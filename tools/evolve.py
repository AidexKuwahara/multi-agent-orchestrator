#!/usr/bin/env python3
"""議論の台帳（.local/records/consults.jsonl。PC ごと、git に載せない）を足し、読み、見直しの合図を出す。

議論1回（協議・軽い相談・1人への質問・直接対話）ごとに1行を足し、たまった行と
学びの台帳（playbooks/lessons.md）を突き合わせて、「同じ失敗が繰り返された」
「重い失敗が起きた」「規則の無い失敗が繰り返された」を見直しの合図として出す。

    python3 tools/evolve.py brief                       # 議論を始める前に読む
    python3 tools/evolve.py add --name 表示条件の判断 --kind ask-many \\
        --role skeptic=grok --role user=claude \\
        --changed user="返事に直し方の手順を足した（a_user.md）" \\
        --incident subordinate-fact-miss:重="照合役が原文の記載を見落とした" \\
        --evidence "当時の記録のみ"                      # 議論が終わったら足す
    python3 tools/evolve.py add --name 原稿の作り直し --kind work --role maker=claude --reworks 2 \\
        --no-incident "渡した後の知らせと harvest の候補を読んだ" --evidence "当時の記録のみ"
    python3 tools/evolve.py backup                      # 台帳を別の場所に写す（add などの後は自動）
    python3 tools/evolve.py harvest                     # 会話の記録から訂正の発言を拾う（書かない）
    python3 tools/evolve.py scan [--base main | --all]  # コミット前に、差分（か全部）を伏せる語の検査に通す
    python3 tools/evolve.py add --name … --kind ask-many --from-ledger /abs/ledger.json \\
        --evidence "当時の記録のみ"                      # herdr-turns の --ledger-out から役と出来事を読む
    python3 tools/evolve.py amend --ref c0007 --incident ...   # 後から分かったことを足す
    python3 tools/evolve.py review [--mark]             # 見直しの合図と観察を出す
    python3 tools/evolve.py gates                       # 協議の関門の表

自己進化の範囲（playbooks/orchestration.md 13.5）
    - この道具は合図と観察を出すだけで、規則・手順書・台帳を書き換えない。規則を直す・
      効果なしと書く・廃止するのは進行役で、PR にして人間が確かめる（13.2・13.3）。
    - 「定着」は出さない。失敗のタグが一度も出ていない規則は「効果は言えない（未確認の
      まま）」と表示するだけにする（規則を使った回数は自己申告なので数えない）。
    - AI の推奨は出さない。役×AI の件数と「指摘で結論・案が変わった」件数を観察として
      出すだけにする（L-009・L-012：AI の性質は交絡があり規則にしない）。

出来事は自己申告
    出来事（--incident）は進行役が書く。協議では、forum_check.py の点検の対象と RESULT.md の
    一覧（届かなかった反論・受理しなかった投稿・未回答の質問）を見てから add する。失敗が無い
    ときは --no-incident に見た物を書く（書かないと足せない）。
    見直しの印の前後は、ファイルの行の順で決める（--date ではない）。行を並べ替えない。

伏せる語の検査
    自由記述（名前・一言・根拠・見直しの印の文）に、メールアドレス・鍵らしき文字列・
    IP アドレス・電話番号・伏せる語が入っていたら書かない。伏せる語は全角・半角、大文字・
    小文字、空白の違いをそろえて比べる。伏せる語の一覧はリポジトリの外に置く（一覧そのものが顧客情報になる
    ため）：環境変数 MAO_DENY_WORDS のパス、無ければリポジトリの .local/deny-words.txt
    （.gitignore 済み。1行1語、# から行末は注釈）。
    一覧が無いと add・amend・review --mark は止まる（--no-deny-list で、無いことを承知で続ける）。

終了コード
    0  成功（review は合図があっても 0）
    1  入力の誤り・伏せる語の検出・一覧が無い
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import socket
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
def main_root() -> Path:
    """worktree（.local/wt/<名前>）で動いていれば、元の作業フォルダを返す。"""
    if ROOT.parent.name == "wt" and ROOT.parent.parent.name == ".local":
        return ROOT.parents[2]
    return ROOT


# 台帳は案件の話を含むので、git に載せず PC ごとに持つ（別の PC では空から始まる）
LEDGER = main_root() / ".local" / "records" / "consults.jsonl"
LESSONS = ROOT / "playbooks" / "lessons.md"
DEFAULT_DENY = ROOT / ".local" / "deny-words.txt"  # .gitignore 済み

# work は、議論ではなく成果物（原稿・画像・コード・判断）を作って渡した案件・操作（13.5）。
KINDS = ("forum", "ask-many", "ask", "dialog", "work")
SEVERITIES = ("重", "軽")
JST = _dt.timezone(_dt.timedelta(hours=9))
SILENT_RUN = 3  # 失敗の記入が無い議論が何回続いたら、書き漏れを疑うか
REVIEW_EVERY = 5  # 前回の見直しから何行で見直しを促すか

# 出来事のタグ。足すときはここと lessons.md の「出来事のタグ」の行を PR で直す。
TAGS: dict[str, str] = {
    "relay-error": "進行役の要約・中継・メモが誤りを持ち込んだ",
    "screen-read-loss": "回答を画面から読んで欠けた",
    "send-busy": "作業中・確認待ちの相手に送った／送れなかった",
    "delivery-unknown": "届いたかどうか分からなくなった",
    "context-bleed": "前の案件の会話が残って前提が混ざった",
    "usage-limit": "使用量の上限で止まった・返事が無かった",
    "unverified-claim": "法令・仕様の主張や、今の有無・設定の値を、原文・実物で確かめずに決めた",
    "undelivered-rebuttal": "名指しの反論・質問が本人に届かなかった",
    "rejected-post": "投稿が受理されなかった",
    "unchecked-close": "close・上限を議論の終わりと読み、点検せずに結論を書きかけた",
    "quota-misfit": "重い役に少ない枠・上限の低い AI を置いた",
    "evidence-lost": "根拠が一時領域にしか無く、確かめ直せない",
    "assignment-sway": "担当の割り当てで結論が変わった疑い",
    "subordinate-fact-miss": "部下が原文の記載を見落とした・誤って断定した",
    "fake-mismatch": "テストの偽物が実物と違い、通ったのに実機で動かなかった",
    "tool-side-effect": "道具が利用者の画面・入力など意図しないものを動かした",
    "stale-state": "止まった・終わった・古い状態を、見直さずに今の事実として伝えた",
    "irreversible-before-check": "食い違いや未確認を残したまま、取り消しにくい操作をした・賛成した",
    "split-authority": "許可や決定を、2か所で聞いた・決める権限の無い人に聞いた",
    "bulk-replace": "語の一括置換で、変えてはいけない所まで変わった",
    "retry-overrun": "回数を決めずに繰り返し、共有の上限や環境に負担をかけた",
    "secret-exposed": "パスワードなどの値が、画面・会話・記録に出た",
    "lead-bottleneck": "進行役の返事・条件・受け渡しを待って、できた物や担当が止まった",
    "wrong-target": "台本や操作が、決めた相手と違う環境・ペインへ流れた",
    "decision-gap": "渡した決めで元の困り事が残った・前の決めと食い違った",
    "requester-overturned": "依頼元の推薦を覆した（根拠つき）",
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SECRET_RES = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}"),
    re.compile(r"\bxox[abpr]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}\."),  # JWT
    re.compile(r"(?i)\bbearer\s+[\w.~+/-]{16,}"),
    re.compile(r"(?i)(?:password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S{6,}"),
    re.compile(r"(?:パスワード|暗証番号|トークン|秘密鍵|APIキー)\s*[:：=＝]\s*\S{4,}"),
)
IPV4_RE = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
PHONE_RE = re.compile(r"(?<!\d)0\d{1,4}-\d{1,4}-\d{3,4}(?!\d)")


def _norm(text: str) -> str:
    """表記ゆれをそろえる（全角・半角、大文字・小文字、空白）。"""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).casefold()


class InputError(Exception):
    pass


# ---------------------------------------------------------------- 台帳の読み書き


def load_ledger(path: Path = LEDGER) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as err:
            raise InputError(f"{path.name}:{n}: JSON として読めない（{err}）") from err
        if not isinstance(row, dict) or "id" not in row or "type" not in row:
            raise InputError(f"{path.name}:{n}: id と type が要る")
        rows.append(row)
    return rows


ID_PREFIX = {"consult": "c", "amend": "a", "review": "r"}


def next_id(rows: list[dict[str, Any]], kind: str = "consult") -> str:
    """種類ごとの通し番号（議論 c0001、訂正 a0001、見直し r0001）。"""
    prefix = ID_PREFIX[kind]
    nums = [int(r["id"][1:]) for r in rows if re.fullmatch(prefix + r"\d+", str(r.get("id", "")))]
    return f"{prefix}{(max(nums) + 1) if nums else 1:04d}"


def append_row(row: dict[str, Any], path: Path = LEDGER) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


# ---------------------------------------------------------------- 伏せる語


def load_deny_words(explicit: str | None = None) -> list[str] | None:
    """一覧のパスが無ければ None。"""
    raw = explicit or os.environ.get("MAO_DENY_WORDS")
    path = Path(raw).expanduser() if raw else DEFAULT_DENY
    if not raw and not path.is_file():
        path = main_root() / ".local" / "deny-words.txt"  # worktree では本体の一覧を使う
    if not path.is_file():
        return None
    words = []
    for line in path.read_text(encoding="utf-8").splitlines():
        word = line.split("#", 1)[0].strip()
        if word:
            words.append(word)
    return words


def scan_text(text: str, deny: list[str]) -> list[str]:
    """伏せるべきものの種類を返す（語そのものは返さない：画面に出さないため）。"""
    found = []
    wide = unicodedata.normalize("NFKC", text)
    if EMAIL_RE.search(wide):
        found.append("メールアドレス")
    if any(r.search(wide) for r in SECRET_RES):
        found.append("鍵・パスワードらしき文字列")
    if IPV4_RE.search(wide):
        found.append("IP アドレス")
    if PHONE_RE.search(wide):
        found.append("電話番号")
    flat = _norm(text)
    if any(_norm(w) and _norm(w) in flat for w in deny):
        found.append("伏せる語の一覧にある語")
    return found


def check_private(row: dict[str, Any], deny: list[str]) -> None:
    texts: list[tuple[str, str]] = []

    def walk(value: Any, where: str) -> None:
        if isinstance(value, str):
            texts.append((where, value))
        elif isinstance(value, dict):
            for k, v in value.items():
                walk(v, f"{where}.{k}" if where else k)
        elif isinstance(value, list):
            for i, v in enumerate(value):
                walk(v, f"{where}[{i}]")

    walk(row, "")
    problems = []
    for where, text in texts:
        kinds = scan_text(text, deny)
        if kinds:
            problems.append(f"{where}: {'・'.join(kinds)}")
    if problems:
        raise InputError("伏せるべき記述があるので書かない：" + "／".join(problems))


# ---------------------------------------------------------------- 引数の解釈


def parse_role(spec: str) -> dict[str, str]:
    m = re.fullmatch(r"([A-Za-z0-9_-]{1,32})=([A-Za-z0-9_-]{1,32})(?:@([A-Za-z0-9:_-]{1,32}))?", spec)
    if not m:
        raise InputError(f"--role は 役名=AI[@ペイン] の形（例 skeptic=grok@w3F:p3）：{spec}")
    role = {"role": m.group(1), "agent": m.group(2).lower()}
    if m.group(3):
        role["pane"] = m.group(3)
    return role


def parse_incident(spec: str) -> dict[str, str]:
    m = re.fullmatch(r"([a-z-]+)(?::(重|軽))?=(.+)", spec, re.S)
    if not m:
        raise InputError(f"--incident は タグ[:重|:軽]=一言 の形：{spec}")
    tag, sev, note = m.group(1), m.group(2) or "軽", m.group(3).strip()
    if tag not in TAGS:
        raise InputError(f"知らないタグ {tag}。使えるタグ：{', '.join(TAGS)}（足すときは evolve.py の TAGS と lessons.md を PR で直す）")
    if not note:
        raise InputError("--incident の一言が空")
    return {"tag": tag, "severity": sev, "note": note}


def parse_changed(spec: str, roles: set[str] | None) -> dict[str, str]:
    role, sep, why = spec.partition("=")
    if not sep or not why.strip():
        raise InputError(f"--changed は 役名=何が変わったか（根拠）の形：{spec}")
    if roles is not None and role not in roles:
        raise InputError(f"--changed の役名 {role} が --role に無い")
    return {"role": role, "what": why.strip()}


def require_evidence(text: str | None) -> str:
    if not text or not text.strip():
        raise InputError("--evidence が要る（後から開ける根拠のパス、または「当時の記録のみ」）")
    return text.strip()


# ---------------------------------------------------------------- 学びの台帳


def load_lessons(path: Path = LESSONS) -> dict[str, dict[str, Any]]:
    """L-xxx ごとに 題・タグ・独立確認の状態を返す。"""
    lessons: dict[str, dict[str, Any]] = {}
    current: dict[str, Any] | None = None
    in_confirm = False
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^## (L-\d{3}) (.+)$", line)
        if m:
            current = {"id": m.group(1), "title": m.group(2).strip(), "tags": [], "confirm": ""}
            lessons[m.group(1)] = current
            in_confirm = False
            continue
        if current is None:
            continue
        if in_confirm and line.startswith("  "):
            # 「- 確認：」の下に字下げで続く箇条も確認の記載として読む（L-009 の形）
            current["confirm"] += " " + line.strip()
            continue
        in_confirm = False
        m = re.match(r"^- 出来事のタグ：(.+)$", line)
        if m:
            current["tags"] = re.findall(r"`([a-z-]+)`", m.group(1))
            continue
        if line.startswith("- 確認："):
            current["confirm"] = line[len("- 確認："):].strip()
            in_confirm = True
    return lessons


def confirm_state(text: str) -> str:
    if not text:
        return "独立確認の記載なし"
    if "独立確認済み" not in text:
        return "独立未確認"
    # 「観察3は独立確認済み」「規則1・2は…」のように一部だけを確かめた書き方は「一部」にする。
    # 言い過ぎより控えめに倒す（13.5 の5：定着と言えるのは独立確認の記録があるときだけ）。
    if "未確認" in text or re.search(r"(?:観察|規則|原因)\s*\d", text):
        return "一部独立確認済み"
    return "独立確認済み"


# ---------------------------------------------------------------- 集計


def consults_only(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in rows if r.get("type") == "consult"]


def merged_incidents(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, str]]]:
    """議論の id → 出来事（議論の行と、後から足した amend の行を合わせる）。"""
    out: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        if r.get("type") == "consult":
            out[r["id"]].extend(r.get("incidents", []))
        elif r.get("type") == "amend":
            out[r["ref"]].extend(r.get("incidents", []))
    return out


def merged_changed(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, str]]]:
    out: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        if r.get("type") == "consult":
            out[r["id"]].extend(r.get("changed", []))
        elif r.get("type") == "amend":
            out[r["ref"]].extend(r.get("changed", []))
    return out


def since_last_review(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    last = max((i for i, r in enumerate(rows) if r.get("type") == "review"), default=-1)
    return [r for r in rows[last + 1:] if r.get("type") == "consult"]


def signals(rows: list[dict[str, Any]], lessons: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """見直しの合図。前回の見直し（review --mark）の後に足した出来事だけが合図を起こす。

    - repeat：同じタグの出来事が、別々の2回以上の議論で起きた（過去の分も数える）。
      そのうち1回以上が前回の見直しの後のとき合図にする。タグを持つ学びがあれば
      「規則が防げていない疑い」、無ければ「新しい学びの候補」。
    - severe：前回の見直しの後に、重い出来事が1回でも起きた（まれだが結論を左右する
      失敗は2回を待たない）。
    - silent：前回の見直しの後の議論が3回以上あり、直近の3回に失敗の記入が1つも無い
      （「無かった」ではなく「書いていない」を疑う。2026-12-24 の監査）。
    処置した合図は review --mark で消える。同じ失敗がまた起きれば、また出る。
    """
    last = max((i for i, r in enumerate(rows) if r.get("type") == "review"), default=-1)
    fresh_rows = {id(r) for r in rows[last + 1:]}
    by_tag: dict[str, set[str]] = defaultdict(set)
    fresh_tags: dict[str, set[str]] = defaultdict(set)
    severe: list[tuple[str, dict[str, str]]] = []
    for r in rows:
        if r.get("type") not in ("consult", "amend"):
            continue
        cid = r["id"] if r.get("type") == "consult" else r["ref"]
        for i in r.get("incidents", []):
            by_tag[i["tag"]].add(cid)
            if id(r) in fresh_rows:
                fresh_tags[i["tag"]].add(cid)
                if i.get("severity") == "重":
                    severe.append((cid, i))
    tag_to_lessons: dict[str, list[str]] = defaultdict(list)
    for lid, lesson in lessons.items():
        for tag in lesson["tags"]:
            tag_to_lessons[tag].append(lid)
    out: list[dict[str, Any]] = []
    for tag, cids in sorted(by_tag.items()):
        if len(cids) < 2 or not fresh_tags.get(tag):
            continue
        lids = tag_to_lessons.get(tag, [])
        out.append({
            "kind": "repeat",
            "tag": tag,
            "consults": sorted(cids),
            "lessons": lids,
            "message": (f"{'・'.join(lids)} の規則が防げていない疑い：直すか「効果なし」と書く"
                        if lids else "規則の無い失敗が繰り返された：新しい学びを起こす候補"),
        })
    for cid, i in severe:
        lids = tag_to_lessons.get(i["tag"], [])
        out.append({
            "kind": "severe",
            "tag": i["tag"],
            "consults": [cid],
            "lessons": lids,
            "message": f"重い出来事（{i['note']}）：1回でも原因を見て、規則を直すか学びを起こすかを決める",
        })
    fresh = [r["id"] for r in since_last_review(rows)]
    inc = merged_incidents(rows)
    if len(fresh) >= SILENT_RUN and not any(inc.get(c) for c in fresh[-SILENT_RUN:]):
        out.append({
            "kind": "silent", "tag": "-", "consults": fresh[-SILENT_RUN:], "lessons": [],
            "message": "失敗の記入が続けて無い：`evolve.py harvest` で訂正の発言を拾い、書き漏れを amend・add で足す。"
                       "本当に無ければ、見た物を review --mark の --note に書く",
        })
    return out


def lesson_status(rows: list[dict[str, Any]], lessons: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    inc = merged_incidents(rows)
    out = []
    for lid, lesson in lessons.items():
        tags = set(lesson["tags"])
        hits = sum(1 for items in inc.values() if tags & {i["tag"] for i in items})
        if not lesson["tags"]:
            note = "タグなし（出来事と結べないので、台帳からは効果を言えない）"
        elif hits == 0:
            note = "台帳の議論ではこの失敗は出ていない（効果は言えない）"
        else:
            note = f"この失敗が出た議論 {hits} 回"
        out.append({"id": lid, "title": lesson["title"], "tags": lesson["tags"],
                    "confirm": confirm_state(lesson["confirm"]), "note": note})
    return out


def observations(rows: list[dict[str, Any]]) -> list[tuple[str, str, int, int]]:
    """(役名, AI, 割り当て回数, 指摘で結論・案が変わった回数)。推奨には使わない。"""
    changed = merged_changed(rows)
    count: Counter[tuple[str, str]] = Counter()
    moved: Counter[tuple[str, str]] = Counter()
    for r in consults_only(rows):
        roles = {x["role"]: x["agent"] for x in r.get("roles", [])}
        for role, agent in roles.items():
            count[(role, agent)] += 1
        for c in {x["role"] for x in changed.get(r["id"], [])}:
            if c in roles:
                moved[(c, roles[c])] += 1
    return [(role, agent, n, moved[(role, agent)]) for (role, agent), n in sorted(count.items())]


# ---------------------------------------------------------------- 出力


def render_brief(rows: list[dict[str, Any]], lessons: dict[str, dict[str, Any]], kind: str | None) -> str:
    out = ["# 議論の前に読むこと（tools/evolve.py brief）", ""]
    pending = since_last_review(rows)
    out.append(f"- 台帳の議論：{len(consults_only(rows))} 回。前回の見直しの後：{len(pending)} 回。")
    if len(pending) >= REVIEW_EVERY:
        out.append(f"- **見直しの時期**：前回の見直しから {len(pending)} 回たまった。"
                   "`python3 tools/evolve.py review` を読み、合図を処置してから `review --mark` する。")
    consults = consults_only(rows)
    if not consults:
        out.append("- この PC の台帳はまだ空。リポジトリの学び（lessons.md）だけを使い、前の案件の話を持ち込まない。")
    if consults:
        last = consults[-1]
        out.append(f"- 直近の議論：{last['id']} {last.get('date', '')} {last.get('name', '')}"
                   "（この後の議論を足し忘れていないか確かめる）")
    sig = signals(rows, lessons)
    if sig:
        out += ["", "## 処置していない見直しの合図（前回の見直しの後）", ""]
        for s in sig:
            out.append(f"- [{s['kind']}] `{s['tag']}` {', '.join(s['consults'])}：{s['message']}")
    out += ["", "## 規則を照らす（学びの台帳）", ""]
    for st in lesson_status(rows, lessons):
        tags = ", ".join(f"`{t}`" for t in st["tags"]) or "なし"
        out.append(f"- {st['id']} {st['title']}（{st['confirm']}。タグ {tags}。{st['note']}）")
    out += ["", "## 割り当ての前に", "",
            "- 重い役（照合・批判・懐疑・唯一の当事者）に少ない枠を置かない。Codex は絵とデザインの校正だけに使う"
            "（runtimes/herdr.md 第10章、L-010・L-011）。協議なら forum_precheck.py を通す。",
            "- AI の向き不向きは推奨しない（L-009・L-012）。役と AI の件数の観察は review で見る。"]
    if kind:
        out += ["", f"- 今回の種類：{kind}。終わったら `python3 tools/evolve.py add --kind {kind} …` で1行足す。"]
    return "\n".join(out) + "\n"


def render_review(rows: list[dict[str, Any]], lessons: dict[str, dict[str, Any]]) -> str:
    out = ["# 見直し（tools/evolve.py review）", "",
           "合図は「見るべき所」を示すだけで、規則の正しさは判定しない。処置（規則を直す・"
           "効果なしと書く・学びを起こす・処置不要と判断する）は進行役が決め、手順書・台帳の"
           "変更は PR にする（orchestration.md 13.2・13.3・13.5）。", ""]
    sig = signals(rows, lessons)
    out.append("## 見直しの合図")
    out.append("")
    if not sig:
        out.append("- なし")
    for s in sig:
        lids = f"（{'・'.join(s['lessons'])}）" if s["lessons"] else "（対応する学びなし）"
        out.append(f"- [{s['kind']}] `{s['tag']}` {TAGS.get(s['tag'], '')}{lids}：議論 {', '.join(s['consults'])}。{s['message']}")
    pending = since_last_review(rows)
    out += ["", f"## 前回の見直しの後の議論（{len(pending)} 回）", ""]
    inc = merged_incidents(rows)
    for r in pending:
        tags = ", ".join(f"{i['tag']}({i['severity']})" for i in inc.get(r["id"], [])) or ("出来事なし（確かめた）" if r.get("no_incident") else "出来事の記入なし")
        out.append(f"- {r['id']} {r.get('date', '')} {r.get('kind', '')} {r.get('name', '')}：{tags}")
    out += ["", "## 学びごとの状態", ""]
    for st in lesson_status(rows, lessons):
        out.append(f"- {st['id']}：{st['confirm']}。{st['note']}")
    out += ["", "## 観察（推奨ではない。「変わった」は記入した回だけを数える）", ""]
    obs = observations(rows)
    if obs:
        out += ["| 役名 | AI | 割り当て | 指摘で結論・案が変わった |", "| --- | --- | --- | --- |"]
        out += [f"| {r} | {a} | {n} | {m} |" for r, a, n, m in obs]
    else:
        out.append("- まだ無い")
    return "\n".join(out) + "\n"


def render_gates(rows: list[dict[str, Any]]) -> str:
    head = ("| 日付 | 協議 | precheck rc | precheck の注意と判断 | forum_check rc | "
            "返事・議事録の前に 0 だったか | draft.md が雛形のまま終わったか | 所要（準備／協議／点検と判断／記録と返事） |")
    out = [head, "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in consults_only(rows):
        if r.get("kind") != "forum":
            continue
        g = r.get("gates", {})
        out.append("| " + " | ".join(str(x) for x in (
            r.get("date", ""), r.get("name", ""), g.get("precheck_rc", "未記入"), g.get("precheck_note", "未記入"),
            g.get("check_rc", "未記入"), g.get("zero_before_reply", "未記入"), g.get("draft_left_blank", "未記入"),
            r.get("minutes", "未測"))) + " |")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- コマンド


def backup_dir() -> Path | None:
    """写しを置く親フォルダ。.local/backup-dir.txt（1行、PC ごと）に書く。無ければ写さない。"""
    conf = main_root() / ".local" / "backup-dir.txt"
    if not conf.is_file():
        return None
    line = conf.read_text(encoding="utf-8").strip()
    return Path(line) if line else None


def backup_ledger(ledger: Path, parent: Path, host: str | None = None) -> Path:
    """台帳を <親>/kenja/<PC の名前>/ に写す。最新の1つと、日ごとの1つ。

    親フォルダが無ければ作らない（共有フォルダがつながっていないときに、手元へ書かないため）。
    写しのほうが台帳より進んでいる・食い違うときは、台帳が壊れた疑いがあるので上書きしない。
    """
    if not parent.is_dir():
        raise InputError(f"写しの置き場が無い（共有フォルダがつながっているか確かめる）：{parent}")
    data = ledger.read_bytes()
    target = parent / "kenja" / re.sub(r"[^\w.-]", "_", host or socket.gethostname())
    target.mkdir(parents=True, exist_ok=True)
    latest = target / "consults.jsonl"
    if latest.exists() and not data.startswith(latest.read_bytes()):
        raise InputError(f"写しに、いまの台帳に無い行がある。台帳が欠けていないか確かめる：{latest}")
    for name in (f"consults-{_dt.date.today():%Y%m%d}.jsonl", "consults.jsonl"):
        part = target / (name + ".part")
        part.write_bytes(data)
        if part.read_bytes() != data:
            raise InputError(f"写しの中身が合わない：{part}")
        os.replace(part, target / name)
    return latest


def backup_after_write(ledger: Path) -> None:
    """台帳に書いた後の自動の写し。失敗しても台帳は書けているので、注意だけ出す。"""
    if ledger.resolve() != LEDGER.resolve():
        return
    parent = backup_dir()
    if parent is None:
        return
    try:
        backup_ledger(ledger, parent)
    except (InputError, OSError) as err:
        print(f"注意：台帳には書いたが、写しを取れなかった（{err}）", file=sys.stderr)


def cmd_backup(args: argparse.Namespace) -> int:
    parent = args.to or backup_dir()
    if parent is None:
        raise InputError("写しの置き場が決まっていない（.local/backup-dir.txt に1行で書くか、--to で渡す）")
    if not args.ledger.is_file():
        raise InputError("台帳がまだ無い")
    print(f"台帳を写した：{backup_ledger(args.ledger, parent)}")
    return 0


def deny_or_stop(args: argparse.Namespace) -> list[str]:
    deny = load_deny_words(args.deny_list)
    if deny is None:
        if not args.no_deny_list:
            raise InputError("伏せる語の一覧が無い（MAO_DENY_WORDS か .local/deny-words.txt）。"
                             "置いてから足すか、承知のうえで --no-deny-list を付ける")
        print("注意：伏せる語の一覧なしで検査した（メール・鍵らしき文字列だけ）", file=sys.stderr)
        deny = []
    return deny


# herdr の pane list が出す AI の名前を、この台帳の呼び名にそろえる。
# この環境では Cursor のペインが Grok を動かしている（pane-39）。
AGENT_ALIASES = {"cursor": "grok"}
LEDGER_FORMAT = "herdr-turns/ledger"


def load_herdr_ledger(path: Path) -> tuple[str | None, list[dict[str, str]], list[dict[str, str]]]:
    """herdr-turns の --ledger-out の JSON から (種類, 役, 出来事) を読む。

    役の AI は AGENT_ALIASES でそろえる。AI が分からない役は "unknown"。出来事は
    機械で分かったものだけで、重さは「軽」（重いかは進行役が --incident で足す）。
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise InputError(f"--from-ledger を読めない（{err}）") from err
    if data.get("format") != LEDGER_FORMAT or data.get("version") != 1:
        raise InputError(f"--from-ledger の形式が違う（format={data.get('format')} version={data.get('version')}）")
    kind = data.get("kind") if data.get("kind") in KINDS else None
    roles = []
    for r in data.get("roles") or []:
        agent = str(r.get("agent") or "unknown").lower()
        role = {"role": str(r.get("role")), "agent": AGENT_ALIASES.get(agent, agent)}
        if r.get("pane"):
            role["pane"] = str(r["pane"])
        roles.append(role)
    incidents = []
    for i in data.get("incidents") or []:
        tag = str(i.get("tag"))
        if tag not in TAGS:
            raise InputError(f"--from-ledger に知らないタグ {tag}（evolve.py の TAGS を確かめる）")
        incidents.append({"tag": tag, "severity": "軽", "note": "（道具の記録）" + str(i.get("note") or "")})
    return kind, roles, incidents


