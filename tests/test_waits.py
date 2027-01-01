#!/usr/bin/env python3
"""tools/waits.py（待ちの台帳）のテスト。"""

from __future__ import annotations

import contextlib
import datetime as dt
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import waits  # noqa: E402

NOW = dt.datetime(2027, 1, 1, 15, 0)


class WaitsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "sub" / "waits.jsonl"

    def run_at(self, now: dt.datetime, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = waits.main(["--file", str(self.file), *argv], now=now)
        return rc, out.getvalue()

    def add(self, what: str = "版Bを入れる", due: str = "17:00", now: dt.datetime = NOW) -> tuple[int, str]:
        return self.run_at(now, "add", "--what", what, "--by", "利用者", "--why", "数え方が変わる",
                           "--holds", "版B", "--due", due, "--then", "控えて進める")

    def test_overdue_first_and_exit_code(self) -> None:
        self.add("先の物", "+5h")
        self.add("近い物", "+30m")
        rc, out = self.run_at(NOW, "list")
        self.assertEqual(rc, 0)
        self.assertLess(out.index("近い物"), out.index("先の物"))
        rc, out = self.run_at(NOW + dt.timedelta(minutes=45), "list")
        self.assertEqual(rc, 1)
        self.assertIn("★期限切れ 15分｜近い物", out)
        self.assertIn("期限が来たら：控えて進める", out)
        self.assertIn("期限切れ 1", out)

    def test_done_disappears_and_ids_do_not_repeat(self) -> None:
        self.add()
        self.run_at(NOW, "done", "w1", "--result", "済み")
        self.assertIn("w2", self.add()[1])
        self.assertNotIn("w1 ", self.run_at(NOW, "list")[1])
        with self.assertRaises(SystemExit):
            self.run_at(NOW, "done", "w1", "--result", "もう一度")
        with self.assertRaises(SystemExit):
            self.run_at(NOW, "done", "w9", "--result", "無い物")

    def test_due_forms(self) -> None:
        self.assertEqual(waits.parse_due("17:00", NOW), dt.datetime(2027, 1, 1, 17, 0))
        self.assertEqual(waits.parse_due("9:00", NOW), dt.datetime(2027, 1, 2, 9, 0))
        self.assertEqual(waits.parse_due("+2h", NOW), dt.datetime(2027, 1, 1, 17, 0))
        self.assertEqual(waits.parse_due("2027-01-06 10:00", NOW), dt.datetime(2027, 1, 6, 10, 0))
        with self.assertRaises(SystemExit):
            waits.parse_due("そのうち", NOW)
        with self.assertRaises(SystemExit):
            self.add(due="2026-12-31 10:00")

    def test_reason_is_required(self) -> None:
        with self.assertRaises(SystemExit):
            self.run_at(NOW, "add", "--what", "版B", "--by", "利用者", "--why", " ",
                        "--holds", "版B", "--due", "17:00", "--then", "進める")
        self.assertFalse(self.file.exists())

    def test_broken_line_is_reported(self) -> None:
        self.add()
        with open(self.file, "a", encoding="utf-8") as f:
            f.write("{こわれた\n")
        with self.assertRaises(SystemExit) as e:
            self.run_at(NOW, "list")
        self.assertIn("2 行目", str(e.exception))

    def test_empty(self) -> None:
        self.assertEqual(self.run_at(NOW, "list"), (0, "開いている待ち 0、期限切れ 0\n"))


if __name__ == "__main__":
    unittest.main()
