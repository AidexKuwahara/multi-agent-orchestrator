#!/usr/bin/env python3
"""専門職カタログの参照と、代表的な勤怠チームの組み立てを検証する。"""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import compose_team as ct  # noqa: E402


class SpecialistCatalogTest(unittest.TestCase):
    def test_catalog_links_and_required_specialist_sections(self) -> None:
        catalog = (ROOT / "docs" / "specialist-role-catalog.md").read_text(
            encoding="utf-8"
        )
        ids = re.findall(
            r"\[\x60([a-z][a-z0-9_]*)\x60\]\(\.\./roles/\1\.md\)", catalog
        )
        self.assertGreaterEqual(len(ids), 100)
        self.assertEqual(len(ids), len(set(ids)))
        labor_count = 0
        for role_id in ids:
            with self.subTest(role=role_id):
                metadata, text = ct.split_front_matter(
                    ROOT / "roles" / f"{role_id}.md"
                )
                self.assertEqual(metadata["id"], role_id)
                self.assertEqual(metadata["kind"], "function")
                for field in (
                    "expertise", "perspective", "unknowns", "authority",
                    "constraints", "outputs", "evaluation", "reporting",
                ):
                    self.assertTrue(metadata[field], field)
                self.assertIn("典型的な失敗と点検", text)
                self.assertIn("優先する確認資料", text)
                if "## 7. 勤怠管理ソフトへの落とし込み" in text:
                    labor_count += 1
                    self.assertIn("優先する境界・例外ケース", text)
                    self.assertIn("jurisdiction", metadata["params"])
                    self.assertIn("workforce_scope", metadata["params"])
                    self.assertIn("資格者", text)
        self.assertGreaterEqual(labor_count, 20)

    def test_labor_team_composition(self) -> None:
        def version(path: str) -> str:
            return ct.split_front_matter(ROOT / path)[0]["version"]

        role_ids = [
            "orchestrator", "legal_research", "variable_working_time",
            "labor_product_spec", "labor_qa",
        ]
        team = {
            "id": "labor-demo",
            "version": "0.1.0",
            "title": "仮想の勤怠要件検討",
            "scenario": {
                "id": "ai-adoption-support",
                "version": version("scenarios/ai-adoption-support/context.md"),
            },
            "runtime": {
                "id": "herdr",
                "version": version("runtimes/herdr.md"),
            },
            "policies": [
                {"id": "common", "version": version("policies/common.md")}
            ],
            "members": [
                {
                    "member_id": role_id,
                    "role": role_id,
                    "role_version": version(f"roles/{role_id}.md"),
                    "params": (
                        {} if role_id == "orchestrator" else {
                            "target_scope": "仮想事業場の勤怠要件",
                            "jurisdiction": "日本",
                        }
                    ),
                }
                for role_id in role_ids
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            team_path = Path(tmp) / "team.yaml"
            # JSON is also valid YAML; no extra serializer dependency.
            team_path.write_text(
                json.dumps(team, ensure_ascii=False), encoding="utf-8"
            )
            out = Path(tmp) / "out"
            result = ct.compose_team(
                team_path=team_path,
                out_dir=out,
                root=ROOT,
                panes={role: f"pane-{i}" for i, role in enumerate(role_ids)},
            )
            self.assertEqual(len(result["briefs"]), len(role_ids))
            for role in role_ids[1:]:
                brief = (out / "briefs" / f"{role}.md").read_text(
                    encoding="utf-8"
                )
                self.assertIn(f"Role ID: {role}", brief)
                self.assertIn("仮想事業場の勤怠要件", brief)
                self.assertIn("資格者", brief)


if __name__ == "__main__":
    unittest.main()
