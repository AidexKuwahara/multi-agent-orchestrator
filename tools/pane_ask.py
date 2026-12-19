#!/usr/bin/env python3
"""herdr のペインに問いを送り、回答をファイルで受け取る。

画面（herdr pane read）では長い回答が欠ける（Claude Code は代替画面で履歴が
残らない）ため、回答はファイルに書かせ、1行目の照合用の値（nonce）と最終行の
終端行で、今回の問いへの完全な回答かを確かめる。

    python3 tools/pane_ask.py --pane w3F:p4 --out /path/answer.md \\
        --prompt-file question.md [--timeout-min 15]

- 送る前に、相手が作業中（working / blocked）でなくなるまで待つ（割り込まない）。
- 回答ファイルが無い・nonce が違う・終端行が無いときは、1回だけ催促する。
- 画面を読んで代わりにしない。取れなかったら失敗として終わる（終了コード 1）。
- 標準ライブラリだけを使う。
"""

from __future__ import annotations

import argparse
import json
import secrets
import subprocess
import sys
import time
from pathlib import Path

END_MARK = "ANSWER_END"
BUSY = {"working", "blocked"}


def build_prompt(question: str, out: Path, nonce: str) -> str:
    """問いの末尾に、回答の書き方の指示を足す。"""
    return (
        f"{question.rstrip()}\n\n"
        "---\n"
        f"回答は画面ではなく、ファイル {out} に書いてください。\n"
        f"1行目は次の照合用の値だけにします: {nonce}\n"
        f"最終行は {END_MARK} だけにします。\n"
        "書き終えたら、画面には「書いた」とだけ返してください。"
    )


def check_answer(path: Path, nonce: str) -> tuple[bool, str]:
    """回答ファイルを検査し、(完全か, 本文 or 理由) を返す。"""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False, "回答ファイルがない"
    lines = text.strip().splitlines()
    if not lines or lines[0].strip() != nonce:
        return False, "照合用の値が一致しない（前の回答か、別の問いへの回答）"
    if lines[-1].strip() != END_MARK:
        return False, "終端行がない（書きかけか、形式の誤り）"
    return True, "\n".join(lines[1:-1]).strip()


def _herdr(*args: str) -> dict:
    proc = subprocess.run(
        ["herdr", *args], capture_output=True, text=True, check=False
    )
    try:
        return json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return {}


def agent_status(pane: str) -> str:
    data = _herdr("pane", "list")
    for p in (data.get("result") or {}).get("panes") or []:
        if p.get("pane_id") == pane or p.get("label") == pane:
            return str(p.get("agent_status") or "unknown")
    return "missing"


def wait_not_busy(pane: str, timeout_s: float, poll_s: float = 5.0) -> str:
    """作業中でなくなるまで待ち、最後に見た状態を返す。"""
    deadline = time.monotonic() + timeout_s
    status = agent_status(pane)
    while status in BUSY and time.monotonic() < deadline:
        time.sleep(poll_s)
        status = agent_status(pane)
    return status


def send_and_wait(pane: str, text: str, timeout_ms: int) -> None:
    subprocess.run(["herdr", "agent", "prompt", pane, text],
                   capture_output=True, check=True)
    subprocess.run(["herdr", "agent", "wait", pane, "--until", "working",
                    "--timeout", "15000"], capture_output=True, check=False)
    subprocess.run(["herdr", "agent", "wait", pane, "--until", "idle",
                    "--until", "done", "--until", "blocked",
                    "--timeout", str(timeout_ms)], capture_output=True, check=False)


def ask(pane: str, question: str, out: Path, timeout_min: float) -> tuple[bool, str]:
    timeout_ms = int(timeout_min * 60_000)
    status = wait_not_busy(pane, timeout_min * 60)
    if status == "missing":
        return False, f"ペイン {pane} が見つからない"
    if status in BUSY:
        return False, f"ペイン {pane} が {status} のまま（割り込まずに中止）"
    nonce = f"NONCE-{secrets.token_hex(6)}"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    send_and_wait(pane, build_prompt(question, out, nonce), timeout_ms)
    ok, body = check_answer(out, nonce)
    if ok:
        return ok, body
    if agent_status(pane) in BUSY:
        return False, f"時間切れ（{pane} はまだ作業中）。理由: {body}"
    send_and_wait(
        pane,
        f"回答ファイル {out} を確認できませんでした（{body}）。"
        f"1行目を {nonce}、最終行を {END_MARK} にして、回答の全文をそのファイルに書き直してください。",
        timeout_ms,
    )
    return check_answer(out, nonce)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pane", required=True, help="pane_id（例 w3F:p4）または一意なラベル")
    ap.add_argument("--out", required=True, type=Path, help="回答を書かせるファイル")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--prompt", help="問いの本文")
    src.add_argument("--prompt-file", type=Path, help="問いの本文のファイル")
    ap.add_argument("--timeout-min", type=float, default=15.0)
    args = ap.parse_args(argv)
    question = args.prompt if args.prompt is not None else args.prompt_file.read_text(encoding="utf-8")
    ok, body = ask(args.pane, question, args.out.resolve(), args.timeout_min)
    if ok:
        print(f"ok {args.pane} {args.out}")
        return 0
    print(f"failed {args.pane}: {body}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