def cmd_add(args: argparse.Namespace) -> int:
    rows = load_ledger(args.ledger)
    roles = [parse_role(s) for s in args.role]
    machine_incidents: list[dict[str, str]] = []
    if args.from_ledger:
        kind, ledger_roles, machine_incidents = load_herdr_ledger(args.from_ledger)
        if kind and kind != args.kind:
            raise InputError(f"--kind {args.kind} と --from-ledger の種類 {kind} が違う")
        given = {r["role"] for r in roles}
        roles += [r for r in ledger_roles if r["role"] not in given]
    if not roles:
        raise InputError("--role が1つ以上要る（1人への質問でも役名と AI を書く）")
    names = [r["role"] for r in roles]
    if len(set(names)) != len(names):
        raise InputError("--role の役名が重複している")
    if not args.name.strip():
        raise InputError("--name が空")
    row: dict[str, Any] = {
        "id": next_id(rows),
        "type": "consult",
        "date": args.date or _dt.date.today().isoformat(),
        "name": args.name.strip(),
        "kind": args.kind,
        "roles": roles,
        "changed": [parse_changed(s, set(names)) for s in args.changed],
        "incidents": machine_incidents + [parse_incident(s) for s in args.incident],
        "evidence": require_evidence(args.evidence),
    }
    if args.zero_before_reply == "no" and not any(
            i["tag"] == "unchecked-close" for i in row["incidents"]):
        row["incidents"].append({"tag": "unchecked-close", "severity": "軽",
                                 "note": "（道具の記録）点検が 0 になる前に返事・議事録を書いた"})
    if args.no_incident is not None:
        if any(re.search(r"訂正|誤り|取り消", c["what"]) for c in row["changed"]):
            print("注意：--changed に「訂正・誤り・取り消し」がある。進行役か部下の失敗なら、"
                  "amend --incident で足す", file=sys.stderr)
        if row["incidents"]:
            raise InputError("--no-incident と出来事（--incident・--from-ledger）は一緒に書けない")
        if not args.no_incident.strip():
            raise InputError("--no-incident には、何を見て無いと言えるかを書く")
        row["no_incident"] = args.no_incident.strip()
    elif not row["incidents"]:
        raise InputError("失敗の記入が無い（道具の記録も0件）。失敗・やり直し・訂正が無かったなら --no-incident に何を見て確かめたかを書く"
                         "（あったなら --incident。書かないと「無かった」と「書き忘れた」を区別できない）")
    if args.kind == "work":
        if args.reworks is None or not re.fullmatch(r"\d+|不明", args.reworks):
            raise InputError("成果物の案件（work）は --reworks（渡した後に直して渡し直した回数。0 も書く。"
                             "数えていなければ 不明）が要る")
        row["reworks"] = int(args.reworks) if args.reworks != "不明" else "不明"
    elif args.reworks is not None:
        raise InputError("--reworks は --kind work のときだけ")
    if args.requester:
        row["requester"] = args.requester
    if args.recommendation:
        row["recommendation"] = args.recommendation
    if args.minutes:
        row["minutes"] = args.minutes
    gates = {k: v for k, v in (
        ("precheck_rc", args.precheck_rc), ("precheck_note", args.precheck_note), ("check_rc", args.check_rc),
        ("zero_before_reply", args.zero_before_reply), ("draft_left_blank", args.draft_left_blank),
    ) if v is not None}
    if args.kind == "forum":
        missing = [k for k in ("precheck_rc", "precheck_note", "check_rc", "zero_before_reply", "draft_left_blank")
                   if k not in gates]
        if missing:
            raise InputError("協議（forum）は関門の項目が要る：" + ", ".join("--" + m.replace("_", "-") for m in missing))
        row["gates"] = gates
    elif gates:
        raise InputError("関門の項目は --kind forum のときだけ")
    check_private(row, deny_or_stop(args))
    append_row(row, args.ledger)
    backup_after_write(args.ledger)
    print(json.dumps({"added": row["id"]}, ensure_ascii=False))
    return 0


