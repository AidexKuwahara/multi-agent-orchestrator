#!/usr/bin/env python3
"""進行役の作業スペースに部下のペインを等分して作り、決まった引数で起動する。

runtimes/herdr.md 11.1・11.2 の手順を1つにした道具。

    python3 tools/spawn_panes.py up --agents claude,cursor,codex [--leader w3F:p1] [--cwd DIR]
                                    [--allow-shared-tab] [--dry-run]
    python3 tools/spawn_panes.py status [--leader w3F:p1]
    python3 tools/spawn_panes.py down [--leader w3F:p1] [--dry-run]

  --leader を省くと環境変数 HERDR_PANE_ID（呼んだ進行役のペイン）を使う。どちらも無ければ中止する。

- 並べ方：進行役を含めた数 n を、2行×ceil(n/2)列（n<=3 なら1行）で等分する。
  n が奇数で2行のときは、進行役の列だけを上下に分けない（進行役が縦に広い）。
- split には必ず --no-focus を付ける（利用者の表示を動かさない。L-015）。
- 起動の引数は AGENT_ARGS の1か所に持つ（11.1 の表。根拠は利用者の判断だけ）。
- 進行役のタブにほかのペインがあれば up を中止する（--allow-shared-tab で許可）。
- 作ったペインの ID・terminal_id・種類・名前・ラベル（取れれば agent_session）を、進行役ごとの
  状態ファイル .local/spawned-panes/<進行役の ID を安全な名前にしたもの>.json に残す。
  up・down・status は自分（--leader）のファイルだけを読み書きし、ほかの進行役の分は読まない。
  書き込みは一時ファイルに書いてから rename する。
- down は自分のファイルにあるペインだけを、次がすべて合うときに閉じる：作業スペースが記録と
  同じ、terminal_id が記録と同じ、進行役自身のペインでない。エージェントが居れば、種類（agent）が
  記録と同じで idle/done のときだけ終了させる。閉じる直前に、前面がシェルだけであることを
  pane process-info で確かめる。どれかが合わなければ閉じずに理由を出す。
- herdr を呼ぶ部分（Herdr）と、コマンドを組み立てる部分（plan_up など）を分けてある。
- 標準ライブラリだけを使う。

終了コード:
    0  すべて済んだ（up: 作成・起動・幅と高さの確認まで。down: 対象をすべて閉じた）
    1  一部が済まなかった（理由を出力する。状態ファイルには実際に作ったものを残す）
    2  始める前に中止した（引数の誤り、進行役のペインが無い、既に作ったペインが残っている、
       進行役のタブにほかのペインがある、状態ファイルの形が違う など）
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STATE_DIR = ROOT / ".local" / "spawned-panes"
STATE_VERSION = 2

# 11.1 の表（利用者の判断 2026-12-22）。起動の引数はここだけに持つ。
AGENT_ARGS: dict[str, list[str]] = {
    "claude": ["--permission-mode", "auto"],
    "codex": ["--yolo"],
    "cursor": ["--yolo"],
}
# エージェントを終了させる操作（11.3）。("run", 文字列) は文字と Enter、("keys", [...]) はキー入力。
# キーは1つずつ、KEY_GAP 秒あけて送る。1回の send-keys で ctrl+c を2つ送ると Cursor は終了しない
# （2026-12-22 に実機で確認。画面に「Press Ctrl+C again to exit」が出てから2つ目を送る必要がある）。
AGENT_EXIT: dict[str, tuple[str, object]] = {
    "claude": ("run", "/exit"),
    "codex": ("run", "/exit"),
    "cursor": ("keys", ["ctrl+c", "ctrl+c"]),
}

MAX_SUBORDINATES = 7          # 11.2 の上限（天井。人数は依頼に必要な最小にする）
START_TIMEOUT_MS = 90000
EXIT_KEY_ROUNDS = 3           # 終了のキーを送り直す上限（隣のペインを閉じて幅が変わった直後は、1つ目が無視される）
KEY_GAP = 1.0                 # 終了のキーを続けて送るときにあける秒数
START_RETRY_WAIT = 5.0        # agent start が失敗したとき、1回だけ再試行する前に待つ秒数
CLOSABLE = {"idle", "done"}   # down で閉じてよい agent_status
LAYOUT_TOLERANCE = 2          # 幅・高さの差を「そろった」とみなす上限（セル。枠と端数の分）

EXIT_OK = 0
EXIT_PARTIAL = 1
EXIT_ABORT = 2


# ---------------------------------------------------------------- 計画（herdr を呼ばない）


def session_value(raw):
    """herdr の pane list の agent_session（{agent, kind, source, value} か文字列）から値の文字列を取り出す。"""
    if isinstance(raw, dict):
        value = raw.get("value")
        return value if isinstance(value, str) and value else None
    return raw if isinstance(raw, str) and raw else None

def grid_shape(n: int) -> tuple[int, int]:
    """進行役を含めた数 n から (行, 列) を返す。"""
    if n < 1:
        raise ValueError("n は1以上")
    rows = 1 if n <= 3 else 2
    return rows, math.ceil(n / rows)


@dataclass
class Split:
    target: str      # 分ける元（"leader" か "new1" など）
    direction: str   # right / down
    ratio: float     # 元のペインが残す割合
    new: str         # 新しいペインの参照名


@dataclass
class Start:
    pane: str        # 参照名
    name: str
    kind: str
    args: list[str]


@dataclass
class Plan:
    rows: int
    cols: int
    splits: list[Split] = field(default_factory=list)
    starts: list[Start] = field(default_factory=list)


def agent_name(prefix: str, kind: str, index: int) -> str:
    """herdr のエージェント名（[a-z][a-z0-9_-]{0,31}）を作る。"""
    base = re.sub(r"[^a-z0-9_-]+", "-", prefix.lower()).strip("-") or "sub"
    if not base[0].isalpha():
        base = "s" + base
    suffix = f"-{kind}-{index}"
    return (base[: 32 - len(suffix)] + suffix)[:32]


def plan_up(agents: list[str], prefix: str) -> Plan:
    """split の順・ratio と、起動するエージェントを決める。

    列を左から作り（右へ分けるたびに、残りを等分できる ratio = 1/残りの列数）、
    そのあと各列を下へ半分に分ける。n が奇数で2行のときは、進行役の列（左端）を分けない。
    部下の並びは上の行の左から、次に下の行の左から。
    """
    for kind in agents:
        if kind not in AGENT_ARGS:
            raise ValueError(f"未対応の種類: {kind}（使えるのは {', '.join(AGENT_ARGS)}）")
    if not agents:
        raise ValueError("部下を1つ以上指定する")
    if len(agents) > MAX_SUBORDINATES:
        raise ValueError(f"部下は最大 {MAX_SUBORDINATES} ペイン（runtimes/herdr.md 11.2）")

    n = len(agents) + 1
    rows, cols = grid_shape(n)
    plan = Plan(rows=rows, cols=cols)
    counter = 0

    def new_ref() -> str:
        nonlocal counter
        counter += 1
        return f"new{counter}"

    col_refs = ["leader"]
    for i in range(1, cols):
        ref = new_ref()
        plan.splits.append(Split(col_refs[-1], "right", 1 / (cols - i + 1), ref))
        col_refs.append(ref)

    bottoms = n - cols if rows == 2 else 0
    bottom_refs = []
    for j in range(cols - bottoms, cols):
        ref = new_ref()
        plan.splits.append(Split(col_refs[j], "down", 0.5, ref))
        bottom_refs.append(ref)

    order = col_refs[1:] + bottom_refs
    seen: dict[str, int] = {}
    for ref, kind in zip(order, agents):
        seen[kind] = seen.get(kind, 0) + 1
        plan.starts.append(Start(ref, agent_name(prefix, kind, seen[kind]), kind, AGENT_ARGS[kind]))
    return plan


def split_cmd(target: str, s: Split, cwd: str) -> list[str]:
    return ["pane", "split", target, "--direction", s.direction,
            "--ratio", f"{s.ratio:.4f}", "--cwd", cwd, "--no-focus"]


def start_cmd(pane: str, st: Start) -> list[str]:
    return ["agent", "start", st.name, "--kind", st.kind, "--pane", pane,
            "--timeout", str(START_TIMEOUT_MS), "--", *st.args]


def exit_cmds(pane: str, kind: str) -> list[list[str]]:
    how, what = AGENT_EXIT.get(kind, ("keys", ["ctrl+c", "ctrl+c"]))
    if how == "run":
        return [["pane", "run", pane, str(what)]]
    return [["pane", "send-keys", pane, key] for key in what]


def dry_run_lines(plan: Plan, leader: str, cwd: str) -> list[str]:
    refs = {"leader": leader}
    lines = [f"# 並べ方: {plan.rows}行×{plan.cols}列（進行役を含めて {len(plan.starts) + 1}）"]
    for s in plan.splits:
        refs[s.new] = f"<{s.new}>"
        lines.append("herdr " + " ".join(split_cmd(refs[s.target], s, cwd)) + f"   # → {refs[s.new]}")
    for st in plan.starts:
        lines.append("herdr " + " ".join(start_cmd(refs[st.pane], st)))
    lines.append(f"herdr pane layout --pane {leader}")
    return lines


def check_layout(layout: dict, pane_ids: list[str]) -> tuple[bool, list[str]]:
    """対象のペインの幅・高さがそろっているかを見る。

    幅はすべてのペインで、高さは「同じ高さのはずの組」（上下に分けたペインどうし）で比べる。
    上下に分けていないペインは、分けたペインの約2倍の高さであればよい。
    """
    rects = {}
    for p in (layout.get("panes") or []):
        if isinstance(p, dict) and p.get("pane_id") in pane_ids:
            rects[p["pane_id"]] = p.get("rect") or {}
    lines = []
    missing = [p for p in pane_ids if p not in rects]
    if missing:
        return False, [f"レイアウトに無いペイン: {', '.join(missing)}"]
    widths = [rects[p].get("width", 0) for p in pane_ids]
    heights = [rects[p].get("height", 0) for p in pane_ids]
    for p in pane_ids:
        r = rects[p]
        lines.append(f"{p}: 幅 {r.get('width')} 高さ {r.get('height')} (x={r.get('x')}, y={r.get('y')})")
    ok = max(widths) - min(widths) <= LAYOUT_TOLERANCE
    low = min(heights)
    for h in heights:
        if not (abs(h - low) <= LAYOUT_TOLERANCE or abs(h - 2 * low) <= LAYOUT_TOLERANCE + 1):
            ok = False
    lines.append("幅と高さはそろった" if ok else "幅と高さがそろっていない（herdr pane resize で直すか、利用者に知らせる）")
    return ok, lines


# ---------------------------------------------------------------- 状態ファイル

class StateError(ValueError):
    """状態ファイルの形が違う（終了コード 2）。"""


def safe_name(leader: str) -> str:
    """進行役の ID をファイル名にする。英数字と - 以外は _xx（16進）にするので、違う ID が同じ名前にならない。"""
    if not leader:
        raise ValueError("進行役の ID が空")
    return "".join(c if (c.isascii() and c.isalnum()) or c == "-" else
                   "".join(f"_{b:02x}" for b in c.encode("utf-8")) for c in leader)


def state_path(state_dir: Path, leader: str) -> Path:
    return state_dir / f"{safe_name(leader)}.json"


def new_state(leader: str) -> dict:
    return {"version": STATE_VERSION, "leader": leader, "workspace": None, "tab": None,
            "cwd": None, "created": None, "panes": []}


def _need(cond: bool, path: Path, where: str, what: str) -> None:
    if not cond:
        raise StateError(f"状態ファイルの形が違う: {path} の {where} が{what}")


def validate_state(data: object, path: Path, leader: str) -> dict:
    """形を確かめる。合わなければ StateError（どこが悪いかを出す）。"""
    _need(isinstance(data, dict), path, "全体", "オブジェクトでない")
    _need(data.get("version") == STATE_VERSION, path, "version", f" {STATE_VERSION} でない")
    _need(isinstance(data.get("leader"), str), path, "leader", "文字列でない")
    _need(data["leader"] == leader, path, "leader", f" {leader} でない（{data['leader']}）")
    for key in ("workspace", "tab", "cwd", "created"):
        _need(data.get(key) is None or isinstance(data.get(key), str), path, key, "文字列でも null でもない")
    _need(isinstance(data.get("panes"), list), path, "panes", "配列でない")
    for i, rec in enumerate(data["panes"]):
        where = f"panes[{i}]"
        _need(isinstance(rec, dict), path, where, "オブジェクトでない")
        for key in ("pane_id", "kind", "name"):
            _need(isinstance(rec.get(key), str) and rec[key] != "", path, f"{where}.{key}", "空か文字列でない")
        _need("terminal_id" in rec, path, f"{where}.terminal_id", "無い")
        for key in ("terminal_id", "agent_session", "label"):
            _need(rec.get(key) is None or isinstance(rec.get(key), str), path, f"{where}.{key}",
                  "文字列でも null でもない")
        _need(isinstance(rec.get("started", False), bool), path, f"{where}.started", "真偽値でない")
    return data


def load_state(state_dir: Path, leader: str) -> dict:
    """自分（leader）のファイルだけを読む。無ければ空の記録を返す。"""
    path = state_path(state_dir, leader)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return new_state(leader)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise StateError(f"状態ファイルが JSON として読めない: {path}（{exc}）") from exc
    return validate_state(data, path, leader)


def save_state(state_dir: Path, state: dict) -> None:
    """一時ファイルに書いてから rename する。ペインが残っていなければファイルを消す。"""
    path = state_path(state_dir, state["leader"])
    if not state["panes"]:
        path.unlink(missing_ok=True)
        return
    state_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=state_dir, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(state, ensure_ascii=False, indent=2) + "\n")
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


# ---------------------------------------------------------------- herdr を呼ぶ部分

class Herdr:
    """herdr を呼ぶ。テストでは同じ形の偽物に差し替える。"""

    def call(self, args: list[str]) -> tuple[int, dict | None, str]:
        try:
            proc = subprocess.run(["herdr", *args], capture_output=True, text=True, check=False)
        except OSError as exc:
            return 127, None, str(exc)
        try:
            data = json.loads(proc.stdout) if proc.stdout.strip() else None
        except json.JSONDecodeError:
            data = None
        err = (proc.stderr or "").strip() or (proc.stdout or "").strip()
        return proc.returncode, data if isinstance(data, dict) else None, err

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


def _result(data: dict | None) -> dict:
    r = (data or {}).get("result")
    return r if isinstance(r, dict) else {}


def pane_table(h: Herdr) -> dict[str, dict] | None:
    rc, data, _ = h.call(["pane", "list"])
    panes = _result(data).get("panes")
    if rc != 0 or not isinstance(panes, list):
        return None
    return {p["pane_id"]: p for p in panes if isinstance(p, dict) and "pane_id" in p}


def get_layout(h: Herdr, pane: str) -> dict | None:
    rc, data, _ = h.call(["pane", "layout", "--pane", pane])
    layout = _result(data).get("layout")
    return layout if rc == 0 and isinstance(layout, dict) else None


def _last(err: str) -> str:
    return (err.splitlines() or [""])[-1]


def shell_only(h: Herdr, pane: str) -> tuple[bool, str]:
    """前面がシェルだけか（pane process-info の foreground_processes がすべて shell_pid）。

    形が分からないとき・取れないときは「シェルだけとは言えない」に倒す。
    """
    rc, data, err = h.call(["pane", "process-info", "--pane", pane])
    info = _result(data).get("process_info")
    if rc != 0 or not isinstance(info, dict):
        return False, f"process-info を取得できない（{_last(err)}）"
    shell, procs = info.get("shell_pid"), info.get("foreground_processes")
    if not isinstance(shell, int) or not isinstance(procs, list) or not procs:
        return False, "process-info の形が分からない"
    others = [p for p in procs if not isinstance(p, dict) or p.get("pid") != shell]
    if others:
        names = ", ".join(str(p.get("name")) if isinstance(p, dict) else "?" for p in others)
        return False, f"前面でシェル以外が動いている（{names}）"
    return True, ""


# ---------------------------------------------------------------- up / down / status

def cmd_up(h: Herdr, leader: str, agents: list[str], cwd: str, state_dir: Path,
           prefix: str | None, dry_run: bool, allow_shared_tab: bool = False, out=print) -> int:
    try:
        plan = plan_up(agents, prefix or leader)
    except ValueError as exc:
        out(f"中止: {exc}")
        return EXIT_ABORT
    if dry_run:
        out(f"herdr pane layout --pane {leader}   # 進行役のタブにほかのペインが無いことを確かめる")
        for line in dry_run_lines(plan, leader, cwd):
            out(line)
        out(f"# 記録: {state_path(state_dir, leader)}")
        return EXIT_OK

    state = load_state(state_dir, leader)
    if state["panes"]:
        out(f"中止: {leader} が作ったペインが状態ファイルに残っている。先に down するか status で確かめる")
        return EXIT_ABORT
    panes = pane_table(h)
    if panes is None:
        out("中止: herdr pane list を取得できない")
        return EXIT_ABORT
    if leader not in panes:
        out(f"中止: 進行役のペイン {leader} が見つからない")
        return EXIT_ABORT
    layout = get_layout(h, leader)
    if layout is None:
        out("中止: 進行役のタブのレイアウトを取得できない（herdr pane layout）")
        return EXIT_ABORT
    others = [p.get("pane_id") for p in (layout.get("panes") or [])
              if isinstance(p, dict) and p.get("pane_id") != leader]
    if others and not allow_shared_tab:
        out(f"中止: 進行役のタブにほかのペインがある（{', '.join(map(str, others))}）。"
            "このまま分けると不格好になる。分けてよければ --allow-shared-tab を付ける")
        return EXIT_ABORT
    if others:
        out(f"注意: 進行役のタブにほかのペインがある（{', '.join(map(str, others))}）。幅と高さは作ったペインどうしで比べる")

    state.update(workspace=panes[leader].get("workspace_id"), tab=panes[leader].get("tab_id"),
                 cwd=cwd, created=datetime.now().isoformat(timespec="seconds"))
    refs = {"leader": leader}
    kinds = {st.pane: st for st in plan.starts}
    out(f"並べ方: {plan.rows}行×{plan.cols}列（進行役を含めて {len(agents) + 1}）")

    for s in plan.splits:
        rc, data, err = h.call(split_cmd(refs[s.target], s, cwd))
        pane = _result(data).get("pane")
        new_id = pane.get("pane_id") if isinstance(pane, dict) else None
        if rc != 0 or not new_id:
            out(f"失敗: {refs[s.target]} を {s.direction} に分けられない（{_last(err)}）。ここで止める")
            _fill_terminal_ids(h, state)
            save_state(state_dir, state)
            return EXIT_PARTIAL
        refs[s.new] = new_id
        st = kinds[s.new]
        state["panes"].append({"pane_id": new_id, "terminal_id": pane.get("terminal_id"),
                               "kind": st.kind, "name": st.name, "label": pane.get("label"),
                               "agent_session": None, "started": False})
        save_state(state_dir, state)  # 途中で止まっても down で片付けられるように、毎回残す
        out(f"分けた: {refs[s.target]} → {new_id}（{s.direction}, ratio {s.ratio:.4f}）")
    _fill_terminal_ids(h, state)
    save_state(state_dir, state)

    ok = True
    for st in plan.starts:
        pid = refs[st.pane]
        rec = next(p for p in state["panes"] if p["pane_id"] == pid)
        rc, _, err = h.call(start_cmd(pid, st))
        if rc != 0:
            out(f"起動を再試行する: {pid} {st.name}（{_last(err)}）。{START_RETRY_WAIT:g} 秒待つ")
            h.sleep(START_RETRY_WAIT)
            rc, _, err = h.call(start_cmd(pid, st))
        if rc == 0:
            rec["started"] = True
            out(f"起動した: {pid} {st.name}（{st.kind} {' '.join(st.args)}）")
        else:
            ok = False
            out(f"起動できない: {pid} {st.name}（{_last(err)}）。初回の確認が出ていないか画面を見る")
        save_state(state_dir, state)

    panes = pane_table(h) or {}
    for rec in state["panes"]:
        p = panes.get(rec["pane_id"], {})
        rec["label"] = p.get("label", rec.get("label"))
        if rec.get("terminal_id") is None:
            rec["terminal_id"] = p.get("terminal_id")
        rec["agent_session"] = session_value(p.get("agent_session")) or rec.get("agent_session")
        agent, status = p.get("agent"), p.get("agent_status")
        out(f"確認: {rec['pane_id']} agent={agent} agent_status={status}")
        if not agent or not status or status in {"blocked", "unknown"}:
            ok = False
        if rec.get("terminal_id") is None:
            out(f"  {rec['pane_id']}: terminal_id を記録できない。down では閉じない（手で閉じる）")
    save_state(state_dir, state)

    layout = get_layout(h, leader)
    if layout is None:
        out("レイアウトを取得できない（herdr pane layout）")
        return EXIT_PARTIAL
    lay_ok, lines = check_layout(layout, [leader] + [p["pane_id"] for p in state["panes"]])
    for line in lines:
        out(line)
    return EXIT_OK if ok and lay_ok else EXIT_PARTIAL


def _fill_terminal_ids(h: Herdr, state: dict) -> None:
    """split の結果に terminal_id が無かったペインを pane list で埋める。"""
    if all(rec.get("terminal_id") for rec in state["panes"]):
        return
    table = pane_table(h) or {}
    for rec in state["panes"]:
        if not rec.get("terminal_id"):
            rec["terminal_id"] = table.get(rec["pane_id"], {}).get("terminal_id")


def _wait_agent_gone(h: Herdr, pane: str, tries: int = 15, interval: float = 2.0) -> bool:
    for _ in range(tries):
        table = pane_table(h)
        if table is not None and not table.get(pane, {}).get("agent"):
            return True
        h.sleep(interval)
    return False


def _exit_agent(h: Herdr, pane: str, kind: str) -> bool:
    """エージェントを終了させ、終わったかを返す。

    キーで終了させる種類は、終わらなければ初めから送り直す。余った ctrl+c はシェルに届くだけで害が無い。
    文字で終了させる種類（/exit）は送り直さない（終わった後のシェルに文字を打ち込まないため）。
    """
    cmds = exit_cmds(pane, kind)
    rounds = EXIT_KEY_ROUNDS if cmds[0][:2] == ["pane", "send-keys"] else 1
    for n in range(rounds):
        for i, c in enumerate(cmds):
            if i:
                h.sleep(KEY_GAP)
            h.call(c)
        last = n == rounds - 1
        if _wait_agent_gone(h, pane) if last else _wait_agent_gone(h, pane, tries=3, interval=1.0):
            return True
    return False


def _why_not_close(state: dict, rec: dict, p: dict) -> str | None:
    """閉じてはいけない理由（無ければ None）。エージェントの状態とプロセスは別に見る。"""
    pid = rec["pane_id"]
    if pid == state["leader"]:
        return "進行役自身のペイン。閉じない（状態ファイルが壊れていないか確かめる）"
    if not state.get("workspace"):
        return "作業スペースが記録に無い。閉じない"
    if p.get("workspace_id") != state["workspace"]:
        return f"作ったときと作業スペースが違う（{p.get('workspace_id')}）。閉じない"
    if not rec.get("terminal_id"):
        return "terminal_id が記録に無い。同じペインか確かめられないので閉じない"
    if p.get("terminal_id") != rec["terminal_id"]:
        return f"terminal_id が記録と違う（{p.get('terminal_id')}）。別のペインの可能性があるので閉じない"
    agent = p.get("agent")
    if agent and agent != rec["kind"]:
        return f"記録と違う種類のエージェント（{agent}）が動いている。閉じない"
    if agent and p.get("agent_status") not in CLOSABLE:
        return f"agent_status={p.get('agent_status')}。作業中か状態が分からないため閉じない"
    return None


def cmd_down(h: Herdr, state_dir: Path, leader: str, dry_run: bool, out=print) -> int:
    state = load_state(state_dir, leader)
    targets = list(state["panes"])
    if not targets:
        out(f"{leader} の状態ファイルに閉じる対象のペインが無い（ほかのペインは閉じない）")
        return EXIT_OK
    if dry_run:
        for rec in targets:
            if rec["pane_id"] == leader:
                out(f"# {rec['pane_id']}: 進行役自身のペイン。閉じない")
                continue
            out(f"# {rec['pane_id']}: 作業スペース・terminal_id・種類・状態が記録と合うときだけ")
            for c in exit_cmds(rec["pane_id"], rec["kind"]):
                out("herdr " + " ".join(c))
            out(f"herdr pane process-info --pane {rec['pane_id']}   # 前面がシェルだけのときだけ閉じる")
            out(f"herdr pane close {rec['pane_id']}")
        out(f"herdr pane layout --pane {leader}")
        return EXIT_OK

    table = pane_table(h)
    if table is None:
        out("中止: herdr pane list を取得できない")
        return EXIT_ABORT
    ok = True
    for rec in targets:
        pid = rec["pane_id"]
        p = table.get(pid)
        if p is None and pid != leader:
            out(f"{pid}: もう無い。状態ファイルから外す")
            state["panes"].remove(rec)
            continue
        why = _why_not_close(state, rec, p or {})
        if why:
            out(f"{pid}: {why}")
            ok = False
            continue
        if p.get("agent"):
            if not _exit_agent(h, pid, rec["kind"]):
                out(f"{pid}: エージェントが終了しない。閉じない（画面を見て判断する）")
                ok = False
                continue
        shell, why = shell_only(h, pid)
        if not shell:
            out(f"{pid}: {why}。閉じない（画面を見て判断する）")
            ok = False
            continue
        rc, _, err = h.call(["pane", "close", pid])
        if rc != 0:
            out(f"{pid}: 閉じられない（{_last(err)}）")
            ok = False
            continue
        out(f"閉じた: {pid} {rec.get('name')}")
        state["panes"].remove(rec)
    save_state(state_dir, state)

    layout = get_layout(h, leader)
    if layout is None:
        out(f"{leader} のレイアウトを取得できない")
    else:
        ids = [p["pane_id"] for p in layout.get("panes", []) if isinstance(p, dict)]
        out(f"残りのペイン（{leader} のタブ）:")
        for p in layout.get("panes", []):
            r = p.get("rect") or {}
            out(f"  {p.get('pane_id')}: 幅 {r.get('width')} 高さ {r.get('height')}")
        if len(ids) > 1:
            out("  幅と高さが偏っていれば herdr pane resize で直す（runtimes/herdr.md 11.2）")
    return EXIT_OK if ok else EXIT_PARTIAL


def cmd_status(h: Herdr, state_dir: Path, leader: str, out=print) -> int:
    state = load_state(state_dir, leader)
    if not state["panes"]:
        out(f"{leader} の状態ファイルに記録されたペインは無い")
        return EXIT_OK
    table = pane_table(h)
    out(f"進行役 {leader}（{state.get('workspace')}、{state.get('created')}、{state.get('cwd')}）")
    for rec in state["panes"]:
        p = (table or {}).get(rec["pane_id"])
        if table is None:
            now = "取得できない"
        elif p is None:
            now = "無い"
        else:
            now = f"agent={p.get('agent')} agent_status={p.get('agent_status')}"
            if p.get("terminal_id") != rec.get("terminal_id"):
                now += "（terminal_id が記録と違う）"
        out(f"  {rec['pane_id']} {rec.get('kind')} {rec.get('name')} label={rec.get('label')}: {now}")
    return EXIT_OK


def resolve_leader(arg: str | None) -> str:
    leader = arg or os.environ.get("HERDR_PANE_ID", "")
    if not leader:
        raise ValueError("進行役が分からない。--leader を付けるか、herdr のペインの中で実行する（HERDR_PANE_ID）")
    return leader


def main(argv: list[str] | None = None, herdr: Herdr | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--state-dir", type=Path, default=DEFAULT_STATE_DIR,
                    help="状態ファイルを置くフォルダ（進行役ごとに1ファイル）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    leader_help = "進行役の pane_id（例 w3F:p1。省くと HERDR_PANE_ID）"
    up = sub.add_parser("up", help="ペインを作って起動する")
    up.add_argument("--leader", help=leader_help)
    up.add_argument("--agents", required=True, help=f"種類をカンマ区切りで（{', '.join(AGENT_ARGS)}）")
    up.add_argument("--cwd", default=str(ROOT), help="部下の作業フォルダ（既定はこのリポジトリ）")
    up.add_argument("--name-prefix", help="エージェント名の頭（既定は進行役の pane_id から作る）")
    up.add_argument("--allow-shared-tab", action="store_true",
                    help="進行役のタブにほかのペインがあっても分ける")
    up.add_argument("--dry-run", action="store_true", help="実行せずにコマンドだけ出す")
    down = sub.add_parser("down", help="自分の状態ファイルにあるペインだけを閉じる")
    down.add_argument("--leader", help=leader_help)
    down.add_argument("--dry-run", action="store_true")
    status = sub.add_parser("status", help="自分の状態ファイルの記録と今の状態を出す")
    status.add_argument("--leader", help=leader_help)
    args = ap.parse_args(argv)
    h = herdr or Herdr()
    try:
        leader = resolve_leader(args.leader)
        if args.cmd == "up":
            agents = [a.strip() for a in args.agents.split(",") if a.strip()]
            return cmd_up(h, leader, agents, args.cwd, args.state_dir, args.name_prefix,
                          args.dry_run, args.allow_shared_tab)
        if args.cmd == "down":
            return cmd_down(h, args.state_dir, leader, args.dry_run)
        return cmd_status(h, args.state_dir, leader)
    except ValueError as exc:
        print(f"中止: {exc}", file=sys.stderr)
        return EXIT_ABORT


if __name__ == "__main__":
    sys.exit(main())
