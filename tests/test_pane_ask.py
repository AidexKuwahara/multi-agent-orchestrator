#!/usr/bin/env python3
"""pane_ask.py の unittest（herdr は呼ばない。subprocess と状態取得は差し替える）。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import pane_ask as pa  # noqa: E402
from herdr_shapes import assert_real_shape  # noqa: E402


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


def _proc(returncode: int = 0, stdout: str = "", stderr: str = "") -> mock.Mock:
    return mock.Mock(returncode=returncode, stdout=stdout, stderr=stderr)


def _panes(*panes: dict) -> str:
    data = {"result": {"panes": list(panes)}}
    assert_real_shape(["pane", "list"], data)  # 偽の応答を実物の形にそろえる（L-017）
    return json.dumps(data)


class AgentStatusTest(unittest.TestCase):
    def status_with(self, **run_kwargs) -> str:
        with mock.patch.object(pa.subprocess, "run", **run_kwargs):
            return pa.agent_status("w1:p1")

    def test_found(self) -> None:
        out = _panes({"pane_id": "w1:p1", "agent_status": "idle"})
        self.assertEqual(self.status_with(return_value=_proc(stdout=out)), "idle")

    def test_found_by_label_without_status_is_unknown(self) -> None:
        out = _panes({"pane_id": "w1:p9", "label": "w1:p1"})
        self.assertEqual(self.status_with(return_value=_proc(stdout=out)), "unknown")

    def test_missing_pane(self) -> None:
        out = _panes({"pane_id": "w1:p2", "agent_status": "idle"})
        self.assertEqual(self.status_with(return_value=_proc(stdout=out)), pa.STATUS_MISSING)

    def test_empty_output_is_error(self) -> None:
        self.assertEqual(self.status_with(return_value=_proc(stdout="")), pa.STATUS_ERROR)

    def test_broken_json_is_error(self) -> None:
        self.assertEqual(self.status_with(return_value=_proc(stdout="{")), pa.STATUS_ERROR)

    def test_nonzero_exit_is_error(self) -> None:
        out = _panes({"pane_id": "w1:p1", "agent_status": "idle"})
        self.assertEqual(self.status_with(return_value=_proc(1, stdout=out)), pa.STATUS_ERROR)

    def test_unexpected_shape_is_error(self) -> None:
        self.assertEqual(self.status_with(return_value=_proc(stdout='{"result": []}')), pa.STATUS_ERROR)

    def test_herdr_not_found_is_error(self) -> None:
        self.assertEqual(self.status_with(side_effect=FileNotFoundError("herdr")), pa.STATUS_ERROR)


class SendAndWaitTest(unittest.TestCase):
    def test_prompt_failure_is_delivery_unknown(self) -> None:
        with mock.patch.object(pa.subprocess, "run", return_value=_proc(1, stderr="boom")) as run:
            with self.assertRaises(pa.DeliveryUnknown):
                pa.send_and_wait("w1:p1", "問い", 1000)
        self.assertEqual(run.call_count, 1)  # 待ちには進まない

    def test_herdr_not_found_is_not_sent(self) -> None:
        with mock.patch.object(pa.subprocess, "run", side_effect=FileNotFoundError("herdr")):
            with self.assertRaises(pa.NotSent):
                pa.send_and_wait("w1:p1", "問い", 1000)

    def test_success_waits(self) -> None:
        with mock.patch.object(pa.subprocess, "run", return_value=_proc()) as run:
            pa.send_and_wait("w1:p1", "問い", 1000)
        self.assertEqual(run.call_count, 3)


def _nonce_of(text: str) -> str:
    return next(w for w in text.split() if w.startswith("NONCE-"))


class AskTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "a.md"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def ask_before_send(self, status: str) -> tuple[int, str, mock.Mock]:
        with mock.patch.object(pa, "wait_not_busy", return_value=status), \
             mock.patch.object(pa, "send_and_wait") as send:
            code, why = pa.ask("w1:p1", "問い", self.out, 0.01)
        return code, why, send

    def test_not_sendable_states_are_not_sent(self) -> None:
        for status in ("working", "blocked", "unknown", "", pa.STATUS_MISSING, pa.STATUS_ERROR):
            with self.subTest(status=status):
                code, why, send = self.ask_before_send(status)
                self.assertEqual(code, pa.EXIT_NOT_SENT)
                self.assertIn("送っていない", why)
                send.assert_not_called()

    def test_missing_and_error_reasons_differ(self) -> None:
        _, missing, _ = self.ask_before_send(pa.STATUS_MISSING)
        _, error, _ = self.ask_before_send(pa.STATUS_ERROR)
        self.assertIn("見つからない", missing)
        self.assertIn("取得できなかった", error)

    def test_sendable_states_are_sent(self) -> None:
        for status in sorted(pa.SENDABLE):
            with self.subTest(status=status):
                def fake_send(pane: str, text: str, timeout_ms: int) -> None:
                    self.out.write_text(f"{_nonce_of(text)}\n答え\n{pa.END_MARK}\n", encoding="utf-8")

                with mock.patch.object(pa, "wait_not_busy", return_value=status), \
                     mock.patch.object(pa, "send_and_wait", side_effect=fake_send) as send:
                    code, body = pa.ask("w1:p1", "問い", self.out, 0.01)
                self.assertEqual((code, body), (pa.EXIT_OK, "答え"))
                send.assert_called_once()

    def test_not_sent_from_send_is_exit_2(self) -> None:
        with mock.patch.object(pa, "wait_not_busy", return_value="idle"), \
             mock.patch.object(pa, "send_and_wait", side_effect=pa.NotSent("x")):
            code, _ = pa.ask("w1:p1", "問い", self.out, 0.01)
        self.assertEqual(code, pa.EXIT_NOT_SENT)

    def test_delivery_unknown_is_exit_3_without_resend(self) -> None:
        with mock.patch.object(pa, "wait_not_busy", return_value="idle"), \
             mock.patch.object(pa, "send_and_wait", side_effect=pa.DeliveryUnknown("x")) as send:
            code, why = pa.ask("w1:p1", "問い", self.out, 0.01)
        self.assertEqual(code, pa.EXIT_DELIVERY_UNKNOWN)
        self.assertIn("再送しない", why)
        self.assertNotIn("送っていない", why)
        send.assert_called_once()

    def test_reminds_once_then_accepts(self) -> None:
        calls: list[str] = []

        def fake_send(pane: str, text: str, timeout_ms: int) -> None:
            calls.append(text)
            if len(calls) == 2:  # 催促のあとで書く
                self.out.write_text(f"{_nonce_of(calls[0])}\n答え\n{pa.END_MARK}\n", encoding="utf-8")

        with mock.patch.object(pa, "wait_not_busy", return_value="idle"), \
             mock.patch.object(pa, "agent_status", return_value="idle"), \
             mock.patch.object(pa, "send_and_wait", side_effect=fake_send):
            code, body = pa.ask("w1:p1", "問い", self.out, 0.01)
        self.assertEqual((code, body), (pa.EXIT_OK, "答え"))
        self.assertEqual(len(calls), 2)

    def test_stale_answer_is_kept_and_rejected_by_nonce(self) -> None:
        stale = "NONCE-old\n古い\nANSWER_END\n"
        self.out.write_text(stale, encoding="utf-8")
        seen: list[str] = []

        def fake_send(pane: str, text: str, timeout_ms: int) -> None:
            seen.append(self.out.read_text(encoding="utf-8"))

        with mock.patch.object(pa, "wait_not_busy", return_value="idle"), \
             mock.patch.object(pa, "agent_status", return_value="idle"), \
             mock.patch.object(pa, "send_and_wait", side_effect=fake_send):
            code, why = pa.ask("w1:p1", "問い", self.out, 0.01)
        self.assertEqual(code, pa.EXIT_INCOMPLETE)
        self.assertIn("照合", why)
        self.assertEqual(seen[0], stale)  # 送る前に消していない
        self.assertEqual(self.out.read_text(encoding="utf-8"), stale)

    def test_busy_after_send_is_timeout_not_undelivered(self) -> None:
        with mock.patch.object(pa, "wait_not_busy", return_value="idle"), \
             mock.patch.object(pa, "agent_status", return_value="working"), \
             mock.patch.object(pa, "send_and_wait") as send:
            code, why = pa.ask("w1:p1", "問い", self.out, 0.01)
        self.assertEqual(code, pa.EXIT_INCOMPLETE)
        self.assertIn("working のまま", why)
        self.assertIn("時間切れ", why)
        self.assertIn("未達とは断定しない", why)
        send.assert_called_once()  # 作業中には催促しない

    def test_unknown_after_send_does_not_remind(self) -> None:
        with mock.patch.object(pa, "wait_not_busy", return_value="idle"), \
             mock.patch.object(pa, "agent_status", return_value="unknown"), \
             mock.patch.object(pa, "send_and_wait") as send:
            code, why = pa.ask("w1:p1", "問い", self.out, 0.01)
        self.assertEqual(code, pa.EXIT_INCOMPLETE)
        self.assertIn("催促はしない", why)
        send.assert_called_once()

    def test_reminder_delivery_unknown_is_exit_3(self) -> None:
        sends = [None, pa.DeliveryUnknown("x")]
        with mock.patch.object(pa, "wait_not_busy", return_value="idle"), \
             mock.patch.object(pa, "agent_status", return_value="idle"), \
             mock.patch.object(pa, "send_and_wait", side_effect=sends):
            code, why = pa.ask("w1:p1", "問い", self.out, 0.01)
        self.assertEqual(code, pa.EXIT_DELIVERY_UNKNOWN)
        self.assertIn("問いは送った", why)

    def test_busy_after_reminder_is_timeout(self) -> None:
        with mock.patch.object(pa, "wait_not_busy", return_value="idle"), \
             mock.patch.object(pa, "agent_status", side_effect=["idle", "working"]), \
             mock.patch.object(pa, "send_and_wait") as send:
            code, why = pa.ask("w1:p1", "問い", self.out, 0.01)
        self.assertEqual(code, pa.EXIT_INCOMPLETE)
        self.assertIn("未達とは断定しない", why)
        self.assertEqual(send.call_count, 2)


class MainTest(unittest.TestCase):
    def test_exit_code_is_passed_through(self) -> None:
        for code in (pa.EXIT_OK, pa.EXIT_INCOMPLETE, pa.EXIT_NOT_SENT, pa.EXIT_DELIVERY_UNKNOWN):
            with self.subTest(code=code), \
                 mock.patch.object(pa, "ask", return_value=(code, "x")), \
                 mock.patch("sys.stdout"), mock.patch("sys.stderr"):
                self.assertEqual(pa.main(["--pane", "w1:p1", "--out", "/tmp/a.md", "--prompt", "q"]), code)


if __name__ == "__main__":
    unittest.main()
