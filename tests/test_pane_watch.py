#!/usr/bin/env python3
"""tools/pane_watch.py（頼んだペインの見張り）のテスト。"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import pane_watch  # noqa: E402
from herdr_shapes import assert_real_shape  # noqa: E402


class WatchTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "a.md"
        self.states = ["idle"]  # 見るたびに1つ進み、最後の状態で止まる
        self.screen: str | None = "ふつうの画面\n"
        self.more: list[dict] = []
        self.calls: list[tuple[str, ...]] = []
        for p in (mock.patch.object(pane_watch, "herdr", self.fake), mock.patch.object(pane_watch.time, "sleep")):
            p.start()
            self.addCleanup(p.stop)

    def fake(self, *args: str) -> str | None:
        self.calls.append(args)
        if args[:2] == ("pane", "read"):
            return self.screen
        state = self.states.pop(0) if len(self.states) > 1 else self.states[0]
        if state == "error":
            return None
        data = {"result": {"panes": [{"pane_id": "w1:p1", "label": "pane-1", "agent_status": state}, *self.more]}}
        assert_real_shape(["pane", "list"], data)
        return json.dumps(data)

    def watch(self, *extra: str, file: bool = True) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = pane_watch.main(["--pane", f"pane-1={self.out}" if file else "pane-1", *extra])
        return rc, out.getvalue()

    def test_file_after_start_is_done_and_old_file_is_not(self) -> None:
        self.out.write_text("前の回答", encoding="utf-8")
        rc, out = self.watch("--since", "2999-01-01")
        self.assertEqual(rc, 3)
        self.assertIn("見張る前のまま", out)
        self.assertEqual(self.watch("--since", "2000-01-01")[0], 0)

    def test_file_while_working_is_not_done(self) -> None:
        self.out.write_text("書きかけ", encoding="utf-8")
        self.states = ["working"]
        self.assertEqual(self.watch("--since", "2000-01-01")[0], 2)

    def test_limit_words_are_reported_even_without_a_file_argument(self) -> None:
        for text in ("Your team's prepaid balance is used up", "⎿ You've hit your weekly limit · resets 7am",
                     "Usage limit reached · set to continue", "Monthly additional usage limit reached",
                     "You've reached your org's monthly usage limit", "5-hour limit reached"):
            with self.subTest(text=text):
                self.screen = f"前の文\n{text}\n❯\n"
                rc, out = self.watch(file=False)
                self.assertEqual(rc, 3)
                self.assertIn("止まった疑い", out)

    def test_blocked_missing_and_error(self) -> None:
        self.states = ["blocked"]
        self.assertEqual(self.watch()[0], 3)
        self.states = ["error"]
        self.assertIn("見えない", self.watch()[1])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(pane_watch.main(["--pane", "pane-9"]), 3)
        self.assertIn("見えない", out.getvalue())

    def test_unreadable_screen_is_not_success(self) -> None:
        self.screen = None
        rc, out = self.watch(file=False)
        self.assertEqual(rc, 3)
        self.assertIn("画面を読めない", out)

    def test_partial_file_with_limit_words_is_not_done(self) -> None:
        self.out.write_text("途中まで", encoding="utf-8")
        self.screen = "You've hit your weekly limit\n"
        rc, out = self.watch("--since", "2000-01-01")
        self.assertEqual(rc, 3)
        self.assertIn("途中かもしれない", out)

    def test_approaching_warning_is_not_a_stop(self) -> None:
        self.screen = "Approaching usage limit · resets at 7pm\n"
        self.assertEqual(self.watch(file=False)[0], 0)

    def test_empty_file_folder_unknown_and_same_label(self) -> None:
        self.out.touch()
        self.assertEqual(self.watch("--since", "2000-01-01")[0], 3)
        self.out.unlink()
        self.out.mkdir()
        (self.out / "x").touch()
        self.assertEqual(self.watch("--since", "2000-01-01")[0], 3)
        self.states = ["unknown"]
        self.assertIn("状態が unknown", self.watch(file=False)[1])
        self.states = ["blocked"]
        self.assertIn("許可待ち", self.watch(file=False)[1])
        self.states = ["idle"]
        self.more = [{"pane_id": "w1:p2", "label": "pane-1", "agent_status": "idle"}]
        self.assertIn("複数ある", self.watch(file=False)[1])

    def clock(self, step: float) -> None:
        """time.monotonic を、呼ぶたびに step 秒進める。"""
        now = iter(range(100000))
        p = mock.patch.object(pane_watch.time, "monotonic", lambda: next(now) * step)
        p.start()
        self.addCleanup(p.stop)

    def test_waiting_does_not_call_unstarted_work_finished(self) -> None:
        self.states = ["idle", "idle", "idle", "working", "working", "idle"]
        rc, out = self.watch("--wait-min", "5", file=False)
        self.assertEqual(rc, 0)
        self.assertIn("開始待ち", out)
        self.assertEqual(out.count("作業中（"), 0)
        self.assertEqual(out.count("：作業中"), 1)  # 同じ状態は1回だけ出す

    def test_never_started_is_reported_after_the_grace(self) -> None:
        self.clock(20)
        rc, out = self.watch("--wait-min", "30", "--start-min", "2", file=False)
        self.assertEqual(rc, 3)
        self.assertIn("始まっていない疑い", out)

    def test_trouble_must_repeat_on_the_same_pane(self) -> None:
        self.states = ["working", "idle"]
        self.assertEqual(self.watch("--wait-min", "5")[0], 3)
        self.states = ["working", "error", "working", "idle"]  # 1回だけの読み損ねでは騒がない
        self.assertEqual(self.watch("--wait-min", "5", file=False)[0], 0)
        self.states = ["working", "error", "blocked", "working", "idle"]  # 続いても、種類が違えば騒がない
        self.assertEqual(self.watch("--wait-min", "5", file=False)[0], 0)

    def test_timeout(self) -> None:
        self.clock(20)
        self.states = ["working"]
        self.assertEqual(self.watch("--wait-min", "2")[0], 2)

    def test_only_reads(self) -> None:
        self.watch(file=False)
        self.assertTrue(all(c[:2] in (("pane", "list"), ("pane", "read")) for c in self.calls))

    def test_bad_arguments(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(pane_watch.main(["--pane", "pane-1=a.md"]), 1)
            self.assertEqual(pane_watch.main(["--pane", "pane-1", "--since", "きのう"]), 1)
            self.assertEqual(pane_watch.main(["--pane", "pane-1", "--every", "nan"]), 1)


if __name__ == "__main__":
    unittest.main()