def cmd_amend(args: argparse.Namespace) -> int:
    rows = load_ledger(args.ledger)
    target = next((r for r in rows if r.get("id") == args.ref and r.get("type") == "consult"), None)
    if target is None:
        raise InputError(f"議論 {args.ref} が台帳に無い")
    roles = {x["role"] for x in target.get("roles", [])}
    row: dict[str, Any] = {
        "id": next_id(rows, "amend"),
        "type": "amend",
        "date": args.date or _dt.date.today().isoformat(),
        "ref": args.ref,
        "changed": [parse_changed(s, roles) for s in args.changed],
        "incidents": [parse_incident(s) for s in args.incident],
        "evidence": require_evidence(args.evidence),
    }
    if not row["changed"] and not row["incidents"]:
        raise InputError("amend は --changed か --incident を1つ以上")
    check_private(row, deny_or_stop(args))
    append_row(row, args.ledger)
    backup_after_write(args.ledger)
    print(json.dumps({"added": row["id"], "ref": args.ref}, ensure_ascii=False))
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    rows = load_ledger(args.ledger)
    print(render_review(rows, load_lessons(args.lessons)), end="")
    if args.mark:
        if not args.note or not args.note.strip():
            raise InputError("--mark には --note（合図ごとの処置の要旨か、PR の番号）が要る")
        row = {"id": next_id(rows, "review"), "type": "review",
               "date": args.date or _dt.date.today().isoformat(), "note": args.note.strip()}
        check_private(row, deny_or_stop(args))
        append_row(row, args.ledger)
        backup_after_write(args.ledger)
        print(json.dumps({"added": row["id"], "type": "review"}, ensure_ascii=False))
    return 0


