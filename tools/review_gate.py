#!/usr/bin/env python3
"""独立レビューの記録と結論案の対応を点検する（承認や内容の真偽は判定しない）。

python3 tools/review_gate.py review.json --draft draft.md
終了コード: 0=人間の判断に提出できる記録、1=保留、2=入力エラー。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

CHECKS = ("scope", "team", "evidence", "alternatives", "risks")
FORMAT = "kenja/decision-review-v1"


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON キーの重複: {key}")
        result[key] = value
    return result


def object_fields(value: object, fields: set[str], label: str) -> dict:
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError(f"{label}: 必須項目は {', '.join(sorted(fields))}")
    return value


def nonempty(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}: 空でない文字列が必要")
    return value.strip()


def check_review(record: object, draft_sha256: str) -> list[str]:
    """書式が正しければ保留理由の一覧を返す。不正な入力は ValueError。"""
    data = object_fields(record, {
        "format", "decision_id", "draft_sha256", "authors", "reviewer",
        "independent_initial_review", "checks", "claims",
    }, "記録")
    if data["format"] != FORMAT:
        raise ValueError("未対応の記録形式")
    nonempty(data["decision_id"], "decision_id")
    digest = data["draft_sha256"]
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("draft_sha256: SHA-256 の小文字16進表記が必要")
    authors = data["authors"]
    if not isinstance(authors, list) or not authors:
        raise ValueError("authors: 1人以上が必要")
    author_ids = [nonempty(x, "authors").casefold() for x in authors]
    if len(set(author_ids)) != len(author_ids):
        raise ValueError("authors: 担当者IDが重複")
    reviewer = nonempty(data["reviewer"], "reviewer").casefold()
    independent = data["independent_initial_review"]
    if type(independent) is not bool:
        raise ValueError("independent_initial_review: 真偽値が必要")

    holds = []
    if digest != draft_sha256:
        holds.append("結論案がレビュー対象から変更されている")
    if reviewer in author_ids:
        holds.append("レビュー担当者が結論案の作成者と重複")
    if not independent:
        holds.append("結論案提示前の独立確認が未実施")

    checks = object_fields(data["checks"], set(CHECKS), "checks")
    for name in CHECKS:
        check = object_fields(checks[name], {"status", "note"}, f"checks.{name}")
        nonempty(check["note"], f"checks.{name}.note")
        if check["status"] not in ("pass", "hold"):
            raise ValueError(f"checks.{name}.status: pass または hold")
        if check["status"] == "hold":
            holds.append(f"点検 {name} が保留")

    claims = data["claims"]
    if not isinstance(claims, list) or not claims:
        raise ValueError("claims: 結論を左右する主張を1件以上記録する")
    seen = set()
    critical_count = 0
    for index, raw in enumerate(claims, 1):
        claim = object_fields(raw, {"id", "statement", "critical", "status", "evidence", "note"},
                              f"claims[{index}]")
        claim_id = nonempty(claim["id"], "claim.id")
        if claim_id in seen:
            raise ValueError("claim.id: 重複")
        seen.add(claim_id)
        nonempty(claim["statement"], "claim.statement")
        nonempty(claim["note"], "claim.note")
        if type(claim["critical"]) is not bool:
            raise ValueError("claim.critical: 真偽値が必要")
        if claim["critical"]:
            critical_count += 1
        status = claim["status"]
        if status not in ("confirmed", "contradicted", "unverified"):
            raise ValueError("claim.status: confirmed / contradicted / unverified")
        evidence = claim["evidence"]
        if not isinstance(evidence, list):
            raise ValueError("claim.evidence: 参照先の一覧が必要")
        for ref in evidence:
            nonempty(ref, "claim.evidence")
        if status in ("confirmed", "contradicted") and not evidence:
            raise ValueError("確認または反証した主張には根拠の参照が必要")
        if status == "contradicted" or (claim["critical"] and status != "confirmed"):
            holds.append(f"主張 {index} が未解消")
    if critical_count == 0:
        holds.append("重要な主張が1件も指定されていない")
    return holds


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("--draft", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        body = args.draft.read_bytes()
        if not body.strip():
            raise ValueError("空の結論案")
        record = json.loads(args.review.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        holds = check_review(record, hashlib.sha256(body).hexdigest())
    except (OSError, UnicodeError, ValueError) as err:
        print(f"入力エラー: {err}", file=sys.stderr)
        return 2
    if holds:
        print("保留（判断・実行に進まない）")
        for reason in holds:
            print(f"- {reason}")
        return 1
    print("記録の点検OK（内容の正しさ・承認・権限は保証しない）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
