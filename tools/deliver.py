#!/usr/bin/env python3
"""渡す物（フォルダ）の版を控え、版どうしの違いを出し、相手に届いた物と同じかを確かめる。

成果物を渡す・直して渡し直す仕事で、手で写しを取り、比べる手間と取り違えを減らす。

    python3 tools/deliver.py snap <フォルダ> --note "1回目"       # 今の中身を v1 として控える
    python3 tools/deliver.py diff <フォルダ>                      # 最後の版から今まで、何が変わったか
    python3 tools/deliver.py diff <フォルダ> --from v1 --to v2 --text   # 版どうし。--text で文の違いも出す
    python3 tools/deliver.py list <フォルダ>                      # 版の一覧
    python3 tools/deliver.py restore <フォルダ> v1 --out <新しいフォルダ>  # 前の版を別の場所に取り出す
    python3 tools/deliver.py verify <フォルダ> v2 --against <相手のフォルダ>
    python3 tools/deliver.py verify <フォルダ> v2 --git <リポジトリ> --rev <コミット> --path <その中のパス>

- 控えは <フォルダ>.versions/ に置く（--store で変えられる）。同じ中身のファイルは1つだけ持つ。
- 渡すフォルダそのものは、読むだけで変えない。restore も元のフォルダには書かない。
- リンク（symlink）と、認証情報らしい名前のファイル（.env、*.pem、*.key、id_rsa など）は控えない。
  あれば名前を出して止まる。渡す物から外すか、要らないと分かっていれば --skip-refused で除いて続ける。
- .git と __pycache__ は見ない。実行の印などの権限と、空のフォルダは控えない。
- 控えは案件の中身そのものなので、git に載る場所に置かない（.local/ か一時領域）。

終了コード
    0  成功。diff・verify では「違いなし」
    1  入力の誤り・控えられないファイルがある
    3  diff・verify で違いがある。verify では、相手の側に見ていない物（リンクなど）があるときも
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import difflib
import fcntl
import fnmatch
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Callable, Iterator

SKIP_NAMES = {".git", "__pycache__"}  # worktree では .git がファイルのこともある
SECRET_NAMES = (".env", ".env.*", "*.env", ".envrc", "*.pem", "*.key", "*.key.*", "*.p8", "*.p12", "*.pfx", "*.jks",
                "*.keystore", "*.kdbx", "*.ppk", "id_rsa*", "id_dsa*", "id_ed25519*", "id_ecdsa*", "credentials",
                "credentials.*", ".git-credentials", ".netrc", ".pgpass", ".npmrc", ".pypirc", ".htpasswd",
                "secrets.*", "token.json", "service-account*.json", "wp-config.php")
SAMPLE_NAMES = (".env.example", ".env.sample", ".env.template")
FORMAT = "kenja/deliver"

Files = dict[str, str]  # 相対パス → sha256


class InputError(Exception):
    pass


def is_secret_name(name: str) -> bool:
    low = name.lower()
    return low not in SAMPLE_NAMES and any(fnmatch.fnmatchcase(low, p) for p in SECRET_NAMES)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def collect(folder: Path) -> tuple[Files, list[str]]:
    """(ファイルごとの sha256, 控えられないもの) を返す。"""
    if not folder.is_dir():
        raise InputError(f"フォルダが無い：{folder}")
    files: Files = {}
    refused: list[str] = []
    for base, dirs, names in os.walk(folder, onerror=_raise):
        here = Path(base)
        for d in list(dirs):
            if d not in SKIP_NAMES and (here / d).is_symlink():
                refused.append(f"{(here / d).relative_to(folder).as_posix()}（リンク）")
        dirs[:] = sorted(d for d in dirs if d not in SKIP_NAMES and not (here / d).is_symlink())
        for name in sorted(names):
            if name in SKIP_NAMES:
                continue
            path = here / name
            rel = path.relative_to(folder).as_posix()
            if path.is_symlink():
                refused.append(f"{rel}（リンク）")
            elif not path.is_file():
                refused.append(f"{rel}（普通のファイルでない）")
            elif is_secret_name(name):
                refused.append(f"{rel}（認証情報らしい名前）")
            else:
                files[rel] = digest(path.read_bytes())
    return files, refused


def _raise(err: OSError) -> None:
    raise InputError(f"読めないフォルダがある：{err}")


# ---------------------------------------------------------------- 控えの置き場


class Store:
    def __init__(self, folder: Path, where: Path | None) -> None:
        self.folder = folder.resolve()
        self.root = (where or self.folder.with_name(self.folder.name + ".versions")).resolve()
        if self.root == self.folder or self.folder in self.root.parents or self.root in self.folder.parents:
            raise InputError("控えの置き場と渡すフォルダは、片方がもう片方の中にあってはいけない")
        self.index = self.root / "index.json"

    def versions(self) -> list[dict]:
        if not self.index.exists():
            return []
        try:
            data = json.loads(self.index.read_text(encoding="utf-8"))
        except ValueError as err:  # JSON でない、UTF-8 でない
            raise InputError(f"控えの一覧を読めない：{self.index}（{err}）") from err
        if not isinstance(data, dict) or data.get("format") != FORMAT or not isinstance(data.get("versions"), list):
            raise InputError(f"控えの一覧の形式が違う：{self.index}")
        if data.get("folder") != str(self.folder):
            raise InputError(f"この置き場は別のフォルダの控え：{data.get('folder')}（--store を分ける）")
        return data["versions"]

    @contextlib.contextmanager
    def lock(self) -> Iterator[None]:
        """同時に2つ控えると版が消えるので、1つずつにする。"""
        self.root.mkdir(parents=True, exist_ok=True)
        with (self.root / ".lock").open("w") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            yield

    def get(self, name: str) -> dict:
        for v in self.versions():
            if v["id"] == name:
                return v
        have = "・".join(v["id"] for v in self.versions()) or "なし"
        raise InputError(f"版 {name} が無い（ある版：{have}）")

    def blob(self, sha: str) -> bytes:
        data = (self.root / "objects" / sha).read_bytes()
        if digest(data) != sha:
            raise InputError(f"控えの中身が壊れている：{sha[:12]}")
        return data

    def add(self, files: Files, note: str) -> dict:
        objects = self.root / "objects"
        objects.mkdir(parents=True, exist_ok=True)
        for rel, sha in files.items():
            target = objects / sha
            if not target.exists() or digest(target.read_bytes()) != sha:  # 壊れた控えは書き直す
                data = (self.folder / rel).read_bytes()
                if digest(data) != sha:
                    raise InputError(f"控えている間に中身が変わった：{rel}（書き終わってからやり直す）")
                part = target.with_suffix(".part")
                part.write_bytes(data)
                part.replace(target)
        rows = self.versions()
        row = {"id": f"v{len(rows) + 1}", "at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
               "note": note, "files": files}
        part = self.index.with_suffix(".part")
        part.write_text(json.dumps({"format": FORMAT, "folder": str(self.folder), "versions": rows + [row]},
                                   indent=1, sort_keys=True), encoding="utf-8")
        part.replace(self.index)
        return row


# ---------------------------------------------------------------- 比べる


def compare(old: Files, new: Files) -> dict[str, list]:
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    changed = sorted(p for p in set(old) & set(new) if old[p] != new[p])
    moved = []
    for a in list(added):  # 中身が同じで名前だけ変わった物
        twin = next((r for r in removed if old[r] == new[a]), None)
        if twin:
            moved.append((twin, a))
            added.remove(a)
            removed.remove(twin)
    return {"added": added, "removed": removed, "changed": changed, "moved": moved}


def as_text(data: bytes) -> list[str] | None:
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return None


def show(delta: dict[str, list], read_old: Callable[[str], bytes], read_new: Callable[[str], bytes],
         text: bool) -> int:
    """違いを出し、違いの数を返す。"""
    total = sum(len(v) for v in delta.values())
    print(f"足した {len(delta['added'])}、直した {len(delta['changed'])}、名前を変えた {len(delta['moved'])}、"
          f"消した {len(delta['removed'])}")
    bodies = []
    for p in delta["added"]:
        print(f"- 足した：{p}")
    for p in delta["changed"]:
        a, b = as_text(read_old(p)), as_text(read_new(p))
        if a is None or b is None:
            print(f"- 直した：{p}（文でないファイル）")
            continue
        lines = list(difflib.unified_diff(a, b, f"前/{p}", f"後/{p}", lineterm="", n=1))
        plus = sum(1 for x in lines[2:] if x.startswith("+"))
        minus = sum(1 for x in lines[2:] if x.startswith("-"))
        print(f"- 直した：{p}（+{plus} −{minus} 行）" if lines else f"- 直した：{p}（改行の違いだけ）")
        bodies += lines
    for a, b in delta["moved"]:
        print(f"- 名前を変えた：{a} → {b}")
    for p in delta["removed"]:
        print(f"- 消した：{p}")
    if text and bodies:
        print("\n" + "\n".join(bodies))
    return total


def git_files(repo: Path, rev: str, path: str) -> tuple[Files, list[str]]:
    """リポジトリのある時点の path の下の (中身, 見ていない物)。作業フォルダも git の状態も変えない。"""
    if rev.startswith("-"):
        raise InputError(f"--rev が正しくない：{rev}")
    prefix = path.strip("/")
    # GIT_DIR などがあると -C より優先され、別のリポジトリを見てしまう。足りない中身も取りに行かせない
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {"GIT_NO_LAZY_FETCH": "1"}

    def run(*argv: str, data: bytes | None = None) -> bytes:
        res = subprocess.run(["git", "-C", str(repo), *argv], input=data, env=env, capture_output=True, check=False)
        if res.returncode != 0:
            raise InputError(f"git {argv[0]} が失敗した：{res.stderr.decode('utf-8', 'replace').strip()}")
        return res.stdout

    entries = []
    unseen = []
    # --full-tree：リポジトリの中のどこで実行しても、パスを根元から数える
    argv = ["ls-tree", "-r", "-z", "--full-tree", rev] + (["--", prefix] if prefix else [])
    for row in run(*argv).split(b"\0"):
        if row:
            meta, name = row.split(b"\t", 1)
            mode, kind, sha = meta.decode().split()
            full = PurePosixPath(name.decode("utf-8", "surrogateescape"))
            rel = full.relative_to(prefix).as_posix() if prefix and str(full) != prefix else full.as_posix()
            if SKIP_NAMES & set(full.parts):
                continue
            if kind != "blob" or mode == "120000":
                unseen.append(f"{rel}（{'リンク' if kind == 'blob' else 'サブモジュール'}）")
            elif is_secret_name(full.name):
                unseen.append(f"{rel}（認証情報らしい名前）")
            else:
                entries.append((rel, sha))
    if not entries:
        raise InputError(f"{rev} の {path or '根元'} にファイルが無い")
    out: Files = {}
    stream, pos = run("cat-file", "--batch", data="".join(s + "\n" for _, s in entries).encode()), 0
    for rel, _ in entries:
        end = stream.index(b"\n", pos)
        head = stream[pos:end].split()
        if len(head) != 3:
            raise InputError(f"中身を読めない：{rel}（手元に無い。リポジトリを取り直す）")
        size = int(head[2])
        out[rel] = digest(stream[end + 1:end + 1 + size])
        pos = end + 1 + size + 1
    return out, unseen


# ---------------------------------------------------------------- コマンド


def current(folder: Path, skip_refused: bool) -> Files:
    files, refused = collect(folder)
    if refused:
        text = "\n".join(f"  - {r}" for r in refused)
        if not skip_refused:
            raise InputError(f"渡す物に、控えられないファイルがある：\n{text}\n外すか、除いてよければ --skip-refused を付ける")
        print(f"注意：次は除いた\n{text}", file=sys.stderr)
    return files


def cmd_snap(args: argparse.Namespace) -> int:
    store = Store(args.folder, args.store)
    files = current(args.folder, args.skip_refused)
    if not files:
        raise InputError("フォルダが空")
    with store.lock():
        rows = store.versions()
        if rows and rows[-1]["files"] == files:
            print(f"{rows[-1]['id']} と同じなので、新しい版は作らない")
            return 0
        row = store.add(files, args.note)
    print(f"{row['id']} を控えた（{len(files)} ファイル、置き場 {store.root}）")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    rows = Store(args.folder, args.store).versions()
    for v in rows:
        print(f"{v['id']}  {v['at']}  {len(v['files'])} ファイル  {v['note']}")
    if not rows:
        print("まだ版が無い")
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    store = Store(args.folder, args.store)
    rows = store.versions()
    if not rows:
        raise InputError("まだ版が無い（先に snap する）")
    old = store.get(args.from_ or rows[-1]["id"])
    if args.to:
        new = store.get(args.to)["files"]
        read_new = lambda p: store.blob(new[p])  # noqa: E731
    else:
        new = current(args.folder, args.skip_refused)
        read_new = lambda p: (args.folder / p).read_bytes()  # noqa: E731
    print(f"{old['id']} → {args.to or '今'}")
    return 3 if show(compare(old["files"], new), lambda p: store.blob(old["files"][p]), read_new, args.text) else 0


def cmd_restore(args: argparse.Namespace) -> int:
    store = Store(args.folder, args.store)
    version = store.get(args.version)
    if store.folder in args.out.resolve().parents:
        raise InputError("渡すフォルダの中には取り出せない")
    for rel in version["files"]:
        if PurePosixPath(rel).is_absolute() or ".." in PurePosixPath(rel).parts:
            raise InputError(f"控えの一覧に正しくないパスがある：{rel}")
    try:
        args.out.mkdir(parents=True)
    except FileExistsError as err:
        raise InputError(f"取り出す先がもうある：{args.out}（新しいフォルダを指定する）") from err
    try:
        for rel, sha in version["files"].items():
            target = args.out / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(store.blob(sha))
    except (OSError, InputError):
        shutil.rmtree(args.out, ignore_errors=True)  # いま自分が作ったフォルダだけを消す
        raise
    print(f"{args.version} を {args.out} に取り出した（{len(version['files'])} ファイル）")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    version = Store(args.folder, args.store).get(args.version)["files"]
    if args.against:
        other, unseen = collect(args.against)
    elif args.git:
        if not args.rev:
            raise InputError("--git には --rev（コミット）が要る")
        other, unseen = git_files(args.git, args.rev, args.path)
    else:
        raise InputError("--against か --git のどちらかが要る")
    delta = compare(version, other)
    names = {"added": "相手にだけある", "removed": "相手に無い", "changed": "中身が違う"}
    count = sum(len(v) for v in delta.values())
    print(f"{args.version}（{len(version)} ファイル）と相手（{len(other)} ファイル）：" + ("同じ" if not count else f"違い {count}")
          + (f"。ただし、相手の側に見ていない物が {len(unseen)}" if unseen else ""))
    for key, label in names.items():
        for p in delta[key]:
            print(f"- {label}：{p}")
    for a, b in delta["moved"]:
        print(f"- 名前が違う：{a} → {b}")
    for u in unseen:
        print(f"- 見ていない：{u}")
    return 3 if count or unseen else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="渡す物の版の控えと違い")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(name: str, text: str) -> argparse.ArgumentParser:
        c = sub.add_parser(name, help=text)
        c.add_argument("folder", type=Path)
        c.add_argument("--store", type=Path, help="控えの置き場（既定は <フォルダ>.versions）")
        return c

    c = common("snap", "今の中身を新しい版として控える")
    c.add_argument("--note", default="")
    c.add_argument("--skip-refused", action="store_true")
    common("list", "版の一覧")
    c = common("diff", "版どうし、または最後の版と今の違い")
    c.add_argument("--from", dest="from_")
    c.add_argument("--to")
    c.add_argument("--text", action="store_true", help="文の違いも出す")
    c.add_argument("--skip-refused", action="store_true")
    c = common("restore", "前の版を新しいフォルダに取り出す")
    c.add_argument("version")
    c.add_argument("--out", type=Path, required=True)
    c = common("verify", "相手に届いた物が、その版と同じかを確かめる")
    c.add_argument("version")
    g = c.add_mutually_exclusive_group(required=True)
    g.add_argument("--against", type=Path)
    g.add_argument("--git", type=Path)
    c.add_argument("--rev")
    c.add_argument("--path", default="")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return {"snap": cmd_snap, "list": cmd_list, "diff": cmd_diff,
                "restore": cmd_restore, "verify": cmd_verify}[args.cmd](args)
    except (InputError, OSError, UnicodeError) as err:
        print(f"deliver: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