CORRECTION_RE = re.compile(r"訂正|申し訳|誤りでした|誤っていました|間違えて|間違いでした|取り下げ|取り消します|"
                           r"間に合わず|見落とし|先に確かめるべき|行き違い")


def transcripts(since: str) -> list[Path]:
    """この作業フォルダの会話の記録のうち、since（JST の日）以後に更新された物。古い順。"""
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(main_root()))
    files = (Path.home() / ".claude" / "projects" / slug).glob("*.jsonl")
    dated = [(f.stat().st_mtime, f) for f in files]
    return [f for m, f in sorted(dated) if _dt.datetime.fromtimestamp(m, JST).date().isoformat() >= since]


def to_jst(stamp: str) -> str:
    """記録の UTC の時刻を JST の「YYYY-MM-DDTHH:MM」にする。読めなければ空。"""
    try:
        t = _dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return ""
    return (t if t.tzinfo else t.replace(tzinfo=_dt.timezone.utc)).astimezone(JST).isoformat()[:16]


def corrections(path: Path, since: str) -> list[tuple[str, str]]:
    """会話の記録から、訂正らしい文を (JST の時刻, 文) で返す。同じ文は1回だけ。"""
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(row, dict) or row.get("type") != "assistant":
                continue
            stamp = to_jst(str(row.get("timestamp") or ""))
            message = row.get("message")
            if stamp[:10] < since or not isinstance(message, dict):
                continue
            content = message.get("content")
            blocks = content if isinstance(content, list) else [{"type": "text", "text": content}]
            for b in blocks:
                if not isinstance(b, dict) or b.get("type") != "text":
                    continue
                for text in re.split(r"(?<=。)|\n", str(b.get("text") or "")):
                    text = text.strip()
                    if CORRECTION_RE.search(text) and text not in seen:
                        seen.add(text)
                        out.append((stamp, text))
    return out


