#!/usr/bin/env python3
"""teams/<案件>.yaml から herdr の team.toml とメンバーごとの brief を生成する。

依存: PyYAML（この変換器だけ）。herdr 本体は標準ライブラリのまま。
"""

from __future__ import annotations

import argparse
import re
import secrets
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover - 環境依存
    raise SystemExit(
        "PyYAML が入っていない。インストールせずに止める。変換器だけが PyYAML を使う。"
    ) from exc

# 人数の上限は既定で無い（利用者の判断 2026-12-22。herdr の turn-team も kuwa2005/herdr #84 で上限を外した）。
# 何人を使うかは進行役が決める（playbooks/orchestration.md Step 2：必要な最小）。--max-panes で上限を付けられる。
TEAM_MAX_PANES: int | None = None
TEAM_MIN_PANES = 2
LEADER_ROLE_ID = "orchestrator"
HERDR_LEADER_ROLE = "leader"
BRIEF_TOKEN_RE = re.compile(r"^[A-Za-z0-9]{8,32}$")
HERDR_ROLE_RE = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
ROLE_ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")
ROLE_DIRECTORIES = ("roles", "roles2")
FRONT_MATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.DOTALL)
LAYER_ORDER_TEXT = (
    "連結の順序: 共通方針 → 実行環境 → Role（手順書があれば続ける）→ 案件のファイル → params。"
)
PRIORITY_TEXT = "上位の制約を下位で緩めない。"


class ComposeError(Exception):
    """変換を続けられない入力エラー。"""


def repo_root_from(start: Path | None = None) -> Path:
    here = (start or Path(__file__)).resolve()
    if here.is_file():
        here = here.parent
    for candidate in [here, *here.parents]:
        if (candidate / "teams").is_dir() and (candidate / "roles").is_dir():
            return candidate
    raise ComposeError("リポジトリ根（teams/ と roles/ がある場所）が見つからない")


def resolve_role_path(root: Path, role_id: str) -> Path:
    """Role ID は両方のRoleディレクトリで一意。既存のteam形式は変えない。"""
    if not ROLE_ID_RE.fullmatch(role_id):
        raise ComposeError(f"Role ID の形式が違う: {role_id!r}")
    candidates = [
        root / directory / f"{role_id}.md" for directory in ROLE_DIRECTORIES
    ]
    matches = [path for path in candidates if path.is_file()]
    if not matches:
        raise ComposeError(f"Role が見つからない (roles/・roles2/): {role_id}")
    if len(matches) != 1:
        raise ComposeError(f"Role ID が roles/ と roles2/ で重複: {role_id}")
    return matches[0]


def load_yaml(path: Path) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ComposeError(f"読めない: {path}: {exc}") from exc
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ComposeError(f"YAML として読めない: {path}: {exc}") from exc
    return data


