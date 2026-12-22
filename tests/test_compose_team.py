#!/usr/bin/env python3
"""compose_team.py の unittest。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import compose_team as ct  # noqa: E402


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _mini_repo(base: Path) -> Path:
    _write(
        base / "policies" / "common.md",
        "---\nid: common\nversion: 0.1.0\nlayer: policy\ntitle: 共通\n---\n\nPOLICY_MARK\n",
    )
    _write(
        base / "runtimes" / "herdr.md",
        "---\nid: herdr\nversion: 0.1.0\nlayer: runtime\ntitle: herdr\n---\n\nRUNTIME_MARK\n",
    )
    _write(
        base / "roles" / "orchestrator.md",
        "---\nid: orchestrator\nversion: 0.1.0\nkind: function\n"
        "title: オーケストレーター\nmission: 進行する。\nparams: {}\n---\n\nROLE_ORCH_MARK\n",
    )
    _write(
        base / "roles" / "client_clerk.md",
        "---\nid: client_clerk\nversion: 0.1.0\nkind: persona\n"
        "title: 事務員\nmission: 受け止める。\n"
        "params:\n  label:\n    description: 呼び名\n    required: true\n"
        "  speech_style:\n    description: 話し方\n---\n\nROLE_CLERK_MARK\n",
    )
    _write(
        base / "playbooks" / "orchestration.md",
        "---\nid: orchestration\nversion: 0.1.0\nlayer: playbook\ntitle: 手順\n---\n\nPLAYBOOK_MARK\n",
    )
    _write(
        base / "scenarios" / "demo" / "context.md",
        "---\nid: demo\nversion: 0.1.0\nlayer: scenario\ntitle: demo\n---\n\nCONTEXT_MARK\n",
    )
    _write(
        base / "scenarios" / "demo" / "notes" / "clerk.md",
        "---\nid: demo-notes-clerk\nversion: 0.1.0\nlayer: scenario\ntitle: notes\n---\n\nNOTES_MARK\n",
    )
    _write(
        base / "teams" / "demo.yaml",
        "id: demo\nversion: 0.1.0\ntitle: demo team\n"
        "scenario:\n  id: demo\n  version: 0.1.0\n"
        "runtime:\n  id: herdr\n  version: 0.1.0\n"
        "policies:\n  - id: common\n    version: 0.1.0\n"
        "members:\n"
        "  - member_id: orchestrator\n    role: orchestrator\n    role_version: 0.1.0\n"
        "    playbooks:\n      - id: orchestration\n        version: 0.1.0\n"
        "    scenario_files: [context.md]\n    params: {}\n"
        "  - member_id: clerk\n    role: client_clerk\n    role_version: 0.1.0\n"
        "    scenario_files: [context.md, notes/clerk.md]\n"
        "    params:\n      label: 事務員A\n      speech_style: 短い\n",
    )
    return base


class ComposeTeamTest(unittest.TestCase):
    def test_roles2_persona_can_be_composed_with_existing_roles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _mini_repo(Path(tmp) / "repo")
            _write(
                root / "roles2" / "ordinary_person.md",
                '---\nid: ordinary_person\nversion: 0.1.0\nkind: persona\n'
                'title: 一般人\nmission: 疑問を述べる\n'
                'params:\n  stance:\n    description: 態度\n'
                '---\n\nPERSPECTIVE_MARK\n',
            )
            team_path = root / "teams" / "demo.yaml"
            team = team_path.read_text(encoding="utf-8")
            team_path.write_text(
                team + "  - member_id: resident\n    role: ordinary_person\n"
                "    role_version: 0.1.0\n    params:\n      stance: 慎重\n",
                encoding="utf-8",
            )
            out = Path(tmp) / "out"
            result = ct.compose_team(
                team_path=team_path,
                out_dir=out,
                root=root,
                panes={"orchestrator": "pane-1", "clerk": "pane-2", "resident": "pane-3"},
            )
            self.assertEqual(len(result["briefs"]), 3)
            brief = (out / "briefs" / "resident.md").read_text(encoding="utf-8")
            self.assertIn("PERSPECTIVE_MARK", brief)
            self.assertIn("慎重", brief)
            self.assertNotIn("ROLE_CLERK_MARK", brief)
            self.assertLess(brief.index("POLICY_MARK"), brief.index("PERSPECTIVE_MARK"))
            self.assertLess(brief.index("PERSPECTIVE_MARK"), brief.index("CONTEXT_MARK"))

    def test_role_resolution_rejects_missing_duplicate_and_invalid_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _mini_repo(Path(tmp) / "repo")
            self.assertEqual(
                ct.resolve_role_path(root, "orchestrator"),
                root / "roles" / "orchestrator.md",
            )
            _write(root / "roles2" / "client_clerk.md", "duplicate")
            with self.assertRaisesRegex(ct.ComposeError, "重複"):
                ct.resolve_role_path(root, "client_clerk")
            with self.assertRaisesRegex(ct.ComposeError, "見つからない"):
                ct.resolve_role_path(root, "not_found")
            with self.assertRaisesRegex(ct.ComposeError, "形式"):
                ct.resolve_role_path(root, "../orchestrator")

    def test_roles2_requires_persona(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _mini_repo(Path(tmp) / "repo")
            _write(
                root / "roles2" / "wrong_kind.md",
                '---\nid: wrong_kind\nversion: 0.1.0\nkind: function\n'
                'mission: テスト\n---\n',
            )
            team_path = root / "teams" / "demo.yaml"
            team = team_path.read_text(encoding="utf-8")
            team_path.write_text(
                team + "  - member_id: wrong\n    role: wrong_kind\n"
                "    role_version: 0.1.0\n    params: {}\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ct.ComposeError, "persona"):
                ct.compose_team(
                    team_path=team_path,
                    out_dir=Path(tmp) / "out",
                    root=root,
                    panes={"orchestrator": "pane-1", "clerk": "pane-2", "wrong": "pane-3"},
                )

    def test_concatenation_order(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _mini_repo(Path(tmp) / "repo")
            out = Path(tmp) / "out"
            ct.compose_team(
                team_path=root / "teams" / "demo.yaml",
                out_dir=out,
                root=root,
                panes={"orchestrator": "pane-1", "clerk": "pane-2"},
                tokens={"orchestrator": "TokenOrch01", "clerk": "TokenClerk02"},
            )
            brief = (out / "briefs" / "clerk.md").read_text(encoding="utf-8")
            self.assertIn(ct.LAYER_ORDER_TEXT, brief)
            self.assertIn(ct.PRIORITY_TEXT, brief)
            self.assertLess(brief.index(ct.LAYER_ORDER_TEXT), brief.index("POLICY_MARK"))
            self.assertLess(brief.index(ct.PRIORITY_TEXT), brief.index("POLICY_MARK"))
            markers = [
                "POLICY_MARK",
                "RUNTIME_MARK",
                "ROLE_CLERK_MARK",
                "CONTEXT_MARK",
                "NOTES_MARK",
                "# params",
            ]
            positions = [brief.index(mark) for mark in markers]
            self.assertEqual(positions, sorted(positions))
            orch = (out / "briefs" / "orchestrator.md").read_text(encoding="utf-8")
            self.assertLess(orch.index("ROLE_ORCH_MARK"), orch.index("PLAYBOOK_MARK"))
            self.assertLess(orch.index("PLAYBOOK_MARK"), orch.index("CONTEXT_MARK"))

    def test_undeclared_params_are_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _mini_repo(Path(tmp) / "repo")
            team = (root / "teams" / "demo.yaml").read_text(encoding="utf-8")
            team = team.replace("speech_style: 短い\n", "speech_style: 短い\n      unknown_key: x\n")
            (root / "teams" / "demo.yaml").write_text(team, encoding="utf-8")
            with self.assertRaises(ct.ComposeError) as ctx:
                ct.compose_team(
                    team_path=root / "teams" / "demo.yaml",
                    out_dir=Path(tmp) / "out",
                    root=root,
                    panes={"orchestrator": "pane-1", "clerk": "pane-2"},
                )
            self.assertIn("宣言されていない", str(ctx.exception))

    def test_brief_token_format(self) -> None:
        token = ct.new_brief_token()
        self.assertRegex(token, r"^[A-Za-z0-9]{8,32}$")
        with tempfile.TemporaryDirectory() as tmp:
            root = _mini_repo(Path(tmp) / "repo")
            out = Path(tmp) / "out"
            result = ct.compose_team(
                team_path=root / "teams" / "demo.yaml",
                out_dir=out,
                root=root,
                panes={"orchestrator": "pane-1", "clerk": "pane-2"},
            )
            for member_id, value in result["tokens"].items():
                self.assertRegex(value, r"^[A-Za-z0-9]{8,32}$")
                brief = (out / "briefs" / f"{member_id}.md").read_text(encoding="utf-8")
                self.assertRegex(
                    brief,
                    rf"(?m)^BRIEF_TOKEN: {value}$",
                )
            with self.assertRaises(ct.ComposeError):
                ct.compose_team(
                    team_path=root / "teams" / "demo.yaml",
                    out_dir=Path(tmp) / "out2",
                    root=root,
                    panes={"orchestrator": "pane-1", "clerk": "pane-2"},
                    tokens={"orchestrator": "short", "clerk": "TokenClerk02"},
                )

    def test_pane_limit(self) -> None:
        members = []
        for i in range(9):
            member_id = "orchestrator" if i == 0 else f"m{i}"
            role = "orchestrator" if i == 0 else "client_clerk"
            members.append(
                {
                    "member_id": member_id,
                    "role": role,
                    "role_version": "0.1.0",
                    "params": {} if i == 0 else {"label": f"人{i}"},
                }
            )
        self.assertEqual(len(ct.select_members(members, None)), len(members))  # 既定は上限なし
        with self.assertRaises(ct.ComposeError) as ctx:
            ct.select_members(members, None, max_panes=8)
        message = str(ctx.exception)
        self.assertIn("上限 8", message)
        self.assertIn("--member", message)
        self.assertIn("--max-panes", message)
        chosen = ct.select_members(
            members, ["orchestrator", "m1", "m2", "m3", "m4", "m5", "m6", "m7"]
        )
        self.assertEqual(len(chosen), 8)
        with self.assertRaises(ct.ComposeError) as over:
            ct.select_members(
                members,
                ["orchestrator", "m1", "m2", "m3", "m4", "m5", "m6", "m7", "m8"],
                max_panes=8,
            )
        self.assertIn("上限 8", str(over.exception))
        with self.assertRaises(ct.ComposeError) as lowered:
            ct.select_members(members[:5], None, max_panes=4)
        self.assertIn("上限 4", str(lowered.exception))

    def test_ai_adoption_support_generation(self) -> None:
        team_path = ROOT / "teams" / "ai-adoption-support.yaml"
        self.assertTrue(team_path.is_file())
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            # 標準の編成は進行役込み7人。既定上限8の内側なので --member なしで通る。
            all_ids = [
                "orchestrator",
                "client_president",
                "vendor_account_manager",
                "vendor_ceo",
                "clerk_a",
                "clerk_b",
                "family_clerk",
            ]
            all_panes = {member_id: f"pane-{index}" for index, member_id in enumerate(all_ids, start=1)}
            all_result = ct.compose_team(
                team_path=team_path,
                out_dir=Path(tmp) / "all",
                root=ROOT,
                panes=all_panes,
            )
            self.assertEqual(len(all_result["briefs"]), 7)

            selected = [
                "orchestrator",
                "client_president",
                "clerk_a",
                "vendor_ceo",
            ]
            panes = {
                "orchestrator": "pane-32",
                "client_president": "pane-39",
                "clerk_a": "pane-40",
                "vendor_ceo": "pane-41",
            }
            result = ct.compose_team(
                team_path=team_path,
                out_dir=out,
                root=ROOT,
                panes=panes,
                selected_ids=selected,
            )
            toml = (out / "team.toml").read_text(encoding="utf-8")
            self.assertIn('role = "leader"', toml)
            self.assertIn('brief_file = "briefs/orchestrator.md"', toml)
            self.assertIn('brief_file = "briefs/clerk_a.md"', toml)
            self.assertIn('pane = "pane-32"', toml)
            self.assertNotIn("ROLE_CLERK", toml)
            clerk_brief = (out / "briefs" / "clerk_a.md").read_text(encoding="utf-8")
            self.assertIn(ct.PRIORITY_TEXT, clerk_brief)
            self.assertIn("BRIEF_TOKEN:", clerk_brief)
            self.assertLess(clerk_brief.index("# 共通方針"), clerk_brief.index("# 実行環境"))
            self.assertLess(clerk_brief.index("# 実行環境"), clerk_brief.index("# Role"))
            self.assertLess(clerk_brief.index("# Role"), clerk_brief.index("# 案件"))
            self.assertLess(clerk_brief.index("# 案件"), clerk_brief.index("# params"))
            self.assertIn("事務員A", clerk_brief)
            self.assertNotIn("事務員B", clerk_brief.split("# params")[0][-200:])
            orch_brief = (out / "briefs" / "orchestrator.md").read_text(encoding="utf-8")
            self.assertIn("# 手順書", orch_brief)
            self.assertEqual(len(result["briefs"]), 4)
            instructions_line = [
                line for line in toml.splitlines() if line.startswith("instructions = ")
            ]
            self.assertTrue(instructions_line)
            for line in instructions_line:
                self.assertLess(len(line), 400)
            self.assertIn('mode = "read"', toml)
            self.assertNotIn('mode = "write"', toml)

    def test_missing_required_params(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _mini_repo(Path(tmp) / "repo")
            team = (root / "teams" / "demo.yaml").read_text(encoding="utf-8")
            team = team.replace("      label: 事務員A\n", "")
            (root / "teams" / "demo.yaml").write_text(team, encoding="utf-8")
            with self.assertRaises(ct.ComposeError) as ctx:
                ct.compose_team(
                    team_path=root / "teams" / "demo.yaml",
                    out_dir=Path(tmp) / "out",
                    root=root,
                    panes={"orchestrator": "pane-1", "clerk": "pane-2"},
                )
            self.assertIn("必須 params", str(ctx.exception))

    def test_scenario_path_escape_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _mini_repo(Path(tmp) / "repo")
            outside = root / "secret.md"
            outside.write_text("OUTSIDE\n", encoding="utf-8")
            team = (root / "teams" / "demo.yaml").read_text(encoding="utf-8")
            team = team.replace(
                "scenario_files: [context.md, notes/clerk.md]",
                "scenario_files: [context.md, ../secret.md]",
            )
            (root / "teams" / "demo.yaml").write_text(team, encoding="utf-8")
            with self.assertRaises(ct.ComposeError) as ctx:
                ct.compose_team(
                    team_path=root / "teams" / "demo.yaml",
                    out_dir=Path(tmp) / "out",
                    root=root,
                    panes={"orchestrator": "pane-1", "clerk": "pane-2"},
                )
            self.assertIn("外を指している", str(ctx.exception))

    def test_notes_distribution(self) -> None:
        team_path = ROOT / "teams" / "ai-adoption-support.yaml"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            ct.compose_team(
                team_path=team_path,
                out_dir=out,
                root=ROOT,
                panes={
                    "orchestrator": "pane-32",
                    "clerk_a": "pane-40",
                    "clerk_b": "pane-41",
                },
                selected_ids=["orchestrator", "clerk_a", "clerk_b"],
            )
            orch = (out / "briefs" / "orchestrator.md").read_text(encoding="utf-8")
            clerk_a = (out / "briefs" / "clerk_a.md").read_text(encoding="utf-8")
            clerk_b = (out / "briefs" / "clerk_b.md").read_text(encoding="utf-8")
            self.assertIn("事務員A役", orch)
            self.assertIn("事務員B役", orch)
            self.assertIn("事務員A役", clerk_a)
            self.assertNotIn("事務員B役", clerk_a)
            self.assertIn("事務員B役", clerk_b)
            self.assertNotIn("事務員A役", clerk_b)

    def test_mode_and_goal_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _mini_repo(Path(tmp) / "repo")
            team = (root / "teams" / "demo.yaml").read_text(encoding="utf-8")
            team = team.replace(
                "role: client_clerk\n    role_version: 0.1.0\n",
                "role: client_clerk\n    role_version: 0.1.0\n    mode: write\n",
            )
            (root / "teams" / "demo.yaml").write_text(team, encoding="utf-8")
            out = Path(tmp) / "out"
            ct.compose_team(
                team_path=root / "teams" / "demo.yaml",
                out_dir=out,
                root=root,
                panes={"orchestrator": "pane-1", "clerk": "pane-2"},
                goal="点検する",
            )
            toml = (out / "team.toml").read_text(encoding="utf-8")
            self.assertIn('goal = "点検する"', toml)
            self.assertIn('mode = "write"', toml)
            ct.compose_team(
                team_path=root / "teams" / "demo.yaml",
                out_dir=Path(tmp) / "out2",
                root=root,
                panes={"orchestrator": "pane-1", "clerk": "pane-2"},
                modes={"clerk": "read"},
            )
            toml2 = (Path(tmp) / "out2" / "team.toml").read_text(encoding="utf-8")
            self.assertIn('goal = "demo team"', toml2)
            self.assertIn('mode = "read"', toml2)

    def test_toml_escape_control_chars(self) -> None:
        escaped = ct.toml_escape("a\nb\tc\x00d\x7fe")
        self.assertEqual(escaped, "a\\nb\\tc\\u0000d\\u007fe")

    def test_seven_subordinates_compose(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _mini_repo(Path(tmp) / "repo")
            members_yaml = [
                "  - member_id: orchestrator\n    role: orchestrator\n    role_version: 0.1.0\n"
                "    playbooks:\n      - id: orchestration\n        version: 0.1.0\n"
                "    scenario_files: [context.md]\n    params: {}\n"
            ]
            panes = {"orchestrator": "pane-1"}
            argv_panes = ["--pane", "orchestrator=pane-1"]
            for i in range(1, 8):
                member_id = f"clerk{i}"
                members_yaml.append(
                    f"  - member_id: {member_id}\n    role: client_clerk\n    role_version: 0.1.0\n"
                    f"    scenario_files: [context.md]\n    params:\n      label: 事務員{i}\n"
                )
                panes[member_id] = f"pane-{i+1}"
                argv_panes.extend(["--pane", f"{member_id}=pane-{i+1}"])
            team_text = (
                "id: demo\nversion: 0.1.0\ntitle: demo team\n"
                "scenario:\n  id: demo\n  version: 0.1.0\n"
                "runtime:\n  id: herdr\n  version: 0.1.0\n"
                "policies:\n  - id: common\n    version: 0.1.0\n"
                "members:\n" + "".join(members_yaml)
            )
            (root / "teams" / "demo.yaml").write_text(team_text, encoding="utf-8")
            out = Path(tmp) / "out"
            result = ct.compose_team(
                team_path=root / "teams" / "demo.yaml",
                out_dir=out,
                root=root,
                panes=panes,
            )
            self.assertEqual(len(result["members"]), 8)
            self.assertEqual(len(result["briefs"]), 8)
            toml = (out / "team.toml").read_text(encoding="utf-8")
            self.assertEqual(toml.count("[[member]]"), 8)
            self.assertTrue((out / "briefs" / "clerk7.md").is_file())

            members_yaml.append(
                "  - member_id: clerk8\n    role: client_clerk\n    role_version: 0.1.0\n"
                "    scenario_files: [context.md]\n    params:\n      label: 事務員8\n"
            )
            (root / "teams" / "demo.yaml").write_text(
                team_text + members_yaml[-1], encoding="utf-8"
            )
            panes["clerk8"] = "pane-9"
            nine = ct.compose_team(
                team_path=root / "teams" / "demo.yaml",
                out_dir=Path(tmp) / "nine",
                root=root,
                panes=panes,
            )
            self.assertEqual(len(nine["members"]), 9)  # 既定は上限なし
            with self.assertRaises(ct.ComposeError) as ctx:
                ct.compose_team(
                    team_path=root / "teams" / "demo.yaml",
                    out_dir=Path(tmp) / "over",
                    root=root,
                    panes=panes,
                    max_panes=8,
                )
            over = str(ctx.exception)
            self.assertIn("9 人", over)
            self.assertIn("上限 8", over)
            self.assertIn("--member", over)

            rc = ct.main(
                [
                    "--team",
                    str(root / "teams" / "demo.yaml"),
                    "--out",
                    str(Path(tmp) / "cli-over"),
                    "--root",
                    str(root),
                    *argv_panes,
                    "--pane",
                    "clerk8=pane-9",
                    "--max-panes",
                    "8",
                ]
            )
            self.assertEqual(rc, 1)

    def test_max_panes_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _mini_repo(Path(tmp) / "repo")
            members_yaml = [
                "  - member_id: orchestrator\n    role: orchestrator\n    role_version: 0.1.0\n"
                "    scenario_files: [context.md]\n    params: {}\n"
            ]
            panes = {"orchestrator": "pane-1"}
            for i in range(1, 5):
                member_id = f"clerk{i}"
                members_yaml.append(
                    f"  - member_id: {member_id}\n    role: client_clerk\n    role_version: 0.1.0\n"
                    f"    scenario_files: [context.md]\n    params:\n      label: 事務員{i}\n"
                )
                panes[member_id] = f"pane-{i+1}"
            team_text = (
                "id: demo\nversion: 0.1.0\ntitle: demo team\n"
                "scenario:\n  id: demo\n  version: 0.1.0\n"
                "runtime:\n  id: herdr\n  version: 0.1.0\n"
                "policies:\n  - id: common\n    version: 0.1.0\n"
                "members:\n" + "".join(members_yaml)
            )
            (root / "teams" / "demo.yaml").write_text(team_text, encoding="utf-8")
            with self.assertRaises(ct.ComposeError) as ctx:
                ct.compose_team(
                    team_path=root / "teams" / "demo.yaml",
                    out_dir=Path(tmp) / "capped",
                    root=root,
                    panes=panes,
                    max_panes=4,
                )
            self.assertIn("上限 4", str(ctx.exception))
            result = ct.compose_team(
                team_path=root / "teams" / "demo.yaml",
                out_dir=Path(tmp) / "raised",
                root=root,
                panes=panes,
                max_panes=5,
            )
            self.assertEqual(len(result["members"]), 5)
            with self.assertRaises(ct.ComposeError) as bad:
                ct.parse_max_panes(1)
            self.assertIn("--max-panes", str(bad.exception))


if __name__ == "__main__":
    unittest.main()
