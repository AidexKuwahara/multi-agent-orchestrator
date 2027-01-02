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

    def test_renew_needs_a_new_reason(self) -> None:
        self.add()
        later = NOW + dt.timedelta(hours=3)
        for why in ("数え方が変わる", " 数え方が変わる ", " "):
            with self.assertRaises(SystemExit):
                self.run_at(later, "renew", "w1", "--why", why, "--due", "+2h")
        self.assertEqual(self.run_at(later, "list")[0], 1)
        self.run_at(later, "renew", "w1", "--why", "前の数の控えがまだ無い", "--due", "+2h")
        rc, out = self.run_at(later, "list")
        self.assertEqual(rc, 0)
        self.assertIn("訳：前の数の控えがまだ無い", out)
        self.assertIn("3時間00分前から", out)
        self.assertIn("延ばした回数：1\n", out)

    def test_renew_rejects_any_earlier_reason_and_can_narrow(self) -> None:
        self.run_at(NOW, "add", "--what", "確認", "--by", "利用者", "--why", "訳A", "--holds", "版B",
                    "--holds", "版C", "--due", "17:00", "--then", "聞き直す")
        self.run_at(NOW, "renew", "w1", "--why", "訳B", "--due", "+2h", "--holds", "版C", "--then", "版Cも進める")
        out = self.run_at(NOW, "list")[1]
        self.assertIn("止まる物：版C｜訳：訳B", out)
        self.assertIn("期限が来たら：版Cも進める", out)
        with self.assertRaises(SystemExit):
            self.run_at(NOW, "renew", "w1", "--why", "訳A", "--due", "+2h")

    def test_unknown_event_is_not_read_as_closed(self) -> None:
        self.add()
        with open(self.file, "a", encoding="utf-8") as f:
            f.write('{"event": "later", "id": "w1"}\n')
        with self.assertRaises(SystemExit):
            self.run_at(NOW, "list")

    def test_many_renewals_question_the_wait(self) -> None:
        self.add()
        for i in range(3):
            self.run_at(NOW, "renew", "w1", "--why", f"訳{i}", "--due", "+2h")
        self.assertIn("延ばした回数：3。待ちをやめて", self.run_at(NOW, "list")[1])

    def test_renew_only_open_waits(self) -> None:
        self.add()
        self.run_at(NOW, "done", "w1", "--result", "済み")
        for wid in ("w1", "w9"):
            with self.assertRaises(SystemExit):
                self.run_at(NOW, "renew", wid, "--why", "別の訳", "--due", "+1h")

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