def cmd_harvest(args: argparse.Namespace) -> int:
    """訂正の発言を画面に出すだけ。台帳には書かない（案件の名前が混ざるので、進行役が書き直して足す）。"""
    since = args.since or max((r.get("date", "") for r in load_ledger(args.ledger) if r.get("type") == "review"),
                              default="")
    paths = [args.transcript] if args.transcript else transcripts(since)
    if not paths or not all(p.is_file() for p in paths):
        raise InputError("会話の記録が見つからない（--transcript で渡す）")
    total = 0
    for path in paths:
        found = corrections(path, since)
        total += len(found)
        if found:
            print(f"## {path.name}")
        for stamp, text in found:
            print(f"- {stamp} {text[:160]}")
    print(f"読んだ記録 {len(paths)} 本（同じフォルダで動いた部下の会話も入る）。"
          f"候補 {total} 件（{since or '最初'} から、時刻は JST）。台帳に無い失敗だけを、案件の名前を外して足す。"
          "語で拾うので、漏れと無関係な文がある")
    return 0


def added_lines(diff: str) -> list[tuple[str, int, str]]:
    """git diff の足した行を (ファイル, 行番号, 文) で返す。"""
    out: list[tuple[str, int, str]] = []
    path, n, in_hunk = "", 0, False
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            in_hunk = False
        elif not in_hunk and line.startswith("+++ "):
            path = line[4:].removeprefix("b/")
        elif line.startswith("@@"):
            m = re.match(r"@@ -\S+ \+(\d+)", line)
            n, in_hunk = int(m.group(1)) if m else 0, True
        elif in_hunk and line.startswith("+"):
            out.append((path, n, line[1:]))
            n += 1
    return out


