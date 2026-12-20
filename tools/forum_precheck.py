#!/usr/bin/env python3
"""協議（herdr の turn-forum）を始める前に、役・発言の枠・資料を規則と照らす。

turn-forum に渡すのと同じ引数をそのまま渡す。協議に関係しない引数（--run-dir・--minutes など）は無視する。

    python3 tools/forum_precheck.py --member "w3F:p2=skeptic:posts=3" \\
        --role "skeptic=懐疑役。…" --topic-file topic.md [--run-dir …] \\
        [--sole NAME] [--allow "NAME:posts=理由"] [--allow "NAME:materials=理由"] [--no-herdr]

照らす規則（playbooks/orchestration.md Step 2、runtimes/herdr.md 第10章、学びの台帳 L-010・L-011）
    1. 引数が turn-forum に受け付けられる形か：参加者 2〜4 人、名前は英小文字・数字・-・_（32字まで）、
       名前とペインの重複なし、posts・wakes は 1 以上、付加項目は posts・wakes だけ、全員に --role。
    2. 重い役（照合役・批判役・懐疑役・唯一の当事者）に、少ない発言の枠（posts が 5 未満）を置かない。
       5 は進行役が決めた境界（2026-12-20）：規則の例は posts=3、既定は 8。変えるときは orchestration.md に書く。
    3. 重い役に、使用量の上限が低いエージェント（Codex）を置かない（第10章）。
       herdr pane list でペインのエージェントを確かめる。確かめられなければ注意を出す。
    4. 照合役を置くなら、議題の「## 許可の欄」に、読んでよい資料のパスか、その役（または全員）への Web の許可がある。
       「許可なし」「不許可」「読まない」「資料：なし」などの否定の行は数えない。
    5. 議題に「## 共通の約束」と「## 許可の欄」の見出しがある（forum-agenda-template.md）。

役の見分けは、名前（- と _ で分けた語）と、役割文の最初の文（「。」まで）の語による推定で、
「〜役の指摘」「〜役に答える」のように他の役を指す語は除く。漏れも誤検出もありうる。
唯一の当事者は語では見分けにくいので、--sole NAME で宣言する。重い役に見えない posts<5 の参加者には、
「唯一の当事者でないか、論点が狭く答えて終われる役か」の注意を必ず出す。

--allow NAME:posts=理由 は規則2・3を、--allow NAME:materials=理由 は規則4を、止めずに注意として出す
（人間が決めた例外。理由は空にできない。NAME=理由 は両方）。規則1・5は --allow で外せない。

終了コード
    0  照らした範囲で問題なし（注意は出ることがある。照らしていない規則も出力に書く）
    1  規則に合わない（一覧を標準出力に出す。協議を始めない）
    2  入力エラー（議題を読めない、引数の形が違う など）
    3  道具の不具合（想定外の例外）
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

MIN_MEMBERS = 2
MAX_MEMBERS = 4  # herdr の FORUM_MAX_MEMBERS
DEFAULT_POSTS = 8  # herdr の FORUM_DEFAULT_POSTS_PER_MEMBER
MIN_POSTS_HEAVY = 5
NAME_RE = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")  # herdr の TEAM_ROLE_KEY_RE
LOW_USAGE_AGENTS = ("codex",)

NAME_WORDS_FACTCHECK = {"factcheck", "fact", "fc", "verifier", "verify", "checker"}
NAME_WORDS_HEAVY = NAME_WORDS_FACTCHECK | {
    "critic", "skeptic", "sceptic", "reviewer", "review", "rev", "redteam", "red", "devil",
    "advocate", "auditor", "audit", "opponent", "contrarian",
}
TEXT_WORDS_FACTCHECK = ("照合", "事実確認", "ファクトチェック", "検証役", "検証の担当", "factcheck", "fact-check", "fact check")
TEXT_WORDS_HEAVY = TEXT_WORDS_FACTCHECK + (
    "批判", "懐疑", "反論", "反対役", "レビュー役", "レビューの担当", "査読", "監査", "批評", "悪魔の代弁", "疑う", "疑っ",
    "唯一の当事者", "1人だけ", "一人だけ", "critic", "skeptic", "reviewer", "red team", "devil",
)
# 「懐疑役の指摘に答える」のように、他の役を指す部分
OTHER_ROLE_RE = re.compile(
    r"(?:[^\s。、とでは]*?(?:役|者|担当)|[A-Za-z_-]+\s*)(?:の(?:指摘|反論|質問|照合|意見|主張)|に(?:答え|応じ))"
)
RE_WEB_NEGATION = re.compile(r"許可[^。、]*?(?:なし|無し|ない|ません|せず)|不許可|禁止")
RE_MATERIAL_NEGATION = re.compile(
    r"読まない|使わない|渡さない|[：:]\s*(?:今回は)?(?:なし|無し|無い|ない)|^[\s\-*]*(?:なし|無し|無い)"
)
RE_PATH = re.compile(
    r"(?<![\w.:/-])~?/[^\s、。，,（）()`<>]+|(?<![\w./-])[\w.-]+(?:/[\w.-]+)*\.(?:md|json|jsonl|txt|py|yaml|yml|csv|log|pdf)\b"
)
RE_PERMIT_HEADING = re.compile(r"^## 許可の欄(?:\s|（|\(|$)")
RE_PROMISE_HEADING = re.compile(r"^## 共通の約束(?:\s|（|\(|$)")
NOT_CHECKED = (
    "照らしていない規則：1回の協議は1つの依頼（まとめるなら3つまで・課題別の欄）、"
    "Web の許可が議題の性質（根拠が要るか・架空か）に合うか、役割文の中身の妥当性"
)


class InputError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise InputError(f"引数: {message}")


@dataclass
class Member:
    pane: str
    name: str
    posts: int


def parse_member(spec: str, default_posts: int) -> Member:
    pane, sep, rest = spec.partition("=")
    if not sep or not pane.strip() or not rest.strip():
        raise InputError(f"--member は PANE=NAME[:posts=N][:wakes=N]: {spec!r}")
    name, *options = rest.split(":")
    posts = default_posts
    for opt in options:
        key, eq, value = opt.partition("=")
        key = key.strip()
        if not eq or key not in {"posts", "wakes"}:
            raise InputError(f"--member の付加項目は posts=N か wakes=N だけ: {opt!r}（{spec!r}）")
        try:
            number = int(value.strip())
        except ValueError as exc:
            raise InputError(f"--member の {key} が整数でない: {spec!r}") from exc
        if number < 1:
            raise InputError(f"--member の {key} は 1 以上: {spec!r}")
        if key == "posts":
            posts = number
    return Member(pane.strip(), name.strip(), posts)


def parse_roles(specs: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for spec in specs:
        name, sep, text = spec.partition("=")
        if not sep or not name.strip():
            raise InputError(f"--role は NAME=TEXT: {spec!r}")
        name = name.strip()
        if name in out:
            raise InputError(f"--role {name} が2回ある（後の文で上書きされる）")
        out[name] = text.strip()
    return out


def parse_allows(specs: list[str], names: list[str]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for spec in specs:
        head, sep, reason = spec.partition("=")
        if not sep:
            raise InputError(f"--allow は NAME[:posts|:materials]=理由: {spec!r}")
        name, _, kind = head.strip().partition(":")
        kinds = [kind] if kind else ["posts", "materials"]
        if any(k not in {"posts", "materials"} for k in kinds):
            raise InputError(f"--allow の種類は posts か materials: {spec!r}")
        if not reason.strip():
            raise InputError(f"--allow の理由が空: {spec!r}")
        if name not in names:
            raise InputError(f"--allow の {name} は参加者にいない: {spec!r}")
        for k in kinds:
            out.setdefault(name, {})[k] = reason.strip()
    return out


def name_words(name: str) -> set[str]:
    parts = {p for p in re.split(r"[-_\d]+", name.lower()) if p}
    parts.add(re.sub(r"[-_\d]", "", name.lower()))
    return parts


def self_intro(role: str) -> str:
    """役割文の最初の文から、他の役を指す部分を除いたもの。"""
    first = role.split("。", 1)[0]
    return OTHER_ROLE_RE.sub("", first).lower()


def is_heavy(name: str, role: str) -> bool:
    return bool(name_words(name) & NAME_WORDS_HEAVY) or any(w.lower() in self_intro(role) for w in TEXT_WORDS_HEAVY)


def is_factcheck(name: str, role: str) -> bool:
    return bool(name_words(name) & NAME_WORDS_FACTCHECK) or any(
        w.lower() in self_intro(role) for w in TEXT_WORDS_FACTCHECK
    )


def find_heading(lines: list[str], pattern: re.Pattern[str]) -> list[int]:
    return [i for i, line in enumerate(lines) if pattern.match(line)]


def section_after(lines: list[str], start: int) -> list[str]:
    out: list[str] = []
    for line in lines[start + 1:]:
        if line.startswith("## ") or line.startswith("# "):
            break
        out.append(line)
    return out


def negated(line: str) -> bool:
    """資料の行の否定（読まない・「：なし」など）。"""
    return RE_MATERIAL_NEGATION.search(line) is not None


def material_paths(permit: list[str]) -> list[str]:
    """「読んでよい資料」の行と、その下の字下げした箇条から、否定でない行のパスを拾う。"""
    found: list[str] = []
    inside = False
    for line in permit:
        if "読んでよい資料" in line:
            inside = True
            rest = line.split("読んでよい資料", 1)[1]
            if not negated(rest):
                found += RE_PATH.findall(rest)
            continue
        if inside:
            if re.match(r"^\s+[-*] ", line):
                if not negated(line):
                    found += RE_PATH.findall(line)
                continue
            if line.strip():
                inside = False
    return found


def mentions(line: str, name: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9_-]){re.escape(name)}(?![A-Za-z0-9_-])", line) is not None


def web_permitted(permit: list[str], name: str) -> bool:
    for line in permit:
        if "Web" not in line and "web" not in line:
            continue
        if "許可" not in line or RE_WEB_NEGATION.search(line):
            continue
        if mentions(line, name) or "全員" in line:
            return True
    return False


def herdr_agents() -> dict[str, str]:
    """pane_id とラベル → エージェントの種類。取れなければ例外。"""
    out = subprocess.run(["herdr", "pane", "list"], capture_output=True, text=True, timeout=20, check=True)
    data = json.loads(out.stdout)
    panes = data.get("result", {}).get("panes", [])
    agents: dict[str, str] = {}
    for p in panes:
        agent = str(p.get("agent") or "")
        for key in ("pane_id", "label"):
            if p.get(key):
                agents[str(p[key])] = agent
    return agents


def check(argv: list[str], agent_lookup: Callable[[], dict[str, str]] | None = herdr_agents) -> tuple[list[str], list[str]]:
    ap = _Parser(allow_abbrev=False, add_help=False)
    ap.add_argument("--member", action="append", default=[])
    ap.add_argument("--role", action="append", default=[])
    ap.add_argument("--topic", default="")
    ap.add_argument("--topic-file", type=Path)
    ap.add_argument("--posts-per-member", type=int, default=DEFAULT_POSTS)
    ap.add_argument("--sole", action="append", default=[])
    ap.add_argument("--allow", action="append", default=[])
    ap.add_argument("--no-herdr", action="store_true")
    args, _unknown = ap.parse_known_args(argv)

    if args.posts_per_member < 1:
        raise InputError("--posts-per-member は 1 以上")
    if args.topic_file is not None:
        try:
            topic = args.topic_file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise InputError(f"議題のファイルを読めない（UTF-8 のテキストか）: {args.topic_file}: {exc}") from exc
    elif args.topic:
        topic = args.topic
    else:
        raise InputError("--topic-file か --topic が無い")

    members = [parse_member(s, args.posts_per_member) for s in args.member]
    roles = parse_roles(args.role)
    names = [m.name for m in members]
    for s in args.sole:
        if s not in names:
            raise InputError(f"--sole の {s} は参加者にいない")
    allows = parse_allows(args.allow, names)

    problems: list[str] = []
    notes: list[str] = []

    def fail(name: str, kind: str, msg: str) -> None:
        reason = allows.get(name, {}).get(kind)
        if reason:
            notes.append(f"{msg}（--allow：{reason}）")
        else:
            problems.append(msg)

    # 規則1：turn-forum に受け付けられる形
    if not MIN_MEMBERS <= len(members) <= MAX_MEMBERS:
        problems.append(f"参加者は {MIN_MEMBERS}〜{MAX_MEMBERS} 人（今は {len(members)} 人）")
    for m in members:
        if not NAME_RE.match(m.name):
            problems.append(f"名前 {m.name!r} は英小文字で始まり、英小文字・数字・-・_ の32字まで")
    for dup in sorted({n for n in names if names.count(n) > 1}):
        problems.append(f"参加者の名前が重複: {dup}")
    panes = [m.pane for m in members]
    for dup in sorted({p for p in panes if panes.count(p) > 1}):
        problems.append(f"同じペインが2回: {dup}")
    for m in members:
        if m.name not in roles:
            problems.append(f"{m.name}（{m.pane}）に --role が無い")
    for name in roles:
        if name not in names:
            problems.append(f"--role {name} に当たる参加者がいない")

    # 規則5：議題の見出し
    lines = topic.splitlines()
    if not find_heading(lines, RE_PROMISE_HEADING):
        problems.append("議題に「## 共通の約束」が無い（forum-agenda-template.md を貼る）")
    permit_at = find_heading(lines, RE_PERMIT_HEADING)
    if not permit_at:
        problems.append("議題に「## 許可の欄」が無い（forum-agenda-template.md を貼る）")
    elif len(permit_at) > 1:
        notes.append("「## 許可の欄」が2つ以上ある。最初のものだけを読んだ")
    permit = section_after(lines, permit_at[0]) if permit_at else []

    # 規則3の準備：エージェントの種類
    agents: dict[str, str] | None = None
    if args.no_herdr:
        notes.append("--no-herdr：ペインのエージェントを確かめていない（規則3は照らしていない）")
    elif agent_lookup is not None:
        try:
            agents = agent_lookup()
        except Exception as exc:  # noqa: BLE001 - 取れないことを注意にするだけ
            notes.append(f"ペインのエージェントを確かめられなかった（規則3は照らしていない）: {exc}")

    # 規則2〜4
    for m in members:
        role = roles.get(m.name, "")
        heavy = is_heavy(m.name, role) or m.name in args.sole
        if heavy and m.posts < MIN_POSTS_HEAVY:
            fail(m.name, "posts", f"{m.name}（{m.pane}）は照合役・批判役・懐疑役・唯一の当事者に見えるが posts={m.posts}"
                 f"（{MIN_POSTS_HEAVY} 以上にするか、役を替える。orchestration.md Step 2）")
        if not heavy and m.posts < MIN_POSTS_HEAVY:
            notes.append(f"{m.name}（{m.pane}）は posts={m.posts}。唯一の当事者でないか、論点が狭く答えて終われる役かを確かめる"
                         "（唯一の当事者なら --sole で宣言する）")
        if heavy and agents is not None:
            agent = agents.get(m.pane, "")
            if agent in LOW_USAGE_AGENTS:
                fail(m.name, "posts", f"{m.name}（{m.pane}）は重い役に見えるが、使用量の上限が低い {agent}（runtimes/herdr.md 第10章）")
            elif not agent:
                notes.append(f"{m.name}（{m.pane}）のエージェントを herdr で確かめられなかった（ペインが無いか、エージェントを検出していない）")
        if is_factcheck(m.name, role):
            paths = material_paths(permit)
            if not paths and not web_permitted(permit, m.name):
                fail(m.name, "materials", f"{m.name}（{m.pane}）は照合役だが、許可の欄に読んでよい資料のパスも、"
                     f"{m.name}（または全員）への Web の許可も無い（無いまま置くなら到達点を根拠不足の検出に限り、--allow で理由を書く）")
            for p in paths:
                if p.startswith(("/", "~/")) and not Path(p).expanduser().exists():
                    notes.append(f"読んでよい資料 {p} が見つからない（打ち間違いか、まだ作っていない）")
    return problems, notes


def main(argv: list[str] | None = None, agent_lookup: Callable[[], dict[str, str]] | None = herdr_agents) -> int:
    try:
        problems, notes = check(sys.argv[1:] if argv is None else argv, agent_lookup)
    except InputError as exc:
        print(f"入力エラー: {exc}")
        return 2
    except Exception as exc:  # noqa: BLE001
        print(f"道具の不具合: {type(exc).__name__}: {exc}")
        return 3
    for n in notes:
        print(f"注意: {n}")
    if problems:
        print(f"規則に合わない {len(problems)} 件（協議を始めない）:")
        for p in problems:
            print(f"- {p}")
        print(NOT_CHECKED)
        return 1
    print("照らした範囲で問題なし（役の見分けは語による推定）")
    print(NOT_CHECKED)
    return 0


if __name__ == "__main__":
    sys.exit(main())
