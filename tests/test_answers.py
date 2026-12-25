#!/usr/bin/env python3
"""tools/answers.py（回答ファイルの、まだ読んでいない節）のテスト。"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import answers  # noqa: E402


class AnswersTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "ans"
        self.dir.mkdir()
        self.state = Path(tmp.name) / "local" / "read.json"
        self.a = self.dir / "a.md"
        self.a.write_text("# 1回目\n直った\n# 2回目\nまだ\n", encoding="utf-8")

    def run_it(self, *args: str, target: Path | None = None) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = answers.main([str(target or self.dir), "--state", str(self.state), *args])
        return code, out.getvalue()

    def add(self, text: str) -> None:
        with self.a.open("a", encoding="utf-8") as f:
            f.write(text)

    def test_shows_once_then_only_new_section(self) -> None:
        code, out = self.run_it()
        self.assertEqual(code, 0)
        self.assertIn("直った", out)
        self.assertEqual(self.run_it(), (2, "新しい節は無い\n"))
        self.add("# 3回目\n全部よい\n")
        code, out = self.run_it()
        self.assertEqual(code, 0)
        self.assertIn("新しい｜3回目", out)
        self.assertNotIn("直った", out)

    def test_appended_text_is_shown_as_rest(self) -> None:
        self.run_it()
        self.add("追記：直った後も同じ\n")
        _, out = self.run_it()
        self.assertIn("続き｜2回目", out)
        self.assertIn("追記", out)
        self.assertNotIn("\nまだ\n", out)

    def test_rewritten_section_is_shown_whole(self) -> None:
        self.run_it()
        self.a.write_text("# 1回目\n訂正：まだ\n# 2回目\nまだ\n", encoding="utf-8")
        _, out = self.run_it()
        self.assertIn("書き換わった｜1回目", out)
        self.assertIn("訂正", out)
        self.assertNotIn("2回目", out)

    def test_shortened_section_is_noticed(self) -> None:
        self.run_it()
        self.a.write_text("# 1回目\n直\n# 2回目\nまだ\n", encoding="utf-8")
        self.assertIn("書き換わった｜1回目", self.run_it()[1])

    def test_peek_and_list_do_not_mark(self) -> None:
        for option in ("--peek", "--list"):
            self.assertEqual(self.run_it(option)[0], 0)
        self.assertFalse(self.state.exists())
        self.assertEqual(self.run_it()[0], 0)

    def test_long_section_continues_without_loss(self) -> None:
        self.a.write_text("# 長い\n" + "".join(f"行{i:03d}\n" for i in range(100)), encoding="utf-8")
        shown = ""
        for _ in range(20):
            code, out = self.run_it("--max-chars", "97")
            if code == 2:
                break
            shown += "".join(x for x in out.splitlines() if not x.startswith(("=====", "…")))
        for i in range(100):
            self.assertIn(f"行{i:03d}", shown)

    def test_total_limit_holds_the_rest_unread(self) -> None:
        # 1回の出力が大きすぎると途中で切られ、見ていない節にも印が付いた
        self.a.unlink()
        for i in range(5):
            (self.dir / f"f{i}.md").write_text(f"# 節\n{'あ' * 80}印{i}\n", encoding="utf-8")
        _, out = self.run_it("--max-chars", "170")
        self.assertIn("まだ出していない節が", out)
        shown = out
        for _ in range(6):
            shown += self.run_it("--max-chars", "170")[1]
        for i in range(5):
            self.assertIn(f"印{i}", shown)

    def test_heading_without_hit_tells_other_unread(self) -> None:
        code, out = self.run_it("--heading", "9回目")
        self.assertEqual(code, 2)
        self.assertIn("まだ読んでいない節が 2 ある", out)

    def test_bom_and_inline_backticks_do_not_hide_headings(self) -> None:
        self.a.write_text("\ufeff# 1回目\n```x``` を見た\n# 2回目\nよい\n", encoding="utf-8")
        _, out = self.run_it()
        self.assertIn("新しい｜1回目", out)
        self.assertIn("新しい｜2回目", out)

    def test_heading_filter_leaves_others_unread(self) -> None:
        _, out = self.run_it("--heading", "2回目")
        self.assertNotIn("直った", out)
        self.assertIn("直った", self.run_it()[1])

    def test_mark_all_hides_old_ones(self) -> None:
        self.assertEqual(self.run_it("--mark-all")[0], 0)
        self.assertEqual(self.run_it()[0], 2)

    def test_same_heading_twice_and_code_fence(self) -> None:
        self.a.write_text("# 結果\nA\n```sh\n# 注釈\n```\n# 結果\nB\n", encoding="utf-8")
        found = answers.sections(self.a.read_text(encoding="utf-8"))
        self.assertEqual([t for _, t, _ in found], ["結果", "結果"])
        self.assertNotEqual(found[0][0], found[1][0])
        self.assertIn("# 注釈", found[0][2])

    def test_state_keeps_no_text(self) -> None:
        self.run_it()
        text = self.state.read_text(encoding="utf-8")
        self.assertNotIn("直った", text)
        self.assertNotIn("1回目", text)

    def test_input_errors(self) -> None:
        self.assertEqual(self.run_it(target=self.dir / "nai.md")[0], 1)
        self.assertEqual(self.run_it("--max-chars", "0")[0], 1)
        self.state.parent.mkdir()
        self.state.write_text('{"x": 1}', encoding="utf-8")
        self.assertEqual(self.run_it()[0], 1)

    def test_answer_files_are_not_changed(self) -> None:
        before = self.a.read_bytes()
        self.run_it()
        self.assertEqual(self.a.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
