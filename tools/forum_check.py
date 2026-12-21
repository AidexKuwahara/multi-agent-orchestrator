#!/usr/bin/env python3
"""turn-forum の1回分の run-dir について、協議の終了後の点検が済んだかを検査する。

    python3 tools/forum_check.py <run-dir> [--draft <draft.md>]

記入の検査だけを行う。内容の正しさや対立の解消は判定しない。自動の再送・修正も
しない。一括実行では、各回の後にこれが 0 で終わるまで次の回へ進まない。

結果の版（herdr-turns/forum-result）
    run-dir に result.json があれば、まず format と version を確かめ、知っている版
    （version 1）なら点検の対象を result.json から取り出す（RESULT.md の見出しは
    読まない）。知らない版なら入力エラーで止まる。RESULT.md の1行目に版のコメント
    （<!-- herdr-turns/forum-result version=N -->）があるのに result.json が無いとき
    も、書き込みに失敗した結果として入力エラーにする。版の無い古い RESULT.md は、
    これまでどおり見出しから読む。

点検の対象（run-dir から取り出すもの）
    RESULT.md の「本人に届かなかった名指しの反論」  → 識別子 #<投稿番号>
    RESULT.md の「未回答の質問」                    → 識別子 #<投稿番号>
    forum.log で宛先に届かなかった名指しの
      question・answer（runtimes/herdr.md 9.8）     → 識別子 #<投稿番号>
    受理しなかった投稿（RESULT.md の「受理しなかった投稿」「認証情報らしき記述で
      拒否した投稿」と forum.log の event=rejected）
                                                    → 識別子 <参加者>/<wake>/block=<n>/<理由コード>
                                                       例: critic/w004/block=3/open-late
    同じ投稿番号が複数の分類に当たるときは、1行で処置すればよい。

draft.md の点検表の書式
    見出し「## 終了後の点検」の下に、次の3列の Markdown の表を置く。

    ## 終了後の点検

    | 対象 | 処置 | 根拠 |
    | --- | --- | --- |
    | #15 | 結論への影響なし（#13 で sales が同じ点を取り下げ済み） | #4 #13 |
    | #13 | 追加確認済み | transcript.md、#18 |
    | critic/w004/block=3/open-late | 保留（利用者の判断待ち） | outbox/critic/w004.md |

    - 対象：上の識別子。1行に1件。
    - 処置：「追加確認済み」「保留」「結論への影響なし」のどれかで始める。処置の語のすぐ後は、終わりか区切り（括弧・コロン・空白・読点）に限る（「保留中」「追加確認済みではない」は認めない）。後ろに
      括弧などで理由を足してよい。
    - 根拠：参照を1つ以上。投稿番号（#12）、ファイル名（forum.log、
      outbox/critic/w004.md など拡張子つき）、URL のどれか。
    - 表に無い対象、処置か根拠が欠けた行は未処理とする。対象以外の行は無視する。

未処理とするもの
    - draft.md が雛形のまま（「（空欄：進行役が書く」を含む、または見出しと
      「議題:」の行の他に何も無い）
    - 対象のうち、点検表に識別子が無いもの
    - 識別子はあるが、処置か根拠の参照が無いもの

終了コード
    0  点検済み
    1  未処理あり（一覧を標準出力に出す）
    2  入力エラー（run-dir・RESULT.md・draft.md が無い、RESULT.md の見出しや
       一覧の行が想定の形でない）
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

TEMPLATE_MARK = "（空欄：進行役が書く"
CHECK_HEADING = "## 終了後の点検"
ACTIONS = ("追加確認済み", "保留", "結論への影響なし")

H_REBUTTAL = "## 本人に届かなかった名指しの反論"
H_QUESTION = "## 未回答の質問"
H_REJECTED = "## 受理しなかった投稿"
H_SECRET = "## 認証情報らしき記述で拒否した投稿"
REQUIRED_HEADINGS = (H_REBUTTAL, H_QUESTION, H_REJECTED)

NONE_LINE = "（なし）"
RE_POST_LINE = re.compile(r"^- #(\d+)（")
RE_REJECT_LINE = re.compile(r"^- (\S+) (w\d+) の (\d+) 通目: .*（([A-Za-z0-9_-]+)）\s*$")
RE_LOG_KV = re.compile(r"(\w+)=(\S+)")
RE_REJECT_ID = re.compile(r"^(\S+?)\s*/\s*(w\d+)\s*/\s*block\s*=\s*(\d+)\s*/\s*([A-Za-z0-9_-]+)$")
RE_POST_ID = re.compile(r"^#(\d+)$")
RE_REF = re.compile(r"#\d+|https?://\S+|[\w./-]+\.(?:md|log|jsonl|json|txt|py|sh)\b")


class InputError(Exception):
    pass


RESULT_FORMAT = "herdr-turns/forum-result"
KNOWN_RESULT_VERSIONS = {1}
RE_RESULT_VERSION = re.compile(r"^<!--\s*herdr-turns/forum-result\s+version=(\d+)\s*-->\s*$")


@dataclass
class Target:
    ident: str
    reasons: list[str] = field(default_factory=list)


def reject_id(member: str, wake: str, block: str, code: str) -> str:
    return f"{member}/{wake}/block={int(block)}/{code}"


def sections(text: str) -> dict[str, list[str]]:
    """'## ' 見出しごとの本文の行。キーは見出しの行（括弧の補足を含む全体）。"""
    out: dict[str, list[str]] = {}
    cur: str | None = None
    for line in text.splitlines():
        if line.startswith("## "):
            cur = line.strip()
            out[cur] = []
        elif cur is not None:
            out[cur].append(line)
    return out


def find_section(secs: dict[str, list[str]], prefix: str) -> list[str] | None:
    for head, body in secs.items():
        if head.startswith(prefix):
            return body
    return None


def list_lines(body: list[str], head: str) -> list[str]:
    lines = [ln.rstrip() for ln in body if ln.strip()]
    if lines == [NONE_LINE]:
        return []
    for ln in lines:
        if not ln.startswith("- "):
            raise InputError(f"RESULT.md の「{head[3:]}」に想定外の行があります: {ln}")
    return lines


def add(targets: dict[str, Target], ident: str, reason: str) -> None:
    t = targets.setdefault(ident, Target(ident))
    if reason not in t.reasons:
        t.reasons.append(reason)


def targets_from_result(text: str) -> dict[str, Target]:
    secs = sections(text)
    targets: dict[str, Target] = {}
    for head in REQUIRED_HEADINGS:
        if find_section(secs, head) is None:
            raise InputError(f"RESULT.md に見出し「{head[3:]}」がありません（ランナーの出力の形が変わった可能性）")
    for head, reason in ((H_REBUTTAL, "本人に届かなかった名指しの反論"), (H_QUESTION, "未回答の質問")):
        for ln in list_lines(find_section(secs, head) or [], head):
            m = RE_POST_LINE.match(ln)
            if not m:
                raise InputError(f"RESULT.md の「{head[3:]}」の行を読めません: {ln}")
            add(targets, f"#{int(m.group(1))}", reason)
    for head in (H_REJECTED, H_SECRET):
        body = find_section(secs, head)
        if body is None:
            continue
        for ln in list_lines(body, head):
            m = RE_REJECT_LINE.match(ln)
            if not m:
                raise InputError(f"RESULT.md の「{head[3:]}」の行を読めません: {ln}")
            add(targets, reject_id(*m.groups()), "受理しなかった投稿")
    return targets


def targets_from_log(text: str, targets: dict[str, Target]) -> None:
    """forum.log から、届かなかった名指しの question・answer と拒否を足す。"""
    accepted: list[tuple[int, str, list[str]]] = []
    last_upto: dict[str, int] = {}
    for line in text.splitlines():
        kv = dict(RE_LOG_KV.findall(line))
        ev = kv.get("event")
        if ev == "deliver" and "member" in kv and kv.get("upto", "").isdigit():
            m = kv["member"]
            last_upto[m] = max(last_upto.get(m, -1), int(kv["upto"]))
        elif ev == "accepted" and kv.get("kind") in ("question", "answer") and kv.get("seq", "").isdigit():
            to = [t for t in kv.get("to", "").split(",") if t and t != "*"]
            if to:
                accepted.append((int(kv["seq"]), kv["kind"], to))
        elif ev == "rejected":
            need = ("member", "wake", "block", "code")
            if not all(k in kv for k in need) or not kv["block"].isdigit():
                raise InputError(f"forum.log の拒否の行を読めません: {line}")
            add(targets, reject_id(*(kv[k] for k in need)), "受理しなかった投稿")
    for seq, kind, to in accepted:
        for member in to:
            if last_upto.get(member, -1) < seq:
                add(targets, f"#{seq}", f"宛先 {member} に届かなかった {kind}")


def is_template(draft: str) -> bool:
    if TEMPLATE_MARK in draft:
        return True
    for ln in draft.splitlines():
        s = ln.strip()
        if not s or s.startswith("#") or s.startswith("議題:") or s.startswith("議題："):
            continue
        return False
    return True


def normalize_ident(cell: str) -> str | None:
    s = cell.strip().strip("`").strip()
    m = RE_POST_ID.match(s)
    if m:
        return f"#{int(m.group(1))}"
    m = RE_REJECT_ID.match(s)
    if m:
        return reject_id(*m.groups())
    return None


def check_rows(draft: str) -> dict[str, list[tuple[str, str]]]:
    """点検表の行。識別子 → [(処置, 根拠)]。"""
    rows: dict[str, list[tuple[str, str]]] = {}
    body = find_section(sections(draft), CHECK_HEADING)
    if body is None:
        return rows
    for ln in body:
        s = ln.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 3:
            cells += [""] * (3 - len(cells))
        ident = normalize_ident(cells[0])
        if ident is None:
            continue
        rows.setdefault(ident, []).append((cells[1], cells[2]))
    return rows


ACTION_TAIL = ("", "（", "(", "：", ":", " ", "\u3000", "、", "。")


def action_ok(action: str) -> bool:
    """処置の語のちょうど後が、終わりか区切り（括弧・コロン・空白・読点）のときだけ認める。"""
    for a in ACTIONS:
        if action.startswith(a):
            rest = action[len(a):]
            if rest == "" or rest.startswith(ACTION_TAIL[1:]):
                return True
    return False


def row_problem(action: str, basis: str) -> str | None:
    if not action_ok(action):
        return "処置が無い（" + "・".join(ACTIONS) + " のどれかで始める）"
    if not RE_REF.search(basis):
        return "根拠の参照が無い（#投稿番号・ファイル名・URL のどれか）"
    return None


def result_md_version(text: str) -> int | None:
    """RESULT.md の1行目の版。コメントが無ければ None（版の無い古い形）。"""
    first = text.split("\n", 1)[0].strip()
    m = RE_RESULT_VERSION.match(first)
    return int(m.group(1)) if m else None


def targets_from_result_json(path: Path) -> dict[str, Target]:
    """result.json（version 1）から点検の対象を取り出す。"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise InputError(f"result.json を読めません: {e}") from e
    if not isinstance(data, dict) or data.get("format") != RESULT_FORMAT:
        raise InputError(f"result.json の format が {RESULT_FORMAT} ではありません")
    version = data.get("version")
    if version not in KNOWN_RESULT_VERSIONS:
        raise InputError(f"result.json の版 {version!r} を知りません（このツールが読めるのは {sorted(KNOWN_RESULT_VERSIONS)}）")
    targets: dict[str, Target] = {}
    try:
        for item in data["unseen_rebuttals"]:
            add(targets, f"#{int(item['seq'])}", "本人に届かなかった名指しの反論")
        for item in data["unanswered"]:
            add(targets, f"#{int(item['seq'])}", "未回答の質問")
        for item in data["rejections"]:
            add(
                targets,
                reject_id(str(item["member"]), str(item["wake"]), str(item["block"]), str(item["code"])),
                "受理しなかった投稿",
            )
    except (KeyError, TypeError, ValueError) as e:
        raise InputError(f"result.json の形が version {version} と合いません: {e!r}") from e
    return targets


