#!/usr/bin/env python3
"""pane_ask.py の unittest（herdr は呼ばない部分）。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import pane_ask as pa  # noqa: E402


class CheckAnswerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "a.md"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_missing_file(self) -> None:
        ok, why = pa.check_answer(self.path, "NONCE-x")
        self.assertFalse(ok)
        self.assertIn("ない", why)

    def test_complete(self) -> None:
        self.path.write_text("NONCE-x\n本文1\n本文2\nANSWER_END\n", encoding="utf-8")
        self.assertEqual(pa.check_answer(self.path, "NONCE-x"), (True, "本文1\n本文2"))

    def test_wrong_nonce(self) -> None:
        self.path.write_text("NONCE-old\n本文\nANSWER_END\n", encoding="utf-8")
        ok, why = pa.check_answer(self.path, "NONCE-x")
        self.assertFalse(ok)
        self.assertIn("照合", why)

    def test_unfinished(self) -> None:
        self.path.write_text("NONCE-x\n書きかけ\n", encoding="utf-8")
        ok, why = pa.check_answer(self.path, "NONCE-x")
        self.assertFalse(ok)
        self.assertIn("終端", why)


class BuildPromptTest(unittest.TestCase):
    def test_contains_path_nonce_end(self) -> None:
        text = pa.build_prompt("問い", Path("/tmp/x.md"), "NONCE-1")
        for part in ("問い", "/tmp/x.md", "NONCE-1", pa.END_MARK):
            self.assertIn(part, text)


class AskTest(unittest.TestCase):
    def test_does_not_send_while_busy(self) -> None:
        with mock.patch.object(pa, "wait_not_busy", return_value="working"), \
             mock.patch.object(pa, "send_and_wait") as send:
            ok, why = pa.ask("w1:p1", "問い", Path("/tmp/none.md"), 0.01)
        self.assertFalse(ok)
        self.assertIn("割り込まず", why)
        send.assert_not_called()

    def test_missing_pane(self) -> None:
        with mock.patch.object(pa, "wait_not_busy", return_value="missing"), \
             mock.patch.object(pa, "send_and_wait") as send:
            ok, _ = pa.ask("w9:p9", "問い", Path("/tmp/none.md"), 0.01)
        self.assertFalse(ok)
        send.assert_not_called()

    def test_reminds_once_then_accepts(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "a.md"
            calls: list[str] = []

            def fake_send(pane: str, text: str, timeout_ms: int) -> None:
                calls.append(text)
                if len(calls) == 2:  # 催促のあとで書く
                    nonce = next(w for w in calls[0].split() if w.startswith("NONCE-"))
                    out.write_text(f"{nonce}\n答え\n{pa.END_MARK}\n", encoding="utf-8")

            with mock.patch.object(pa, "wait_not_busy", return_value="idle"), \
                 mock.patch.object(pa, "agent_status", return_value="idle"), \
                 mock.patch.object(pa, "send_and_wait", side_effect=fake_send):
                ok, body = pa.ask("w1:p1", "問い", out, 0.01)
        self.assertTrue(ok)
        self.assertEqual(body, "答え")
        self.assertEqual(len(calls), 2)

    def test_stale_answer_is_removed_before_sending(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "a.md"
            out.write_text("NONCE-old\n古い\nANSWER_END\n", encoding="utf-8")
            with mock.patch.object(pa, "wait_not_busy", return_value="idle"), \
                 mock.patch.object(pa, "agent_status", return_value="idle"), \
                 mock.patch.object(pa, "send_and_wait"):
                ok, _ = pa.ask("w1:p1", "問い", out, 0.01)
            self.assertFalse(ok)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
