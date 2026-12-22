#!/usr/bin/env python3
"""spawn_panes.py の unittest（herdr は呼ばない。偽の実行器で確かめる）。"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import spawn_panes as sp  # noqa: E402
from herdr_shapes import assert_real_shape  # noqa: E402

SHELL_PID = 100


class FakeHerdr:
    """split の ratio から矩形を計算する偽の herdr。呼ばれたコマンドを記録する。

    応答は実物の記録と形を照らしてから返す（herdr_shapes.py。L-017）。
    内部だけで使う値は "_" で始める（_rect・_fg）。
    """

    def __init__(self, leader: str = "w9:p1", width: int = 240, height: int = 64) -> None:
        self.calls: list[list[str]] = []
        self.next_id = 10
        self.panes: dict[str, dict] = {}
        self.add_pane(leader, agent="claude", agent_status="working",
                      _rect={"x": 0, "y": 0, "width": width, "height": height})
        self.fail_split_after: int | None = None
        self.start_failures = 0       # agent start を最初の何回失敗させるか
        self.exit_works = True
        self.split_has_terminal_id = True
        self.has_session = True       # 実物では agent_session が無いペインもある（cursor の一部）
        self.sleeps: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)

    def add_pane(self, pid: str, **kw) -> None:
        self.panes[pid] = {"pane_id": pid, "workspace_id": "w9", "tab_id": "w9:t1",
                           "terminal_id": f"term-{pid}", "label": pid,
                           "_rect": {"x": 0, "y": 0, "width": 10, "height": 10}, **kw}

    def call(self, args: list[str]):
        rc, data, err = self._call(args)
        if rc == 0:
            assert_real_shape(args, data)
        return rc, data, err

    def _call(self, args: list[str]):
        self.calls.append(list(args))
        if args[:2] == ["pane", "list"]:
            panes = [{k: v for k, v in p.items() if not k.startswith("_")} for p in self.panes.values()]
            return 0, {"result": {"panes": panes}}, ""
        if args[:2] == ["pane", "layout"]:
            tab = self.panes[args[args.index("--pane") + 1]]["tab_id"]
            panes = [{"pane_id": p["pane_id"], "focused": False, "rect": dict(p["_rect"])}
                     for p in self.panes.values() if p["tab_id"] == tab]
            return 0, {"result": {"layout": {"panes": panes, "tab_id": tab}}}, ""
        if args[:2] == ["pane", "process-info"]:
            p = self.panes[args[args.index("--pane") + 1]]
            if p.get("agent"):
                fg = [{"pid": SHELL_PID + 1, "name": p["agent"]}]
            elif p.get("_fg"):
                fg = [{"pid": SHELL_PID + 2, "name": p["_fg"]}]
            else:
                fg = [{"pid": SHELL_PID, "name": "bash"}]
            return 0, {"result": {"process_info": {"shell_pid": SHELL_PID,
                                                   "foreground_processes": fg}}}, ""
        if args[:2] == ["pane", "split"]:
            if self.fail_split_after is not None and self._splits() > self.fail_split_after:
                return 1, None, "error: split failed"
            target = args[2]
            direction = args[args.index("--direction") + 1]
            ratio = float(args[args.index("--ratio") + 1])
            r = self.panes[target]["_rect"]
            pid = f"w9:p{self.next_id}"
            self.next_id += 1
            if direction == "right":
                keep = round(r["width"] * ratio)
                new = {"x": r["x"] + keep, "y": r["y"], "width": r["width"] - keep, "height": r["height"]}
                r["width"] = keep
            else:
                keep = round(r["height"] * ratio)
                new = {"x": r["x"], "y": r["y"] + keep, "width": r["width"], "height": r["height"] - keep}
                r["height"] = keep
            self.add_pane(pid, _rect=new, label=f"pane-{pid}", tab_id=self.panes[target]["tab_id"])
            pane = {"pane_id": pid}
            if self.split_has_terminal_id:
                pane["terminal_id"] = f"term-{pid}"
            return 0, {"result": {"pane": pane}}, ""
        if args[:2] == ["agent", "start"]:
            if self.start_failures > 0:
                self.start_failures -= 1
                return 1, None, "error: pane is not at an interactive shell prompt"
            kind, pane = args[args.index("--kind") + 1], args[args.index("--pane") + 1]
            self.panes[pane].update(agent=kind, agent_status="idle")
            if self.has_session:
                self.panes[pane]["agent_session"] = {"agent": kind, "kind": "id", "source": f"herdr:{kind}",
                                                     "value": f"sess-{pane}"}
            return 0, {"result": {}}, ""
        if args[:2] in (["pane", "run"], ["pane", "send-keys"]):
            if self.exit_works and self._exits(args):
                for k in ("agent", "agent_status", "agent_session"):
                    self.panes[args[2]].pop(k, None)
            return 0, None, ""
        if args[:2] == ["pane", "close"]:
            self.panes.pop(args[2])
            for p in self.panes.values():
                p["_resized_at"] = len(self.sleeps)
            return 0, {"result": {"type": "ok"}}, ""
        return 1, None, "unexpected"

    def _exits(self, args: list[str]) -> bool:
        """実物の Cursor は、間をあけて1つずつ送った2つ目の ctrl+c で終わる（2026-12-22 に実機で確認）。"""
        pane = self.panes[args[2]]
        if pane.get("agent") != "cursor":
            return args[:2] == ["pane", "run"] and args[3] == "/exit"
        if args[3:] != ["ctrl+c"]:
            return False
        if pane.pop("_resized_at", None) == len(self.sleeps):
            return False              # 幅が変わった直後の1つ目は無視される（実機で再現）
        armed_at = pane.get("_ctrl_c_at")
        pane["_ctrl_c_at"] = len(self.sleeps)
        return armed_at is not None and len(self.sleeps) > armed_at

    def _splits(self) -> int:
        return sum(1 for c in self.calls if c[:2] == ["pane", "split"])

    def names(self, verb: list[str]) -> list[list[str]]:
        return [c for c in self.calls if c[:len(verb)] == verb]


class GridShapeTest(unittest.TestCase):
    def test_shapes(self) -> None:
        expect = {1: (1, 1), 2: (1, 2), 3: (1, 3), 4: (2, 2), 5: (2, 3),
                  6: (2, 3), 7: (2, 4), 8: (2, 4)}
        for n, shape in expect.items():
            self.assertEqual(sp.grid_shape(n), shape, n)


class PlanTest(unittest.TestCase):
    def test_six_is_two_by_three(self) -> None:
        plan = sp.plan_up(["claude", "cursor", "codex", "claude", "cursor"], "w3F:p1")
        self.assertEqual((plan.rows, plan.cols), (2, 3))
        rights = [s for s in plan.splits if s.direction == "right"]
        downs = [s for s in plan.splits if s.direction == "down"]
        self.assertEqual([round(s.ratio, 4) for s in rights], [0.3333, 0.5])
        self.assertEqual(len(downs), 3)
        self.assertTrue(all(s.ratio == 0.5 for s in downs))
        self.assertEqual(len(plan.starts), 5)

    def test_args_from_table(self) -> None:
        plan = sp.plan_up(["claude", "codex", "cursor"], "w3F:p1")
        args = {st.kind: st.args for st in plan.starts}
        self.assertEqual(args["claude"], ["--permission-mode", "auto"])
        self.assertEqual(args["codex"], ["--yolo"])
        self.assertEqual(args["cursor"], ["--yolo"])

    def test_names_valid_and_unique(self) -> None:
        plan = sp.plan_up(["claude"] * 7, "W3F:p1")
        names = [st.name for st in plan.starts]
        self.assertEqual(len(set(names)), 7)
        for n in names:
            self.assertRegex(n, r"^[a-z][a-z0-9_-]{0,31}$")

    def test_rejects(self) -> None:
        with self.assertRaises(ValueError):
            sp.plan_up(["claude"] * 8, "x")
        with self.assertRaises(ValueError):
            sp.plan_up(["gemini"], "x")
        with self.assertRaises(ValueError):
            sp.plan_up([], "x")


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / ".local" / "spawned-panes"
        self.out: list[str] = []

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def up(self, h: FakeHerdr, agents: list[str], leader: str = "w9:p1", shared: bool = False) -> int:
        return sp.cmd_up(h, leader, agents, "/work", self.dir, None, False, shared, out=self.out.append)

    def state(self, leader: str = "w9:p1") -> dict:
        return json.loads(sp.state_path(self.dir, leader).read_text(encoding="utf-8"))

    def write_state(self, data: object, leader: str = "w9:p1") -> Path:
        path = sp.state_path(self.dir, leader)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
        return path


class UpTest(Base):
    def test_equal_layout_for_every_size(self) -> None:
        for k in range(1, 8):
            with self.subTest(subordinates=k):
                sp.state_path(self.dir, "w9:p1").unlink(missing_ok=True)
                self.out.clear()
                h = FakeHerdr()
                self.assertEqual(self.up(h, ["claude"] * k), sp.EXIT_OK, "\n".join(self.out))
                self.assertIn("幅と高さはそろった", self.out)
                widths = {p["_rect"]["width"] for p in h.panes.values()}
                self.assertLessEqual(max(widths) - min(widths), 1)

    def test_no_focus_and_cwd_on_every_split(self) -> None:
        h = FakeHerdr()
        self.up(h, ["claude", "cursor", "codex", "claude", "cursor"])
        splits = h.names(["pane", "split"])
        self.assertEqual(len(splits), 5)
        for c in splits:
            self.assertIn("--no-focus", c)
            self.assertEqual(c[c.index("--cwd") + 1], "/work")

    def test_start_command_shape(self) -> None:
        h = FakeHerdr()
        self.up(h, ["codex"])
        (start,) = h.names(["agent", "start"])
        self.assertEqual(start[start.index("--timeout") + 1], "90000")
        self.assertEqual(start[start.index("--") + 1:], ["--yolo"])
        self.assertEqual(start[start.index("--kind") + 1], "codex")

    def test_state_records_created_panes(self) -> None:
        # 指摘2・4：terminal_id・kind・agent_session を記録する
        h = FakeHerdr()
        self.up(h, ["claude", "cursor"])
        g = self.state()
        self.assertEqual(g["version"], sp.STATE_VERSION)
        self.assertEqual(g["leader"], "w9:p1")
        self.assertEqual(g["workspace"], "w9")
        self.assertEqual(g["tab"], "w9:t1")
        self.assertEqual([p["kind"] for p in g["panes"]], ["claude", "cursor"])
        self.assertTrue(all(p["pane_id"] != "w9:p1" for p in g["panes"]))
        self.assertTrue(all(p["label"] and p["name"] and p["started"] for p in g["panes"]))
        self.assertEqual([p["terminal_id"] for p in g["panes"]], ["term-w9:p10", "term-w9:p11"])
        self.assertEqual([p["agent_session"] for p in g["panes"]], ["sess-w9:p10", "sess-w9:p11"])

    def test_pane_without_session_is_recorded_as_none(self) -> None:
        h = FakeHerdr()
        h.has_session = False
        self.assertEqual(self.up(h, ["cursor"]), sp.EXIT_OK, "\n".join(self.out))
        self.assertIsNone(self.state()["panes"][0]["agent_session"])

    def test_terminal_id_is_filled_from_pane_list(self) -> None:
        h = FakeHerdr()
        h.split_has_terminal_id = False
        self.assertEqual(self.up(h, ["claude"]), sp.EXIT_OK, "\n".join(self.out))
        self.assertEqual(self.state()["panes"][0]["terminal_id"], "term-w9:p10")

    def test_split_failure_keeps_what_was_made(self) -> None:
        h = FakeHerdr()
        h.fail_split_after = 2
        self.assertEqual(self.up(h, ["claude"] * 5), sp.EXIT_PARTIAL)
        g = self.state()
        self.assertEqual(len(g["panes"]), 2)
        self.assertTrue(all(p["terminal_id"] for p in g["panes"]))
        self.assertEqual(h.names(["agent", "start"]), [])

    def test_refuses_when_previous_group_remains(self) -> None:
        h = FakeHerdr()
        self.up(h, ["claude"])
        calls = len(h.calls)
        self.assertEqual(self.up(h, ["claude"]), sp.EXIT_ABORT)
        self.assertEqual(len(h.calls), calls)

    def test_missing_leader(self) -> None:
        h = FakeHerdr(leader="w9:p2")
        self.assertEqual(self.up(h, ["claude"]), sp.EXIT_ABORT)
        self.assertEqual(h.names(["pane", "split"]), [])

    # 指摘6
    def test_start_retried_once_after_wait(self) -> None:
        h = FakeHerdr()
        h.start_failures = 1
        self.assertEqual(self.up(h, ["claude"]), sp.EXIT_OK, "\n".join(self.out))
        self.assertEqual(len(h.names(["agent", "start"])), 2)
        self.assertEqual(h.sleeps, [sp.START_RETRY_WAIT])
        self.assertTrue(self.state()["panes"][0]["started"])

    def test_start_gives_up_after_one_retry(self) -> None:
        h = FakeHerdr()
        h.start_failures = 2
        self.assertEqual(self.up(h, ["claude"]), sp.EXIT_PARTIAL)
        self.assertEqual(len(h.names(["agent", "start"])), 2)
        self.assertFalse(self.state()["panes"][0]["started"])

    # 指摘7
    def test_refuses_shared_tab(self) -> None:
        h = FakeHerdr()
        h.add_pane("w9:p5", agent="codex", agent_status="idle")   # 進行役と同じタブ
        self.assertEqual(self.up(h, ["claude"]), sp.EXIT_ABORT)
        self.assertEqual(h.names(["pane", "split"]), [])
        self.assertIn("w9:p5", "\n".join(self.out))
        self.assertFalse(sp.state_path(self.dir, "w9:p1").exists())

    def test_other_tab_does_not_block(self) -> None:
        h = FakeHerdr()
        h.add_pane("w9:p5", tab_id="w9:t2")
        self.assertEqual(self.up(h, ["claude"]), sp.EXIT_OK, "\n".join(self.out))

    def test_allow_shared_tab(self) -> None:
        h = FakeHerdr()
        h.add_pane("w9:p5", agent="codex", agent_status="idle")
        self.assertEqual(self.up(h, ["claude"], shared=True), sp.EXIT_OK, "\n".join(self.out))
        self.assertEqual(len(h.names(["pane", "split"])), 1)


class DryRunTest(unittest.TestCase):
    def test_dry_run_calls_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            h = FakeHerdr()
            out: list[str] = []
            rc = sp.cmd_up(h, "w9:p1", ["claude", "cursor", "codex"], "/work",
                           Path(d), None, True, out=out.append)
            self.assertEqual(rc, sp.EXIT_OK)
            self.assertEqual(h.calls, [])
            self.assertEqual(list(Path(d).iterdir()), [])
        text = "\n".join(out)
        self.assertIn("2行×2列", text)
        self.assertIn("herdr pane split w9:p1 --direction right --ratio 0.5000 --cwd /work --no-focus", text)
        self.assertIn("--pane <new1> --timeout 90000 -- --permission-mode auto", text)
        self.assertIn("herdr pane layout --pane w9:p1", text)
        self.assertEqual(sum(1 for line in out if "agent start" in line), 3)


class StateFileTest(Base):
    # 指摘1・5：進行役ごとのファイル、一時ファイル＋rename
    def test_safe_name_is_injective_and_plain(self) -> None:
        self.assertEqual(sp.safe_name("w3F:p1"), "w3F_3ap1")
        self.assertNotEqual(sp.safe_name("w3F:p1"), sp.safe_name("w3F_p1"))
        self.assertRegex(sp.safe_name("../x/y"), r"^[A-Za-z0-9_-]+$")

    def test_one_file_per_leader(self) -> None:
        h = FakeHerdr()
        h.add_pane("w9:p2", tab_id="w9:t2", _rect={"x": 0, "y": 0, "width": 240, "height": 64})
        self.assertEqual(self.up(h, ["claude"]), sp.EXIT_OK)
        self.assertEqual(self.up(h, ["codex"], leader="w9:p2"), sp.EXIT_OK, "\n".join(self.out))
        names = sorted(p.name for p in self.dir.iterdir())
        self.assertEqual(names, [sp.safe_name("w9:p1") + ".json", sp.safe_name("w9:p2") + ".json"])
        self.assertEqual(self.state("w9:p2")["panes"][0]["kind"], "codex")

    def test_save_uses_temp_and_rename(self) -> None:
        state = sp.new_state("w9:p1")
        state["panes"].append({"pane_id": "w9:p10", "terminal_id": "t", "kind": "claude", "name": "n"})
        with mock.patch.object(sp.os, "replace", wraps=os.replace) as rep:
            sp.save_state(self.dir, state)
        (src, dst), _ = rep.call_args
        self.assertTrue(str(src).endswith(".tmp"))
        self.assertEqual(Path(dst), sp.state_path(self.dir, "w9:p1"))
        self.assertEqual([p.name for p in self.dir.iterdir()], [sp.safe_name("w9:p1") + ".json"])

    def test_empty_state_removes_file(self) -> None:
        path = self.write_state({"version": 2, "leader": "w9:p1", "panes": []})
        sp.save_state(self.dir, sp.new_state("w9:p1"))
        self.assertFalse(path.exists())

    # 指摘3
    def test_malformed_record_is_input_error(self) -> None:
        bad = {"version": 2, "leader": "w9:p1", "workspace": "w9",
               "panes": [{"kind": "claude", "name": "n", "terminal_id": "t"}]}
        self.write_state(bad)
        h = FakeHerdr()
        for cmd in (["down", "--dry-run"], ["down"], ["status"]):
            with self.subTest(cmd=cmd):
                err = StringIO()
                with redirect_stderr(err):
                    rc = sp.main(["--state-dir", str(self.dir), *cmd[:1], "--leader", "w9:p1", *cmd[1:]],
                                 herdr=h)
                self.assertEqual(rc, sp.EXIT_ABORT)
                self.assertIn("panes[0].pane_id", err.getvalue())
        self.assertEqual(h.calls, [])

    def test_wrong_shapes_rejected(self) -> None:
        cases = [
            [],
            {"version": 1, "groups": []},
            {"version": 2, "leader": "w9:p9", "panes": []},
            {"version": 2, "leader": "w9:p1", "panes": {}},
            {"version": 2, "leader": "w9:p1", "panes": ["x"]},
            {"version": 2, "leader": "w9:p1", "panes": [{"pane_id": "a", "kind": "claude", "name": "n"}]},
            {"version": 2, "leader": "w9:p1", "workspace": 3, "panes": []},
        ]
        for data in cases:
            with self.subTest(data=data):
                self.write_state(data)
                with self.assertRaises(sp.StateError):
                    sp.load_state(self.dir, "w9:p1")

    def test_broken_json_is_input_error(self) -> None:
        path = sp.state_path(self.dir, "w9:p1")
        path.parent.mkdir(parents=True)
        path.write_text("{", encoding="utf-8")
        with redirect_stderr(StringIO()):
            self.assertEqual(sp.main(["--state-dir", str(self.dir), "status", "--leader", "w9:p1"],
                                     herdr=FakeHerdr()), sp.EXIT_ABORT)


class DownTest(Base):
    def setUp(self) -> None:
        super().setUp()
        self.h = FakeHerdr()
        sp.cmd_up(self.h, "w9:p1", ["claude", "cursor"], "/work", self.dir, None, False, out=self.out.append)
        # 利用者が起動したペインと、他案件のペイン
        self.h.add_pane("w9:p99", agent="claude", agent_status="idle", tab_id="w9:t2")
        self.h.add_pane("w5:p1", agent="codex", agent_status="idle", workspace_id="w5", tab_id="w5:t1")
        self.h.calls.clear()
        self.out.clear()

    def down(self, dry: bool = False, leader: str = "w9:p1") -> int:
        return sp.cmd_down(self.h, self.dir, leader, dry, out=self.out.append)

    def closed(self) -> list[str]:
        return [c[2] for c in self.h.names(["pane", "close"])]

    def edit_state(self, **changes) -> None:
        g = self.state()
        for pid, kv in changes.items():
            rec = next(p for p in g["panes"] if p["pane_id"] == pid.replace("_", ":"))
            rec.update(kv)
        self.write_state(g)

    def test_closes_only_recorded_panes(self) -> None:
        self.assertEqual(self.down(), sp.EXIT_OK, "\n".join(self.out))
        self.assertEqual(sorted(self.closed()), ["w9:p10", "w9:p11"])
        for pid in ("w9:p1", "w9:p99", "w5:p1"):
            self.assertIn(pid, self.h.panes)
        self.assertFalse(sp.state_path(self.dir, "w9:p1").exists())
        # エージェントを終了してから閉じる（claude は /exit、cursor は Ctrl+C を2回）
        self.assertIn(["pane", "run", "w9:p10", "/exit"], self.h.calls)
        self.assertEqual(self.h.names(["pane", "send-keys"]), [["pane", "send-keys", "w9:p11", "ctrl+c"]] * 4)  # 1回目は幅の変化で無視
        self.assertIn(sp.KEY_GAP, self.h.sleeps)
        first_close = next(i for i, c in enumerate(self.h.calls) if c[:2] == ["pane", "close"])
        first_exit = next(i for i, c in enumerate(self.h.calls) if c[:2] == ["pane", "run"])
        first_info = next(i for i, c in enumerate(self.h.calls) if c[:2] == ["pane", "process-info"])
        self.assertLess(first_exit, first_info)
        self.assertLess(first_info, first_close)

    def test_skips_busy_pane(self) -> None:
        self.h.panes["w9:p10"]["agent_status"] = "working"
        self.assertEqual(self.down(), sp.EXIT_PARTIAL)
        self.assertEqual(self.closed(), ["w9:p11"])
        self.assertNotIn(["pane", "run", "w9:p10", "/exit"], self.h.calls)
        self.assertEqual([p["pane_id"] for p in self.state()["panes"]], ["w9:p10"])

    def test_does_not_close_if_agent_does_not_exit(self) -> None:
        self.h.exit_works = False
        self.assertEqual(self.down(), sp.EXIT_PARTIAL)
        self.assertEqual(self.closed(), [])

    def test_dry_run_calls_nothing(self) -> None:
        self.assertEqual(self.down(dry=True), sp.EXIT_OK)
        self.assertEqual(self.h.calls, [])
        text = "\n".join(self.out)
        self.assertIn("herdr pane close w9:p10", text)
        self.assertNotIn("w9:p99", text)
        self.assertNotIn("w5:p1", text)

    def test_empty_state_closes_nothing(self) -> None:
        sp.state_path(self.dir, "w9:p1").unlink()
        self.assertEqual(self.down(), sp.EXIT_OK)
        self.assertEqual(self.h.calls, [])

    # 指摘1・5：ほかの進行役の分は読まない・閉じない
    def test_other_leader_group_untouched(self) -> None:
        other = {"version": 2, "leader": "w5:p1", "workspace": "w5", "tab": None, "cwd": None,
                 "created": None, "panes": [{"pane_id": "w9:p99", "terminal_id": "term-w9:p99",
                                             "kind": "claude", "name": "x"}]}
        other_path = self.write_state(other, leader="w5:p1")
        before = other_path.read_text(encoding="utf-8")
        self.assertEqual(self.down(), sp.EXIT_OK)
        self.assertNotIn("w9:p99", self.closed())
        self.assertEqual(other_path.read_text(encoding="utf-8"), before)

    def test_down_without_leader_uses_env_or_aborts(self) -> None:
        base = ["--state-dir", str(self.dir), "down"]
        with mock.patch.dict(os.environ, {}, clear=True), redirect_stderr(StringIO()) as err:
            self.assertEqual(sp.main(base, herdr=self.h), sp.EXIT_ABORT)
        self.assertIn("--leader", err.getvalue())
        self.assertEqual(self.h.calls, [])
        with mock.patch.dict(os.environ, {"HERDR_PANE_ID": "w5:p1"}, clear=True), redirect_stdout(StringIO()):
            self.assertEqual(sp.main(base, herdr=self.h), sp.EXIT_OK)
        self.assertEqual(self.closed(), [])          # w5:p1 の記録は無いので何も閉じない
        with mock.patch.dict(os.environ, {"HERDR_PANE_ID": "w9:p1"}, clear=True), redirect_stdout(StringIO()):
            self.assertEqual(sp.main(base, herdr=self.h), sp.EXIT_OK)
        self.assertEqual(sorted(self.closed()), ["w9:p10", "w9:p11"])

    def test_status_reads_only_own_file(self) -> None:
        self.write_state({"version": 2, "leader": "w5:p1", "workspace": "w5", "panes": [
            {"pane_id": "w5:p7", "terminal_id": "t", "kind": "codex", "name": "other-codex-1"}]}, "w5:p1")
        self.assertEqual(sp.cmd_status(self.h, self.dir, "w9:p1", out=self.out.append), sp.EXIT_OK)
        text = "\n".join(self.out)
        self.assertIn("w9:p10", text)
        self.assertIn("agent=claude agent_status=idle", text)
        self.assertNotIn("w5:p7", text)

    # 指摘2・4
    def test_terminal_id_mismatch_not_closed(self) -> None:
        self.h.panes["w9:p10"]["terminal_id"] = "term-new"     # 同じ ID の別のペイン
        self.assertEqual(self.down(), sp.EXIT_PARTIAL)
        self.assertEqual(self.closed(), ["w9:p11"])
        self.assertNotIn(["pane", "run", "w9:p10", "/exit"], self.h.calls)

    def test_other_kind_not_closed(self) -> None:
        self.h.panes["w9:p10"]["agent"] = "codex"               # 記録は claude
        self.assertEqual(self.down(), sp.EXIT_PARTIAL)
        self.assertNotIn("w9:p10", self.closed())
        self.assertIn("codex", "\n".join(self.out))

    def test_agentless_pane_closed_only_with_shell_in_front(self) -> None:
        for pid in ("w9:p10", "w9:p11"):
            for k in ("agent", "agent_status", "agent_session"):
                self.h.panes[pid].pop(k)
        self.h.panes["w9:p11"]["_fg"] = "vim"                   # 利用者が作業を始めた
        self.assertEqual(self.down(), sp.EXIT_PARTIAL)
        self.assertEqual(self.closed(), ["w9:p10"])
        self.assertIn("vim", "\n".join(self.out))

    def test_unknown_process_info_not_closed(self) -> None:
        orig = self.h.call

        def call(args):
            if args[:2] == ["pane", "process-info"]:
                self.h.calls.append(list(args))
                return 0, {"result": {"process_info": {}}}, ""
            return orig(args)
        self.h.call = call
        self.assertEqual(self.down(), sp.EXIT_PARTIAL)
        self.assertEqual(self.closed(), [])

    def test_missing_workspace_not_closed(self) -> None:
        g = self.state()
        g["workspace"] = None
        self.write_state(g)
        self.assertEqual(self.down(), sp.EXIT_PARTIAL)
        self.assertEqual(self.closed(), [])

    def test_other_workspace_not_closed(self) -> None:
        self.h.panes["w9:p10"]["workspace_id"] = "w5"
        self.assertEqual(self.down(), sp.EXIT_PARTIAL)
        self.assertNotIn("w9:p10", self.closed())

    def test_missing_terminal_id_not_closed(self) -> None:
        self.edit_state(w9_p10={"terminal_id": None})
        self.assertEqual(self.down(), sp.EXIT_PARTIAL)
        self.assertEqual(self.closed(), ["w9:p11"])

    def test_gone_pane_removed_from_record(self) -> None:
        self.h.panes.pop("w9:p10")
        self.assertEqual(self.down(), sp.EXIT_OK)
        self.assertEqual(self.closed(), ["w9:p11"])
        self.assertFalse(sp.state_path(self.dir, "w9:p1").exists())

    # 指摘8
    def test_never_closes_leader(self) -> None:
        self.edit_state(w9_p10={"pane_id": "w9:p1", "terminal_id": "term-w9:p1", "kind": "claude"})
        self.h.panes["w9:p1"]["agent_status"] = "idle"
        self.assertEqual(self.down(), sp.EXIT_PARTIAL)
        self.assertNotIn("w9:p1", self.closed())
        self.assertNotIn(["pane", "run", "w9:p1", "/exit"], self.h.calls)
        self.assertIn("w9:p1", self.h.panes)
        self.assertIn("進行役自身", "\n".join(self.out))
        self.out.clear()
        self.assertEqual(self.down(dry=True), sp.EXIT_OK)
        self.assertNotIn("herdr pane close w9:p1\n", "\n".join(self.out) + "\n")


class SessionValueTest(unittest.TestCase):
    def test_object_and_string(self) -> None:
        self.assertEqual(sp.session_value({"agent": "claude", "kind": "id", "value": "abc"}), "abc")
        self.assertEqual(sp.session_value("abc"), "abc")
        self.assertIsNone(sp.session_value({"agent": "claude"}))
        self.assertIsNone(sp.session_value(None))


if __name__ == "__main__":
    unittest.main()
