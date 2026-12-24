#!/usr/bin/env python3
"""tools/deliver.py（渡す物の版の控えと違い）のテスト。"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import deliver  # noqa: E402


class DeliverTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.dir = self.base / "渡す物"
        (self.dir / "images").mkdir(parents=True)
        self.write("a.md", "一\n二\n")
        self.write("b.md", "消す\n")
        (self.dir / "images" / "x.png").write_bytes(b"\x89PNG\0\1")

    def write(self, name: str, text: str) -> None:
        (self.dir / name).write_text(text, encoding="utf-8")

    def run_(self, cmd: str, *argv: object) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = deliver.main([cmd, str(self.dir), *map(str, argv)])
        return rc, out.getvalue(), err.getvalue()

    def test_versions_diff_and_restore(self) -> None:
        self.assertEqual(self.run_("diff")[0], 1)  # まだ版が無い
        self.assertEqual(self.run_("snap", "--note", "1回目")[0], 0)
        self.assertEqual(self.run_("diff")[0], 0)
        self.assertIn("作らない", self.run_("snap")[1])
        self.write("a.md", "一\n三\n四\n")
        (self.dir / "b.md").unlink()
        self.write("c.md", "新しい\n")
        (self.dir / "images" / "x.png").rename(self.dir / "images" / "y.png")
        rc, out, _ = self.run_("diff", "--text")
        self.assertEqual(rc, 3)
        self.assertIn("足した 1、直した 1、名前を変えた 1、消した 1", out)
        self.assertIn("a.md（+2 −1 行）", out)
        self.assertIn("images/x.png → images/y.png", out)
        self.assertIn("\n+三\n", out)
        self.run_("snap", "--note", "2回目")
        self.assertEqual(self.run_("diff", "--from", "v1", "--to", "v2")[0], 3)
        self.assertEqual(len(self.run_("list")[1].splitlines()), 2)
        old = self.base / "前の版"
        self.assertEqual(self.run_("restore", "v1", "--out", old)[0], 0)
        self.assertEqual((old / "a.md").read_text(encoding="utf-8"), "一\n二\n")
        self.assertEqual(self.run_("verify", "v1", "--against", old)[0], 0)
        self.assertEqual(self.run_("restore", "v1", "--out", old)[0], 1)  # ある物には書かない
        self.assertEqual(self.run_("restore", "v1", "--out", self.dir / "中")[0], 1)
        self.assertEqual((self.dir / "a.md").read_text(encoding="utf-8"), "一\n三\n四\n")

    def test_markdown_rule_lines_are_counted(self) -> None:
        self.write("a.md", "-- 前\n++ 前\n")
        self.run_("snap")
        self.write("a.md", "-- 後\n++ 後\n")
        self.assertIn("a.md（+2 −2 行）", self.run_("diff")[1])

    def test_secrets_and_links_stop_the_snapshot(self) -> None:
        self.write(".env", "X=1\n")
        (self.dir / "link").symlink_to(self.base)
        rc, _, err = self.run_("snap")
        self.assertEqual(rc, 1)
        self.assertIn(".env（認証情報らしい名前）", err)
        self.assertIn("link（リンク）", err)
        self.assertEqual(self.run_("snap", "--skip-refused")[0], 0)
        kept = json.loads((self.base / "渡す物.versions" / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(kept["versions"][0]["files"]), ["a.md", "b.md", "images/x.png"])

    def test_store_inside_the_folder_is_refused(self) -> None:
        self.assertEqual(self.run_("snap", "--store", self.dir / "控え")[0], 1)
        self.assertFalse((self.dir / "控え").exists())

        self.assertEqual(self.run_("snap", "--store", self.base)[0], 1)  # 渡すフォルダを含む置き場
        other = self.base / "別の物"
        other.mkdir()
        (other / "z.md").write_text("z", encoding="utf-8")
        store = self.base / "共用"
        self.assertEqual(self.run_("snap", "--store", store)[0], 0)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(deliver.main(["snap", str(other), "--store", str(store)]), 1)
        self.assertIn("別のフォルダの控え", err.getvalue())

    def test_secret_names(self) -> None:
        for name in ("prod.env", "server.key.bak", "a.pem", "id_dsa", ".npmrc", "wp-config.php", "Secrets.yml"):
            self.assertTrue(deliver.is_secret_name(name), name)
        for name in (".env.example", "keyboard.md", "id.md", "environment.md"):
            self.assertFalse(deliver.is_secret_name(name), name)

    def test_git_names_are_skipped(self) -> None:
        self.write(".git", "gitdir: x\n")
        (self.dir / "images" / ".git").mkdir()
        (self.dir / "images" / ".git" / "config").write_text("x", encoding="utf-8")
        self.assertEqual(sorted(deliver.collect(self.dir)[0]), ["a.md", "b.md", "images/x.png"])

    def test_change_while_copying_is_noticed(self) -> None:
        store = deliver.Store(self.dir, None)
        files = deliver.collect(self.dir)[0]
        self.write("a.md", "途中で変わった\n")
        with self.assertRaises(deliver.InputError):
            store.add(files, "")
        self.assertEqual(store.versions(), [])

    def test_two_snapshots_at_once_keep_both(self) -> None:
        # 片方が置き場を使っている間、もう片方は待つ
        store = deliver.Store(self.dir, None)
        with store.lock():
            proc = subprocess.Popen([sys.executable, str(ROOT / "tools" / "deliver.py"), "snap", str(self.dir)],
                                    stdout=subprocess.DEVNULL)
            with self.assertRaises(subprocess.TimeoutExpired):
                proc.wait(timeout=0.5)
            store.add({"a.md": deliver.collect(self.dir)[0]["a.md"]}, "先")
        self.assertEqual(proc.wait(timeout=10), 0)
        self.assertEqual([v["id"] for v in store.versions()], ["v1", "v2"])

    def test_bad_index_and_escaping_path_are_refused(self) -> None:
        self.run_("snap")
        index = self.base / "渡す物.versions" / "index.json"
        good = json.loads(index.read_text(encoding="utf-8"))
        good["versions"][0]["files"] = {"../外.md": "0" * 64}
        index.write_text(json.dumps(good), encoding="utf-8")
        rc, _, err = self.run_("restore", "v1", "--out", self.base / "出す")
        self.assertEqual(rc, 1)
        self.assertIn("正しくないパス", err)
        for bad in (b"[]", b'{"format": "x"}', b'{"format": "kenja/deliver"}', b"\xff\xfe"):
            index.write_bytes(bad)
            self.assertEqual(self.run_("list")[0], 1)

    def test_damaged_store_is_noticed(self) -> None:
        self.run_("snap")
        for f in (self.base / "渡す物.versions" / "objects").iterdir():
            f.write_bytes(b"x")
        out = self.base / "出す"
        self.assertEqual(self.run_("restore", "v1", "--out", out)[0], 1)
        self.assertFalse(out.exists())
        self.write("a.md", "次の版\n")
        self.assertEqual(self.run_("snap")[0], 0)  # 壊れた控えは、同じ中身が手元にあれば書き直す
        self.assertEqual(self.run_("restore", "v2", "--out", out)[0], 0)

    def test_verify_against_a_commit(self) -> None:
        repo = self.base / "repo"
        self.run_("snap")
        self.assertEqual(self.run_("restore", "v1", "--out", repo / "site" / "content")[0], 0)

        def git(*argv: str) -> None:
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", "-c", "commit.gpgsign=false",
                            "-c", "core.hooksPath=/dev/null", "-c", "core.autocrlf=false", *argv],
                           cwd=repo, check=True, capture_output=True)
        git("init", "-q")
        git("add", ".")
        git("commit", "-qm", "x")
        where = ["--git", repo, "--path", "site/content"]
        self.assertEqual(self.run_("verify", "v1", *where, "--rev", "HEAD")[0], 0)
        self.assertEqual(self.run_("verify", "v1", "--git", repo / "site", "--path", "site/content", "--rev", "HEAD")[0], 0)
        (repo / "site" / "content" / "a.md").write_text("相手が直した\n", encoding="utf-8")
        self.assertEqual(self.run_("verify", "v1", *where, "--rev", "HEAD")[0], 0)  # コミットの中身だけを見る
        git("commit", "-qam", "y")
        rc, out, _ = self.run_("verify", "v1", *where, "--rev", "HEAD")
        self.assertEqual(rc, 3)
        self.assertIn("中身が違う：a.md", out)
        self.assertEqual(self.run_("verify", "v1", *where)[0], 1)
        self.assertEqual(self.run_("verify", "v1", *where, "--rev=--help")[0], 1)
        empty = self.base / "空"
        subprocess.run(["git", "init", "-q", str(empty)], check=True, capture_output=True)
        with mock.patch.dict(os.environ, {"GIT_DIR": str(empty / ".git")}):  # 環境変数より --git が優先
            self.assertEqual(self.run_("verify", "v1", *where, "--rev", "HEAD~1")[0], 0)
        (repo / "site" / "content" / "l").symlink_to("a.md")
        (repo / "site" / "content" / "a.md").write_text("一\n二\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-qm", "z")
        rc, out, _ = self.run_("verify", "v1", *where, "--rev", "HEAD")
        self.assertEqual(rc, 3)
        self.assertIn("見ていない：l（リンク）", out)
        self.assertEqual(self.run_("verify", "v1", "--against", repo / "site" / "content")[0], 3)
        self.assertEqual(self.run_("verify", "v1", *where, "--rev", "nai")[0], 1)


if __name__ == "__main__":
    unittest.main()
