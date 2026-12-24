#!/usr/bin/env python3
"""部下のペインの会話を消す（/clear）。預かり中の連絡とつながらないことを、前と後で確かめる。

役を替える前の /clear が、ほかのペインが同じ相手へ預けた依頼と同時に届いてつながり、
両方の依頼が消えた（playbooks/lessons.md L-003）。相手が idle かを見るだけでは防げない。

    python3 tools/clear_pane.py w3F:p4 [w3F:p5 ...]

- 送るのは、状態が idle / done で、その相手への預かり中の連絡が無いときだけ。
- 送った後にもう一度見て、同じ間に別の連絡が届いていたら知らせる（送り直しはしない）。
- 自分のペイン（HERDR_PANE_ID）には送らない。
- 入力欄に書きかけの文があるかは分からない。応答待ちを取り消した後などは、先に画面を見る。
- 会話が消えたかは画面で確かめる。相手が自分の部下かどうかも、この道具は見ない。

終了コード
    0  全員に送り、重なった連絡は無い
    1  引数の誤り
    2  送らなかった相手がいる（ほかの相手には送っている）
    3  送れたか分からない、または別の連絡と重なった疑いがある（2 より優先）
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

SENDABLE = ("idle", "done")
SETTLE_S = 3.0


def herdr(*args: str) -> dict | None:
    """herdr を呼び、JSON を返す。失敗したら None。"""
    try:
        res = subprocess.run(["herdr", *args], capture_output=True, text=True, errors="replace", timeout=20, check=False)
        data = json.loads(res.stdout) if res.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def rows(data: dict | None, key: str) -> list[dict] | None:
    result = data.get("result") if data else None
    found = result.get(key) if isinstance(result, dict) else None
    return [r for r in found if isinstance(r, dict)] if isinstance(found, list) else None


def queue(pane_id: str) -> list[dict] | None:
    items = rows(herdr("agent", "queue", pane_id), "items")
    return None if items is None else [i for i in items if i.get("pane_id") == pane_id]


def clear(pane: str) -> tuple[int, str]:
    panes = rows(herdr("pane", "list"), "panes")
    if panes is None:
        return 2, "送っていない：herdr から一覧を取れない"
    hit = [p for p in panes if pane in (p.get("pane_id"), p.get("label"))]
    if len(hit) != 1:
        return 2, "送っていない：ペインが無い" if not hit else "送っていない：同じ名前のペインが複数ある（pane_id で指定する）"
    pane_id = str(hit[0]["pane_id"])
    if pane_id == os.environ.get("HERDR_PANE_ID"):
        return 2, "送っていない：自分のペイン"
    if hit[0].get("agent_status") not in SENDABLE:
        return 2, f"送っていない：状態が {hit[0].get('agent_status')}"
    before = queue(pane_id)
    if before is None:
        return 2, "送っていない：預かり中の連絡を確かめられない"
    # 終わった連絡には finished_unix_ms が付く。状態の名前が増えても、終わっていない物を見落とさない
    waiting = [str(i.get("id")) for i in before if not i.get("finished_unix_ms")]
    if waiting:
        return 2, f"送っていない：預かり中の連絡が {len(waiting)} 件ある（{'、'.join(waiting)}）。届いて終わってから消す"
    if herdr("agent", "prompt", pane_id, "/clear", "--require-idle") is None:
        return 3, "送れたか分からない：画面を見て確かめる"
    time.sleep(SETTLE_S)
    after = queue(pane_id)
    if after is None:
        return 3, "送ったが、後の連絡を確かめられない：画面を見て確かめる"
    known = {i.get("id") for i in before}
    new = [str(i.get("id")) for i in after if i.get("id") not in known]
    if new:
        return 3, f"送った間に別の連絡が入った（{'、'.join(new)}）。つながって消えた疑い：画面を見て、要るなら送り主に知らせる"
    return 0, "送った（消えたかは画面で確かめる）"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="部下のペインに /clear を送る（預かり中の連絡があれば送らない）")
    p.add_argument("panes", nargs="+", metavar="ペイン", help="pane_id か名前")
    try:
        args = p.parse_args(argv)
    except SystemExit as err:
        return 1 if err.code else 0
    codes = []
    for pane in dict.fromkeys(args.panes):
        code, note = clear(pane)
        codes.append(code)
        print(f"{pane}：{note}", flush=True)
    return max(codes)


if __name__ == "__main__":
    sys.exit(main())