def scan_all(repo: Path, deny: list[str]) -> int:
    """git に載っている全部のファイルに、伏せる語が残っていないかを見る（形だけの検査は試験の値に当たるので外す）。"""
    res = subprocess.run(["git", "ls-files", "-z"], cwd=repo, capture_output=True, check=False)
    if res.returncode != 0:
        raise InputError(f"git ls-files が失敗した（{res.stderr.decode('utf-8', 'replace').strip()}）")
    words = [w for w in map(_norm, deny) if w]
    names = [n for n in res.stdout.decode("utf-8", "replace").split("\0") if n]
    hits = [f"{n}: ファイル名" for n in names if any(w in _norm(n) for w in words)]
    for name in names:
        path = repo / name
        if path.is_file():
            for n, text in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if any(w in _norm(text) for w in words):
                    hits.append(f"{name}:{n}")
    for h in hits:
        print(h)
    print(f"ファイル {len(names)}、伏せる語が見つかった所 {len(hits)}（過去の履歴・Issue・PR は見ていない）")
    return 1 if hits else 0


def cmd_scan(args: argparse.Namespace) -> int:
    """これからコミット・PR にする差分の、足した行とファイル名を伏せる語の検査に通す。"""
    deny = deny_or_stop(args)
    if args.all:
        return scan_all(args.repo, deny)
    scope = [f"{args.base}...HEAD"] if args.base else ["--cached"]

    def diff(*options: str) -> str:
        cmd = ["git", "-c", "core.quotepath=off", "diff", *options, *scope]
        res = subprocess.run(cmd, cwd=args.repo, capture_output=True, check=False)
        if res.returncode != 0:
            raise InputError(f"git diff が失敗した（{res.stderr.decode('utf-8', 'replace').strip()}）")
        return res.stdout.decode("utf-8", "replace")

    lines = added_lines(diff("--no-color", "--no-ext-diff", "--unified=0", "--src-prefix=a/", "--dst-prefix=b/"))
    # 名前だけの変更・空ファイル・バイナリは足した行が出ないので、名前は別に取る
    names = [n for n in diff("--name-only", "-z", "--diff-filter=d").split("\0") if n]
    hits = [f"{path}:{n}: {'・'.join(k)}" for path, n, text in lines if (k := scan_text(text, deny))]
    hits += [f"{path}: ファイル名に{'・'.join(k)}" for path in names if (k := scan_text(path, deny))]
    for h in hits:
        print(h)
    print(f"足した行 {len(lines)}、ファイル {len(names)}、見つかった所 {len(hits)}"
          "（バイナリの中身・コミットの文・PR の本文は見ていない）")
    if not names:
        print("注意：差分が空。git add の後か、--base main を付けて実行する", file=sys.stderr)
    return 1 if hits else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="議論の台帳と見直しの合図")
    p.add_argument("--ledger", type=Path, default=LEDGER)
    p.add_argument("--lessons", type=Path, default=LESSONS)
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("brief", help="議論を始める前に読む")
    b.add_argument("--kind", choices=KINDS)

    a = sub.add_parser("add", help="議論1回を足す")
    a.add_argument("--name", required=True, help="短い仮名（固有名・顧客名を入れない）")
    a.add_argument("--kind", required=True, choices=KINDS)
    a.add_argument("--role", action="append", default=[], help="役名=AI[@ペイン]（繰り返す）")
    a.add_argument("--from-ledger", type=Path,
                   help="herdr-turns の --ledger-out の JSON。役と、機械で分かった出来事を読む（--role が優先）")
    a.add_argument("--changed", action="append", default=[], help="役名=その役の指摘で結論・案が何と変わったか（根拠）")
    a.add_argument("--incident", action="append", default=[], help="タグ[:重|:軽]=一言")
    a.add_argument("--no-incident", help="失敗が無かったときに必ず書く。何を見て無いと言えるか")
    a.add_argument("--reworks", help="work だけ：渡した後に直して渡し直した回数か、不明")
    a.add_argument("--evidence", help="根拠のパス（.local/records/forums/… など）か「当時の記録のみ」")
    a.add_argument("--requester", help="依頼元の種類（例 人間・他案件のペイン）")
    a.add_argument("--recommendation", choices=("そのまま", "修正して採用", "覆した", "推薦なし"))
    a.add_argument("--minutes", help="所要（測っていなければ書かない。推測で埋めない）")
    a.add_argument("--precheck-rc")
    a.add_argument("--precheck-note")
    a.add_argument("--check-rc")
    a.add_argument("--zero-before-reply", choices=("yes", "no"))
    a.add_argument("--draft-left-blank", choices=("yes", "no"))
    a.add_argument("--date")
    a.add_argument("--deny-list")
    a.add_argument("--no-deny-list", action="store_true")

    m = sub.add_parser("amend", help="後から分かったことを足す（元の行は書き換えない）")
    m.add_argument("--ref", required=True)
    m.add_argument("--changed", action="append", default=[])
    m.add_argument("--incident", action="append", default=[])
    m.add_argument("--evidence")
    m.add_argument("--date")
    m.add_argument("--deny-list")
    m.add_argument("--no-deny-list", action="store_true")

    r = sub.add_parser("review", help="見直しの合図と観察")
    r.add_argument("--mark", action="store_true", help="見直しを済ませた印の行を足す")
    r.add_argument("--note")
    r.add_argument("--date")
    r.add_argument("--deny-list")
    r.add_argument("--no-deny-list", action="store_true")

    k = sub.add_parser("backup", help="台帳を、共有フォルダなど別の場所に写す")
    k.add_argument("--to", type=Path, help="置き場の親フォルダ。無ければ .local/backup-dir.txt")

    h = sub.add_parser("harvest", help="会話の記録から訂正の発言を拾い、書き漏れの候補を画面に出す")
    h.add_argument("--transcript", type=Path)
    h.add_argument("--since", help="YYYY-MM-DD。無ければ前回の見直しの日")

    c = sub.add_parser("scan", help="コミット前に、差分の足した行を伏せる語の検査に通す")
    c.add_argument("--base", help="この枝との差を見る（例 main）。無ければ git add した分")
    c.add_argument("--all", action="store_true", help="差分でなく、git に載っている全部のファイルを見る")
    c.add_argument("--repo", type=Path, default=ROOT)
    c.add_argument("--deny-list")
    c.add_argument("--no-deny-list", action="store_true")

    sub.add_parser("gates", help="協議の関門の表")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "brief":
            print(render_brief(load_ledger(args.ledger), load_lessons(args.lessons), args.kind), end="")
            return 0
        if args.cmd == "add":
            return cmd_add(args)
        if args.cmd == "amend":
            return cmd_amend(args)
        if args.cmd == "review":
            return cmd_review(args)
        if args.cmd == "backup":
            return cmd_backup(args)
        if args.cmd == "harvest":
            return cmd_harvest(args)
        if args.cmd == "scan":
            return cmd_scan(args)
        if args.cmd == "gates":
            print(render_gates(load_ledger(args.ledger)), end="")
            return 0
    except InputError as err:
        print(f"evolve: {err}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
