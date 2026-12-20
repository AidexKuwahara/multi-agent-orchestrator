#!/usr/bin/env python3
"""roles/ と文書（policies・runtimes・playbooks・scenarios）の front matter を schemas/ で検証する。

jsonschema（MIT ライセンス）が入っていない環境では、スキーマ検証のテストを skip する。
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import compose_team as ct  # noqa: E402

try:
    import jsonschema
except ImportError:  # pragma: no cover - 環境による
    jsonschema = None

DOCUMENT_DIRS = ("policies", "runtimes", "playbooks", "scenarios")


def _validator(name: str):
    schema = json.loads((ROOT / "schemas" / name).read_text(encoding="utf-8"))
    return jsonschema.Draft202012Validator(schema)


@unittest.skipIf(jsonschema is None, "jsonschema が無い")
class FrontMatterSchemaTest(unittest.TestCase):
    def test_roles_match_role_schema(self) -> None:
        validator = _validator("role.schema.json")
        paths = sorted((ROOT / "roles").glob("*.md"))
        self.assertTrue(any(p.stem == "factcheck" for p in paths))
        for path in paths:
            with self.subTest(role=path.name):
                meta, _ = ct.split_front_matter(path)
                errors = [e.message for e in validator.iter_errors(meta)]
                self.assertEqual(errors, [])
                self.assertEqual(meta["id"], path.stem)

    def test_documents_match_document_schema(self) -> None:
        validator = _validator("document.schema.json")
        paths = [p for d in DOCUMENT_DIRS for p in sorted((ROOT / d).rglob("*.md"))]
        self.assertTrue(paths)
        for path in paths:
            with self.subTest(document=str(path.relative_to(ROOT))):
                meta, _ = ct.split_front_matter(path)
                errors = [e.message for e in validator.iter_errors(meta)]
                self.assertEqual(errors, [])

    def test_role_schema_rejects_unknown_key_and_bad_kind(self) -> None:
        # 検証が素通りしていないことを確かめる
        validator = _validator("role.schema.json")
        meta, _ = ct.split_front_matter(ROOT / "roles" / "factcheck.md")
        self.assertTrue(list(validator.iter_errors({**meta, "tone": "x"})))
        self.assertTrue(list(validator.iter_errors({**meta, "kind": "agent"})))


class FactcheckComposeTest(unittest.TestCase):
    def test_factcheck_role_composes_into_a_team(self) -> None:
        # 標準の編成には入れていないので、一時的な team で組み立てられることを確かめる
        meta, _ = ct.split_front_matter(ROOT / "roles" / "factcheck.md")
        orch_meta, _ = ct.split_front_matter(ROOT / "roles" / "orchestrator.md")
        herdr_meta, _ = ct.split_front_matter(ROOT / "runtimes" / "herdr.md")
        common_meta, _ = ct.split_front_matter(ROOT / "policies" / "common.md")
        scenario_meta, _ = ct.split_front_matter(
            ROOT / "scenarios" / "ai-adoption-support" / "context.md"
        )
        team_text = (
            "id: factcheck-demo\nversion: 0.1.0\ntitle: demo\n"
            f"scenario:\n  id: ai-adoption-support\n  version: {scenario_meta['version']}\n"
            f"runtime:\n  id: herdr\n  version: {herdr_meta['version']}\n"
            f"policies:\n  - id: common\n    version: {common_meta['version']}\n"
            "members:\n"
            f"  - member_id: orchestrator\n    role: orchestrator\n    role_version: {orch_meta['version']}\n"
            "    params: {}\n"
            f"  - member_id: factcheck\n    role: factcheck\n    role_version: {meta['version']}\n"
            "    params: {}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            team_path = Path(tmp) / "team.yaml"
            team_path.write_text(team_text, encoding="utf-8")
            result = ct.compose_team(
                team_path=team_path,
                out_dir=Path(tmp) / "out",
                root=ROOT,
                panes={"orchestrator": "pane-1", "factcheck": "pane-2"},
            )
            self.assertEqual(len(result["briefs"]), 2)
            brief = (Path(tmp) / "out" / "briefs" / "factcheck.md").read_text(encoding="utf-8")
            _, role_text = ct.split_front_matter(ROOT / "roles" / "factcheck.md")
            self.assertIn(role_text.split("---", 2)[2].strip()[:40], brief)


if __name__ == "__main__":
    unittest.main()
