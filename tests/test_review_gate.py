#!/usr/bin/env python3
"""review_gate.py の回帰テスト。実際の法令や顧客データは使わない。"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import review_gate as gate  # noqa: E402


class ReviewGateTest(unittest.TestCase):
    def setUp(self):
        self.draft = b"synthetic draft"
        self.digest = hashlib.sha256(self.draft).hexdigest()
        self.record = {
            "format": gate.FORMAT,
            "decision_id": "synthetic-1",
            "draft_sha256": self.digest,
            "authors": ["pane-a", "pane-b"],
            "reviewer": "pane-c",
            "independent_initial_review": True,
            "checks": {name: {"status": "pass", "note": "checked"} for name in gate.CHECKS},
            "claims": [{"id": "C1", "statement": "synthetic claim", "critical": True,
                        "status": "confirmed", "evidence": ["fixture:line1"], "note": "checked"}],
        }

    def test_valid(self):
        self.assertEqual(gate.check_review(self.record, self.digest), [])

    def test_changed_draft(self):
        self.assertTrue(gate.check_review(self.record, "0" * 64))

    def test_same_author(self):
        self.record["reviewer"] = " PANE-A "
        self.assertTrue(gate.check_review(self.record, self.digest))

    def test_no_independent_initial_review(self):
        self.record["independent_initial_review"] = False
        self.assertTrue(gate.check_review(self.record, self.digest))

    def test_hold_and_unconfirmed(self):
        self.record["checks"]["team"]["status"] = "hold"
        self.record["claims"][0]["status"] = "unverified"
        self.record["claims"][0]["evidence"] = []
        self.assertEqual(len(gate.check_review(self.record, self.digest)), 2)

    def test_contradiction_even_noncritical(self):
        self.record["claims"].append({**self.record["claims"][0], "id": "C2",
                                      "critical": False, "status": "contradicted"})
        self.assertTrue(gate.check_review(self.record, self.digest))

    def test_no_critical_claim(self):
        self.record["claims"][0]["critical"] = False
        self.assertTrue(gate.check_review(self.record, self.digest))

    def test_bad_record_and_missing_evidence(self):
        for bad in ([], {}, {**self.record, "unexpected": True},
                    {**self.record, "independent_initial_review": "true"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                gate.check_review(bad, self.digest)
        self.record["claims"][0]["evidence"] = []
        with self.assertRaises(ValueError):
            gate.check_review(self.record, self.digest)

    def test_missing_check_duplicate_claim(self):
        check = self.record["checks"].pop("team")
        with self.assertRaises(ValueError):
            gate.check_review(self.record, self.digest)
        self.record["checks"]["team"] = check
        self.record["claims"].append(dict(self.record["claims"][0]))
        with self.assertRaises(ValueError):
            gate.check_review(self.record, self.digest)

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            draft, review = Path(tmp) / "draft.md", Path(tmp) / "review.json"
            draft.write_bytes(self.draft)
            review.write_text(json.dumps(self.record), encoding="utf-8")
            argv = [str(review), "--draft", str(draft)]
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(gate.main(argv), 0)
                draft.write_bytes(b"changed")
                self.assertEqual(gate.main(argv), 1)
                review.write_text('{"format":"a","format":"b"}', encoding="utf-8")
                self.assertEqual(gate.main(argv), 2)
