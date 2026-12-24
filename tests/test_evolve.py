#!/usr/bin/env python3
"""tools/evolve.py（議論の台帳と見直しの合図）のテスト。"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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
        # 失敗の有無は必ず書く決まりなので、どちらも無い呼び方には「無い」を足す
        if not {"--incident", "--no-incident", "--from-ledger"} & set(extra):
            extra += ("--no-incident", "回答ファイルを読み直した")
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
                                "--zero-before-reply", "yes", "--draft-left-blank", "no", kind="forum")
        self.assertEqual(rc, 0)
        rc, _, err = self.env.add("軽い相談", "--check-rc", "0")
        self.assertEqual(rc, 1)
        self.assertIn("forum", err)
        rc, out, _ = self.env.run("gates")
        self.assertIn("| 協議 | 0 | なし | 0 | yes | no | 未測 |", out)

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
                "--no-incident", "見た", "--deny-list", missing]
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
        self.assertNotIn("| skeptic |", out)  # 件数の表は review だけに出す
        self.assertIn("| skeptic | grok | 5 | 4 |", self.env.run("review")[1])
        self.assertNotIn("推奨する", out)
        self.env.run("review", "--mark", "--note", "処置不要")
        rc, out, _ = self.env.run("brief")
        self.assertNotIn("見直しの時期", out)

    def test_broken_ledger_line_is_an_input_error(self) -> None:
        self.env.ledger.write_text('{"id": "c0001", "type": "consult"}\nnot json\n', encoding="utf-8")
        rc, _, err = self.env.run("brief")
        self.assertEqual(rc, 1)
        self.assertIn(":2:", err)


class IncidentAndWorkTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()
        self.addCleanup(self.env.close)

    def raw(self, *extra: str, kind: str = "ask-many") -> tuple[int, str, str]:
        return self.env.run("add", "--name", "案件", "--kind", kind, "--role", "maker=claude",
                            "--evidence", "当時の記録のみ", *extra)

    def test_absence_of_incidents_must_be_stated(self) -> None:
        rc, _, err = self.raw()
        self.assertEqual(rc, 1)
        self.assertIn("--no-incident", err)
        self.assertEqual(self.raw("--no-incident", " ")[0], 1)
        self.assertEqual(self.raw("--no-incident", "見た", "--incident", "relay-error=誤り")[0], 1)
        self.assertEqual(self.env.rows(), [])
        self.assertEqual(self.raw("--no-incident", "知らせと訂正を読み直した")[0], 0)
        self.assertEqual(self.env.rows()[0]["no_incident"], "知らせと訂正を読み直した")
        self.assertIn("出来事なし（確かめた）", self.env.run("review")[1])

    def test_old_rows_without_statement_are_shown_as_not_filled(self) -> None:
        self.env.ledger.write_text(json.dumps({"id": "c0001", "type": "consult", "kind": "ask", "roles": [],
                                               "incidents": [], "evidence": "x"}) + "\n", encoding="utf-8")
        self.assertIn("出来事の記入なし", self.env.run("review")[1])

    def test_work_needs_rework_count_and_others_refuse_it(self) -> None:
        self.assertEqual(self.raw("--no-incident", "見た", kind="work")[0], 1)
        self.assertEqual(self.raw("--no-incident", "見た", "--reworks", "1")[0], 1)
        self.assertEqual(self.raw("--no-incident", "見た", "--reworks", "0", kind="work")[0], 0)
        self.assertEqual(self.env.rows()[0]["reworks"], 0)
        self.assertEqual(self.raw("--no-incident", "見た", "--reworks=-3", kind="work")[0], 1)
        self.assertEqual(self.raw("--no-incident", "見た", "--reworks", "不明", kind="work")[0], 0)


class SilentAndHarvestTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()
        self.addCleanup(self.env.close)

    def kinds(self) -> list[str]:
        return [s["kind"] for s in evolve.signals(self.env.rows(), evolve.load_lessons(self.env.lessons))]

    def test_three_silent_consults_raise_a_signal_until_filled_or_marked(self) -> None:
        self.env.add("a"), self.env.add("b")
        self.assertEqual(self.kinds(), [])
        self.env.add("c")
        self.assertEqual(self.kinds(), ["silent"])
        self.env.run("amend", "--ref", "c0002", "--incident", "relay-error=後で分かった", "--evidence", "x")
        self.assertEqual(self.kinds(), [])
        self.env.add("d")
        self.assertEqual(self.kinds(), [])  # 直近の3回（b・c・d）に b の記入がある
        self.env.add("e")
        self.assertEqual(self.kinds(), ["silent"])
        self.env.run("review", "--mark", "--note", "読んで確かめた")
        self.assertEqual(self.kinds(), [])

    def test_gate_no_becomes_an_incident(self) -> None:
        gates = ["--precheck-rc", "0", "--precheck-note", "なし", "--check-rc", "0", "--draft-left-blank", "no"]
        rc, _, _ = self.env.add("協議", *gates, "--zero-before-reply", "no", kind="forum")
        self.assertEqual(rc, 1)  # 「失敗なし」とは書けない
        rc, _, _ = self.env.run("add", "--name", "協議", "--kind", "forum", "--role", "a=claude", "--evidence", "x",
                                *gates, "--zero-before-reply", "no")
        self.assertEqual(rc, 0)
        self.assertEqual([i["tag"] for i in self.env.rows()[0]["incidents"]], ["unchecked-close"])

    def test_correction_in_changed_is_warned(self) -> None:
        self.assertIn("訂正", self.env.add("a", "--changed", "user=進行役の前の答えを訂正した")[2])

    def test_harvest_reads_only_the_leader_and_writes_nothing(self) -> None:
        def row(kind: str, day: str, text: str) -> str:
            return json.dumps({"type": kind, "timestamp": f"{day}T01:02:03Z",
                               "message": {"content": [{"type": "text", "text": text}]}}, ensure_ascii=False)
        log = Path(self.env.tmp.name) / "log.jsonl"
        log.write_text("\n".join([
            row("assistant", "2026-01-01", "古い訂正です。"),
            row("assistant", "2026-01-03", "進みました。先ほどの数は誤りでした。次へ。"),
            row("assistant", "2026-01-03", "先ほどの数は誤りでした。"),
            row("user", "2026-01-03", "訂正してください。"),
            row("assistant", "2026-01-01", "日本では次の日の訂正。").replace("T01:02", "T23:30"),
            "壊れた行", "[1]", "3", "null", '{"type": "assistant", "message": "文字列"}']), encoding="utf-8")
        rc, out, _ = self.env.run("harvest", "--transcript", str(log), "--since", "2026-01-02")
        self.assertEqual(rc, 0)
        self.assertIn("候補 2 件", out)  # 1月1日 23:30（UTC）は、日本では1月2日
        self.assertIn("先ほどの数は誤りでした。", out)
        self.assertNotIn("進みました", out)
        self.assertFalse(self.env.ledger.exists())
        self.assertEqual(self.env.run("harvest", "--transcript", str(log) + ".nai")[0], 1)


class ScanTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()
        self.addCleanup(self.env.close)
        self.repo = Path(self.env.tmp.name) / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        (self.repo / "a.md").write_text("架空商事の古い行\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "最初")

    def git(self, *argv: str) -> None:
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t" + "@" + "example.invalid",
                        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *argv],
                       cwd=self.repo, check=True, capture_output=True)

    def scan(self, *extra: str) -> tuple[int, str, str]:
        return self.env.run("scan", "--repo", str(self.repo), "--deny-list", str(self.env.deny), *extra)

    def test_only_added_lines_count_and_the_word_is_not_printed(self) -> None:
        (self.repo / "a.md").write_text("架空商事の古い行\n問題のない行\n", encoding="utf-8")
        self.git("add", ".")
        self.assertEqual(self.scan()[0], 0)
        (self.repo / "a.md").write_text("架空商事の古い行\n問題のない行\n架空 商事へ送る\n", encoding="utf-8")
        self.git("add", ".")
        rc, out, _ = self.scan()
        self.assertEqual(rc, 1)
        self.assertIn("a.md:3:", out)
        self.assertNotIn("商事", out)

    def test_branch_range_file_name_and_plus_lines(self) -> None:
        self.git("switch", "-qc", "topic")
        (self.repo / "架空商事.md").write_text("++ 架空商事\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "次")
        self.assertIn("差分が空", self.scan()[2])
        self.git("switch", "-q", "main")
        (self.repo / "b.md").write_text("架空商事の、枝とは別に main で足した行\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "main が進む")
        self.git("switch", "-q", "topic")
        rc, out, _ = self.scan("--base", "main")
        self.assertEqual(rc, 1)
        self.assertIn("見つかった所 2", out)
        self.assertEqual(self.scan("--base", "nai")[0], 1)


    def test_names_without_added_lines_are_checked(self) -> None:
        self.git("mv", "a.md", "架空商事の表.md")
        (self.repo / "架空商事2.md").touch()
        (self.repo / "架空商事3.bin").write_bytes(b"\0\1\2")
        self.git("add", ".")
        rc, out, _ = self.scan()
        self.assertEqual(rc, 1)
        self.assertIn("見つかった所 3", out)


class WorktreeRootTest(unittest.TestCase):
    def test_worktree_points_at_the_main_folder(self) -> None:
        with mock.patch.object(evolve, "ROOT", Path("/w/repo/.local/wt/x")):
            self.assertEqual(evolve.main_root(), Path("/w/repo"))
        with mock.patch.object(evolve, "ROOT", Path("/w/repo")):
            self.assertEqual(evolve.main_root(), Path("/w/repo"))


class BackupTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()
        self.addCleanup(self.env.close)
        self.parent = Path(self.env.tmp.name) / "共有"

    def latest(self) -> Path:
        return next((self.parent / "kenja").glob("*/consults.jsonl"))

    def test_copy_follows_the_ledger_and_never_goes_back(self) -> None:
        self.env.add("a")
        self.assertEqual(self.env.run("backup", "--to", str(self.parent))[0], 1)  # つながっていない
        self.assertFalse(self.parent.exists())
        self.parent.mkdir()
        self.assertEqual(self.env.run("backup", "--to", str(self.parent))[0], 0)
        self.env.add("b")
        self.assertEqual(self.env.run("backup", "--to", str(self.parent))[0], 0)
        good = self.env.ledger.read_bytes()
        self.assertEqual(self.latest().read_bytes(), good)
        self.assertEqual(len(list(self.latest().parent.iterdir())), 2)
        self.env.ledger.write_bytes(good.splitlines(keepends=True)[0])  # 台帳が欠けた
        rc, _, err = self.env.run("backup", "--to", str(self.parent))
        self.assertEqual(rc, 1)
        self.assertIn("欠けていないか", err)
        self.assertEqual(self.latest().read_bytes(), good)

    def test_automatic_copy_after_writing_and_failure_is_only_a_warning(self) -> None:
        with mock.patch.object(evolve, "LEDGER", self.env.ledger), \
                mock.patch.object(evolve, "backup_dir", return_value=self.parent):
            rc, _, err = self.env.add("a")
            self.assertEqual(rc, 0)
            self.assertIn("写しを取れなかった", err)
            self.parent.mkdir()
            self.assertEqual(self.env.add("b")[0], 0)
            self.env.run("amend", "--ref", "c0001", "--incident", "relay-error=x", "--evidence", "x")
            self.env.run("review", "--mark", "--note", "済み")
        self.assertEqual(self.latest().read_bytes(), self.env.ledger.read_bytes())

    def test_other_ledgers_are_not_copied(self) -> None:
        self.parent.mkdir()
        with mock.patch.object(evolve, "backup_dir", return_value=self.parent):
            self.env.add("試験の台帳")
        self.assertEqual(list(self.parent.iterdir()), [])


class PortableTest(unittest.TestCase):
    """別の PC に clone したとき、前の案件の話が付いてこないこと。"""

    def test_case_records_are_not_tracked(self) -> None:
        res = subprocess.run(["git", "ls-files", "records", ".local"], cwd=ROOT, capture_output=True, text=True)
        if res.returncode != 0:
            self.skipTest("git の作業フォルダではない")
        tracked = res.stdout.split()
        self.assertNotIn("records/consults.jsonl", tracked)
        self.assertEqual([t for t in tracked if t.startswith(".local/")], [])
        self.assertIn(".local", evolve.LEDGER.parts)

    def test_empty_ledger_says_so(self) -> None:
        env = Env()
        self.addCleanup(env.close)
        rc, out, _ = env.run("brief")
        self.assertEqual(rc, 0)
        self.assertIn("この PC の台帳はまだ空", out)
        self.assertNotIn("直近の議論", out)

    def test_scan_all_finds_words_in_old_files(self) -> None:
        t = ScanTest("test_names_without_added_lines_are_checked")
        t.setUp()
        self.addCleanup(t.doCleanups)
        rc, out, _ = t.scan("--all")
        self.assertEqual(rc, 1)
        self.assertIn("a.md:1", out)
        self.assertNotIn("商事", out)
        (t.repo / "a.md").write_text("問題のない行\n", encoding="utf-8")
        self.assertEqual(t.scan("--all")[0], 0)


class RepositoryLedgerTest(unittest.TestCase):
    """この PC の台帳（あれば）とリポジトリの学びの台帳が、道具と食い違っていないこと。"""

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
