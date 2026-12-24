#!/usr/bin/env python3
"""仕事を頼んだペインを見張り、終わった・止まった・止まった疑いを知らせる。

頼んだ相手が使用量の上限や残高切れで止まっても、知らせは来ない。気づかずに「進めています」と
報告し、待ち続けた（playbooks/lessons.md L-019）。この道具は画面の下のほうと回答ファイルを見て、
1ペイン1行で状態を出す。**見るだけで、送信・再送・起動し直しはしない。**

    python3 tools/pane_watch.py --pane w3F:p4=/abs/a.md --pane pane-18         # いまの状態を1回見る
    python3 tools/pane_watch.py --pane w3F:p4=/abs/a.md --wait-min 60          # 決まるまで見張る

ペインの後の「=絶対パス」は、できあがりのファイル。見張りを始めた後（--since で変えられる）に
書かれたら「できた」とする。書きかけと区別するため、ペインが作業中の間と、画面に上限らしい文がある間は「できた」にしない。
パスを付けないペインは、作業が終わったこと（idle・done）だけを見る。

出る状態
    できた        ファイルが新しく書かれ、相手の作業も終わっている
    終わった      ファイルの指定が無く、相手の作業が終わっている（中身は確かめていない）
    作業中        相手が作業している
    開始待ち      見張り始めてから、まだ一度も作業中になっていない（--start-min を過ぎると「始まっていない疑い」）
    止まった疑い  作業中でないのに、画面に上限・残高切れらしい文がある。または blocked（許可待ちなど）
    出ていない    作業が終わっているのに、ファイルが無い・古い
    見えない      ペインが無い、または herdr から状態を取れない

「止まった疑い」は画面の文の手がかりで、断定ではない。画面を読んで確かめてから、人に伝える。
残高を足す・契約を変えるのは課金なので、人が決める。

終了コード
    0  全部が「できた」か「終わった」
    1  引数の誤り
    2  時間切れ、または1回だけ見て「作業中」が残っている
    3  「止まった疑い」「出ていない」「見えない」「始まっていない疑い」がある（残りのペインは見張り直す）
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path

LIMIT_PATTERNS = tuple(re.compile(p, re.I) for p in (
    r"(?:hit|reached|exceeded) your (?:[\w'’-]+ ){0,4}(?:limit|quota)",
    r"(?:usage|weekly|monthly|session|hour) limit (?:reached|exceeded)",
    r"\b(?:rate|usage) limit(?:ed)?\b.*\b(?:try again|resets?|upgrade)\b",
    r"\bout of (?:extra )?(?:usage|(?:usage )?credits?)\b",
    r"(?:prepaid|credit) balance is (?:used up|depleted|too low)",  # 2026-12-23 に Cursor のペインで見た文
    r"(?:使用量|利用)の?上限に達し|残高が(?:不足|なくな|無くな)",
))
NOT_YET = re.compile(r"approaching", re.I)  # 近づいた知らせは、まだ止まっていない
READ_LINES = 40
HINT_CHARS = 120
DONE = ("できた", "終わった")
TROUBLE = ("止まった疑い", "出ていない", "見えない", "始まっていない疑い")


class InputError(Exception):
    pass


def herdr(*args: str) -> str | None:
    """herdr を呼び、標準出力を返す。失敗したら None。"""
    try:
        res = subprocess.run(["herdr", *args], capture_output=True, text=True, errors="replace", timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return res.stdout if res.returncode == 0 else None


def list_panes() -> list[dict] | None:
    out = herdr("pane", "list")
    try:
        panes = json.loads(out or "")["result"]["panes"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return None
    return [p for p in panes if isinstance(p, dict)] if isinstance(panes, list) else None


def limit_hint(pane_id: str) -> str | None:
    """画面の下のほうの、上限・残高切れらしい最後の1行。無ければ空、画面を読めなければ None。"""
    text = herdr("pane", "read", pane_id, "--source", "recent-unwrapped", "--lines", str(READ_LINES))
    if text is None:
        return None
    for line in reversed(text.splitlines()):
        clean = line.strip(" \t⎿●■│>❯")
        if not NOT_YET.search(clean) and any(p.search(clean) for p in LIMIT_PATTERNS):
            return clean[:HINT_CHARS]
    return ""


def parse_target(spec: str) -> tuple[str, Path | None]:
    pane, sep, path = spec.partition("=")
    if not pane or (sep and not Path(path).is_absolute()):
        raise InputError(f"--pane は ペイン か ペイン=絶対パス の形：{spec}")
    return pane, Path(path) if sep else None


def judge(pane: str, out: Path | None, panes: list[dict] | None, since: float) -> tuple[str, str]:
    """(状態, 補足) を返す。"""
    if panes is None:
        return "見えない", "herdr から一覧を取れない"
    hit = [p for p in panes if p.get("pane_id") == pane or p.get("label") == pane]
    if not hit:
        return "見えない", "ペインが無い"
    if len(hit) > 1:
        return "見えない", "同じ名前のペインが複数ある（pane_id で指定する）"
    status = str(hit[0].get("agent_status") or "unknown")
    if status == "working":
        return "作業中", ""
    if status == "blocked":
        return "止まった疑い", "blocked（許可待ちなど）"
    if status not in ("idle", "done"):
        return "見えない", f"状態が {status}"
    try:
        made = out.stat() if out and out.is_file() else None
    except OSError:
        made = None
    ready = bool(made and made.st_size and made.st_mtime >= since)
    hint = limit_hint(str(hit[0]["pane_id"]))
    if hint is None:
        return "見えない", "画面を読めない" + ("。ファイルはある" if ready else "")
    if hint:
        return "止まった疑い", f"画面の文：{hint}" + ("。ファイルはあるが、途中かもしれない" if ready else "")
    if ready:
        return "できた", str(out)
    if out is None:
        return "終わった", "中身は確かめていない"
    return "出ていない", f"{out} が{'無い' if not made else '空か、見張る前のまま'}"


def look(targets: list[tuple[str, Path | None]], since: float) -> list[tuple[str, str, str]]:
    panes = list_panes()
    return [(pane, *judge(pane, out, panes, since)) for pane, out in targets]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="頼んだペインを見張る（見るだけ）")
    p.add_argument("--pane", action="append", required=True, help="ペイン か ペイン=できあがりの絶対パス（繰り返す）")
    p.add_argument("--wait-min", type=float, default=0, help="決まるまで見張る分数。無ければ1回だけ見る")
    p.add_argument("--every", type=float, default=20, help="見る間隔（秒）")
    p.add_argument("--start-min", type=float, default=5, help="見張るとき、仕事が始まるのを待つ分数")
    p.add_argument("--since", help="この時刻より後に書かれたファイルを新しいとみなす（例 2026-12-24T10:00）。無ければ今")
    args = p.parse_args(argv)
    try:
        targets = [parse_target(s) for s in args.pane]
        since = _dt.datetime.fromisoformat(args.since).timestamp() if args.since else time.time()
        if not all(map(math.isfinite, (args.wait_min, args.every, args.start_min))) \
                or args.wait_min < 0 or args.start_min < 0 or args.every < 1:
            raise InputError("--wait-min と --start-min は 0 以上、--every は 1 以上")
    except (InputError, ValueError) as err:
        print(f"pane_watch: {err}", file=sys.stderr)
        return 1

    deadline = time.monotonic() + args.wait_min * 60
    last: list[tuple[str, str, str]] = []
    trouble_before: set[tuple[str, str]] = set()
    started: set[str] = set()
    start_by = time.monotonic() + args.start_min * 60
    while True:
        rows = look(targets, since)
        started |= {r[0] for r in rows if r[1] == "作業中"}
        if args.wait_min:
            # 送った直後や、知らせが列で待っている間は idle のまま。働くのを一度も見ていなければ、終わったと言わない
            late = time.monotonic() >= start_by
            rows = [(p, "始まっていない疑い" if late else "開始待ち", "作業中になるのを見ていない")
                    if s in ("終わった", "出ていない") and p not in started else (p, s, note) for p, s, note in rows]
        for row in rows:
            if row not in last:  # 変わったものだけを出す
                print(f"{_dt.datetime.now():%H:%M:%S} {row[0]}：{row[1]}{'（' + row[2] + '）' if row[2] else ''}", flush=True)
        last = rows
        trouble = {r[:2] for r in rows if r[1] in TROUBLE}
        if all(r[1] in DONE for r in rows):
            return 0
        waiting = time.monotonic() < deadline
        # 一時の読み損ねで騒がないよう、見張るときは、同じペインの同じ問題が2回続いたら知らせる
        if trouble and (not waiting or trouble & trouble_before):
            return 3
        if not waiting:
            return 2
        trouble_before = trouble
        time.sleep(min(args.every, max(0.1, deadline - time.monotonic())))


if __name__ == "__main__":
    sys.exit(main())
