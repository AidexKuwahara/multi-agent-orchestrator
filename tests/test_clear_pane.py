#!/usr/bin/env python3
"""tools/clear_pane.py（預かり中の連絡を見てから /clear を送る）のテスト。"""

from __future__ import annotations

import contextlib
import io
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import clear_pane  # noqa: E402
from herdr_shapes import assert_real_shape  # noqa: E402

DONE = {"id": "q-1", "pane_id": "w1:p1", "state": "delivered", "finished_unix_ms": 2}
WAITING = {"id": "q-2", "pane_id": "w1:p1", "state": "queued"}


class ClearTest(unittest.TestCase):
    def setUp(self) -> None:
        self.status = "idle"
        self.queues: list[list[dict] | None] = [[DONE]]  # 見るたびに1つ進み、最後で止まる
        self.prompt_ok = True
        self.sent: list[tuple[str, ...]] = []
        for p in (mock.patch.object(clear_pane, "herdr", self.fake), mock.patch.object(clear_pane.time, "sleep"),
                  mock.patch.dict(os.environ, {"HERDR_PANE_ID": "w1:p9"})):
            p.start()
            self.addCleanup(p.stop)

    def fake(self, *args: str) -> dict | None:
        if args[:2] == ("agent", "prompt"):
            self.sent.append(args)
            return {"result": {}} if self.prompt_ok else None
        if args[:2] == ("agent", "queue"):
            items = self.queues.pop(0) if len(self.queues) > 1 else self.queues[0]
            if items is None:
                return None
            data = {"result": {"items": items}}
        else:
            data = {"result": {"panes": [{"pane_id": "w1:p1", "label": "pane-1", "agent_status": self.status},
                                         {"pane_id": "w1:p9", "label": "pane-9", "agent_status": "idle"}]}}
        assert_real_shape(list(args), data)
        return data

    def run_tool(self, *panes: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = clear_pane.main(list(panes))
        return rc, out.getvalue()

    def test_sends_once_when_idle_and_nothing_is_waiting(self) -> None:
        self.assertEqual(self.run_tool("pane-1", "pane-1")[0], 0)
        self.assertEqual(self.sent, [("agent", "prompt", "w1:p1", "/clear", "--require-idle")])

    def test_waiting_message_stops_it(self) -> None:
        for state in ("queued", "delivering", "知らない状態"):
            with self.subTest(state=state):
                self.queues = [[DONE, {**WAITING, "state": state}]]
                rc, out = self.run_tool("w1:p1")
                self.assertEqual((rc, self.sent), (2, []))
                self.assertIn("q-2", out)

    def test_busy_missing_self_and_unreadable_queue_are_not_sent(self) -> None:
        self.assertEqual(self.run_tool("w1:p5")[0], 2)
        self.assertEqual(self.run_tool("pane-9")[0], 2)
        self.queues = [None]
        self.assertEqual(self.run_tool("w1:p1")[0], 2)
        self.queues = [[]]
        for self.status in ("working", "blocked", "unknown"):
            self.assertEqual(self.run_tool("w1:p1")[0], 2)
        self.assertEqual(self.sent, [])

    def test_message_that_arrived_meanwhile_is_reported(self) -> None:
        self.queues = [[DONE], [DONE, {**DONE, "id": "q-3"}]]
        rc, out = self.run_tool("w1:p1")
        self.assertEqual(rc, 3)
        self.assertIn("q-3", out)

    def test_failed_prompt_is_unknown_and_not_retried(self) -> None:
        self.prompt_ok = False
        self.assertEqual(self.run_tool("w1:p1")[0], 3)
        self.assertEqual(len(self.sent), 1)

    def test_no_pane_is_an_argument_error(self) -> None:
        self.assertEqual(self.run_tool()[0], 1)


if __name__ == "__main__":
    unittest.main()
