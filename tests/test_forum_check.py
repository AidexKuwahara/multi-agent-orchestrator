#!/usr/bin/env python3
"""forum_check.py の unittest。fixture は x30 の試行 f01・f02 の実例を縮めたもの。"""

from __future__ import annotations

import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "forum_check"
sys.path.insert(0, str(ROOT / "tools"))

import forum_check as fc  # noqa: E402

F01_ROWS = """\
| #15 | 結論への影響なし（#13 で sales が答え済み） | #4 #13 |
| #12 | 保留（sales は close 済み。次回に持ち越す） | #12 #14 |
| #13 | 追加確認済み | transcript.md |
"""

F02_ROWS = """\
| #15 | 結論への影響なし | #5 |
| #8 | 保留 | #8 |
| #10 | 追加確認済み（経理の規程で確認） | #2、forum.log |
| critic/w004/block=3/open-late | 結論への影響なし（同じ内容は #2 にある） | #2 outbox/critic/w004.md |
"""


def draft_with(rows: str) -> str:
    return (
        "# 結論の草案\n\n議題: x\n\n## 結論\n\n- 何かを決めた（#3）\n\n"
        "## 終了後の点検\n\n| 対象 | 処置 | 根拠 |\n| --- | --- | --- |\n" + rows
    )


class ForumCheckTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def copy(self, name: str, draft: str | None = None) -> Path:
        d = Path(self.tmp.name) / name
        shutil.copytree(FIX / name, d)
        if draft is not None:
            (d / "draft.md").write_text(draft, encoding="utf-8")
        return d

    def run_main(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = fc.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    # 対象の取り出し
    def test_targets_f01(self) -> None:
        d = FIX / "f01"
        t = fc.targets_from_result((d / "RESULT.md").read_text(encoding="utf-8"))
        fc.targets_from_log((d / "forum.log").read_text(encoding="utf-8"), t)
        self.assertEqual(set(t), {"#15", "#12", "#13"})
        self.assertIn("宛先 pm に届かなかった answer", t["#13"].reasons)

    def test_targets_f02_rejection(self) -> None:
        d = FIX / "f02"
        t = fc.targets_from_result((d / "RESULT.md").read_text(encoding="utf-8"))
        self.assertIn("critic/w004/block=3/open-late", t)
        fc.targets_from_log((d / "forum.log").read_text(encoding="utf-8"), t)
        self.assertEqual(set(t), {"#15", "#8", "#10", "critic/w004/block=3/open-late"})

    # 回帰（#10 の回帰の入力）
    def test_template_draft_fails(self) -> None:
        code, out, _ = self.run_main(str(self.copy("f01")))
        self.assertEqual(code, 1)
        self.assertIn("雛形のまま", out)
        self.assertIn("#15", out)

    def test_template_with_full_table_still_fails(self) -> None:
        d = self.copy("f01", draft_with(F01_ROWS) + "\n（空欄：進行役が書く。根拠は…）\n")
        code, out, _ = self.run_main(str(d))
        self.assertEqual(code, 1)
        self.assertIn("雛形のまま", out)

    def test_headings_only_draft_is_template(self) -> None:
        self.assertTrue(fc.is_template("# 結論の草案\n\n議題: x\n\n## 結論\n\n"))
        self.assertFalse(fc.is_template("# 結論の草案\n\n議題: x\n\n- 決めた\n"))

    def test_f01_missing_15_fails(self) -> None:
        rows = "\n".join(r for r in F01_ROWS.splitlines() if not r.startswith("| #15 ")) + "\n"
        code, out, _ = self.run_main(str(self.copy("f01", draft_with(rows))))
        self.assertEqual(code, 1)
        self.assertIn("#15（本人に届かなかった名指しの反論）: 点検表に無い", out)
        self.assertNotIn("雛形", out)

    def test_f02_missing_rejection_fails(self) -> None:
        rows = "\n".join(r for r in F02_ROWS.splitlines() if "critic/w004" not in r) + "\n"
        code, out, _ = self.run_main(str(self.copy("f02", draft_with(rows))))
        self.assertEqual(code, 1)
        self.assertIn("critic/w004/block=3/open-late", out)

    def test_f01_complete_passes(self) -> None:
        code, out, _ = self.run_main(str(self.copy("f01", draft_with(F01_ROWS))))
        self.assertEqual(code, 0, out)
        self.assertIn("点検済み", out)

    def test_f02_complete_passes(self) -> None:
        code, out, _ = self.run_main(str(self.copy("f02", draft_with(F02_ROWS))))
        self.assertEqual(code, 0, out)

    def test_missing_action_or_basis_fails(self) -> None:
        rows = F01_ROWS.replace("| 追加確認済み | transcript.md |", "| 確認した | transcript.md |")
        rows = rows.replace("| #12 #14 |", "| 後で |")
        code, out, _ = self.run_main(str(self.copy("f01", draft_with(rows))))
        self.assertEqual(code, 1)
        self.assertIn("#13（", out)
        self.assertIn("処置が無い", out)
        self.assertIn("#12（", out)
        self.assertIn("根拠の参照が無い", out)

    def test_rejection_id_spacing_and_backticks(self) -> None:
        rows = F02_ROWS.replace("| critic/w004/block=3/open-late |", "| `critic / w004 / block=3 / open-late` |")
        code, out, _ = self.run_main(str(self.copy("f02", draft_with(rows))))
        self.assertEqual(code, 0, out)

    def test_table_outside_section_is_ignored(self) -> None:
        draft = draft_with("").replace("## 終了後の点検", "## 別の表") + F01_ROWS
        code, out, _ = self.run_main(str(self.copy("f01", draft)))
        self.assertEqual(code, 1)
        self.assertIn("点検表に無い", out)

    def test_custom_draft_path(self) -> None:
        d = self.copy("f01")
        p = Path(self.tmp.name) / "my_draft.md"
        p.write_text(draft_with(F01_ROWS), encoding="utf-8")
        code, _, _ = self.run_main(str(d), "--draft", str(p))
        self.assertEqual(code, 0)

    # 入力エラー
    def test_missing_run_dir(self) -> None:
        code, _, err = self.run_main(str(Path(self.tmp.name) / "nope"))
        self.assertEqual(code, 2)
        self.assertIn("入力エラー", err)

    def test_missing_draft(self) -> None:
        d = self.copy("f01")
        (d / "draft.md").unlink()
        self.assertEqual(self.run_main(str(d))[0], 2)

    def test_missing_heading_is_input_error(self) -> None:
        d = self.copy("f01")
        text = (d / "RESULT.md").read_text(encoding="utf-8").replace("## 未回答の質問", "## 質問")
        (d / "RESULT.md").write_text(text, encoding="utf-8")
        self.assertEqual(self.run_main(str(d))[0], 2)

    def test_unreadable_list_line_is_input_error(self) -> None:
        d = self.copy("f02")
        text = (d / "RESULT.md").read_text(encoding="utf-8").replace(
            "- critic w004 の 3 通目", "- critic の 3 通目"
        )
        (d / "RESULT.md").write_text(text, encoding="utf-8")
        self.assertEqual(self.run_main(str(d))[0], 2)

    def test_no_forum_log_is_input_error(self) -> None:
        d = self.copy("f01", draft_with(F01_ROWS))
        (d / "forum.log").unlink()
        code, _, err = self.run_main(str(d))
        self.assertEqual(code, 2)
        self.assertIn("forum.log がありません", err)



class ActionWordingTest(unittest.TestCase):
    def test_negated_or_extended_action_is_rejected(self):
        for bad in ("追加確認済みではない", "保留中", "結論への影響なしではない"):
            self.assertFalse(fc.action_ok(bad), bad)

    def test_action_with_reason_is_accepted(self):
        for ok in ("保留", "保留（利用者の判断待ち）", "追加確認済み: #4 で答え済み", "結論への影響なし 理由は #13"):
            self.assertTrue(fc.action_ok(ok), ok)


class ForumCheckResultJsonTest(ForumCheckTest):
    """result.json（herdr-turns/forum-result version 1）を読む経路。"""

    def write_json(self, d: Path, **overrides) -> None:
        import json

        data = {
            "format": "herdr-turns/forum-result",
            "version": 1,
            "unseen_rebuttals": [{"seq": 12, "sender": "a", "to": "b"}],
            "unanswered": [{"seq": 15, "sender": "a", "to": "b", "cannot_answer": None}],
            "rejections": [{"member": "critic", "wake": "w004", "block": 3, "code": "open-late"}],
        }
        data.update(overrides)
        (d / "result.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def test_targets_come_from_result_json(self) -> None:
        d = self.copy("f01", draft_with("| #12 | 保留 | #12 |\n| #15 | 保留 | #15 |\n"))
        self.write_json(d)
        code, out, _err = self.run_main(str(d))
        self.assertEqual(code, 1)
        self.assertIn("critic/w004/block=3/open-late", out)
        self.assertIn("result.json", out)

    def test_result_json_complete_passes(self) -> None:
        rows = "| #12 | 保留 | #12 |\n| #15 | 保留 | #15 |\n| critic/w004/block=3/open-late | 結論への影響なし | #2 |\n"
        d = self.copy("f01", draft_with(rows + F01_ROWS))
        self.write_json(d)
        code, out, _err = self.run_main(str(d))
        self.assertEqual(code, 0, out)

    def test_unknown_json_version_stops(self) -> None:
        d = self.copy("f01", draft_with(F01_ROWS))
        self.write_json(d, version=2)
        code, _out, err = self.run_main(str(d))
        self.assertEqual(code, 2)
        self.assertIn("版", err)

    def test_wrong_format_or_shape_stops(self) -> None:
        for overrides in ({"format": "other"}, {"unanswered": [{"no_seq": 1}]}, {"rejections": None}):
            with self.subTest(overrides=overrides):
                d = self.copy("f01", draft_with(F01_ROWS))
                self.write_json(d, **overrides)
                code, _out, _err = self.run_main(str(d))
                self.assertEqual(code, 2)
                import shutil as _sh
                _sh.rmtree(d)

    def test_versioned_result_md_without_json_stops(self) -> None:
        d = self.copy("f01", draft_with(F01_ROWS))
        text = (d / "RESULT.md").read_text(encoding="utf-8")
        (d / "RESULT.md").write_text("<!-- herdr-turns/forum-result version=1 -->\n" + text, encoding="utf-8")
        code, _out, err = self.run_main(str(d))
        self.assertEqual(code, 2)
        self.assertIn("result.json", err)

    def test_unknown_result_md_version_stops(self) -> None:
        d = self.copy("f01", draft_with(F01_ROWS))
        text = (d / "RESULT.md").read_text(encoding="utf-8")
        (d / "RESULT.md").write_text("<!-- herdr-turns/forum-result version=9 -->\n" + text, encoding="utf-8")
        self.write_json(d)
        code, _out, _err = self.run_main(str(d))
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
