#!/usr/bin/env python3
"""tools/evolve.py（議論の台帳と見直しの合図）のテスト。"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import evolve  # noqa: E402

LESSONS_TEXT = """# 台帳

## L-001 要約が誤りを持ち込む

- 規則：原文を渡す。
- 出来事のタグ：`relay-error`
- 確認：独立未確認

## L-002 取りこぼし

- 出来事のタグ：`undelivered-rebuttal`、`unchecked-close`
- 確認：
  - 独立確認済み（pane-40、2026-12-20）
  - 独立未確認：一部の観察

## L-003 できることの発見

- 出来事のタグ：なし
- 確認：独立確認済み（pane-38）
"""


class Env:
    """一時の台帳・学び・伏せる語の一覧。"""

    def __init__(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.ledger = base / "consults.jsonl"
        self.lessons = base / "lessons.md"
        self.lessons.write_text(LESSONS_TEXT, encoding="utf-8")
        self.deny = base / "deny.txt"
        self.deny.write_text("# 架空の語\n架空商事\n", encoding="utf-8")

    def run(self, *argv: str, deny: bool = True) -> tuple[int, str, str]:
        args = ["--ledger", str(self.ledger), "--lessons", str(self.lessons), *argv]
        if deny and argv and (argv[0] in ("add", "amend") or "--mark" in argv):
            args += ["--deny-list", str(self.deny)]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = evolve.main(args)
        return rc, out.getvalue(), err.getvalue()

    def add(self, name: str = "相談", *extra: str, kind: str = "ask-many") -> tuple[int, str, str]:
        return self.run("add", "--name", name, "--kind", kind, "--role", "skeptic=grok",
                        "--role", "user=claude", "--evidence", "当時の記録のみ", *extra)

    def rows(self) -> list[dict]:
        return evolve.load_ledger(self.ledger)

    def close(self) -> None:
        self.tmp.cleanup()


class AddTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()

    def tearDown(self) -> None:
        self.env.close()

    def test_add_writes_one_line_with_sequential_ids(self) -> None:
        self.assertEqual(self.env.add("一回目")[0], 0)
        self.assertEqual(self.env.add("二回目", "--changed", "user=手順を足した（a_user.md）")[0], 0)
        rows = self.env.rows()
        self.assertEqual([r["id"] for r in rows], ["c0001", "c0002"])
        self.assertEqual(rows[1]["changed"], [{"role": "user", "what": "手順を足した（a_user.md）"}])
        self.assertEqual(rows[0]["roles"][0], {"role": "skeptic", "agent": "grok"})

    def test_evidence_is_required(self) -> None:
        rc, _, err = self.env.run("add", "--name", "x", "--kind", "ask", "--role", "a=claude")
        self.assertEqual(rc, 1)
        self.assertIn("--evidence", err)
        self.assertFalse(self.env.ledger.exists())

    def test_unknown_tag_and_bad_forms_are_rejected(self) -> None:
        for extra in (["--incident", "made-up:重=x"], ["--incident", "relay-error"],
                      ["--changed", "nobody=x"], ["--changed", "user="]):
            with self.subTest(extra=extra):
                rc, _, _ = self.env.add("x", *extra)
                self.assertEqual(rc, 1)
        rc, _, _ = self.env.run("add", "--name", "x", "--kind", "ask", "--role", "bad role",
                                "--evidence", "e")
        self.assertEqual(rc, 1)
        self.assertFalse(self.env.ledger.exists())

    def test_forum_requires_gate_fields_and_others_refuse_them(self) -> None:
        rc, _, err = self.env.add("協議", kind="forum")
        self.assertEqual(rc, 1)
        self.assertIn("--precheck-rc", err)
        rc, _, _ = self.env.add("協議", "--precheck-rc", "0", "--precheck-note", "なし", "--check-rc", "0",
                                "--zero-before-reply", "はい", "--draft-left-blank", "いいえ", kind="forum")
        self.assertEqual(rc, 0)
        rc, _, err = self.env.add("軽い相談", "--check-rc", "0")
        self.assertEqual(rc, 1)
        self.assertIn("forum", err)
        rc, out, _ = self.env.run("gates")
        self.assertIn("| 協議 | 0 | なし | 0 | はい | いいえ | 未測 |", out)

    def test_private_text_is_not_written(self) -> None:
        cases = {
            "伏せる語": ["--changed", "user=架空商事の担当が言った"],
            "メール": ["--incident", "relay-error=someone@example.com に聞いた"],
            "鍵": ["--incident", "relay-error=token: abcdef123456 を貼った"],
        }
        for label, extra in cases.items():
            with self.subTest(label=label):
                rc, _, err = self.env.add("x", *extra)
                self.assertEqual(rc, 1)
                self.assertIn("伏せるべき記述", err)
                self.assertNotIn("架空商事", err)  # 語そのものは画面に出さない
        self.assertFalse(self.env.ledger.exists())

    def test_more_secret_shapes_and_spelling_variants_are_caught(self) -> None:
        for text in ("パスワード：Abc12345xyz", "Bearer eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0.sig",
                     "AIza" + "A" * 35, "172.31.5.10 のサーバー", "090-1234-5678 に電話",
                     "ＡＢＣ商事", "架空 商事", "架空商事"):
            with self.subTest(text=text):
                self.assertTrue(evolve.scan_text(text, ["abc商事", "架空商事"]), text)
        for text in ("posts=3 と 0.9.24 の版", "#13 #16", "2026-12-21 の協議"):
            with self.subTest(text=text):
                self.assertEqual(evolve.scan_text(text, ["架空商事"]), [])

    def test_review_note_is_checked_too(self) -> None:
        self.env.add("a")
        rc, _, err = self.env.run("review", "--mark", "--note", "架空商事の件を処置")
        self.assertEqual(rc, 1)
        self.assertIn("伏せるべき記述", err)
        self.assertEqual([r["type"] for r in self.env.rows()], ["consult"])

    def test_missing_deny_list_stops_unless_acknowledged(self) -> None:
        missing = str(Path(self.env.tmp.name) / "none.txt")
        base = ["add", "--name", "x", "--kind", "ask", "--role", "a=claude", "--evidence", "e",
                "--deny-list", missing]
        rc, _, err = self.env.run(*base, deny=False)
        self.assertEqual(rc, 1)
        self.assertIn("一覧が無い", err)
        rc, _, err = self.env.run(*base, "--no-deny-list", deny=False)
        self.assertEqual(rc, 0)
        self.assertIn("一覧なし", err)

    def test_amend_adds_a_row_and_never_rewrites(self) -> None:
        self.env.add("元")
        before = self.env.ledger.read_text(encoding="utf-8")
        rc, _, _ = self.env.run("amend", "--ref", "c0001", "--incident", "relay-error:重=後で誤りと分かった",
                                "--evidence", "recheck.md")
        self.assertEqual(rc, 0)
        after = self.env.ledger.read_text(encoding="utf-8")
        self.assertTrue(after.startswith(before))
        self.assertEqual(self.env.rows()[1]["ref"], "c0001")
        self.assertEqual(self.env.run("amend", "--ref", "c0009", "--incident", "relay-error=x",
                                      "--evidence", "e")[0], 1)
        self.assertEqual(self.env.run("amend", "--ref", "c0001", "--evidence", "e")[0], 1)


class FromLedgerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()

    def tearDown(self) -> None:
        self.env.close()

    def ledger(self, payload: dict) -> str:
        path = Path(self.env.tmp.name) / "ledger.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return str(path)

    def test_roles_and_machine_incidents_are_read_and_aliased(self) -> None:
        path = self.ledger({
            "format": "herdr-turns/ledger", "version": 1, "kind": "ask-many",
            "roles": [{"role": "skeptic", "pane": "w3F:p3", "agent": "cursor"},
                      {"role": "user", "pane": "w3F:p4", "agent": "claude"},
                      {"role": "p3", "pane": "w3F:p2", "agent": None}],
            "incidents": [{"tag": "send-busy", "note": "not_sent 1: p3"}],
        })
        rc, _, err = self.env.run("add", "--name", "x", "--kind", "ask-many", "--from-ledger", path,
                                  "--role", "user=claude@w3F:p4", "--evidence", "e")
        self.assertEqual(rc, 0, err)
        row = self.env.rows()[0]
        self.assertEqual(row["roles"][0], {"role": "user", "agent": "claude", "pane": "w3F:p4"})
        self.assertIn({"role": "skeptic", "agent": "grok", "pane": "w3F:p3"}, row["roles"])
        self.assertIn({"role": "p3", "agent": "unknown", "pane": "w3F:p2"}, row["roles"])
        self.assertEqual(row["incidents"][0]["tag"], "send-busy")
        self.assertEqual(row["incidents"][0]["severity"], "軽")

    def test_wrong_format_kind_or_tag_is_refused(self) -> None:
        cases = [
            {"format": "other", "version": 1},
            {"format": "herdr-turns/ledger", "version": 1, "kind": "forum", "roles": []},
            {"format": "herdr-turns/ledger", "version": 1, "kind": "ask-many",
             "roles": [{"role": "a", "agent": "claude"}], "incidents": [{"tag": "made-up"}]},
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                rc, _, _ = self.env.run("add", "--name", "x", "--kind", "ask-many",
                                        "--from-ledger", self.ledger(payload), "--evidence", "e")
                self.assertEqual(rc, 1)
        self.assertFalse(self.env.ledger.exists())


class SignalTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()

    def tearDown(self) -> None:
        self.env.close()

    def sig(self) -> list[dict]:
        return evolve.signals(self.env.rows(), evolve.load_lessons(self.env.lessons))

    def test_one_light_incident_is_not_a_signal(self) -> None:
        self.env.add("a", "--incident", "relay-error=要約を貼った")
        self.assertEqual(self.sig(), [])

    def test_repeat_in_two_consults_points_at_the_lesson(self) -> None:
        self.env.add("a", "--incident", "relay-error=要約を貼った")
        self.env.add("b", "--incident", "relay-error=また要約を貼った", "--incident", "relay-error=二件目")
        sig = self.sig()
        self.assertEqual(len(sig), 1)
        self.assertEqual(sig[0]["kind"], "repeat")
        self.assertEqual(sig[0]["consults"], ["c0001", "c0002"])
        self.assertEqual(sig[0]["lessons"], ["L-001"])
        self.assertIn("防げていない", sig[0]["message"])

    def test_two_incidents_in_one_consult_are_not_a_repeat(self) -> None:
        self.env.add("a", "--incident", "relay-error=一件目", "--incident", "relay-error=二件目")
        self.assertEqual(self.sig(), [])

    def test_repeat_without_a_lesson_proposes_a_new_one(self) -> None:
        self.env.add("a", "--incident", "tool-side-effect=画面が動いた")
        self.env.add("b", "--incident", "tool-side-effect=また動いた")
        sig = self.sig()
        self.assertEqual(sig[0]["lessons"], [])
        self.assertIn("新しい学び", sig[0]["message"])

    def test_one_severe_incident_is_a_signal(self) -> None:
        self.env.add("a", "--incident", "subordinate-fact-miss:重=記載の見落とし")
        sig = self.sig()
        self.assertEqual([s["kind"] for s in sig], ["severe"])

    def test_amend_incidents_count_for_the_referenced_consult(self) -> None:
        self.env.add("a", "--incident", "relay-error=一件目")
        self.env.add("b")
        self.env.run("amend", "--ref", "c0002", "--incident", "relay-error=後で分かった", "--evidence", "e")
        self.assertEqual(self.sig()[0]["consults"], ["c0001", "c0002"])

    def test_mark_clears_handled_signals_and_recurrence_raises_again(self) -> None:
        self.env.add("a", "--incident", "relay-error:重=一件目")
        self.assertTrue(self.sig())
        rc, _, _ = self.env.run("review", "--mark")
        self.assertEqual(rc, 1)  # --note が要る
        rc, out, _ = self.env.run("review", "--mark", "--note", "L-001 を直した（PR #1）")
        self.assertEqual(rc, 0)
        self.assertEqual(self.sig(), [])
        self.env.add("b")
        self.assertEqual(self.sig(), [])
        self.env.add("c", "--incident", "relay-error=再発")
        sig = self.sig()
        self.assertEqual([(s["kind"], s["consults"]) for s in sig], [("repeat", ["c0001", "c0003"])])
        self.assertEqual([r["id"] for r in self.env.rows()], ["c0001", "r0001", "c0002", "c0003"])


class LessonAndBriefTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()

    def tearDown(self) -> None:
        self.env.close()

    def test_lessons_parse_tags_and_multiline_confirmation(self) -> None:
        lessons = evolve.load_lessons(self.env.lessons)
        self.assertEqual(lessons["L-002"]["tags"], ["undelivered-rebuttal", "unchecked-close"])
        self.assertEqual(lessons["L-003"]["tags"], [])
        self.assertEqual(evolve.confirm_state(lessons["L-001"]["confirm"]), "独立未確認")
        self.assertEqual(evolve.confirm_state(lessons["L-002"]["confirm"]), "一部独立確認済み")
        self.assertEqual(evolve.confirm_state(lessons["L-003"]["confirm"]), "独立確認済み")
        # 一部の観察・規則だけを確かめた書き方は「一部」（言い過ぎない）
        self.assertEqual(evolve.confirm_state("観察3は独立確認済み（pane-38）。観察2は受け入れた"),
                         "一部独立確認済み")
        self.assertEqual(evolve.confirm_state("規則1・2は独立確認済み"), "一部独立確認済み")

    def test_lesson_status_never_says_established_and_counts_consults(self) -> None:
        self.env.add("a", "--incident", "undelivered-rebuttal=届かず", "--incident", "unchecked-close=読み違え")
        status = {s["id"]: s for s in evolve.lesson_status(self.env.rows(), evolve.load_lessons(self.env.lessons))}
        self.assertIn("1 回", status["L-002"]["note"])
        self.assertIn("効果は言えない", status["L-001"]["note"])
        self.assertIn("タグなし", status["L-003"]["note"])
        rc, out, _ = self.env.run("review")
        self.assertNotIn("定着", out)

    def test_brief_prompts_review_after_five_and_shows_no_recommendation(self) -> None:
        for i in range(4):
            self.env.add(f"相談{i}", "--changed", "skeptic=案が変わった")
        rc, out, _ = self.env.run("brief", "--kind", "ask-many")
        self.assertEqual(rc, 0)
        self.assertNotIn("見直しの時期", out)
        self.env.add("相談4")
        rc, out, _ = self.env.run("brief")
        self.assertIn("見直しの時期", out)
        self.assertIn("| skeptic | grok | 5 | 4 |", out)
        self.assertNotIn("推奨する", out)
        self.env.run("review", "--mark", "--note", "処置不要")
        rc, out, _ = self.env.run("brief")
        self.assertNotIn("見直しの時期", out)

    def test_broken_ledger_line_is_an_input_error(self) -> None:
        self.env.ledger.write_text('{"id": "c0001", "type": "consult"}\nnot json\n', encoding="utf-8")
        rc, _, err = self.env.run("brief")
        self.assertEqual(rc, 1)
        self.assertIn(":2:", err)


class RepositoryLedgerTest(unittest.TestCase):
    """リポジトリの実物の台帳と学びの台帳が、道具と食い違っていないこと。"""

    def test_every_lesson_has_a_tag_line_with_known_tags(self) -> None:
        lessons = evolve.load_lessons()
        self.assertTrue(lessons)
        text = evolve.LESSONS.read_text(encoding="utf-8")
        for lid in lessons:
            with self.subTest(lesson=lid):
                section = text.split(f"## {lid} ", 1)[1].split("\n## ", 1)[0]
                self.assertIn("- 出来事のタグ：", section)
                for tag in lessons[lid]["tags"]:
                    self.assertIn(tag, evolve.TAGS)

    def test_repository_ledger_is_well_formed_and_clean(self) -> None:
        rows = evolve.load_ledger()
        ids = [r["id"] for r in rows]
        self.assertEqual(len(ids), len(set(ids)))
        consult_ids = {r["id"] for r in rows if r["type"] == "consult"}
        for r in rows:
            with self.subTest(row=r["id"]):
                self.assertIn(r["type"], ("consult", "amend", "review"))
                self.assertTrue(r["id"].startswith(evolve.ID_PREFIX[r["type"]]))
                evolve.check_private(r, [])  # メール・鍵らしき文字列が無い
                if r["type"] == "consult":
                    self.assertIn(r["kind"], evolve.KINDS)
                    self.assertTrue(r["evidence"])
                    for i in r.get("incidents", []):
                        self.assertIn(i["tag"], evolve.TAGS)
                        self.assertIn(i["severity"], evolve.SEVERITIES)
                    if r["kind"] == "forum":
                        self.assertIn("gates", r)
                if r["type"] == "amend":
                    self.assertIn(r["ref"], consult_ids)

    def test_deny_list_is_not_tracked(self) -> None:
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("/.local/", gitignore)


if __name__ == "__main__":
    unittest.main()