def split_front_matter(path: Path) -> tuple[dict[str, Any], str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ComposeError(f"読めない: {path}: {exc}") from exc
    match = FRONT_MATTER_RE.match(text)
    if not match:
        raise ComposeError(f"先頭の YAML front matter が無い: {path}")
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        raise ComposeError(f"front matter が YAML として読めない: {path}: {exc}") from exc
    if not isinstance(meta, dict):
        raise ComposeError(f"front matter が mapping ではない: {path}")
    return meta, text


def require_mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ComposeError(f"{where} は mapping である必要がある")
    return value


def require_str(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ComposeError(f"{where} は空でない文字列である必要がある")
    return value


def check_version(actual: Any, expected: str, where: str) -> None:
    if actual != expected:
        raise ComposeError(f"{where} の version が team の固定と違う: file={actual!r} team={expected!r}")


def one_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def new_brief_token() -> str:
    # 16 文字の英数字。secrets で変換のたびに作る。
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    return "".join(secrets.choice(alphabet) for _ in range(16))


def toml_escape(value: str) -> str:
    escaped: list[str] = []
    for char in value:
        code = ord(char)
        if char == "\\":
            escaped.append("\\\\")
        elif char == '"':
            escaped.append('\\"')
        elif char == "\n":
            escaped.append("\\n")
        elif char == "\r":
            escaped.append("\\r")
        elif char == "\t":
            escaped.append("\\t")
        elif code < 0x20 or code == 0x7F:
            escaped.append(f"\\u{code:04x}")
        else:
            escaped.append(char)
    return "".join(escaped)


def parse_mode_args(items: list[str]) -> dict[str, str]:
    modes: dict[str, str] = {}
    for item in items:
        member_id, sep, mode = item.partition("=")
        member_id = member_id.strip()
        mode = mode.strip()
        if not sep or not member_id or mode not in {"read", "write"}:
            raise ComposeError(f"--mode は MEMBER_ID=read または MEMBER_ID=write の形: {item!r}")
        if member_id in modes:
            raise ComposeError(f"--mode が重複している: {member_id}")
        modes[member_id] = mode
    return modes


def member_mode(member: dict[str, Any], cli_modes: dict[str, str] | None) -> str:
    member_id = require_str(member.get("member_id"), "member_id")
    if cli_modes and member_id in cli_modes:
        return cli_modes[member_id]
    raw = member.get("mode")
    if raw is None or raw == "":
        return "read"
    if raw not in {"read", "write"}:
        raise ComposeError(f"{member_id} の mode は read か write: {raw!r}")
    return str(raw)


def parse_pane_args(items: list[str]) -> dict[str, str]:
    panes: dict[str, str] = {}
    for item in items:
        member_id, sep, pane = item.partition("=")
        member_id = member_id.strip()
        pane = pane.strip()
        if not sep or not member_id or not pane:
            raise ComposeError(f"--pane は MEMBER_ID=PANE の形: {item!r}")
        if member_id in panes:
            raise ComposeError(f"--pane が重複している: {member_id}")
        panes[member_id] = pane
    used = list(panes.values())
    if len(used) != len(set(used)):
        raise ComposeError("同じ pane を複数メンバーに割り当てている")
    return panes


def parse_max_panes(value: int | None) -> int | None:
    if value is None:
        return TEAM_MAX_PANES
    if not isinstance(value, int) or isinstance(value, bool) or value < TEAM_MIN_PANES:
        raise ComposeError(
            f"--max-panes は {TEAM_MIN_PANES} 以上の整数: {value!r}"
        )
    return value


def select_members(
    members: list[dict[str, Any]],
    selected_ids: list[str] | None,
    max_panes: int | None = TEAM_MAX_PANES,
) -> list[dict[str, Any]]:
    max_panes = parse_max_panes(max_panes)
    by_id = {}
    for member in members:
        member_id = require_str(member.get("member_id"), "member_id")
        if member_id in by_id:
            raise ComposeError(f"member_id が重複している: {member_id}")
        by_id[member_id] = member

    if selected_ids:
        chosen: list[dict[str, Any]] = []
        seen: set[str] = set()
        for member_id in selected_ids:
            if member_id not in by_id:
                raise ComposeError(f"--member に無い member_id: {member_id}")
            if member_id in seen:
                raise ComposeError(f"--member が重複している: {member_id}")
            seen.add(member_id)
            chosen.append(by_id[member_id])
    else:
        chosen = list(members)

    if max_panes is not None and len(chosen) > max_panes:
        ids = ", ".join(m["member_id"] for m in members)
        raise ComposeError(
            f"メンバーが {len(chosen)} 人で、上限 {max_panes} を超える。"
            f" --member で使う人を選ぶか、人数を減らすか、--max-panes で上限を変える。"
            f" 候補: {ids}"
        )
    if len(chosen) < TEAM_MIN_PANES:
        raise ComposeError(
            f"team はリーダー1人を含む {TEAM_MIN_PANES} ペイン以上が必要"
            f"（今は {len(chosen)} 人）"
        )
    return chosen


def resolve_under(base: Path, relative: str, where: str) -> Path:
    if Path(relative).is_absolute():
        raise ComposeError(f"{where} は相対パスである必要がある: {relative}")
    path = (base / relative).resolve()
    try:
        path.relative_to(base.resolve())
    except ValueError as exc:
        raise ComposeError(f"{where} が許可されたフォルダの外を指している: {relative}") from exc
    return path


def load_layer_markdown(path: Path, expected_id: str, expected_version: str, layer: str | None) -> str:
    meta, text = split_front_matter(path)
    if meta.get("id") != expected_id:
        raise ComposeError(f"{path} の id が {expected_id!r} ではない: {meta.get('id')!r}")
    check_version(meta.get("version"), expected_version, str(path))
    if layer is not None and meta.get("layer") != layer:
        raise ComposeError(f"{path} の layer が {layer!r} ではない: {meta.get('layer')!r}")
    return text.rstrip() + "\n"


def declared_params(role_meta: dict[str, Any], role_path: Path) -> dict[str, dict[str, Any]]:
    raw = role_meta.get("params") or {}
    if not isinstance(raw, dict):
        raise ComposeError(f"{role_path} の params は mapping である必要がある")
    declared: dict[str, dict[str, Any]] = {}
    for key, spec in raw.items():
        if not isinstance(key, str):
            raise ComposeError(f"{role_path} の params キーが文字列ではない")
        if not isinstance(spec, dict) or "description" not in spec:
            raise ComposeError(f"{role_path} の params.{key} に description が無い")
        declared[key] = spec
    return declared


def check_member_params(
    member: dict[str, Any], declared: dict[str, dict[str, Any]], role_path: Path
) -> dict[str, str]:
    raw = member.get("params") or {}
    if not isinstance(raw, dict):
        raise ComposeError(f"{member.get('member_id')} の params は mapping である必要がある")
    values: dict[str, str] = {}
    for key, value in raw.items():
        if key not in declared:
            raise ComposeError(
                f"{member.get('member_id')} の params.{key} は Role {role_path.name} で宣言されていない"
            )
        if not isinstance(value, str):
            raise ComposeError(f"{member.get('member_id')} の params.{key} は文字列である必要がある")
        values[key] = value
    missing = [
        key
        for key, spec in declared.items()
        if spec.get("required") is True and key not in values
    ]
    if missing:
        raise ComposeError(
            f"{member.get('member_id')} に必須 params が無い: {', '.join(missing)}"
        )
    return values


def render_params_section(
    declared: dict[str, dict[str, Any]], values: dict[str, str]
) -> str:
    lines = ["# params", ""]
    if not declared:
        lines.append("（この Role に params は無い）")
        lines.append("")
        return "\n".join(lines)
    for key, spec in declared.items():
        description = str(spec.get("description") or "")
        if key in values:
            lines.append(f"- {key}: {values[key]}")
        else:
            lines.append(f"- {key}: （未指定。不明として扱い、聞かれたら（仮）で答える）")
        if description:
            lines.append(f"  - 説明: {description}")
    lines.append("")
    return "\n".join(lines)


def compose_brief(
    *,
    token: str,
    policy_texts: list[str],
    runtime_text: str,
    role_text: str,
    playbook_texts: list[str],
    scenario_texts: list[str],
    params_section: str,
) -> str:
    if not BRIEF_TOKEN_RE.match(token):
        raise ComposeError(f"BRIEF_TOKEN の形式が違う: {token!r}")
    parts = [
        "# brief",
        "",
        LAYER_ORDER_TEXT,
        PRIORITY_TEXT,
        "",
        f"BRIEF_TOKEN: {token}",
        "",
        "# 共通方針",
        "",
        *policy_texts,
        "# 実行環境",
        "",
        runtime_text,
        "# Role",
        "",
        role_text,
    ]
    if playbook_texts:
        parts.extend(["# 手順書", "", *playbook_texts])
    parts.extend(["# 案件", "", *scenario_texts, params_section])
    chunks: list[str] = []
    for part in parts:
        if part == "":
            if chunks and chunks[-1] != "":
                chunks.append("")
            continue
        if chunks and chunks[-1] != "":
            chunks.append("")
        chunks.append(part.rstrip("\n"))
    return "\n".join(chunks).rstrip() + "\n"


def herdr_role_for(member: dict[str, Any]) -> str:
    if member.get("role") == LEADER_ROLE_ID:
        return HERDR_LEADER_ROLE
    member_id = require_str(member.get("member_id"), "member_id")
    if not HERDR_ROLE_RE.match(member_id):
        raise ComposeError(
            f"member_id {member_id!r} は herdr の role キーにできない"
            "（^[a-z][a-z0-9_-]{0,31}$）"
        )
    return member_id


def render_team_toml(
    *,
    goal: str,
    members: list[dict[str, str]],
) -> str:
    lines = [
        f'goal = "{toml_escape(goal)}"',
        "",
    ]
    for member in members:
        lines.append("[[member]]")
        lines.append(f'pane = "{toml_escape(member["pane"])}"')
        lines.append(f'role = "{toml_escape(member["role"])}"')
        lines.append(f'title = "{toml_escape(member["title"])}"')
        if member["role"] != HERDR_LEADER_ROLE:
            lines.append(f'mode = "{toml_escape(member["mode"])}"')
        lines.append(f'instructions = "{toml_escape(member["instructions"])}"')
        lines.append(f'brief_file = "{toml_escape(member["brief_file"])}"')
        lines.append("")
    return "\n".join(lines)


def compose_team(
    *,
    team_path: Path,
    out_dir: Path,
    root: Path,
    panes: dict[str, str],
    selected_ids: list[str] | None = None,
    tokens: dict[str, str] | None = None,
    goal: str | None = None,
    modes: dict[str, str] | None = None,
    max_panes: int | None = None,
) -> dict[str, Any]:
    team = require_mapping(load_yaml(team_path), str(team_path))
    team_id = require_str(team.get("id"), "team.id")
    title = str(team.get("title") or team_id)
    goal_text = (goal or "").strip() or title
    scenario = require_mapping(team.get("scenario"), "scenario")
    runtime = require_mapping(team.get("runtime"), "runtime")
    policies = team.get("policies")
    if not isinstance(policies, list) or not policies:
        raise ComposeError("policies は1件以上の配列である必要がある")
    members_raw = team.get("members")
    if not isinstance(members_raw, list) or not members_raw:
        raise ComposeError("members は1件以上の配列である必要がある")
    members_in = [require_mapping(m, "members[]") for m in members_raw]
    chosen = select_members(members_in, selected_ids, parse_max_panes(max_panes))

    leaders = [m for m in chosen if m.get("role") == LEADER_ROLE_ID]
    if len(leaders) != 1:
        raise ComposeError(
            "選んだメンバーに role: orchestrator がちょうど1人必要"
            f"（herdr の role: leader に対応させる。今は {len(leaders)} 人）"
        )

    missing_panes = [m["member_id"] for m in chosen if m["member_id"] not in panes]
    if missing_panes:
        raise ComposeError(
            "pane が未割当: " + ", ".join(missing_panes) + "。--pane MEMBER_ID=PANE で渡す"
        )
    extra_panes = sorted(set(panes) - {m["member_id"] for m in chosen})
    if extra_panes:
        raise ComposeError("選んでいない member に --pane がある: " + ", ".join(extra_panes))
    extra_modes = sorted(set(modes or {}) - {m["member_id"] for m in chosen})
    if extra_modes:
        raise ComposeError("選んでいない member に --mode がある: " + ", ".join(extra_modes))

    policy_texts = []
    for index, policy in enumerate(policies):
        policy = require_mapping(policy, f"policies[{index}]")
        policy_id = require_str(policy.get("id"), f"policies[{index}].id")
        policy_version = require_str(policy.get("version"), f"policies[{index}].version")
        policy_texts.append(
            load_layer_markdown(
                root / "policies" / f"{policy_id}.md",
                policy_id,
                policy_version,
                "policy",
            )
        )

    runtime_id = require_str(runtime.get("id"), "runtime.id")
    runtime_version = require_str(runtime.get("version"), "runtime.version")
    runtime_text = load_layer_markdown(
        root / "runtimes" / f"{runtime_id}.md",
        runtime_id,
        runtime_version,
        "runtime",
    )

    scenario_id = require_str(scenario.get("id"), "scenario.id")
    scenario_version = require_str(scenario.get("version"), "scenario.version")
    scenario_dir = root / "scenarios" / scenario_id
    context_path = scenario_dir / "context.md"
    context_meta, _ = split_front_matter(context_path)
    if context_meta.get("id") != scenario_id:
        raise ComposeError(
            f"{context_path} の id が {scenario_id!r} ではない: {context_meta.get('id')!r}"
        )
    check_version(context_meta.get("version"), scenario_version, str(context_path))

    briefs_dir = out_dir / "briefs"
    briefs_dir.mkdir(parents=True, exist_ok=True)

    toml_members: list[dict[str, str]] = []
    written_briefs: dict[str, Path] = {}
    used_tokens: dict[str, str] = {}

    # リーダーを先頭にする（herdr も leader を先頭へ並べ替える）
    ordered = leaders + [m for m in chosen if m.get("role") != LEADER_ROLE_ID]

    for member in ordered:
        member_id = require_str(member.get("member_id"), "member_id")
        role_id = require_str(member.get("role"), f"{member_id}.role")
        role_version = require_str(member.get("role_version"), f"{member_id}.role_version")
        role_path = resolve_role_path(root, role_id)
        role_meta, role_text = split_front_matter(role_path)
        if role_path.parent.name == "roles2" and role_meta.get("kind") != "persona":
            raise ComposeError(f"{role_path} は persona 型の Role である必要がある")
        if role_meta.get("id") != role_id:
            raise ComposeError(f"{role_path} の id が {role_id!r} ではない")
        check_version(role_meta.get("version"), role_version, str(role_path))
        mission = require_str(role_meta.get("mission"), f"{role_path} の mission")
        declared = declared_params(role_meta, role_path)
        values = check_member_params(member, declared, role_path)

        playbook_texts: list[str] = []
        playbooks = member.get("playbooks") or []
        if playbooks and not isinstance(playbooks, list):
            raise ComposeError(f"{member_id}.playbooks は配列である必要がある")
        for index, playbook in enumerate(playbooks):
            playbook = require_mapping(playbook, f"{member_id}.playbooks[{index}]")
            playbook_id = require_str(playbook.get("id"), f"{member_id}.playbooks[{index}].id")
            playbook_version = require_str(
                playbook.get("version"), f"{member_id}.playbooks[{index}].version"
            )
            playbook_texts.append(
                load_layer_markdown(
                    root / "playbooks" / f"{playbook_id}.md",
                    playbook_id,
                    playbook_version,
                    "playbook",
                )
            )

        scenario_files = member.get("scenario_files")
        if scenario_files is None:
            scenario_files = ["context.md"]
        if not isinstance(scenario_files, list) or not scenario_files:
            raise ComposeError(f"{member_id}.scenario_files は1件以上の配列である必要がある")
        scenario_texts: list[str] = []
        for relative in scenario_files:
            relative = require_str(relative, f"{member_id}.scenario_files[]")
            scenario_path = resolve_under(scenario_dir, relative, f"{member_id}.scenario_files")
            if not scenario_path.is_file():
                raise ComposeError(f"{member_id} の scenario_files が無い: {relative}")
            scenario_texts.append(scenario_path.read_text(encoding="utf-8").rstrip() + "\n")

        token = (tokens or {}).get(member_id) or new_brief_token()
        if not BRIEF_TOKEN_RE.match(token):
            raise ComposeError(f"{member_id} の BRIEF_TOKEN の形式が違う: {token!r}")
        used_tokens[member_id] = token

        brief = compose_brief(
            token=token,
            policy_texts=policy_texts,
            runtime_text=runtime_text,
            role_text=role_text.rstrip() + "\n",
            playbook_texts=playbook_texts,
            scenario_texts=scenario_texts,
            params_section=render_params_section(declared, values),
        )
        brief_path = briefs_dir / f"{member_id}.md"
        brief_path.write_text(brief, encoding="utf-8")
        written_briefs[member_id] = brief_path

        label = str(member.get("label") or role_meta.get("title") or member_id)
        toml_members.append(
            {
                "pane": panes[member_id],
                "role": herdr_role_for(member),
                "title": label,
                "instructions": one_line(mission),
                "brief_file": f"briefs/{member_id}.md",
                "mode": member_mode(member, modes),
            }
        )

    team_toml = out_dir / "team.toml"
    team_toml.write_text(render_team_toml(goal=goal_text, members=toml_members), encoding="utf-8")
    return {
        "team_toml": team_toml,
        "briefs": written_briefs,
        "tokens": used_tokens,
        "members": [m["member_id"] for m in ordered],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="teams/<案件>.yaml から herdr の team.toml と brief を生成する"
    )
    parser.add_argument("--team", required=True, help="teams/<案件>.yaml へのパス")
    parser.add_argument("--out", required=True, help="出力フォルダ（team.toml と briefs/）")
    parser.add_argument(
        "--root",
        default=None,
        help="リポジトリ根。省略時は tools/ の親から探す",
    )
    parser.add_argument(
        "--member",
        action="append",
        default=[],
        dest="members",
        help="使う member_id。上限（既定は進行役込み8）を超える team では必須。複数回指定する",
    )
    parser.add_argument(
        "--max-panes",
        type=int,
        default=None,
        help=(
            "進行役を含むペインの上限。省略時は上限なし"
        ),
    )
    parser.add_argument(
        "--pane",
        action="append",
        default=[],
        help="MEMBER_ID=PANE。選んだメンバー全員に必要",
    )
    parser.add_argument(
        "--mode",
        action="append",
        default=[],
        help="MEMBER_ID=read または MEMBER_ID=write。省略時は team の mode、それも無ければ read",
    )
    parser.add_argument(
        "--goal",
        default=None,
        help="team.toml の goal。省略時は team の title",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        team_path = Path(args.team).resolve()
        root = Path(args.root).resolve() if args.root else repo_root_from(team_path)
        result = compose_team(
            team_path=team_path,
            out_dir=Path(args.out).resolve(),
            root=root,
            panes=parse_pane_args(args.pane),
            selected_ids=args.members or None,
            goal=args.goal,
            modes=parse_mode_args(args.mode) or None,
            max_panes=args.max_panes,
        )
    except ComposeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {result['team_toml']}")
    for member_id, path in result["briefs"].items():
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
