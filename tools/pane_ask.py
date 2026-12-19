#!/usr/bin/env python3
"""herdr のペインに問いを送り、回答をファイルで受け取る。

画面（herdr pane read）では長い回答が欠ける（Claude Code は代替画面で履歴が
残らない）ため、回答はファイルに書かせ、1行目の照合用の値（nonce）と最終行の
終端行で、今回の問いへの完全な回答かを確かめる。

    python3 tools/pane_ask.py --pane w3F:p4 --out /path/answer.md \\
        --prompt-file question.md [--timeout-min 15]

- 送る前に、相手が作業中（working / blocked）でなくなるまで待つ（割り込まない）。
- 送ってよいのは、状態が許可の一覧（idle / done）にあるときだけ。unknown、
  ペインが無い、状態を取得できない、のどれでも送らない。
- 回答ファイルは消さない。古いファイルは nonce の不一致で弾く。
- 回答ファイルが無い・nonce が違う・終端行が無いときは、1回だけ催促する。
- 画面を読んで代わりにしない。
- 標準ライブラリだけを使う。

終了コード:
    0  受理（今回の nonce と終端行がそろった回答を得た）
    1  送ったが回答がそろわない（相手が作業中のまま時間切れ、を含む）
    2  送る前に中止した（送っていないと確かめられる場合だけ）
    3  配送不明（prompt を呼んだ後の異常。届いた可能性があるので再送の根拠にしない）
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
SENDABLE = {"idle", "done"}

# 状態の取得結果のうち、herdr の agent_status ではないもの
STATUS_MISSING = "missing"  # 一覧は取れたが、対象のペインが無い
STATUS_ERROR = "error"      # 一覧そのものを取得・解釈できなかった

EXIT_OK = 0
EXIT_INCOMPLETE = 1
EXIT_NOT_SENT = 2
EXIT_DELIVERY_UNKNOWN = 3


class NotSent(Exception):
    """送信処理を起動できず、送っていないと確かめられる。"""


class DeliveryUnknown(Exception):
    """prompt を呼んだ後に異常があり、届いたかどうか分からない。"""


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


def _herdr(*args: str) -> dict | None:
    """herdr を呼び、JSON を返す。起動できない・異常終了・解釈できないときは None。"""
    try:
        proc = subprocess.run(
            ["herdr", *args], capture_output=True, text=True, check=False
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def agent_status(pane: str) -> str:
    """ペインの agent_status を返す。対象が無ければ missing、取得に失敗したら error。"""
    data = _herdr("pane", "list")
    if data is None:
        return STATUS_ERROR
    result = data.get("result")
    panes = result.get("panes") if isinstance(result, dict) else None
    if not isinstance(panes, list):
        return STATUS_ERROR
    for p in panes:
        if isinstance(p, dict) and (p.get("pane_id") == pane or p.get("label") == pane):
            return str(p.get("agent_status") or "unknown")
    return STATUS_MISSING


def wait_not_busy(pane: str, timeout_s: float, poll_s: float = 5.0) -> str:
    """作業中でなくなるまで待ち、最後に見た状態を返す。"""
    deadline = time.monotonic() + timeout_s
    status = agent_status(pane)
    while status in BUSY and time.monotonic() < deadline:
        time.sleep(poll_s)
        status = agent_status(pane)
    return status


def not_sendable_reason(pane: str, status: str) -> str:
    if status == STATUS_MISSING:
        return f"ペイン {pane} が見つからない（送っていない）"
    if status == STATUS_ERROR:
        return f"ペイン {pane} の状態を取得できなかった（送っていない）"
    if status in BUSY:
        return f"ペイン {pane} が {status} のまま（割り込まずに中止。送っていない）"
    return f"ペイン {pane} の状態が {status}（送ってよい状態でないため中止。送っていない）"


def send_and_wait(pane: str, text: str, timeout_ms: int) -> None:
    """送って完了を待つ。送れなかったら NotSent、届いたか不明なら DeliveryUnknown。"""
    try:
        proc = subprocess.run(["herdr", "agent", "prompt", pane, text],
                              capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:  # herdr を起動できていない
        raise NotSent(f"herdr を起動できない: {exc}") from exc
    except OSError as exc:
        raise DeliveryUnknown(f"prompt の呼び出しで異常: {exc}") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or "").strip().splitlines()[-1:] or [""]
        raise DeliveryUnknown(f"prompt が終了コード {proc.returncode} で終わった {detail[0]}".rstrip())
    subprocess.run(["herdr", "agent", "wait", pane, "--until", "working",
                    "--timeout", "15000"], capture_output=True, check=False)
    subprocess.run(["herdr", "agent", "wait", pane, "--until", "idle",
                    "--until", "done", "--until", "blocked",
                    "--timeout", str(timeout_ms)], capture_output=True, check=False)


def _unfinished(pane: str, body: str, when: str) -> str:
    """回答がそろわないときの理由。作業中なら未達と断定しない。"""
    status = agent_status(pane)
    if status in BUSY:
        return f"{when}、{pane} は {status} のまま時間切れ（未達とは断定しない）。理由: {body}"
    return f"{when}、回答がそろわない（{pane} の状態: {status}）。理由: {body}"


def ask(pane: str, question: str, out: Path, timeout_min: float) -> tuple[int, str]:
    """問いを送り、(終了コード, 本文 or 理由) を返す。"""
    timeout_ms = int(timeout_min * 60_000)
    status = wait_not_busy(pane, timeout_min * 60)
    if status not in SENDABLE:
        return EXIT_NOT_SENT, not_sendable_reason(pane, status)
    nonce = f"NONCE-{secrets.token_hex(6)}"
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        send_and_wait(pane, build_prompt(question, out, nonce), timeout_ms)
    except NotSent as exc:
        return EXIT_NOT_SENT, str(exc)
    except DeliveryUnknown as exc:
        return EXIT_DELIVERY_UNKNOWN, f"問いの配送不明（再送しない）: {exc}"
    ok, body = check_answer(out, nonce)
    if ok:
        return EXIT_OK, body

    status = agent_status(pane)
    if status not in SENDABLE:  # 作業中・状態不明などでは催促を送らない
        return EXIT_INCOMPLETE, _unfinished(pane, body, "問いを送ったあと（催促はしない）")
    try:
        send_and_wait(
            pane,
            f"回答ファイル {out} を確認できませんでした（{body}）。"
            f"1行目を {nonce}、最終行を {END_MARK} にして、回答の全文をそのファイルに書き直してください。",
            timeout_ms,
        )
    except (NotSent, DeliveryUnknown) as exc:
        ok, body = check_answer(out, nonce)
        if ok:
            return EXIT_OK, body
        if isinstance(exc, DeliveryUnknown):
            return EXIT_DELIVERY_UNKNOWN, f"問いは送った。催促の配送不明（再送しない）: {exc}。理由: {body}"
        return EXIT_INCOMPLETE, f"問いは送った。催促は送れなかった: {exc}。理由: {body}"
    ok, body = check_answer(out, nonce)
    if ok:
        return EXIT_OK, body
    return EXIT_INCOMPLETE, _unfinished(pane, body, "催促のあとも")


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
    code, body = ask(args.pane, question, args.out.resolve(), args.timeout_min)
    if code == EXIT_OK:
        print(f"ok {args.pane} {args.out}")
    else:
        print(f"failed({code}) {args.pane}: {body}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