def run(run_dir: Path, draft_path: Path) -> tuple[int, list[str]]:
    if not run_dir.is_dir():
        raise InputError(f"run-dir がありません: {run_dir}")
    result = run_dir / "RESULT.md"
    if not result.is_file():
        raise InputError(f"RESULT.md がありません: {result}")
    if not draft_path.is_file():
        raise InputError(f"draft.md がありません: {draft_path}")
    result_text = result.read_text(encoding="utf-8")
    md_version = result_md_version(result_text)
    if md_version is not None and md_version not in KNOWN_RESULT_VERSIONS:
        raise InputError(f"RESULT.md の版 {md_version} を知りません（このツールが読めるのは {sorted(KNOWN_RESULT_VERSIONS)}）")
    result_json = run_dir / "result.json"
    notes: list[str] = []
    if result_json.is_file():
        targets = targets_from_result_json(result_json)
        notes.append("点検の対象は result.json（herdr-turns/forum-result）から取り出しました")
    elif md_version is not None:
        raise InputError(f"RESULT.md に版 {md_version} があるのに result.json がありません（書き込みに失敗した可能性）")
    else:
        targets = targets_from_result(result_text)
    log = run_dir / "forum.log"
    if log.is_file():
        targets_from_log(log.read_text(encoding="utf-8"), targets)
    else:
        raise InputError(f"forum.log がありません: {log}（届かなかった question・answer を確かめられないため、点検済みとは判定しない）")

    draft = draft_path.read_text(encoding="utf-8")
    problems: list[str] = []
    if is_template(draft):
        problems.append(f"draft.md が雛形のまま（{draft_path}）")
    rows = check_rows(draft)
    for ident, t in targets.items():
        what = f"{ident}（{'、'.join(t.reasons)}）"
        if ident not in rows:
            problems.append(f"{what}: 点検表に無い")
            continue
        errs = [row_problem(a, b) for a, b in rows[ident]]
        if all(errs):
            problems.append(f"{what}: {errs[0]}")

    out = notes[:]
    if problems:
        out.append(f"未処理 {len(problems)} 件（点検の対象 {len(targets)} 件）:")
        out += [f"- {p}" for p in problems]
        return 1, out
    out.append(f"点検済み: 対象 {len(targets)} 件すべてに処置と根拠の参照があります（内容の正しさは判定していません）")
    return 0, out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0],
        epilog="\n\n".join(__doc__.split("\n\n")[1:]),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("run_dir", type=Path, help="turn-forum の run-dir（RESULT.md・forum.log・draft.md がある）")
    ap.add_argument("--draft", type=Path, help="draft.md のパス（既定: <run-dir>/draft.md）")
    args = ap.parse_args(argv)
    try:
        code, lines = run(args.run_dir, args.draft or args.run_dir / "draft.md")
    except (InputError, OSError, UnicodeDecodeError) as e:
        print(f"入力エラー: {e}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
