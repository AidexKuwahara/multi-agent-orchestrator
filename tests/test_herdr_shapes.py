#!/usr/bin/env python3
"""偽の herdr を実物の形と照らす道具（herdr_shapes.py）の unittest。

実物との照合は、herdr を更新したときに手で動かす（読み取りのコマンドだけを呼ぶ）:

    MAO_LIVE_HERDR=1 python3 -m unittest tests.test_herdr_shapes
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import herdr_shapes as hs  # noqa: E402


def _list(**pane: object) -> dict:
    return {"result": {"panes": [pane]}}


class MismatchTest(unittest.TestCase):
    def test_accepts_subset_of_real_shape(self) -> None:
        hs.assert_real_shape(["pane", "list"], _list(pane_id="w1:p1", agent_status="idle"))
        hs.assert_real_shape(["pane", "list"], {"result": {"panes": []}})

    def test_rejects_session_as_string(self) -> None:
        # 台帳 c0015 の失敗そのもの
        with self.assertRaisesRegex(AssertionError, r"agent_session: 偽物は str、実物は dict"):
            hs.assert_real_shape(["pane", "list"], _list(pane_id="w1:p1", agent_session="sess-1"))

    def test_rejects_key_that_real_does_not_have(self) -> None:
        with self.assertRaisesRegex(AssertionError, r"panes\[0\]\.agent_name: 実物に無い項目"):
            hs.assert_real_shape(["pane", "list"], _list(pane_id="w1:p1", agent_name="x"))
        with self.assertRaisesRegex(AssertionError, r"pane\.label: 実物に無い項目"):
            hs.assert_real_shape(["pane", "split"], {"result": {"pane": {"pane_id": "w1:p2", "label": "x"}}})

    def test_rejects_wrong_nested_key(self) -> None:
        with self.assertRaisesRegex(AssertionError, r"agent_session\.id: 実物に無い項目"):
            hs.assert_real_shape(["pane", "list"], _list(agent_session={"id": "x"}))

    def test_bool_is_not_a_number(self) -> None:
        self.assertTrue(hs.mismatches({"a": True}, {"a": 1}))
        self.assertFalse(hs.mismatches({"a": 1}, {"a": 0.5}))

    def test_empty_recorded_list_is_not_a_pass(self) -> None:
        self.assertTrue(hs.mismatches([{"nope": 1}], [], "panes"))
        self.assertFalse(hs.mismatches([], [], "panes"))

    def test_merged_keeps_keys_from_every_element(self) -> None:
        self.assertEqual(hs.merged({"p": [{"a": 1}, {"a": 2, "b": "x"}]}), {"p": [{"a": 1, "b": "x"}]})
        self.assertEqual(hs.merged([{"s": {"a": 1}}, {"s": {"a": 1, "b": 2}}]), [{"s": {"a": 1, "b": 2}}])

    def test_unrecorded_command_is_an_error(self) -> None:
        with self.assertRaisesRegex(AssertionError, "記録に無い"):
            hs.assert_real_shape(["pane", "new-command"], {})


@unittest.skipUnless(os.environ.get("MAO_LIVE_HERDR") == "1", "実物の herdr との照合は手で動かす")
class LiveShapeTest(unittest.TestCase):
    """記録した形が、今の herdr でも変わっていないこと（読み取りの3つだけ。split・start は操作なので呼ばない）。"""

    def live(self, *args: str) -> dict:
        out = subprocess.run(["herdr", *args], capture_output=True, text=True, check=True, timeout=20)
        return json.loads(out.stdout)

    def test_read_only_commands(self) -> None:
        pane = self.live("pane", "list")["result"]["panes"][0]["pane_id"]
        for args in (["pane", "list"], ["pane", "layout", "--pane", pane],
                     ["pane", "process-info", "--pane", pane]):
            with self.subTest(command=args[:2]):
                now = self.live(*args)
                hs.assert_real_shape(args, now)  # 増えた項目・型の違い
                # 消えた項目。splits はペインが1つのタブでは空なので、空のときは照らさない
                recorded = hs.RECORDED[" ".join(args[:2])]
                gone = [m for m in hs.mismatches(recorded, hs.merged(now)) if not ("splits" in m and "配列が空" in m)]
                self.assertEqual(gone, [], "記録にあって今の実物に無い")


if __name__ == "__main__":
    unittest.main()
