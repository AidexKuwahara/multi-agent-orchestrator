#!/usr/bin/env python3
"""部下の回答ファイルから、まだ読んでいない節だけを出す。

同じ回答ファイルに節を書き足してもらう仕事（直し→確かめの往復など）では、「終わり」の知らせを見落として
待たせたり、すでに読んだ分の知らせを新しい結果と取り違えたりした（playbooks/lessons.md L-019）。
この道具は「# 見出し」ごとに、どこまで読んだかを覚え、新しい所だけを出す。**回答ファイルは変えない。**

    python3 tools/answers.py /abs/answers                    # 新しい節を出し、読んだ印を付ける
    python3 tools/answers.py /abs/answers --heading 90回目    # 見出しにこの語を含む節だけ
    python3 tools/answers.py /abs/answers --peek             # 出すだけ。印は付けない
    python3 tools/answers.py /abs/answers --list             # 見出しと、読んだか・新しいかだけ
    python3 tools/answers.py /abs/answers --mark-all         # 出さずに、今ある分を全部読んだことにする

引数は、フォルダ（直下の *.md を見る）かファイル。複数書ける。読んだ節の後ろに書き足されたら「続き」として
足された分だけを、途中が書き換わったら「書き換わった」として節の全部を出す。1回に出すのは --max-chars
（全部の節の合計）までで、出した所までしか印を付けない。残りは「あと」として数を出し、次に動かすと続きが出る。
**head などで出力を切らない**（切ると、見ていない所にも印が付く）。少しだけ見たいときは --peek か --max-chars を使う。

印は、このリポジトリの .local/answers-read.json（git に載らない）に置く。文は残さず、長さと照合の値だけを残す。
節が出たことは、相手の作業が終わったことを意味しない（書きかけのことがある）。終わったかは tools/pane_watch.py で見る。

終了コード
    0  新しい節があった（--mark-all は常に 0）
    1  引数の誤り、ファイルや印を読めない
    2  新しい節が無い（--heading で絞ったときは、ほかに残っている数も出す）
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".local" / "answers-read.json"
HEADING = re.compile(r"^#[ \t]+(.+?)[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}(?=[^`]*$)|~{3,})")  # 1行で閉じる ```x``` は囲みの始まりではない
PREAMBLE = "（見出しの前）"


class InputError(Exception):
    pass


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sections(text: str) -> list[tuple[str, str, str]]:
    """(節の鍵, 見出し, 本文) の並び。コードの囲みの中の # は見出しにしない。同じ見出しは何番目かで分ける。"""
    blocks: list[tuple[str, list[str]]] = [(PREAMBLE, [])]
    fence = ""
    for line in text.splitlines(keepends=True):
        mark = FENCE.match(line)
        if fence:
            if mark and mark[1][0] == fence[0] and len(mark[1]) >= len(fence) and not line.strip().strip(fence[0]):
                fence = ""
        elif mark:
            fence = mark[1]
        elif found := HEADING.match(line):
            blocks.append((found[1], []))
            continue
        blocks[-1][1].append(line)
    seen: dict[str, int] = {}
    out = []
    for title, lines in blocks:
        body = "".join(lines)
        if title == PREAMBLE and not body.strip():
            continue
        seen[title] = seen.get(title, 0) + 1
        out.append((digest(f"{title}\n{seen[title]}"), title, body))
    return out


def unread(body: str, mark: list | None) -> tuple[str, int]:
    """(状態, 読み始める位置)。状態は 新しい・続き・書き換わった・読んだ。"""
    if mark is None:
        return "新しい", 0
    length, value = mark
    if digest(body[:length]) != value:
        return "書き換わった", 0
    return ("続き", length) if body[length:].strip() else ("読んだ", length)


def find_files(targets: list[str]) -> list[Path]:
    files: list[Path] = []
    for target in targets:
        path = Path(target).resolve()
        if path.is_dir():
            files += sorted(p for p in path.glob("*.md") if p.is_file())
        elif path.is_file():
            files.append(path)
        else:
            raise InputError(f"ファイルもフォルダも無い：{target}")
    if not files:
        raise InputError("*.md が1つも無い")
    return list(dict.fromkeys(files))


def load(path: Path) -> dict[str, dict[str, list]]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    ok = isinstance(data, dict) and all(
        isinstance(marks, dict) and all(
            isinstance(m, list) and len(m) == 2 and isinstance(m[0], int) and isinstance(m[1], str) for m in marks.values()
        ) for marks in data.values()
    )
    if not ok:
        raise InputError(f"印のファイルの形が違う：{path}")
    return data


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="回答ファイルの、まだ読んでいない節だけを出す")
    p.add_argument("target", nargs="+", help="フォルダ（直下の *.md）かファイル")
    p.add_argument("--heading", default="", help="見出しにこの語を含む節だけを扱う")
    p.add_argument("--max-chars", type=int, default=20000, help="1回に出す本文の合計の上限（既定 20000 字）")
    p.add_argument("--state", type=Path, default=STATE, help="印の置き場")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--peek", action="store_true", help="印を付けない")
    mode.add_argument("--list", action="store_true", help="見出しと状態だけを出す（印は付けない）")
    mode.add_argument("--mark-all", action="store_true", help="出さずに、全部読んだことにする")
    args = p.parse_args(argv)
    try:
        if args.max_chars < 1:
            raise InputError("--max-chars は 1 以上")
        files = find_files(args.target)
        texts = {f: f.read_text(encoding="utf-8-sig", errors="replace") for f in files}
        state = load(args.state)
    except (InputError, OSError, ValueError) as err:
        print(f"answers: {err}", file=sys.stderr)
        return 1

    fresh = others = held = 0
    room = args.max_chars
    for path in files:
        marks = state.setdefault(str(path), {})
        for key, title, body in sections(texts[path]):
            status, start = unread(body, marks.get(key))
            new = status != "読んだ"
            if args.heading not in title:
                others += new
                continue
            fresh += new
            if args.list:
                print(f"{path.name}｜{status}｜{title}")
                continue
            end = len(body)
            if new and not args.mark_all:
                if room <= 0:
                    held += 1
                    continue
                end = min(end, start + room)
                room -= end - start
                print(f"===== {path.name}｜{status}｜{title}")
                print(body[start:end].strip("\n"))
                if end < len(body):
                    print(f"…（あと {len(body) - end} 字。もう一度動かすと続きが出る）")
            if new:
                marks[key] = [end, digest(body[:end])]
    if args.mark_all:
        print(f"{fresh} 節を読んだことにした")
    elif not fresh:
        print("新しい節は無い" + (f"（見出しに「{args.heading}」を含まない、まだ読んでいない節が {others} ある）" if others else ""))
    if held:
        print(f"===== まだ出していない節が {held} ある。もう一度動かすと出る")
    if fresh and not args.peek and not args.list:
        # 出した物を失わないよう、画面に出し切ってから印を付ける
        sys.stdout.flush()
        try:
            save(args.state, state)
        except OSError as err:
            print(f"answers: 印を付けられない：{err}", file=sys.stderr)
            return 1
    return 0 if fresh or args.mark_all else 2


if __name__ == "__main__":
    sys.exit(main())
