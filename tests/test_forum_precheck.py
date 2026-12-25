#!/usr/bin/env python3
"""forum_precheck.py の unittest。例は 2026-12-20 の協議（evo13・直行直帰・30課題 f06）と、
pane-40 のレビュー（records/forums/2026-12-20-next-improvement 以後）の指摘から作った。"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "records" / "forums" / "2026-12-20-next-improvement"
sys.path.insert(0, str(ROOT / "tools"))

import forum_precheck as fp  # noqa: E402

PROMISE = "## 共通の約束\n- 独立意見の段階では open か pass に加え、出典つきで確かめた事実を kind: fact で出せる（open か pass と同じ返信で）。fact は TO: *、IN_REPLY_TO なし、SOURCE に unverified 以外の出典を書く。fact も本人の発言数と全員宛ての枠に数える。\n\n"


def topic_with(permit: str) -> str:
    return "# 議題：x\n\n" + PROMISE + "## 許可の欄\n" + permit


TOPIC_OK = topic_with("- Web：許可しない。\n- 読んでよい資料（読むだけ）：\n  - facts.md（進行役が集めた事実）\n")
TOPIC_NO_MATERIALS = topic_with("- Web：許可しない。\n")
# forum-agenda-template.md の既定の文に近い形
TOPIC_WEB_FOR_FACTCHECK = topic_with(
    "- Web での確認：factcheck と roumu だけ許可（人間の指示：2026-12-20）。範囲は公開の一次資料。"
    "検索語に案件名を入れない。ログイン・入力・送信はしない。\n"
)

NO_AGENTS: dict[str, str] = {}


def lookup(agents: dict[str, str]):
    return lambda: agents


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def topic(self, text: str, name: str = "topic.md") -> str:
        p = self.dir / name
        p.write_text(text, encoding="utf-8")
        return str(p)

    def run_main(self, argv: list[str], agents: dict[str, str] | None = None) -> tuple[int, str]:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = fp.main(argv, lookup(NO_AGENTS if agents is None else agents))
        return rc, buf.getvalue()

    def forum(self, members: list[str], roles: list[str], topic: str = TOPIC_OK, *extra: str) -> list[str]:
        argv: list[str] = []
        for m in members:
            argv += ["--member", m]
        for r in roles:
            argv += ["--role", r]
        return argv + ["--topic-file", self.topic(topic), *extra]


class RulesTest(Base):
    def test_skeptic_with_three_posts_is_stopped(self) -> None:
        argv = self.forum(
            ["w3F:p2=skeptic:posts=3", "w3F:p3=improver:posts=10", "w3F:p4=factcheck:posts=10"],
            ["skeptic=懐疑役。案を疑う", "improver=改良の案を出す役", "factcheck=照合役。全員の主張を照合"],
        ) + ["--run-dir", "/tmp/none", "--minutes", "30", "--foreground"]
        rc, out = self.run_main(argv)
        self.assertEqual(rc, 1, out)
        self.assertIn("skeptic", out)
        self.assertNotIn("- improver", out)

    def test_record_of_l011_is_stopped(self) -> None:
        # 実記録の回帰：L-011 で起きた編成をそのまま入れると止まる
        cfg = json.loads((RECORD / "forum.json").read_text(encoding="utf-8"))
        members = cfg["members"]
        argv: list[str] = []
        for m in members:
            argv += ["--member", f"{m['pane']}={m['name']}:posts={m['max_posts']}", "--role", f"{m['name']}={m['role']}"]
        argv += ["--topic-file", str(RECORD / "topic.md")]
        rc, out = self.run_main(argv)
        self.assertEqual(rc, 1, out)
        self.assertIn("skeptic", out)

    def test_factcheck_with_three_posts_is_stopped(self) -> None:
        argv = self.forum(["a=factcheck:posts=3", "b=security", "c=legal"], ["factcheck=照合役", "security=セキュリティ", "legal=法務"])
        rc, out = self.run_main(argv)
        self.assertEqual(rc, 1, out)

    def test_posts_per_member_default_is_used(self) -> None:
        argv = self.forum(["a=critic", "b=pm"], ["critic=批判役", "pm=進行"], TOPIC_OK, "--posts-per-member", "3")
        rc, out = self.run_main(argv)
        self.assertEqual(rc, 1, out)

    def test_boundary_four_stops_five_passes(self) -> None:
        rc, _ = self.run_main(self.forum(["a=critic:posts=4", "b=pm"], ["critic=批判役", "pm=進行"]))
        self.assertEqual(rc, 1)
        rc, out = self.run_main(self.forum(["a=critic:posts=5", "b=pm"], ["critic=批判役", "pm=進行"]))
        self.assertEqual(rc, 0, out)

    def test_heavy_role_on_codex_is_stopped(self) -> None:
        argv = self.forum(["w3F:p2=critic:posts=5", "w3F:p3=pm"], ["critic=批判役", "pm=進行"])
        rc, out = self.run_main(argv, {"w3F:p2": "codex", "w3F:p3": "cursor"})
        self.assertEqual(rc, 1, out)
        self.assertIn("codex", out)
        rc, out = self.run_main(argv + ["--allow", "critic:posts=利用者の指示（観点が欠かせない）"], {"w3F:p2": "codex", "w3F:p3": "cursor"})
        self.assertEqual(rc, 0, out)

    def test_light_role_on_codex_is_stopped_too(self) -> None:
        # 用途を絵とデザインの校正に限った（利用者の判断 2026-12-25）。軽い役でも協議には入れない
        argv = self.forum(["w3F:p2=user", "w3F:p3=pm"], ["user=使い手役", "pm=進行"])
        rc, out = self.run_main(argv, {"w3F:p2": "codex", "w3F:p3": "cursor"})
        self.assertEqual(rc, 1, out)
        self.assertIn("協議には入れない", out)
        self.assertEqual(self.run_main(argv, {"w3F:p2": "claude", "w3F:p3": "cursor"})[0], 0)

    def test_empty_agent_and_label_lookup(self) -> None:
        argv = self.forum(["w3F:p2=critic:posts=8", "w3F:p3=pm"], ["critic=批判役", "pm=進行"])
        rc, out = self.run_main(argv, {"w3F:p2": "", "w3F:p3": "cursor"})
        self.assertEqual(rc, 0, out)
        self.assertIn("確かめられなかった", out)
        argv = self.forum(["pane-38=critic:posts=8", "pane-39=pm"], ["critic=批判役", "pm=進行"])
        rc, out = self.run_main(argv, {"pane-38": "codex", "pane-39": "cursor"})
        self.assertEqual(rc, 1, out)

    def test_no_herdr(self) -> None:
        def must_not_call() -> dict[str, str]:
            raise AssertionError("herdr を呼んだ")

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = fp.main(self.forum(["a=critic:posts=8", "b=pm"], ["critic=批判役", "pm=進行"]) + ["--no-herdr"], must_not_call)
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertIn("--no-herdr", buf.getvalue())

    def test_ops_with_verification_environment_is_not_factcheck(self) -> None:
        rc, out = self.run_main(self.forum(["a=ops:posts=8", "b=pm"], ["ops=検証環境と本番の運用の担当", "pm=進行"], topic_with("- Web：許可しない\n")))
        self.assertEqual(rc, 0, out)

    def test_agent_lookup_failure_is_a_note(self) -> None:
        def broken() -> dict[str, str]:
            raise RuntimeError("herdr が無い")

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = fp.main(self.forum(["a=critic:posts=8", "b=pm"], ["critic=批判役", "pm=進行"]), broken)
        self.assertEqual(rc, 0)
        self.assertIn("確かめられなかった", buf.getvalue())


class RoleWordsTest(Base):
    def assert_stopped(self, name: str, role: str) -> None:
        rc, out = self.run_main(self.forum([f"a={name}:posts=3", "b=other"], [f"{name}={role}", "other=進行"], TOPIC_WEB_FOR_FACTCHECK.replace("factcheck", name)))
        self.assertEqual(rc, 1, f"{name}={role}: {out}")

    def assert_passed(self, name: str, role: str) -> None:
        rc, out = self.run_main(self.forum([f"a={name}:posts=3", "b=other"], [f"{name}={role}", "other=進行"]))
        self.assertEqual(rc, 0, f"{name}={role}: {out}")

    def test_variants_are_detected(self) -> None:
        for name, role in [
            ("fact-check", "事実確認の担当"),
            ("verifier", "事実確認役。主張を一次資料で確かめる"),
            ("redteam", "反論役。案の穴を突く"),
            ("advocate", "悪魔の代弁者"),
            ("rev", "レビュー役"),
            ("kensho", "検証役"),
            ("fc", "全員の主張を、リポジトリ・herdr のスクリプト・Issue で照合する役"),
            ("kai", "案を疑ってかかる役。費用を突く"),
            ("second", "批判役として設計者の主張を検める"),
        ]:
            self.assert_stopped(name, role)

    def test_sole_party_is_declared(self) -> None:
        argv = self.forum(["a=legal:posts=3", "b=pm"], ["legal=法務の専門家", "pm=進行"])
        rc, out = self.run_main(argv)
        self.assertEqual(rc, 0, out)
        self.assertIn("唯一の当事者でないか", out)
        rc, out = self.run_main(argv + ["--sole", "legal"])
        self.assertEqual(rc, 1, out)

    def test_other_role_mentions_are_not_detected(self) -> None:
        self.assert_passed("critical-path", "工程の担当")
        self.assert_passed("improver", "懐疑役の指摘に答えて改良案を出す")
        self.assert_passed("pm", "reviewer の指摘をまとめる進行")
        self.assert_passed("pm2", "賛成と反対の論点を整理する進行役")
        self.assert_passed("dev", "コードを書いてレビューを受ける実装役")
        self.assert_passed("system", "勤怠システムの実装とプライバシーの担当。照合役の指摘には短く答える。法令の結論を1人で受け持たない")

    def test_short_post_member_gets_a_note(self) -> None:
        rc, out = self.run_main(self.forum(["a=system:posts=3", "b=pm"], ["system=実装の担当", "pm=進行"]))
        self.assertEqual(rc, 0)
        self.assertIn("答えて終われる役", out)
        self.assertIn("照らしていない規則", out)


class PermitTest(Base):
    def run_fc(self, permit: str, *extra: str) -> tuple[int, str]:
        return self.run_main(self.forum(["a=factcheck:posts=8", "b=pm"], ["factcheck=照合役", "pm=進行"], topic_with(permit), *extra))

    def test_template_web_permission_passes(self) -> None:
        rc, out = self.run_main(self.forum(
            ["a=factcheck:posts=8", "b=roumu:posts=8"], ["factcheck=照合役。e-Gov で照合", "roumu=労務の専門家"], TOPIC_WEB_FOR_FACTCHECK))
        self.assertEqual(rc, 0, out)

    def test_negated_permissions_are_not_counted(self) -> None:
        for permit in [
            "- Web での確認：許可なし。factcheck は議題の本文だけで照合する\n",
            "- Web：factcheck も不許可\n",
            "- /tmp/old/RESULT.md は古いので読まない\n",
            "- 読んでよい資料：なし（facts.md は今回は作っていない）\n",
            "- 読んでよい資料：\n  - /tmp/old/RESULT.md は読まない\n",
            "- Web での確認：factcheck には許可していない\n",
            "- Web での確認：factcheck には許可しません\n",
            "- Web での確認：factcheck には許可を出していない\n",
            "- 読んでよい資料：今回は無い（/tmp/x/facts.md は古い）\n",
        ]:
            rc, out = self.run_fc(permit)
            self.assertEqual(rc, 1, f"{permit!r}: {out}")

    def test_everyone_web_permission_passes(self) -> None:
        rc, out = self.run_fc("- Web での確認：参加者全員に許可（人間の指示）\n")
        self.assertEqual(rc, 0, out)

    def test_short_name_must_match_as_word(self) -> None:
        rc, out = self.run_main(self.forum(["x=fc:posts=8", "y=pm"], ["fc=照合役", "pm=進行"], topic_with("- Web での確認：pfc2 だけ許可\n")))
        self.assertEqual(rc, 1, out)

    def test_missing_material_path_is_a_note(self) -> None:
        rc, out = self.run_fc(f"- 読んでよい資料（読むだけ）：\n  - {self.dir}/none.md\n")
        self.assertEqual(rc, 0, out)
        self.assertIn("見つからない", out)

    def test_relative_paths_are_not_cut(self) -> None:
        rc, out = self.run_fc("- 読んでよい資料（読むだけ）：\n  - /home 配下（とくに docs/EVOLUTION.md、origin/master:<パス> で読む）\n")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("/EVOLUTION.md が見つからない", out)
        self.assertNotIn("/master", out)

    def test_allow_materials_only(self) -> None:
        rc, out = self.run_fc("- Web：許可しない。\n", "--allow", "factcheck:materials=架空の議題。根拠不足の検出に限る")
        self.assertEqual(rc, 0, out)
        self.assertIn("注意", out)

    def test_heading_with_suffix_and_duplicate(self) -> None:
        text = "# 議題\n\n" + PROMISE + "## 許可の欄（この議題）\n- 読んでよい資料：\n  - facts.md\n\n## 許可の欄\n- Web：許可しない\n"
        rc, out = self.run_main(self.forum(["a=factcheck:posts=8", "b=pm"], ["factcheck=照合役", "pm=進行"], text))
        self.assertEqual(rc, 0, out)
        self.assertIn("2つ以上", out)

    def test_template_how_to_heading_is_not_the_permit(self) -> None:
        text = "# 議題\n\n" + PROMISE + "## 許可の欄の書き方\n- 読んでよい資料：\n  - facts.md\n"
        rc, out = self.run_main(self.forum(["a=x", "b=y"], ["x=1", "y=2"], text))
        self.assertEqual(rc, 1)
        self.assertIn("## 許可の欄", out)


class InputTest(Base):
    def test_member_count_and_role_mismatch(self) -> None:
        rc, out = self.run_main(self.forum(["a=x", "b=y", "c=z", "d=w", "e=v"], ["x=1", "y=2", "z=3", "w=4", "q=5"]))
        self.assertEqual(rc, 1)
        self.assertNotIn("人以上", out)  # 5 人は人数では断らない（上限なし）
        self.assertIn("v（e）に --role が無い", out)
        self.assertIn("--role q", out)
        rc, out = self.run_main(self.forum(["a=x"], ["x=1"]))
        self.assertEqual(rc, 1)
        self.assertIn("今は 1 人", out)

    def test_seven_members_pass(self) -> None:
        names = ["a", "b", "c", "d", "e", "f", "g"]
        members = [f"p{i}={n}" for i, n in enumerate(names)]
        roles = [f"{n}=役{i}" for i, n in enumerate(names)]
        rc, out = self.run_main(self.forum(members, roles))
        self.assertNotIn("人以上", out)
        self.assertNotIn("--role が無い", out)

    def test_forms_turn_forum_rejects(self) -> None:
        rc, out = self.run_main(self.forum(["a=x", "a=y"], ["x=1", "y=2"]))
        self.assertEqual(rc, 1)
        self.assertIn("同じペイン", out)
        rc, out = self.run_main(self.forum(["a=X", "b=y"], ["X=1", "y=2"]))
        self.assertEqual(rc, 1)
        self.assertIn("英小文字", out)
        for bad in ["a=x:posts=0", "a=x:post=3", "a=x:posts=many", "nopane"]:
            rc, _ = self.run_main(self.forum([bad, "b=y"], ["x=1", "y=2"]))
            self.assertEqual(rc, 2, bad)

    def test_duplicate_role_is_input_error(self) -> None:
        rc, _ = self.run_main(self.forum(["a=x", "b=y"], ["x=批判役", "x=進行", "y=2"]))
        self.assertEqual(rc, 2)

    def test_topic_text_and_abbreviation(self) -> None:
        rc, out = self.run_main(["--member", "a=x", "--member", "b=y", "--role", "x=1", "--role", "y=2",
                                 "--topic", "# 議題\n" + PROMISE + "## 許可の欄\n- Web：許可しない\n"])
        self.assertEqual(rc, 0, out)
        path = self.topic(TOPIC_OK)
        rc, _ = self.run_main(["--member", "a=x", "--member", "b=y", "--role", "x=1", "--role", "y=2", "--top", path])
        self.assertEqual(rc, 2)

    def test_unreadable_topic_is_input_error(self) -> None:
        p = self.dir / "utf16.md"
        p.write_bytes(b"\xff\xfe" + "議題".encode("utf-16-le"))
        rc, out = self.run_main(["--member", "a=x", "--member", "b=y", "--role", "x=1", "--role", "y=2", "--topic-file", str(p)])
        self.assertEqual(rc, 2, out)
        rc, _ = self.run_main(["--member", "a=x", "--member", "b=y", "--role", "x=1", "--role", "y=2", "--topic-file", str(self.dir / "none.md")])
        self.assertEqual(rc, 2)
        rc, _ = self.run_main(["--member", "a=x", "--member", "b=y", "--role", "x=1", "--role", "y=2"])
        self.assertEqual(rc, 2)

    def test_allow_and_sole_inputs(self) -> None:
        base = self.forum(["a=critic:posts=3", "b=pm"], ["critic=批判役", "pm=進行"])
        for extra in [["--allow", "critic="], ["--allow", "critc=理由"], ["--allow", "critic:other=理由"], ["--sole", "nobody"]]:
            rc, _ = self.run_main(base + extra)
            self.assertEqual(rc, 2, extra)

    def test_argparse_errors_and_help_are_input_errors(self) -> None:
        rc, _ = self.run_main(["--member", "a=x", "--topic-file"])
        self.assertEqual(rc, 2)
        rc, _ = self.run_main(["--member", "a=x", "--member", "b=y", "--role", "x=1", "--role", "y=2",
                               "--topic-file", self.topic(TOPIC_OK), "--posts-per-member", "0"])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
