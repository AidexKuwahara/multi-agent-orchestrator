#!/usr/bin/env python3
"""roles2/ の定義、カタログと docs/role-index.md の索引を照合する。"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import compose_team as ct  # noqa: E402


class PerspectiveCatalogTest(unittest.TestCase):
    def test_catalog_and_index_text_index_match_role_files(self) -> None:
        actual = {p.stem for p in (ROOT / "roles2").glob("*.md")}
        essential = {
            "ordinary_person", "homemaker", "elementary_student",
            "middle_school_student", "high_school_student", "university_student",
            "municipal_employee", "politician", "mayor", "governor",
            "prime_minister", "kogal", "gang_member", "dog", "cat", "monkey",
        }
        self.assertTrue(essential <= actual)
        catalog = (ROOT / "docs" / "perspective-role-catalog.md").read_text(encoding="utf-8")
        ids = re.findall(
            r"\[\x60([a-z][a-z0-9_]*)\x60\]\(\.\./roles2/\1\.md\)", catalog
        )
        self.assertEqual(set(ids), actual)
        self.assertEqual(len(ids), len(actual))
        index_text = (ROOT / "docs" / "role-index.md").read_text(encoding="utf-8")
        section = index_text.split("## 6. 視点Roleインデックス（roles2/）", 1)[1]
        index_ids = re.findall(r"— \x60([a-z][a-z0-9_]*)\x60", section)
        self.assertEqual(set(index_ids), actual)
        self.assertEqual(len(index_ids), len(actual))
        jobs = index_text.split("## 6. 視点Roleインデックス（roles2/）", 1)[0]
        job_ids = re.findall(r"— \x60([a-z][a-z0-9_]*)\x60", jobs)
        self.assertEqual(sorted(job_ids), sorted(p.stem for p in (ROOT / "roles").glob("*.md")))
        existing = {p.stem for p in (ROOT / "roles").glob("*.md")}
        self.assertFalse(actual & existing)
        for role_id in sorted(actual):
            with self.subTest(role=role_id):
                path = ct.resolve_role_path(ROOT, role_id)
                meta, text = ct.split_front_matter(path)
                self.assertEqual(meta["kind"], "persona")
                self.assertEqual(meta["id"], role_id)
                self.assertIn("この役に聞くとよい問い", text)
                self.assertIn("模擬", text)
                for key in ("stance", "priorities", "speech_style", "scenario_focus"):
                    self.assertIn(key, meta["params"])
                    self.assertNotIn("default", meta["params"][key])


if __name__ == "__main__":
    unittest.main()
