"""偽の herdr の応答の形を、実物の記録（fixtures/herdr/responses.json）と照らす。

偽物が実物と違う形を返すと、テストは通るのに実機で止まる（playbooks/lessons.md L-017）。
偽の herdr は、応答を返す前に assert_real_shape を通す。

- 偽物にある項目は、実物にもあり、型も同じであること（入れ子の中まで見る）。
- 偽物に無い項目は咎めない（使わない項目まで写させないため）。偽物に足りない項目を
  道具が読むときは、その道具のテストで気づくようにする。
"""

from __future__ import annotations

import json
from pathlib import Path

RECORDED: dict[str, dict | None] = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "herdr" / "responses.json").read_text(encoding="utf-8")
)["responses"]


def _type(value: object) -> str:
    # JSON の整数と小数は区別しない（0 と 0.5 はどちらも number）
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return "number"
    return type(value).__name__


def mismatches(fake: object, real: object, where: str = "") -> list[str]:
    """fake の形が real と違う所を返す。無ければ空。"""
    if _type(fake) != _type(real):
        return [f"{where or '全体'}: 偽物は {_type(fake)}、実物は {_type(real)}"]
    found: list[str] = []
    if isinstance(fake, dict) and isinstance(real, dict):
        for key, value in fake.items():
            path = f"{where}.{key}" if where else key
            if key not in real:
                found.append(f"{path}: 実物に無い項目")
            else:
                found += mismatches(value, real[key], path)
    elif isinstance(fake, list) and isinstance(real, list) and fake:
        if not real:
            return [f"{where}: 実物の記録の配列が空で、要素の形を照らせない"]
        for i, value in enumerate(fake):
            found += mismatches(value, real[0], f"{where}[{i}]")
    return found


def merged(value: object) -> object:
    """配列を、全要素の項目を合わせた1件にする（agent_session などは無いペインもあるため）。"""
    if isinstance(value, dict):
        return {k: merged(v) for k, v in value.items()}
    if isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
        one: dict = {}
        for item in value:
            for k, v in item.items():
                one[k] = merged([one[k], v])[0] if isinstance(one.get(k), dict) and isinstance(v, dict) \
                    else one.get(k, v)
        return [merged(one)]
    return value


def assert_real_shape(args: list[str], data: object) -> None:
    """herdr のコマンド args への偽の応答 data が、実物の形と合わなければ AssertionError。"""
    command = " ".join(args[:2])
    if command not in RECORDED:
        raise AssertionError(f"herdr {command} の実物の応答が記録に無い。実機で確かめて responses.json に足す")
    found = mismatches(data, RECORDED[command])
    if found:
        raise AssertionError(f"偽の herdr {command} が実物と違う: " + "／".join(found))
