#!/usr/bin/env python3
"""km_swap — KM 은 사용자가 열어 둘 수 있는 파일을 지우지도, 그 속을 다시 쓰지도 않는다.

바꾸는 동안의 모든 순간에, 그리고 다 바꾼 한참 뒤에도 사용자가 저장한 글이 노트나 .km-kept 에 남는가 · 어느 순간에 끊겨도 노트가 있는가 ·
서로 바꾸는 기능이 없는 디스크에서는 원래 파일에 손대지 않는가 · 남긴 파일이 검색 · 색인 · 가져오기 · git 에서 빠지는가.
표준 라이브러리만 · 임시 폴더만 쓴다.
"""
import contextlib
import io
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = str(ROOT / "scripts")
sys.path.insert(0, SCRIPTS)
sys.dont_write_bytecode = True
import km_config  # noqa: E402
import km_delegation_gate as gate  # noqa: E402
import km_fts5_ws as fts  # noqa: E402
import km_swap as sw  # noqa: E402

OLD, NEW, MINE = b"old\n", "새 글\n".encode(), "내가 저장한 글\n".encode()
HAS_SWAP = sys.platform == "darwin" or sys.platform.startswith("linux")
real_call = sw._call


def no_disk(*a):
    """서로 바꾸기도 덮지 않는 이름 바꾸기도 없는 디스크"""
    return None


def no_link(*a, **k):
    raise OSError(45, "하드 링크 없음")


class Swap(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp(prefix="km swap ")).resolve()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.v = self.d / "내 볼트"
        self.v.mkdir()
        self.note = self.v / "노트.md"
        self.note.write_bytes(OLD)

    def texts(self):
        """볼트에 있는 글 모두(남긴 것까지) → {상대 자리: 글}. 남긴 자리의 기록 파일은 뺀다."""
        return {str(p.relative_to(self.v)): p.read_bytes() for p in self.v.rglob("*") if p.is_file() and p.name not in (".gitignore", "info.json", "told")}

    def fresh(self):
        shutil.rmtree(self.v)
        self.v.mkdir()
        self.note.write_bytes(OLD)

    @unittest.skipUnless(HAS_SWAP, "서로 바꾸는 기능이 없는 컴퓨터")
    def test_every_moment(self):
        """바꾸는 동안의 순간마다 하나씩: 사용자가 저장함(제자리에 쓰기 · 새 파일로 갈아 끼우기 · 앞서 연 채로) · 끊김. 연 채로 있던 것은 다 끝난 뒤에 한 번 더 쓴다."""
        names = ("read", "_call", "dress", "_write", "_note_info", "_drop", "_side")
        real = {n: getattr(sw, n) for n in names}
        for disk in ("서로 바꿈", "못 바꿈"):
            for what in ("저장", "갈아 끼움", "연 채로", "끊김", "중단"):      # 끊김 = 그대로 꺼짐 · 중단 = Ctrl-C(뒤의 치우기는 돈다)
                n, fired = 0, True
                while fired:
                    self.fresh()
                    inode = self.note.stat().st_ino
                    held = open(self.note, "r+b", buffering=0) if what in ("연 채로", "끊김", "중단") else None
                    count, fired, dead = 0, False, False

                    def step():
                        nonlocal count, fired, dead
                        if dead:
                            raise KeyboardInterrupt
                        if count == n:
                            fired = True
                            count += 1
                            if what in ("끊김", "중단"):
                                dead = what == "끊김"
                                raise KeyboardInterrupt
                            if what == "연 채로":
                                held.seek(0)
                                held.write(MINE)
                                held.truncate()
                            elif what == "저장":
                                self.note.write_bytes(MINE)
                            else:
                                other = self.v / ".편집기 임시"
                                other.write_bytes(MINE)
                                os.replace(other, self.note)
                            return
                        count += 1

                    def wrap(name):
                        def go(*a, **k):
                            step()
                            out = None if name == "_call" and disk == "못 바꿈" else real[name](*a, **k)
                            step()
                            return out
                        return go
                    with contextlib.ExitStack() as on:
                        for name in names:
                            on.enter_context(mock.patch.object(sw, name, wrap(name)))
                        try:
                            how, kept = sw.swap(str(self.note), NEW, lambda b: b == OLD, str(self.v))
                        except KeyboardInterrupt:
                            how = kept = None
                    with self.subTest(disk=disk, what=what, n=n):
                        got = self.texts()
                        self.assertIn("노트.md", got, "노트의 자리가 비면 안 된다")
                        if what in ("끊김", "중단"):
                            self.assertIn(got["노트.md"], (OLD, NEW))
                            self.assertIn(OLD, got.values())
                        elif fired:
                            self.assertIn(MINE, got.values(), (how, kept, got))
                            if what != "연 채로":      # 창이 저장한 글이 노트 자리에 있다 · 바꿨다고 말했으면 나온 것은 바꾸려던 그 글이다
                                self.assertEqual(got["노트.md"], MINE, how)
                                self.assertIn(how if kept is None else pathlib.Path(kept).read_bytes(), ("done", "changed", "no", OLD))
                        if disk == "못 바꿈" and what != "갈아 끼움":
                            self.assertEqual((self.note.stat().st_ino, how in ("no", "changed", None)), (inode, True))
                        if held:      # 다 끝나고 한참 뒤에도 그 창은 열려 있다
                            late = b"late " + MINE
                            held.seek(0)
                            held.write(late)
                            held.truncate()
                            held.close()
                            got = self.texts()
                            self.assertIn(late, got.values(), "나중에 저장한 글이 사라짐")
                            if got["노트.md"] != late:
                                self.assertEqual([p for t, p in sw.changed(str(self.v))], [str(self.v / k) for k, t in got.items() if t == late], "다음 실행이 그 자리를 말해야 함")
                                self.assertEqual(self.texts(), got, "알리기만 한다")
                    n += 1
                self.assertGreater(n, 8, (disk, what))

    @unittest.skipUnless(HAS_SWAP, "서로 바꾸는 기능이 없는 컴퓨터")
    def test_two_runs_at_once(self):
        """한 실행이 바꾸는 순간마다 다른 실행이 처음부터 끝까지 돎 — 사용자의 글도, 끝났다고 말한 글도 남는다."""
        real, n, fired = sw._call, 0, True
        while fired:
            self.fresh()
            count, fired, inside = 0, False, None

            def call(*a):
                nonlocal count, fired, inside
                for before in (True, False):
                    if count == n:
                        fired = True
                        with mock.patch.object(sw, "_call", real):
                            sw.changed(str(self.v))
                            inside = sw.swap(str(self.note), b"other run\n", lambda b: b in (OLD, NEW), str(self.v))
                            sw.changed(str(self.v))
                    count += 1
                    if before:
                        out = real(*a)
                return out
            with mock.patch.object(sw, "_call", call):
                mine = sw.swap(str(self.note), NEW, lambda b: b == OLD, str(self.v))
            got = self.texts()
            with self.subTest(n=n):
                self.assertIn(OLD, got.values())
                for how, text in ((mine[0], NEW), (inside[0] if inside else "", b"other run\n")):
                    if how == "done":
                        self.assertIn(text, got.values())
            n += 1
        self.assertGreater(n, 1)

    @unittest.skipUnless(HAS_SWAP, "서로 바꾸는 기능이 없는 컴퓨터")
    def test_the_file_that_came_out_is_the_same_file(self):
        """남긴 것은 베낀 사본이 아니라 그 파일이다 · 권한이 넓어지지 않고 폴더는 본인만 · 글이 같으면 아무것도 안 남긴다."""
        self.note.chmod(0o604)
        inode = self.note.stat().st_ino
        self.assertEqual(sw.swap(str(self.note), OLD, lambda b: True, str(self.v)), ("done", None))
        self.assertEqual((os.listdir(self.v), self.note.stat().st_ino), (["노트.md"], inode))
        how, kept = sw.swap(str(self.note), NEW, lambda b: True, str(self.v))
        st = os.stat(kept)
        self.assertEqual((how, st.st_ino, stat.S_IMODE(st.st_mode), stat.S_IMODE(self.note.stat().st_mode)), ("done", inode, 0o604, 0o604))
        for d in (pathlib.Path(kept).parent, pathlib.Path(kept).parent.parent):
            self.assertEqual(stat.S_IMODE(d.stat().st_mode), 0o700)
        self.assertEqual(pathlib.Path(kept).parts[-3], sw.KEEP)
        # 말하기 앞에 끊겼으면 다음 실행이 자리를 말한다 — 지금 바꾸고 있을 수 있는 1분은 기다린다
        self.assertEqual(sw.changed(str(self.v)), [])
        os.utime(os.path.dirname(kept), (1, 1))
        [(text, path)] = sw.changed(str(self.v))
        self.assertEqual((path, kept in text, str(self.note) in text), (kept, True, True))
        sw.told(path)
        self.assertEqual(sw.changed(str(self.v)), [])
        how, kept = sw.swap(str(self.note), b"third\n", lambda b: True, str(self.v))      # 자리를 말하기 앞에 저장된 글도 다음에 알린다
        pathlib.Path(kept).write_bytes(b"before we said it")
        sw.told(kept)
        [(text, path)] = sw.changed(str(self.v))
        self.assertEqual((path, "저장된 글" in text), (kept, True))
        sw.told(path)
        for late in (b"late 1", b"late 2"):      # 그 뒤에 달라질 때마다 한 번씩
            time.sleep(0.05)      # 크기가 같은 두 저장의 시각이 갈리게 — 리눅스는 파일의 시각을 1~4ms 단위로 적는다
            pathlib.Path(kept).write_bytes(late)
            [(text, path)] = sw.changed(str(self.v), str(self.v))
            self.assertIn("저장된 글", text)
            sw.told(path)
            self.assertEqual(sw.changed(str(self.v)), [])

    def test_a_disk_or_a_file_that_cannot_be_swapped(self):
        """원래 파일에 손대지 않는다: 기능 없는 디스크 · 하드 링크로 이어진 노트 · 링크. 아무것도 남기지 않는다."""
        with mock.patch.object(sw, "_call", no_disk):
            self.assertEqual(sw.swap(str(self.note), NEW, lambda b: True, str(self.v)), ("no", None))
        twin = self.d / "같은 글.md"
        os.link(self.note, twin)
        self.assertEqual(sw.swap(str(self.note), NEW, lambda b: True, str(self.v)), ("no", None))
        twin.unlink()
        link = self.v / "링크.md"
        link.symlink_to(self.note)
        self.assertEqual(sw.swap(str(link), NEW, lambda b: True, str(self.v)), ("no", None))
        link.unlink()
        self.assertEqual(self.texts(), {"노트.md": OLD})
        self.assertEqual(os.listdir(self.v / sw.KEEP), [".gitignore"])
        with self.assertRaises(FileNotFoundError):
            sw.swap(str(self.v / "없음.md"), NEW, lambda b: True, str(self.v))
        for name in ("_write", "dress", "_note_info"):      # 디스크가 참
            with mock.patch.object(sw, name, side_effect=OSError(28, "no space")), self.assertRaises(OSError):
                sw.swap(str(self.note), NEW, lambda b: True, str(self.v))
        self.assertEqual(self.texts(), {"노트.md": OLD})
        self.assertEqual(os.listdir(self.v / sw.KEEP), [".gitignore"])

    def test_the_folder_for_kept_files_is_not_a_link(self):
        """.km-kept 를 다른 곳을 가리키는 링크로 바꿔 두었으면 거기에 쓰지 않고 멈춘다."""
        away = self.d / "다른 곳"
        away.mkdir()
        (self.v / sw.KEEP).symlink_to(away)
        with self.assertRaises(OSError):
            sw.swap(str(self.note), NEW, lambda b: True, str(self.v))
        self.assertEqual((self.note.read_bytes(), os.listdir(away)), (OLD, []))

    def test_a_file_km_makes_itself(self):
        """태그 지도처럼 KM 이 만드는 파일: 늘 새 글이 되고 앞 파일이 남는다."""
        for disk in ("서로 바꿈", "못 바꿈"):
            self.fresh()
            with mock.patch.object(sw, "_call", no_disk if disk == "못 바꿈" else real_call), self.subTest(disk=disk):
                sw.generated(str(self.note), NEW, str(self.v))
                self.assertEqual((self.note.read_bytes(), OLD in self.texts().values()), (NEW, True))
                sw.generated(str(self.v / "새 지도.md"), NEW, str(self.v))
                self.assertEqual((self.v / "새 지도.md").read_bytes(), NEW)

    def test_place_never_overwrites(self):
        """있으면 만들지 않는다 — 놓기 바로 앞에 생긴 것도. 세 가지 디스크 모두. 쓰다 멈춰도 그 이름은 지우지 않는다."""
        real_write = sw._write
        for disk in ("이름 바꾸기", "하드 링크", "둘 다 없음"):
            with contextlib.ExitStack() as on:
                if disk != "이름 바꾸기":
                    on.enter_context(mock.patch.object(sw, "_call", no_disk))
                if disk == "둘 다 없음":
                    on.enter_context(mock.patch.object(sw.os, "link", no_link))
                with self.subTest(disk=disk):
                    new = self.v / ("%s.md" % disk)
                    self.assertEqual((sw.place(str(new), NEW), new.read_bytes()), (str(new), NEW))
                    self.assertIsNone(sw.place(str(new), MINE))
                    race = self.v / ("%s 경주.md" % disk)

                    def then_someone(path, data, *a):
                        out = real_write(path, data, *a)
                        if os.path.basename(path).startswith(".km-new-"):
                            race.write_bytes(MINE)
                        return out
                    with mock.patch.object(sw, "_write", then_someone):
                        self.assertIsNone(sw.place(str(race), NEW))
                    self.assertEqual(race.read_bytes(), MINE)
                    got = sw.place(str(self.v / "티로.md"), NEW, tail=" ")
                    self.assertRegex(os.path.basename(got), r"^티로 [0-9a-f]{6}\.md$" if disk == "둘 다 없음" else r"^티로\.md$")
                    os.unlink(got)
                    self.assertEqual([n for n in os.listdir(self.v) if n.startswith(".km-new")], [])
        half = self.v / "반쪽.md"

        def full(path, data, *a):
            if os.path.basename(path).startswith(".km-new-"):
                return real_write(path, data, *a)
            real_write(path, data[:3], *a)
            raise OSError(28, "no space")
        with mock.patch.object(sw, "_call", no_disk), mock.patch.object(sw.os, "link", no_link), mock.patch.object(sw, "_write", full), self.assertRaises(OSError):
            sw.place(str(half), NEW)
        self.assertEqual(half.read_bytes(), NEW[:3])

    def test_renew_keeps_the_old_document_in_place_until_the_new_one_is_there(self):
        """못 하면 앞 문서가 제자리에 있다 — 앞 문서를 옮긴 뒤 새 문서를 못 놓았을 때도, 쓰다 말았을 때도. 덮지 않고 옮길 길이 있으면 같은 파일이고, 없으면 글은 제자리에 새로 놓고 원래 파일은 남긴 자리를 말한다."""
        real = sw._write
        for disk in ("서로 바꿈", "못 바꿈", "둘 다 없음"):
            for why in ("", "새 글을 못 씀", "앞 문서를 옮긴 뒤 못 놓음", "앞 문서를 옮긴 뒤 쓰다 맘"):
                self.fresh()
                inode, n = self.note.stat().st_ino, []

                def write(path, data, *a):
                    late = sw.KEEP not in path
                    if data == NEW and (why == "새 글을 못 씀" or why.endswith("못 놓음") and late or why.endswith("쓰다 맘") and path == str(self.note)):
                        n.append(1)
                        if why.endswith("쓰다 맘"):
                            real(path, data[:4], *a)
                        raise OSError(28, "no space")
                    return real(path, data, *a)
                with contextlib.ExitStack() as on, self.subTest(disk=disk, why=why):
                    if disk != "서로 바꿈":
                        on.enter_context(mock.patch.object(sw, "_call", no_disk))
                    if disk == "둘 다 없음":
                        on.enter_context(mock.patch.object(sw.os, "link", no_link))
                    on.enter_context(mock.patch.object(sw, "_write", write))
                    try:
                        kept = sw.renew(str(self.note), NEW, str(self.v))
                        self.assertEqual((n, self.note.read_bytes(), os.stat(kept).st_ino), ([], NEW, inode))
                    except OSError as e:
                        self.assertEqual((n, self.note.read_bytes()), ([1], OLD))
                        if disk == "둘 다 없음" and why.startswith("앞 문서를"):
                            kept = re.search("앞 글: (.*)", e.strerror)[1]
                            self.assertEqual((os.stat(kept).st_ino, pathlib.Path(kept).read_bytes()), (inode, OLD))
                        else:
                            self.assertEqual(self.note.stat().st_ino, inode)
        self.fresh()
        full, unknown = (mock.Mock(total=t, free=0) for t in (1, 0))
        with mock.patch.object(sw, "_call", no_disk), mock.patch.object(sw.shutil, "disk_usage", return_value=full), self.assertRaises(OSError):
            sw.renew(str(self.note), NEW, str(self.v))      # 자리가 모자라면 옮기지도 않는다
        self.assertEqual(self.texts(), {"노트.md": OLD})
        with mock.patch.object(sw, "_call", no_disk), mock.patch.object(sw.shutil, "disk_usage", return_value=unknown):
            sw.renew(str(self.note), NEW, str(self.v))
        self.assertEqual(self.note.read_bytes(), NEW)
        gone = self.v / "처음.md"
        self.assertIsNone(sw.renew(str(gone), NEW, str(self.v)))
        self.assertEqual(gone.read_bytes(), NEW)

    def test_nothing_is_lost_where_two_files_cannot_be_swapped(self):
        """서로 바꾸는 기능이 없는 곳(하드 링크 있음 · 없음)에서 문서 · 태그 지도 · 설정을 바꾸는 순간마다 하나씩: 사용자가 저장함(제자리에 · 새 파일로 갈아 끼워 · 앞서 연 채로) · 끊김.

        사용자의 글도, 우리가 옮긴 앞 글도 남는다. 다 끝난 뒤에 그 자리가 비지 않는다. 연 채로 있던 창이 한참 뒤에 저장해도 남고, 다음 실행이 그 자리를 말한다."""
        old, new = b'{"a": 1}\n', b'{\n  "a": 2\n}\n'
        fns, calls = ("read", "_call", "dress", "_write", "_note_info", "_drop", "_side", "_look"), ("rename", "replace", "link", "unlink")
        real, real_os = {n: getattr(sw, n) for n in fns}, {n: getattr(os, n) for n in calls}

        def settings(at):
            km_config.read_config(at)
            with contextlib.redirect_stderr(io.StringIO()) as note:
                km_config.write_config(at, {"a": 2})
            return note.getvalue()
        ops = {"문서": lambda at: sw.renew(at, new, str(self.v)), "태그 지도": lambda at: sw.generated(at, new, str(self.v)), "설정": settings}
        for disk in ("하드 링크만", "둘 다 없음", "둘 다 없음 · 쓰다가 자리가 참"):
            for op, go in ops.items():
                for what in ("저장", "갈아 끼움", "연 채로", "끊김", "중단"):
                    n, fired = 0, True
                    while fired:
                        self.fresh()
                        doc = self.v / ("km-config.json" if op == "설정" else "문서.md")
                        doc.write_bytes(old)
                        doc.chmod(0o600)
                        held = open(doc, "r+b", buffering=0) if what not in ("저장", "갈아 끼움") else None
                        count, fired, dead, covered = 0, False, False, set()

                        def step():
                            nonlocal count, fired, dead
                            if dead:
                                raise KeyboardInterrupt
                            count += 1
                            if fired or count != n + 1:
                                return
                            fired = True
                            if what in ("끊김", "중단"):
                                dead = what == "끊김"
                                raise KeyboardInterrupt
                            if what == "연 채로":
                                covered.add(old)
                                held.seek(0)
                                held.write(MINE)
                                held.truncate()
                                return
                            if doc.exists():
                                covered.add(doc.read_bytes())      # 사용자가 스스로 덮은 글
                            if what == "저장":
                                doc.write_bytes(MINE)
                            else:
                                (self.v / ".편집기 임시").write_bytes(MINE)
                                real_os["replace"](self.v / ".편집기 임시", doc)

                        def wrap(name, fn):
                            def run(*a, **k):
                                step()
                                if name == "link" and disk != "하드 링크만":
                                    raise OSError(45, "하드 링크 없음")
                                if name == "_write" and disk.endswith("참") and a[0] == str(doc) and a[1] == new:
                                    fn(a[0], new[:4], *a[2:])
                                    step()
                                    raise OSError(28, "no space")
                                out = None if name == "_call" else fn(*a, **k)
                                step()
                                return out
                            return run
                        said, failed = "", None
                        with contextlib.ExitStack() as on:
                            for name in fns:
                                on.enter_context(mock.patch.object(sw, name, wrap(name, real[name])))
                            for name in calls:
                                on.enter_context(mock.patch.object(os, name, wrap(name, real_os[name])))
                            try:
                                said = str(go(str(doc)) or "")
                            except KeyboardInterrupt:
                                failed = "끊김"
                            except (OSError, ValueError) as e:
                                failed = str(e)
                        with self.subTest(disk=disk, op=op, what=what, n=n):
                            got = self.texts()
                            if failed == "끊김":
                                self.assertIn(old, got.values())
                                if op == "설정":      # 비었다고 «설정 없음»이 되지 않는다
                                    try:
                                        self.assertIn(km_config.read_config(str(doc)), ({"a": 1}, {"a": 2}))
                                    except (OSError, ValueError) as e:
                                        self.assertTrue(doc.exists() or any(str(self.v / k) in str(e) for k in got), e)
                            else:
                                self.assertTrue(doc.exists(), (failed, got))
                                if fired:
                                    self.assertIn(MINE, got.values(), (said, failed, got))
                                if old not in covered:
                                    self.assertIn(old, got.values(), (said, failed, got))
                                if not failed and new not in covered and not (op == "태그 지도" and got[doc.name] == MINE):      # 지도는 다음에 다시 만든다
                                    self.assertIn(new, got.values(), (said, got))
                                if fired and doc.read_bytes() != MINE and (n or op != "태그 지도"):      # 지도는 만들기 앞에 저장된 글까지는 말하지 않는다
                                    words = said + str(failed) + "".join(t for t, _ in sw.changed(str(self.v)))
                                    self.assertTrue(any(str(self.v / k) in words for k, t in got.items() if t == MINE), (words, got))
                                if op == "설정" and not fired:
                                    self.assertEqual(stat.S_IMODE(doc.stat().st_mode), 0o600)
                            if held:
                                late = b"late " + MINE
                                held.seek(0)
                                held.write(late)
                                held.truncate()
                                held.close()
                                got = self.texts()
                                self.assertIn(late, got.values(), "나중에 저장한 글이 사라짐")
                                if doc.name not in got or got[doc.name] != late:
                                    self.assertIn(late, [pathlib.Path(p).read_bytes() for _, p in sw.changed(str(self.v))], "다음 실행이 그 자리를 말해야 함")
                        n += 1
                    self.assertGreater(n, 8, (disk, op, what))

    def test_settings_whose_name_is_empty(self):
        """바꾸다 꺼져 설정의 자리가 비었으면 «설정 없음»이 아니다: 꺼 둔 서버에 묻지 않고, 뺀 폴더를 모른다고 하고, 앞 설정의 자리를 말한다. 말한 뒤에도 같다.
        사용자가 지운 설정은 없는 것이다. 다른 창이 바꾸는 중이면 끝나기를 기다린다."""
        cfg, home = self.v / "km-config.json", self.d / "home"
        home.mkdir()
        (self.v / ".obsidian").mkdir()
        off = json.dumps({"storage": {"obsidian": {"vaultPath": str(self.v)}}, "search": {"graphrag": False, "excludeDirs": ["비밀"], "memoryBank": False}, "routing": {"auto": False}})
        env = {k: v for k, v in os.environ.items() if not k.startswith(("KM_", "CLAUDE", "GRAPHRAG", "XDG"))}
        env.update(HOME=str(home), KM_BODY_FTS_CACHE_DIR=str(self.d / "cache"))
        ask = """import json, sys
sys.path.insert(0, %r)
import km_config, km_fts5_ws as f, km_memory_bank as mb, km_route_detect as rd, km_search_server as s, km_where as w
v, c = sys.argv[1:]
rd._libs()
got = s.choices(v)
try:
    read = km_config.read_config(c)
except (OSError, ValueError) as e:
    read = km_config.reason(e)
print(json.dumps([got["ask"], got["why"], f.config_exclude_dirs(v), mb.of_this_vault(v, [])[1], rd.switched_off({}, {}, v), read, bool(w.here({}, v)), w.for_vault(v)[0]]))""" % SCRIPTS

        def look(where=None):
            p = subprocess.run([sys.executable, "-I", "-B", "-c", ask, str(self.v), str(where or cfg)], capture_output=True, encoding="utf-8", env=env, cwd=self.d)
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout)
        writer = """import os, sys, time
sys.path.insert(0, %r)
import km_config, km_swap as sw
sw._call = lambda *a: None
real, how = os.rename, sys.argv[2]
def rename(a, b):
    real(a, b)
    print("비었음", flush=True)
    sys.stdin.readline() if how == "기다림" else os._exit(9)
os.rename = rename
c = km_config.read_config(sys.argv[1])
km_config.write_config(sys.argv[1], {**c, "a": 1})""" % SCRIPTS
        start = lambda how, at=cfg: subprocess.Popen([sys.executable, "-I", "-B", "-c", writer, str(at), how], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)

        cfg.write_text(off, encoding="utf-8")
        cfg.chmod(0o640)
        p = start("기다림")      # 다른 창이 바꾸는 중
        self.assertEqual((p.stdout.readline(), cfg.exists()), ("비었음\n", False))
        reader = subprocess.Popen([sys.executable, "-I", "-B", "-c", ask, str(self.v), str(cfg)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=self.d)
        with self.assertRaises(subprocess.TimeoutExpired):
            reader.wait(1)
        _, err = p.communicate("\n", timeout=30)
        self.assertEqual(p.returncode, 0, err)
        out, err = reader.communicate(timeout=30)
        self.assertEqual(reader.returncode, 0, err)
        got = json.loads(out)
        self.assertEqual((got[0], got[2], got[3], got[4], got[5]["a"], got[6]), ("off", [["비밀"], ""], [str(cfg)], True, 1, True), err)
        self.assertEqual(stat.S_IMODE(cfg.stat().st_mode), 0o640)
        cfg.unlink()             # 사용자가 지움 — 남긴 앞 파일이 있어도 되살리지 않는다
        got = look()
        self.assertEqual((got[0], got[2], got[3], got[4], got[5], got[6], got[7]), ("on", [[], ""], [], False, {}, False, []))

        for at in (cfg, self.d / "셋업한 폴더" / "km-config.json"):      # 볼트 안 · 다른 폴더(셋업한 자리로 적혀 있음)
            at.parent.mkdir(exist_ok=True)
            at.write_text(off, encoding="utf-8")
            book = home / ".local/state/tofukyung-km/config-places.json"
            book.parent.mkdir(parents=True, exist_ok=True)
            book.write_text(json.dumps([str(at)]), encoding="utf-8")
            p = start("꺼짐", at)
            p.communicate("", timeout=30)
            self.assertEqual((p.returncode, at.exists()), (9, False))
            [kept] = [k for k in (at.parent / sw.KEEP).rglob("*.kept") if not (k.parent / "told").exists()]
            self.assertEqual(kept.read_text(encoding="utf-8"), off)
            for told in (False, True):
                got = look(at)
                with self.subTest(at=at, told=told):
                    self.assertNotEqual(got[0], "on")
                    self.assertIn(str(kept), got[1])
                    self.assertIn(str(kept), got[5])
                    self.assertEqual((got[3], got[7]), ([str(at)], [str(at)]))
                    if at == cfg:
                        self.assertEqual(got[2][0], [])
                        self.assertIn(str(kept), got[2][1])
                        self.assertEqual((got[4], got[6]), (True, True))
                    self.assertEqual(at.exists(), False)
                    p = subprocess.run([sys.executable, "-I", "-B", os.path.join(SCRIPTS, "km_config.py"), "setup", "--vault", str(self.v), "--config", str(at)], capture_output=True, encoding="utf-8", env=env, cwd=self.d)
                    self.assertEqual((p.returncode, "CONFIG=failed" in p.stdout, str(kept) in p.stdout, at.exists()), (2, True, True, False), p.stdout + p.stderr)
                    p = subprocess.run([sys.executable, "-I", "-B", os.path.join(SCRIPTS, "km_config.py"), "show", str(at)], capture_output=True, encoding="utf-8", env=env, cwd=self.d)
                    self.assertIn(str(kept), p.stdout)
                os.utime(kept.parent, (1, 1))
                rows = sw.changed(str(at.parent))
                self.assertIn(str(kept), [r for _, r in rows])
                sw.told(*[r for _, r in rows])
            kept.rename(at)      # 말한 대로 제자리로 옮기면 전과 같다
            got = look(at)
            self.assertEqual((got[0], got[3], got[5]["search"]["graphrag"]), ("off", [str(at)], False))
            at.unlink()
            self.assertEqual(look(at)[0], "on")

    def test_settings_saved_just_after_the_last_look(self):
        """바꾸기 앞에 마지막으로 읽은 바로 뒤에 편집기가 저장한 설정도 앞 글로 알고 바꾸지 않는다 — 다시 읽어 그 글에 고친다."""
        cfg = self.v / "km-config.json"
        for disk in (real_call, no_disk):
            for nth in (1, 2):
                cfg.write_text('{"가": 1}', encoding="utf-8")
                real, n = km_config.bytes_of, []

                def bytes_of(path):
                    got = real(path)
                    n.append(1)
                    if len(n) == nth:
                        cfg.write_text('{"가": 1, "내가 저장": 5}', encoding="utf-8")
                    return got
                with self.subTest(disk=disk, nth=nth), mock.patch.object(sw, "_call", disk), mock.patch.object(km_config, "bytes_of", bytes_of):
                    km_config.again(lambda: km_config.write_config(str(cfg), {**km_config.read_config(str(cfg)), "나": 2}))
                    self.assertEqual(json.loads(cfg.read_text(encoding="utf-8")), {"가": 1, "나": 2, **({"내가 저장": 5} if len(n) >= nth else {})})

    def test_changes_one_after_another(self):
        """다른 창이 끔을 연달아 바꿔, 잠금 없이 볼 때마다 이름이 비어 있다(2 · 3 · 20번). 한 번도 켬으로 읽지 않는다. 켬으로 적은 설정은 켬이고, 지운 설정은 없는 것이다. 잠금을 못 잡으면 모름이고, 모름은 켬이 아니다."""
        import builtins
        import km_fts5_ws as fts
        import km_memory_bank as mb
        import km_route_detect as rd
        import km_search_server as server
        import km_where as w
        cfg, lone = self.v / "km-config.json", self.d / "다른 볼트"
        rd._libs()
        (self.v / ".obsidian").mkdir()
        (lone / ".obsidian").mkdir(parents=True)

        def text(on):
            return json.dumps({"storage": {"obsidian": {"vaultPath": str(self.v)}}, "search": {"graphrag": on, "memoryBank": on, "excludeDirs": ["비밀"]}, "routing": {"auto": on}}).encode()
        env = {"HOME": str(self.d), "KM_WINDOWS_USERS": str(self.d / "없음"), "PATH": os.environ["PATH"]}
        ask = {"검색 서버": lambda: server.choices(str(self.v))["ask"], "지난 대화": lambda: mb.wish(str(cfg)) if mb.there(str(cfg)) else None, "길잡이": lambda: rd.switched_off({}, {"KM_CONFIG": str(cfg)}, "/"),
               "뺀 폴더": lambda: fts.config_exclude_dirs(str(self.v))[0], "있나": lambda: bool(w.here({}, str(self.v)))}
        far = {"검색 서버": ask["검색 서버"], "지난 대화": lambda: mb.of_this_vault(str(self.v), [])[1] != []}
        want = {False: ["off", False, True, ["비밀"], True], True: ["on", True, False, ["비밀"], True], None: ["on", None, False, [], False]}
        real = {(m, n): getattr(m, n) for m, n in ((builtins, "open"), (os, "lstat"), (os, "stat"), (os.path, "isfile"), (os.path, "lexists"), (os.path, "exists"))}
        for at, asks in ((cfg, ask), (lone / "km-config.json", far)):      # 볼트 안 · 다른 볼트에 둔 이 볼트의 설정
            for on, times in ((False, 2), (False, 3), (False, 20), (True, 20), (None, 0)):
                for i, (name, go) in enumerate(asks.items()):
                    left = [times]
                    if on is None:
                        at.unlink(missing_ok=True)
                    else:
                        at.write_bytes(text(on))

                    def look(fn):
                        def seen(p, *a, **k):
                            if not left[0] or w.locked.held or str(p) != str(at) or a[:1] not in ((), ("rb",)):
                                return fn(p, *a, **k)
                            busy, left[0] = left[0] - 1, 0
                            kept = sw.aside(str(at), str(at.parent), text(on), gap=True)
                            try:
                                return fn(p, *a, **k)      # 이름이 빈 순간에 본 것
                            finally:
                                sw._write(str(at), text(on))
                                sw.told(kept)
                                left[0] = busy
                        return seen
                    with self.subTest(name, at=at.parent.name, on=on, times=times), contextlib.ExitStack() as stack:
                        stack.enter_context(mock.patch.dict(os.environ, dict(env, KM_CONFIG=str(at)) if at == cfg else env, clear=True))
                        stack.enter_context(mock.patch.object(w, "obsidian_vaults", lambda env=None: [str(lone)]))
                        for (m, n), fn in real.items():
                            stack.enter_context(mock.patch.object(m, n, look(fn)))
                        got = go()
                        self.assertEqual(got, want[on][i] if at == cfg else ["off" if on is False else "on", on is False][i])
                        self.assertLess(left[0], times or 1)
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(w, "obsidian_vaults", lambda env=None: [str(lone)]):
            for at in (cfg, lone / "km-config.json"):
                (cfg.unlink(missing_ok=True), (lone / "km-config.json").unlink(missing_ok=True))
                (at.parent / sw.KEEP).mkdir(exist_ok=True)      # 바꾼 적이 있는 폴더인데 이름이 비었고 잠금을 못 잡는다
                with mock.patch.object(w, "locked", mock.MagicMock(held=False, side_effect=w.NoLock("다른 창이 바꾸고 있어"))):
                    got = server.choices(str(self.v))
                self.assertEqual((got["ask"], "읽지 못함" in got["why"]), ("unknown", True), got)

    def test_a_list_of_places_that_cannot_be_read(self):
        """설정의 자리를 적은 목록(Obsidian 의 것도)을 못 읽으면 켬이 아니라 모름이다 — 거기 적힌 볼트에 끔이 있을 수 있다."""
        import km_search_server as server
        import km_where as w
        (self.v / ".obsidian").mkdir()
        book = self.d / "win" / "나" / "AppData/Roaming/obsidian/obsidian.json"
        book.parent.mkdir(parents=True)
        with mock.patch.dict(os.environ, {"HOME": str(self.d), "KM_WINDOWS_USERS": str(self.d / "win"), "PATH": os.environ["PATH"]}, clear=True):
            for said, want in (('{"vaults":{}}', "on"), ('{"vaults":{"a":{"pa', "unknown"), ("", "unknown")):
                book.write_text(said, encoding="utf-8")
                self.assertEqual((server.choices(str(self.v))["ask"], w.unread()), (want, "" if want == "on" else str(book)))
                p = subprocess.run([sys.executable, "-I", "-B", os.path.join(SCRIPTS, "km_memory_bank.py"), "--status", "--vault", str(self.v)], capture_output=True, encoding="utf-8", cwd=self.d)      # 지난 대화도
                self.assertEqual("MB_STATE=disabled(config)" in p.stdout and str(book) in p.stdout, want == "unknown", p.stdout + p.stderr)

    def test_a_list_read_only_in_part(self):
        """목록의 항목 하나가 틀려도 뒤의 정상 볼트는 놓치지 않고(거기 적힌 끔을 따른다), 끔이 안 보이면 켬이 아니라 모름이다. 모을 때 못 읽은 목록이 바로 뒤에 읽히게 돼도 같다."""
        import km_search_server as server
        import km_where as w
        (self.v / ".obsidian").mkdir()
        far = self.d / "먼 볼트"
        (far / ".obsidian").mkdir(parents=True)
        home = self.d / "집"
        obs, claude, book = home / ".config/obsidian/obsidian.json", home / ".claude.json", home / ".local/state/tofukyung-km/config-places.json"
        for p in (obs, book):
            p.parent.mkdir(parents=True)
        setting = lambda ask: json.dumps({"storage": {"obsidian": {"vaultPath": str(self.v)}}, "search": {"graphrag": ask, "memoryBank": ask}})
        good, cfg = {"path": str(far), "open": True}, str(far / "km-config.json")
        lists = [(obs, {"vaults": {"a": bad, "b": good}}, bad_ok) for bad, bad_ok in (({"ts": 1}, 0), ({"path": 3}, 0), ({"path": ""}, 0), ({"path": "상대"}, 0), ("글", 0), (None, 0), ({"path": "/없는 볼트"}, 1))]
        lists += [(obs, {"vaults": x}, 0) for x in ([good], None)] + [(obs, {}, 1), (obs, [], 0)]
        lists += [(book, [bad, cfg], 0) for bad in (3, None, "", "상대.json", {"path": cfg})] + [(book, {"a": cfg}, 0), (book, [cfg], 1)]
        lists += [(claude, x, ok) for x, ok in (({"projects": {str(far): {}}}, 1), ({"projects": [str(far)]}, 0), ({}, 1), ([], 0))]
        with mock.patch.dict(os.environ, {"HOME": str(home), "PATH": os.environ["PATH"]}, clear=True):
            for file, top, whole in lists:
                knows = str(far) in json.dumps(top, ensure_ascii=False) and not isinstance(top.get("vaults", top.get("projects", {})) if isinstance(top, dict) else {}, list) and top != {"a": cfg}
                for ask in (False, True):
                    pathlib.Path(cfg).write_text(setting(ask), encoding="utf-8")
                    file.write_text(json.dumps(top, ensure_ascii=False), encoding="utf-8")
                    got = server.choices(str(self.v))
                    with self.subTest(file=file.name, top=top, ask=ask):
                        self.assertEqual(got["ask"], "off" if knows and not ask else "on" if whole else "unknown", got)
                        self.assertEqual(w.unread(), "" if whole else str(file))
                        self.assertTrue(whole or got["ask"] == "off" or str(file) in got["why"], got)
                        p = subprocess.run([sys.executable, "-I", "-B", os.path.join(SCRIPTS, "km_memory_bank.py"), "--status", "--vault", str(self.v)], capture_output=True, encoding="utf-8", cwd=self.d)
                        self.assertEqual("MB_STATE=disabled(config)" in p.stdout, got["ask"] != "on", p.stdout + p.stderr)
                file.unlink()
            # 자리를 모으는 순간에만 잘려 있던 목록
            pathlib.Path(cfg).write_text(setting(False), encoding="utf-8")
            real = w.for_vault

            def then_whole(*a, **k):
                obs.write_text("", encoding="utf-8")
                got = real(*a, **k)
                obs.write_text(json.dumps({"vaults": {"b": good}}, ensure_ascii=False), encoding="utf-8")
                return got
            with mock.patch.object(w, "for_vault", then_whole):
                self.assertEqual(server.choices(str(self.v))["ask"], "unknown")
            self.assertEqual(server.choices(str(self.v))["ask"], "off")
            # 묶음이 아닌 "search" · 못 읽는 설정이 있으면 «아는 볼트가 하나뿐»이라고 하지 않는다
            pathlib.Path(cfg).write_text(json.dumps({"storage": {"obsidian": {"vaultPath": str(self.v)}}, "search": False}), encoding="utf-8")
            self.assertEqual((server.choices(str(self.v))["ask"], w.only_vault(w.elsewhere(cwd=str(self.d)))[0]), ("unknown", str(self.v)))
            (self.d / "km-config.json").write_text('{"storage": {"obsi', encoding="utf-8")
            (self.d / "하위").mkdir()
            self.assertEqual(w.only_vault(w.elsewhere(cwd=str(self.d / "하위"))), ("", ""))
            book.write_text("[3]", encoding="utf-8")
            w.remember(cfg)
            self.assertEqual(book.read_text(encoding="utf-8"), "[3]")       # 다 못 읽은 목록은 덮지 않는다

    def test_every_shape_of_a_list(self):
        """목록 셋 × 파일의 꼴: 파일이 없거나 모양이 맞는 빈 목록일 때만 켬이고, 그 밖은 모두 모름이며 그 자리를 말한다(null 은 «파일 없음»이 아니다). 틀린 항목 뒤의 끔은 끔이다."""
        import km_search_server as server
        import km_where as w
        (self.v / ".obsidian").mkdir()
        far, home = self.d / "먼 볼트", self.d / "집"
        (far / ".obsidian").mkdir(parents=True)
        cfg = far / "km-config.json"
        cfg.write_text(json.dumps({"storage": {"obsidian": {"vaultPath": str(self.v)}}, "search": {"graphrag": False, "memoryBank": False}}), encoding="utf-8")
        at, dumps = {"path": str(far)}, lambda x: json.dumps(x, ensure_ascii=False)
        lists = {"Obsidian": (home / ".config/obsidian/obsidian.json", "{}", [dumps({"vaults": {"a": bad, "b": at}}) for bad in (None, 3, {"path": None})]),
                 "Claude": (home / ".claude.json", "{}", [dumps({"projects": {"/없는 폴더": bad, str(far): bad}}) for bad in (None, 3)]),
                 "셋업한 자리": (home / ".local/state/tofukyung-km/config-places.json", "[]", [dumps([bad, str(cfg)]) for bad in (None, 3, {})])}
        with mock.patch.dict(os.environ, {"HOME": str(home), "PATH": os.environ["PATH"]}, clear=True):
            for name, (file, empty, off) in lists.items():
                file.parent.mkdir(parents=True, exist_ok=True)
                for text in (None, "null", " null\n", "42", "[]", '""', "false", "{}", "", empty[:1], *off):
                    if text is not None:
                        file.write_text(text, encoding="utf-8")
                    want = "off" if text in off else "on" if text in (None, empty) else "unknown"
                    got = server.choices(str(self.v))
                    with self.subTest(name, text=text):
                        self.assertEqual((got["ask"], str(file) in got["why"]), (want, want == "unknown"), got)
                        p = subprocess.run([sys.executable, "-I", "-B", os.path.join(SCRIPTS, "km_memory_bank.py"), "--status", "--vault", str(self.v)], capture_output=True, encoding="utf-8", cwd=self.d)
                        self.assertEqual("MB_STATE=disabled(config)" in p.stdout, want != "on", p.stdout + p.stderr)
                        if name == "셋업한 자리" and want == "unknown":
                            w.remember(str(cfg))
                            self.assertEqual(file.read_text(encoding="utf-8"), text)       # 못 읽은 목록은 덮지 않는다
                file.unlink()

    @unittest.skipUnless(getattr(os, "geteuid", lambda: 0)(), "관리자는 어디든 들어간다")
    def test_a_folder_that_cannot_be_entered(self):
        """들어갈 수 없는 폴더에 둔 설정은 «없음»이 아니라 모름이다 — 다른 폴더의 켬이 이기지 않는다. 지난 대화도 같다. 윈도우의 다른 사용자 볼트는 원래 못 여니 넘어간다."""
        import km_search_server as server
        import km_where as w
        (self.v / ".obsidian").mkdir()
        shut, home, users = self.d / "닫힌 폴더", self.d / "집", self.d / "Users"
        obs = home / ".config/obsidian/obsidian.json"
        claude, book, far = home / ".claude.json", home / ".local/state/tofukyung-km/config-places.json", users / "남/AppData/Roaming/obsidian/obsidian.json"
        for p in (obs, book, far, shut / "안/x"):
            p.parent.mkdir(parents=True)
        cfg, on = shut / "안/km-config.json", self.v / "km-config.json"
        setting = lambda ask, vault: json.dumps({"storage": {"obsidian": {"vaultPath": str(vault)}}, "search": {"graphrag": ask, "memoryBank": ask}})
        cfg.write_text(setting(False, self.v), encoding="utf-8")
        self.addCleanup(shut.chmod, 0o700)
        vaults = json.dumps({"vaults": {"a": {"path": str(shut / "안")}}})
        ways = {"셋업한 자리": (book, json.dumps([str(cfg)]), {}), "Claude 폴더": (claude, json.dumps({"projects": {str(shut / "안"): {}}}), {}), "Obsidian": (obs, vaults, {}),
                "환경값": (None, "", {"KM_CONFIG": str(cfg)}), "윈도우의 다른 사용자": (far, vaults, {"KM_WINDOWS_USERS": str(users)}), "없음": (None, "", {})}
        for name, (file, text, env) in ways.items():
            if file:
                file.write_text(text, encoding="utf-8")
            for own in (True, None):
                on.write_text(setting(True, self.v), encoding="utf-8") if own else on.unlink()
                for mode in (0o700, 0):
                    shut.chmod(mode)
                    open_way = name in ("없음",) or name.startswith("윈도우") and not mode
                    with mock.patch.dict(os.environ, {"HOME": str(home), "PATH": os.environ["PATH"], **env}, clear=True), self.subTest(name, own=own, mode=mode):
                        got = server.choices(str(self.v))
                        self.assertEqual(got["ask"], "on" if open_way else "off" if mode else "unknown", got)
                        p = subprocess.run([sys.executable, "-I", "-B", os.path.join(SCRIPTS, "km_memory_bank.py"), "--status", "--vault", str(self.v)], capture_output=True, encoding="utf-8", cwd=self.d)
                        self.assertEqual("MB_STATE=disabled(config)" in p.stdout, not open_way, p.stdout + p.stderr)
                        if env.get("KM_CONFIG"):
                            self.assertEqual((w.present(str(cfg)), w.present(str(cfg), True), w.here(cwd=str(self.d))), (True, True, str(cfg)))
            shut.chmod(0o700)
            if file:
                file.unlink()
        self.assertEqual([w.present(str(self.d / p), o) for p in ("없음.json", "집/.claude.json/x.json", "없는 폴더/x.json") for o in (False, True)], [False] * 6)

    def test_a_change_that_ends_just_after_the_first_look(self):
        """이름이 빈 순간에 «없음»을 본 바로 뒤에 다른 창의 바꾸기가 끝나도, 설정이 있는지 묻는 곳은 하나도 «설정 없음»으로 지나가지 않는다(끔이 켬이 된다)."""
        import km_deep as deep
        import km_index as index
        import km_memory_bank as mb
        import km_route_detect as rd
        import km_rules_route as rr
        import km_where as w
        cfg = self.v / "km-config.json"
        off = json.dumps({"storage": {"obsidian": {"vaultPath": str(self.v)}}, "search": {"graphrag": False, "memoryBank": False}, "routing": {"auto": False}, "browser": {"provider": "aside"}}).encode()
        seen = []

        def said(fn, *a):
            out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
            with contextlib.redirect_stdout(out):
                fn(*a)
            out.flush()
            return out.buffer.getvalue().decode()
        link = self.v / "링크.json"
        rd._libs()
        ask = {
            "here": lambda: w.here({}, str(self.v)),
            "elsewhere": lambda: w.elsewhere({}, str(self.v / "하위")),
            "for_vault": lambda: w.for_vault(str(self.v), {}, str(self.d))[0],
            "색인": lambda: index.vault_from_config([str(cfg)])[0],
            "길잡이": lambda: rd.switched_off({}, {"KM_CONFIG": str(cfg)}, "/"),
            "지난 대화": lambda: mb.there(str(cfg)),
            "지난 대화 끄는 법": lambda: "를 만들어" not in mb.first_time("x", [str(cfg)]),
            "보여 주기": lambda: "aside" in said(km_config.show, str(cfg)),
            "주소 적기": lambda: "없어 주소를" not in said(km_config.main, ["endpoint", "--config", str(cfg), "--vault", str(self.v), "--api", "http://127.0.0.1:9"]),
            "셋업": lambda: said(km_config.main, ["setup", "--config", str(cfg)]) and json.loads(cfg.read_text(encoding="utf-8"))["search"]["graphrag"] is False,
            "링크로 이어진 설정": lambda: km_config.target_of(str(link)),
            "깊은 검색": lambda: said(deep.main, ["--config", str(cfg), "--vault-path", str(self.v)]) and seen[-1]["search"]["graphrag"] is False,
            "규칙": lambda: said(rr.main) and seen[-1]["browser"],
        }
        real = {n: getattr(os.path, n) for n in ("isfile", "exists", "lexists")}
        real_stat, real_warn = {"lstat": os.lstat, "stat": os.stat}, rr.cfg_node
        for name, go in ask.items():
            shutil.rmtree(self.v)
            (self.v / ".obsidian").mkdir(parents=True)
            cfg.write_bytes(off)
            link.symlink_to(cfg)
            kept, ends = sw.aside(str(cfg), str(self.v), off, gap=True), []

            def end(path, there):
                if not there and not ends and os.path.basename(str(path)) == cfg.name and str(self.v) == os.path.dirname(str(path)):
                    ends.append(1)
                    sw._write(str(cfg), off)
                    sw.told(kept)
                return there

            def status(name):
                def go(path, *a, **k):
                    try:
                        return real_stat[name](path, *a, **k)
                    except OSError:
                        end(path, False)
                        raise
                return go
            with self.subTest(name), contextlib.ExitStack() as on, contextlib.redirect_stderr(io.TextIOWrapper(io.BytesIO(), encoding="utf-8")):
                for n, fn in real.items():
                    on.enter_context(mock.patch.object(os.path, n, lambda p, fn=fn: end(p, fn(p))))
                for n in real_stat:
                    on.enter_context(mock.patch.object(os, n, status(n)))
                on.enter_context(mock.patch.object(rr, "cfg_node", lambda full, *a: (seen.append(full), real_warn(full, *a))[1]))
                on.enter_context(mock.patch.object(deep, "deep", lambda *a, **k: (seen.append(k["config"]), {"rank": [], "calls": dict.fromkeys(("search", "generate", "rerank"), 0), "fused": "", "s2": "", "dropped": 0, "vmode": ""})[1]))
                on.enter_context(mock.patch.object(sys, "argv", ["x", "--config", str(cfg), "--query", "가나"]))
                on.enter_context(mock.patch.dict(os.environ, {"HOME": str(self.d)}))
                self.assertTrue(go(), "설정 없음으로 지나감")
                self.assertTrue(ends or name in ("길잡이",), "바꾸기가 끝나는 순간을 못 만듦")

    def test_a_late_save_is_what_comes_back(self):
        """서로 바꿀 수 없는 디스크: 마지막으로 읽은 뒤 · 옮기기 바로 앞에 저장된 글이면 제자리로 되돌리고 «바뀜»이라고 한다. 설정은 그 글에 다시 고친다."""
        cfg, real = self.v / "km-config.json", sw.aside
        for link in (os.link, no_link):
            n = []

            def aside(*a, **k):
                if not n:
                    cfg.write_text('{"가": 1, "내가 저장": 5}', encoding="utf-8")
                n.append(1)
                return real(*a, **k)
            with self.subTest(link=link), mock.patch.object(sw, "_call", no_disk), mock.patch.object(os, "link", link), mock.patch.object(sw, "aside", aside):
                cfg.write_text('{"가": 1}', encoding="utf-8")
                self.assertEqual(sw.in_turn(str(cfg), b"{}", str(self.v), lambda b: b == '{"가": 1}'.encode())[0], "changed")
                self.assertIn("내가 저장", cfg.read_text(encoding="utf-8"))
                n.clear()
                cfg.write_text('{"가": 1}', encoding="utf-8")
                with contextlib.redirect_stderr(io.StringIO()):
                    km_config.again(lambda: km_config.write_config(str(cfg), {**km_config.read_config(str(cfg)), "나": 2}))
                self.assertEqual(json.loads(cfg.read_text(encoding="utf-8")), {"가": 1, "나": 2, "내가 저장": 5})

    def test_a_document_deleted_meanwhile_stays_deleted(self):
        """바꾸는 순간마다 하나씩 사용자가 문서를 지운다 — 다시 만들지 않는다. 없던 문서를 만들기로 했는데 그 사이에 생겼으면 그것을 둔다."""
        names = ("read", "_call", "_write", "_note_info", "_side", "_look")
        real = {n: getattr(sw, n) for n in names}
        for disk in ("서로 바꿈", "못 바꿈"):
            for shown in (OLD, ..., None):
                n, fired = 0, True
                while fired:
                    self.fresh()
                    if shown is None:
                        self.note.unlink()
                    count, fired, acted = 0, False, False

                    def step():
                        nonlocal count, fired, acted
                        count += 1
                        if count == n + 1:
                            fired = True
                            if shown is None:
                                if not self.note.exists():
                                    self.note.write_bytes(MINE)
                                    acted = True
                            elif self.note.exists():
                                self.note.unlink()
                                acted = True

                    def wrap(name):
                        def go(*a, **k):
                            step()
                            out = None if name == "_call" and disk == "못 바꿈" else real[name](*a, **k)
                            step()
                            return out
                        return go
                    with contextlib.ExitStack() as on, self.subTest(disk=disk, shown=shown, n=n):
                        for name in names:
                            on.enter_context(mock.patch.object(sw, name, wrap(name)))
                        try:
                            sw.renew(str(self.note), NEW, str(self.v), shown)
                            failed = ""
                        except OSError as e:
                            failed = e.strerror
                        if acted and shown is None:
                            self.assertEqual((self.note.read_bytes(), "문서가 생겨" in failed), (MINE, True))
                        elif acted and not (shown is ... and n < 2):      # 안 주면 처음 읽은 때부터다
                            self.assertFalse(self.note.exists(), failed)
                        elif not acted:
                            self.assertEqual((self.note.read_bytes(), failed), (NEW, ""))
                    n += 1
                self.assertGreater(n, 4)

    def test_every_reader_waits_for_a_change_in_progress(self):
        """다른 창이 설정을 바꾸느라 이름이 빈 동안, 설정을 읽는 대본은 하나도 «설정 없음»으로 지나가지 않는다 — 끝나기를 기다렸다가 적힌 값을 읽는다."""
        cfg, home = self.v / "km-config.json", self.d / "home"
        home.mkdir()
        rules = self.d / "rules"
        rules.mkdir()
        cfg.write_text(json.dumps({"storage": {"obsidian": {"vaultPath": str(self.v), "noteName": "{제목}"}}, "browser": {"provider": "aside"}, "routing": {"auto": False}, "linking": {"semantic_adapter": {"endpoint": "http://127.0.0.1:1"}},
                                   "search": {"graphrag": False, "memoryBank": False, "excludeDirs": ["비밀"], "ruleCorpus": {"root": str(rules), "globs": ["*.md"]}}}, ensure_ascii=False), encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("KM_", "CLAUDE", "GRAPHRAG", "XDG"))}
        env.update(HOME=str(home), KM_BODY_FTS_CACHE_DIR=str(self.d / "cache"))
        first = "import sys\nsys.path.insert(0, %r)\nc, v = sys.argv[1:]\n" % SCRIPTS
        py = lambda code: [sys.executable, "-I", "-B", "-c", first + code, str(cfg), str(self.v)]
        tool = lambda name, *a: [sys.executable, "-I", "-B", os.path.join(SCRIPTS, name), *map(str, a)]
        engine = (ROOT / "scripts/graphrag-ops/tofugraph.sh").read_text(encoding="utf-8")
        reads = {
            "read_config": (py("import km_config as m\nprint(m.read_config(c)['browser'])"), "aside"),
            "show": (tool("km_config.py", "show", cfg), "aside"),
            "for_vault": (py("import km_where as m\nprint(m.for_vault(v))"), "km-config.json"),
            "elsewhere": (py("import km_where as m\nprint(m.elsewhere({}, v + '/하위'))"), "km-config.json"),
            "here": (py("import km_where as m\nprint(m.here({}, v))"), "km-config.json"),
            "검색 서버": (py("import km_search_server as m\nprint(m.choices(v)['ask'])"), "off"),
            "뺀 폴더": (py("import km_fts5_ws as m\nprint(m.config_exclude_dirs(v))"), "비밀"),
            "지난 대화": (tool("km_memory_bank.py", "--status", "--config", cfg), "disabled(config)"),
            "길잡이": (py("import km_route_detect as m\nm._libs()\nprint(m.switched_off({}, {'KM_CONFIG': c}, '/'))"), "True"),
            "브라우저": (py("import km_browser_detect as m\nprint(m.provider_from_config([c]))"), "aside"),
            "색인": (py("import km_index as m\nprint(m.vault_from_config([c]))"), "내 볼트"),
            "이름 모양": (py("import km_note_name as m\nprint(m.setting([c]))"), "{제목}"),
            "규칙": (tool("km_rules_route.py", "--config", cfg, "--query", "가나"), "tokens="),
            "tofugraph.sh": (["bash", "-c", engine[engine.index("km_cfg() {"):engine.index("\n}\n", engine.index("km_cfg() {")) + 3] + "km_cfg linking.semantic_adapter.endpoint"], "http://127.0.0.1:1"),
        }
        change = """import os, sys
sys.path.insert(0, %r)
import km_config, km_swap as sw
sw._call = lambda *a: None
real = os.rename
def rename(a, b):
    real(a, b)
    print("비었음", flush=True)
    sys.stdin.readline()
os.rename = rename
km_config.write_config(sys.argv[1], {**km_config.read_config(sys.argv[1]), "a": sys.argv[2]})""" % SCRIPTS
        for i in range(0, len(reads), 2):        # 둘씩 — 한꺼번에 켜면 메모리를 400MB 쓴다
            some = {k: reads[k] for k in list(reads)[i:i + 2]}
            p = subprocess.Popen([sys.executable, "-I", "-B", "-c", change, str(cfg), str(i)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
            self.assertEqual((p.stdout.readline(), cfg.exists()), ("비었음\n", False))
            more = dict(env, KM_CONFIG=str(cfg), KM_FTS=os.path.join(SCRIPTS, "km_fts5_ws.py"))
            running = {k: subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=more, cwd=self.d) for k, (cmd, _) in some.items()}
            time.sleep(3)
            early = [k for k, q in running.items() if q.poll() is not None]
            _, err = p.communicate("\n", timeout=30)
            self.assertEqual((p.returncode, early), (0, []), err)
            for k, q in running.items():
                out, _ = q.communicate(timeout=60)
                with self.subTest(k):
                    self.assertEqual((q.returncode, reads[k][1] in out), (0, True), out)

    def test_yes_does_not_replace_what_was_saved_at_the_last_moment(self):
        """«예»의 지문을 본 뒤, 바꾸기 바로 앞에 저장된(지운 · 새로 생긴) 문서도 안 바꾼다. 나머지는 바꾸고, 못 바꾼 것을 새 지문과 함께 다시 보인다."""
        for disk, what in ((d, w) for d in (real_call, no_disk) for w in ("저장", "지움", "생김")):
            self.fresh()
            docs = [self.v / n for n in ("가.md", "나.md")]
            for f in docs:
                f.write_bytes(OLD)
                pathlib.Path(str(f) + ".R.new").write_bytes(NEW)
            if what == "생김":
                docs[0].unlink()
            real = sw.renew

            def renew(path, *a):
                if path == str(docs[0]):
                    docs[0].unlink() if what == "지움" else docs[0].write_bytes(MINE)
                return real(path, *a)
            with mock.patch.object(sw, "_call", disk), mock.patch.object(sw, "renew", renew), contextlib.redirect_stdout(io.StringIO()) as out:
                sw.drafts(str(self.v), str(self.v), "R", None, True)
                rc = sw.drafts(str(self.v), str(self.v), "R", out.getvalue().split()[-1], False)
            said = out.getvalue()
            self.assertEqual((rc, sw.read(docs[0]), docs[1].read_bytes(), pathlib.Path(str(docs[0]) + ".R.new").read_bytes(), pathlib.Path(str(docs[1]) + ".R.new").exists()), (1, None if what == "지움" else MINE, NEW, NEW, False), (what, said))
            why = {"저장": "저장된 글이 있어 바꾸지 않았습니다", "지움": "문서가 없어져 다시 만들지 않았습니다", "생김": "문서가 생겨 그것을 두었습니다"}[what]
            self.assertIn("그대로 둠: %s (그 사이에 %s" % (docs[0], why), said)
            self.assertEqual((said.count("지문: "), said.count("가.md 달라진 곳"), said.count("나.md 달라진 곳")), (2, 2, 1), said)

    def test_yes_is_for_the_draft_that_was_shown(self):
        """«예»의 지문을 본 뒤, 바꾸기 바로 앞에 초안이 달라지거나 없어지면 그 문서부터 멈추고 남은 것을 다시 보인다. 바뀐 초안은 남는다."""
        for what in ("달라짐", "없어짐"):
            self.fresh()
            docs = [self.v / n for n in ("가.md", "나.md", "다.md")]
            for f in docs:
                f.write_bytes(OLD)
                pathlib.Path(str(f) + ".R.new").write_bytes(NEW)
            late, real = pathlib.Path(str(docs[1]) + ".R.new"), sw.aside

            def aside(path, *a, **k):
                got = real(path, *a, **k)
                if path == str(docs[0]) + ".R.new":      # 첫 문서를 막 끝냈다
                    late.unlink() if what == "없어짐" else late.write_bytes(MINE)
                return got
            with mock.patch.object(sw, "aside", aside), contextlib.redirect_stdout(io.StringIO()) as out:
                sw.drafts(str(self.v), str(self.v), "R", None, True)
                rc = sw.drafts(str(self.v), str(self.v), "R", out.getvalue().split()[-1], False)
            said = out.getvalue()
            self.assertEqual((rc, [f.read_bytes() for f in docs], sw.read(late)), (1, [NEW, OLD, OLD], None if what == "없어짐" else MINE), said)
            self.assertIn("그 사이에 초안이 달라지거나 없어져 멈췄습니다: %s" % late, said)
            self.assertEqual(said.count("지문: "), 2, said)

    def test_a_draft_edited_or_withdrawn_at_any_moment(self):
        """«예»를 처리하는 모든 순간에 초안을 고치거나 치운다: 그때 초안이 그 이름에 있었으면 문서는 안 바뀐다(이미 쥔 뒤면 보여 드린 글이 들어간다). 고친 글은 어디에도 안 사라지고, 말없이 덮이지도 않는다. 문서를 못 바꾸면 초안은 제자리에 있다."""
        def write(p): p.write_bytes(MINE)
        def swap_in(p): (self.v / ".편집기").write_bytes(MINE); os.replace(self.v / ".편집기", p)
        def drop(p): p.unlink(missing_ok=True)
        real = {n: getattr(sw, n) for n in ("read", "_call", "_write", "_note_info", "_side", "_look")}
        for disk in ("서로 바꿈", "둘 다 없음"):
            for act in (write, swap_in, drop):
                at, last, stopped = 0, 1, 0
                while at <= last:
                    self.fresh()
                    draft = pathlib.Path(str(self.note) + ".R.new")
                    draft.write_bytes(NEW)
                    with contextlib.redirect_stdout(io.StringIO()) as out:
                        sw.drafts(str(self.v), str(self.v), "R", None, True)
                    mark, count, there = out.getvalue().split()[-1], 0, None

                    def step():
                        nonlocal count, there
                        count += 1
                        if count == at:
                            there = draft.exists()
                            act(draft)

                    def wrap(fn):
                        def go(*a, **k):
                            step()
                            out = fn(*a, **k)
                            step()
                            return out
                        return go
                    with contextlib.ExitStack() as on, contextlib.redirect_stdout(io.StringIO()) as out:
                        if disk == "둘 다 없음":
                            on.enter_context(mock.patch.object(os, "link", no_link))
                        for n, fn in real.items():
                            on.enter_context(mock.patch.object(sw, n, wrap(no_disk if n == "_call" and disk == "둘 다 없음" else fn)))
                        on.enter_context(mock.patch.object(os, "rename", wrap(os.rename)))
                        rc = sw.drafts(str(self.v), str(self.v), "R", mark, False)
                    said, last = out.getvalue(), last if at else count
                    with self.subTest(disk=disk, act=act.__name__, at=at):
                        if there:
                            self.assertEqual((self.note.read_bytes(), rc), (OLD, 1), said)
                            stopped += 1
                        elif not at:
                            self.assertEqual((self.note.read_bytes(), rc, draft.exists()), (NEW, 0, False), said)
                        if at and act is not drop:
                            self.assertIn(MINE, self.texts().values(), said)
                            if self.note.read_bytes() == NEW and draft.exists():
                                self.assertEqual((rc, str(draft) in said), (1, True), said)
                    at += 1
                self.assertGreater(stopped, 3)
        self.fresh()                         # 문서를 못 바꾸면 초안은 그대로 제자리에
        draft.write_bytes(NEW)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            sw.drafts(str(self.v), str(self.v), "R", None, True)
            with mock.patch.object(sw, "swap", side_effect=OSError(28, "no space")):
                rc = sw.drafts(str(self.v), str(self.v), "R", out.getvalue().split()[-1], False)
        self.assertEqual((rc, self.note.read_bytes(), draft.read_bytes()), (1, OLD, NEW), out.getvalue())

    def test_two_texts_mixed_on_a_disk_without_either(self):
        """서로 바꾸기도 하드 링크도 없는 디스크: 놓는 그 순간에 같은 파일에 저장하면 저장한 글자는 남고, 섞였을 수 있다고 자리와 앞 글이 있는 곳을 말한다. 아무도 저장하지 않으면 말하지 않는다."""
        cfg = self.v / "km-config.json"
        for late in (False, True):
            cfg.write_text('{"a": 1}', encoding="utf-8")
            km_config.read_config(str(cfg))
            real = os.fsync

            def sync(fd):
                if late and cfg.exists() and os.fstat(fd).st_ino == cfg.stat().st_ino:      # 우리 글을 막 쓴 그 자리에 편집기가 저장한다
                    cfg.write_text('{"n":7}', encoding="utf-8")
                return real(fd)
            with mock.patch.object(sw, "_call", no_disk), mock.patch.object(os, "link", no_link), mock.patch.object(sw.os, "fsync", sync), contextlib.redirect_stderr(io.StringIO()) as said:
                km_config.write_config(str(cfg), {"a": 2})
            self.assertEqual("섞였을 수 있습니다: %s · 앞 글: " % os.path.realpath(cfg) in said.getvalue(), late, said.getvalue())
            self.assertEqual('{"n":7}' in cfg.read_text(encoding="utf-8"), late)

    def test_a_note_saved_while_its_name_is_moved(self):
        """하드 링크로 옮기는 디스크: 새 이름을 붙이고 옛 이름을 떼는 사이에 옛 이름으로 저장한 글도 남는다. 쓰기로 옮기는 디스크도."""
        for disk in ("하드 링크만", "둘 다 없음"):
            for calls in ("link", "unlink", "rename", "_write"):
                for before in (True, False):
                    self.fresh()
                    at = sw if calls == "_write" else os
                    real, real_replace, fired = getattr(at, calls), os.replace, []

                    def go(*a, **k):
                        def save():
                            if not fired and str(self.v) in str(a[0]) and self.note.exists():
                                fired.append(1)
                                (self.v / ".편집기").write_bytes(MINE)
                                real_replace(self.v / ".편집기", self.note)
                        if before:
                            save()
                        if calls == "link" and disk == "둘 다 없음":
                            raise OSError(45, "하드 링크 없음")
                        out = real(*a, **k)
                        if not before:
                            save()
                        return out
                    with mock.patch.object(sw, "_call", no_disk), mock.patch.object(at, calls, go), contextlib.ExitStack() as on:
                        if disk == "둘 다 없음" and calls != "link":
                            on.enter_context(mock.patch.object(os, "link", no_link))
                        rc, said = sw.move(str(self.v), str(self.note), str(self.v / "새 자리.md"))
                    got = self.texts()
                    with self.subTest(disk=disk, calls=calls, before=before):
                        self.assertEqual((rc, (self.v / "새 자리.md").exists()), (0, True), said)
                        if fired:
                            self.assertIn(MINE, got.values(), got)

    def run_it(self, *a):
        p = subprocess.run([sys.executable, "-I", "-B", os.path.join(SCRIPTS, "km_swap.py"), *map(str, a)], capture_output=True, encoding="utf-8")
        self.assertEqual(p.stderr, "")
        return p.returncode, p.stdout

    def test_commands(self):
        draft, place = self.v / "_meta" / "draft-1.md", self.d / "place.txt"
        draft.parent.mkdir()
        for name, said in (("가/나.md", "저장함"), ("가/나.md", "이미 있음 — 다른 이름으로"), ("../밖.md", "볼트 밖이나 숨은 자리 — 다시 적기"), ("가/.숨음/나.md", "볼트 밖이나 숨은 자리 — 다시 적기"),
                           (str(self.d / "밖.md"), "볼트 밖이나 숨은 자리 — 다시 적기"), ("가/나.txt", "이름 끝이 .md 가 아님")):
            draft.write_bytes(name.encode())
            place.write_text(name + "\n", encoding="utf-8")
            self.assertEqual(self.run_it("move", "--vault", self.v, "--new", draft, "--place", place), (0 if said == "저장함" else 1, said + "\n"), name)
            self.assertEqual(draft.exists(), said != "저장함")
        self.assertEqual((self.v / "가" / "나.md").read_bytes(), "가/나.md".encode())
        # 두 창의 초안: 그 번호의 것만 다룬다
        (self.v / "노트.md.new").write_bytes(b"left by an older version")
        for run in ("A", "B"):
            (self.v / ("노트.md.%s.new" % run)).write_bytes(run.encode())
        args = ("drafts", "--vault", self.v, "--dir", self.v, "--run", "A")
        code, out = self.run_it(*args, "--show")
        self.assertRegex(out, r"^── 노트\.md 달라진 곳\(앞 20줄\)\n @@ .*\n -old\n \+A\n지문: [0-9a-f]{16}\n$")
        for wrong in ("", "0" * 16):
            code, said = self.run_it(*args, "--yes", wrong)
            self.assertEqual((code, self.note.read_bytes(), "아무것도 바꾸지 않았습니다" in said, said.endswith(out)), (1, OLD, True, True), said)
        code, out = self.run_it(*args, "--yes", out.split()[-1])
        self.assertEqual((code, self.note.read_bytes(), sorted(n for n in os.listdir(self.v) if n.endswith(".new"))), (0, b"A", ["노트.md.B.new", "노트.md.new"]), out)
        self.assertEqual(pathlib.Path(re.search("사본: (.*)", out)[1]).read_bytes(), OLD)
        code, out = self.run_it("drafts", "--vault", self.v, "--dir", self.v, "--run", "B", "--no")
        self.assertEqual((code, self.note.read_bytes(), sorted(n for n in os.listdir(self.v) if n.endswith(".new"))), (0, b"A", ["노트.md.new"]), out)
        self.assertIn(b"B", self.texts().values())
        for run in ("B", "*", "없음"):
            self.assertEqual(self.run_it("drafts", "--vault", self.v, "--dir", self.v, "--run", run, "--yes", "x")[0], 1)
            self.assertEqual(self.run_it("drafts", "--vault", self.v, "--dir", self.v, "--run", run, "--show"), (0, ""))
        self.assertEqual((self.v / "노트.md.new").read_bytes(), b"left by an older version")
        # 빈 새 글로는 바꾸지 않는다 · 찍어 둔 때와 다르면(없던 것이 생김 · 있던 것이 없어짐도) 바꾸지 않는다
        state = lambda: self.run_it("state", "--of", self.note)[1].split()[-1]
        go = lambda was: self.run_it("renew", "--vault", self.v, "--new", draft, "--to", self.note, "--was", was)
        draft.write_bytes(b"")
        code, out = go(state())
        self.assertEqual((code, self.note.read_bytes(), "그대로 둠" in out), (1, b"A", True))
        draft.write_bytes(NEW)
        was = state()
        for wrong in ("", "없음", "0" * 16):
            code, out = go(wrong)
            self.assertEqual((code, self.note.read_bytes(), "지금 지문: %s" % was in out), (1, b"A", True), out)
        self.note.unlink()
        self.assertEqual((go(was)[0], self.note.exists(), state()), (1, False, "없음"))
        self.assertEqual((go("없음")[0], self.note.read_bytes()), (0, NEW))
        self.note.write_bytes(MINE)
        self.assertEqual((go("없음")[0], go(state())[0], self.note.read_bytes()), (1, 0, NEW))

    def test_a_move_on_a_disk_without_either(self):
        draft = self.v / "draft.md"
        draft.write_bytes(NEW)
        with mock.patch.object(sw, "_call", no_disk), mock.patch.object(sw.os, "link", no_link):
            self.assertEqual(sw.move(str(self.v), str(draft), str(self.note)), (1, "이미 있음 — 다른 이름으로"))
            self.assertEqual(sw.move(str(self.v), str(draft), str(self.v / "새.md")), (0, "저장함"))
        self.assertEqual(((self.v / "새.md").read_bytes(), draft.exists(), self.note.read_bytes()), (NEW, False, OLD))

    @unittest.skipUnless(HAS_SWAP, "서로 바꾸는 기능이 없는 컴퓨터")
    def test_what_is_kept_is_not_a_note(self):
        """남긴 옛 글이 지금 노트처럼 나오지 않는다: 본문 색인 · 노트 목록 · 이름과 글 찾기 · 그래프가 읽는 것(*.md) · git."""
        word = "옛날회의낱말"
        self.note.write_text("# 회의\n%s\n[[다른 노트]]\n" % word, encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(self.v)], check=True)
        git = lambda *a: subprocess.run(["git", "-C", str(self.v), "-c", "user.name=a", "-c", "user.email=a@b", *a], capture_output=True, text=True, check=True).stdout
        kept = sw.renew(str(self.note), "# 회의\n지금 글\n".encode(), str(self.v))
        self.assertIn(word, pathlib.Path(kept).read_text(encoding="utf-8"))
        self.assertEqual(sorted(map(str, gate.scan_notes(str(self.v)))), ["노트.md"])
        self.assertEqual([p.name for p in self.v.rglob("*.md")], ["노트.md"])
        self.assertEqual(git("ls-files", "--others", "--exclude-standard", "-z").strip("\0"), "노트.md")
        env = dict(os.environ, HOME=str(self.d), KM_BODY_FTS_CACHE_DIR=str(self.d / "cache"), KM_BODY_FTS_DB="")
        ask = self.d / "word.txt"
        ask.write_text(word + "\n", encoding="utf-8")
        run = lambda *a: subprocess.run([sys.executable, "-I", "-B", *map(str, a)], capture_output=True, encoding="utf-8", env=env, cwd=self.d)
        p = run(ROOT / "scripts/km_index.py", "rebuild", "--vault", self.v)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        with mock.patch.dict(os.environ, env):
            db = __import__("km_index").db_for(fts, str(self.v))
            self.addCleanup(fts.close_cached_searchers)
            self.assertEqual((fts.search_ws_uni(db, word, top_k=5), [h[0] for h in fts.search_ws_uni(db, "지금 글", top_k=5)]), ([], ["노트.md"]))
        for verb in ("word", "title", "link", "source"):
            p = run(ROOT / "scripts/km_vault_find.py", verb, "--vault", self.v, "--from", ask)
            self.assertNotIn(sw.KEEP, p.stdout, verb)
        for text in ("*.md", "'*.md'", "--include=*.md"):      # 그래프 엔진과 명령 글의 훑기는 모두 .md 로 끝나는 것만 본다
            self.assertFalse(kept.endswith(".md"))

    @unittest.skipUnless(HAS_SWAP, "서로 바꾸는 기능이 없는 컴퓨터")
    def test_settings_file(self):
        """km-config.json: 앞 파일이 그대로 남고, 같은 글이면 안 남기고, 토큰 때문에 권한을 좁힌 것은 유지한다 · 기능 없는 디스크에서도 앞 파일이 남는다."""
        cfg = self.v / "km-config.json"
        cfg.write_text(json.dumps({"storage": {"notion": {"token": "PLACEHOLDER-NOT-A-TOKEN"}}, "a": 1}), encoding="utf-8")
        cfg.chmod(0o644)
        was, inode = cfg.read_bytes(), cfg.stat().st_ino
        held = open(cfg, "r+b", buffering=0)
        now = {**km_config.read_config(str(cfg)), "a": 2}
        with contextlib.redirect_stderr(io.StringIO()) as said:
            km_config.write_config(str(cfg), now)
        [kept] = [p for p in (self.v / sw.KEEP).rglob("*.kept")]
        self.assertEqual((json.loads(cfg.read_text(encoding="utf-8")), stat.S_IMODE(cfg.stat().st_mode), kept.read_bytes(), kept.stat().st_ino), (now, 0o600, was, inode))
        self.assertNotIn("PLACEHOLDER", said.getvalue())
        for _ in range(2):
            km_config.read_config(str(cfg))
            km_config.write_config(str(cfg), now)
        self.assertEqual(len(list((self.v / sw.KEEP).rglob("*.kept"))), 1)
        held.write(b"{late")
        held.close()
        km_config.read_config(str(cfg))
        with contextlib.redirect_stderr(io.StringIO()) as said:
            km_config.write_config(str(cfg), {**now, "a": 3})
        self.assertRegex(said.getvalue(), r"(?m)^CONFIG_NOTE=바꾼 뒤에 앞 파일에 저장된 글이 있습니다: ")
        self.assertNotIn("late", said.getvalue())
        km_config.read_config(str(cfg))
        with mock.patch.object(sw, "_call", no_disk), contextlib.redirect_stderr(io.StringIO()):
            km_config.write_config(str(cfg), {**now, "a": 4})
        self.assertEqual((json.loads(cfg.read_text(encoding="utf-8"))["a"], stat.S_IMODE(cfg.stat().st_mode)), (4, 0o600))
        self.assertEqual(sorted(json.loads(p.read_text(encoding="utf-8"))["a"] for p in (self.v / sw.KEEP).rglob("*.kept") if p != kept), [2, 3])

    @unittest.skipUnless(HAS_SWAP, "서로 바꾸는 기능이 없는 컴퓨터")
    def test_the_batch_scripts_in_the_skills(self):
        """/km:reform apply 의 본보기 스크립트를 적힌 그대로 침: 고친 노트의 앞 파일이 남고, 읽은 뒤에 저장된 노트와 이어진 노트는 그대로 두고 이름을 말한다."""
        blocks = lambda f: re.findall(r"(?ms)^```python\n(.*?)^```", (ROOT / "skills" / f).read_text(encoding="utf-8").replace("<KM_DIR>", SCRIPTS))
        [code] = [b for b in blocks("km-batch-python.md") if "def main():" in b]
        code, n = re.subn(r"(?ms)^def process\(.*?^    return content\n", "def process(content, filepath):\n    if '저장' in filepath:\n        open(filepath, 'w').write('saved')\n    return content.replace('old', 'new')\n", code)
        self.assertEqual(n, 1)
        script = self.d / "배치.py"
        script.write_text(code, encoding="utf-8")
        (self.v / "저장.md").write_bytes(OLD)
        (self.v / "그대로.md").write_bytes(b"x\r\n")
        (self.v / "이어진.md").write_bytes(OLD)
        os.link(self.v / "이어진.md", self.d / "다른 이름.md")
        run = lambda *a: subprocess.run([sys.executable, "-I", "-B", str(script), "--vault", str(self.v), *a, str(self.v)], capture_output=True, encoding="utf-8")
        self.note.write_bytes(b"old\r\n")
        p = run()
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        self.assertIn("Results: 1 modified, 1 unchanged, 2 errors", p.stdout)
        for name, why in (("저장.md", "그 사이에 저장된 노트라 고치지 않음"), ("이어진.md", "안전하게 바꿀 수 없어 그대로 둠")):
            self.assertRegex(p.stdout, r"\[ERROR\] .*%s: .*%s" % (name, why))
        got = self.texts()
        self.assertEqual({k: t for k, t in got.items() if k.endswith(".md")}, {"노트.md": b"new\n", "저장.md": b"saved", "이어진.md": OLD, "그대로.md": b"x\r\n"})
        self.assertEqual([t for k, t in got.items() if k.endswith(".kept")], [b"old\r\n"])
        self.assertEqual(sw.changed(str(self.v)), [])
        self.note.write_bytes(OLD)
        self.assertIn("[DRY-RUN] Would modify: %s" % self.note, run("--dry-run").stdout)
        self.assertEqual(self.note.read_bytes(), OLD)
        # 합치다 만 표시를 지우는 짧은 것
        [code] = [b for b in blocks("km-archive-reorganization.md") if "resolve_conflicts" in b]
        both = b"a\n<<<<<<< HEAD\nmine\n=======\ntheirs\n>>>>>>> x\nb\n"
        self.note.write_bytes(both)
        script.write_text(code.replace("{target}", str(self.v)).replace("{vault}", str(self.v)).replace("{때}", ""), encoding="utf-8")
        p = subprocess.run([sys.executable, "-I", "-B", str(script)], capture_output=True, encoding="utf-8")
        self.assertEqual((p.returncode, p.stdout, self.note.read_bytes()), (0, "%s 고침\n" % self.note, b"a\nmine\nb\n"), p.stderr)
        self.assertIn(both, self.texts().values())

    # 이 표에 없는 자리에서 파일을 지우거나 덮으면 떨어진다. 까닭 = 왜 사용자가 열어 둘 파일이 아닌가.
    ERASE = re.compile(r"os\.(?:unlink|remove|replace|rename|truncate)\(|\.unlink\(|\.rename\(|rmtree\(|shutil\.(?:move|copy)|write_(?:text|bytes)\(|open\([^)]*[\"'](?:w|wb|r\+|r\+b)[\"']")
    KNOWN = {
        "km_swap.py": (12, "여기가 그 한 곳 — 덮는 이름 바꾸기는 말했다는 표시(told)와 .km-kept 의 .gitignore 둘뿐(KM 이 만든 파일) · 떼는 하나는 그 .gitignore 의 임시 파일 · 대소문자만 바꾸는 것은 같은 파일"),
        "km_autoupdate.py": (1, "답을 적어 두는 KM 의 기록"),
        "km_delegation_gate.py": (2, "임시 폴더의 발주 기록 · 영수증"),
        "km_first_fetch.py": (1, "말했다는 표시"),
        "km_fts5_ws.py": (8, "본문 색인(볼트 밖 캐시)"),
        "km_index.py": (4, "색인 · 짓는 중 표시 · 기록"),
        "km_index_record.py": (9, "그래프 색인과 그 사본"),
        "km_llm_transport.py": (1, "임시 폴더의 요청 글"),
        "km_memory_bank.py": (1, "말했다는 표시"),
        "km_reform_run.py": (2, "빈 파일로 디스크를 시험해 본 임시 폴더 · 대소문자만 바꾸는 같은 파일의 이름"),
        "km_tiro.py": (17, "티로 설정 홈의 KM 제 파일 · KM 이름의 예약 파일"),
        "km_where.py": (1, "셋업한 자리의 목록(볼트 밖)"),
    }

    def test_nothing_else_erases_or_overwrites(self):
        got = {}
        for p in sorted((ROOT / "scripts").glob("*.py")):
            n = len(self.ERASE.findall(p.read_text(encoding="utf-8")))
            if n:
                got[p.name] = n
        self.assertEqual(got, {k: n for k, (n, _) in self.KNOWN.items()}, "파일을 지우거나 덮는 줄이 늘거나 줄었다 — 사용자의 파일이면 km_swap 을 쓰고, 아니면 까닭과 함께 표에 적는다")
        lines = [line.strip() for d in ("commands", "skills", "agents") for p in sorted((ROOT / d).rglob("*.md")) for block in re.findall(r"(?ms)^```python\n(.*?)^```", p.read_text(encoding="utf-8")) for line in block.splitlines() if self.ERASE.search(line.split("#")[0])]
        self.assertEqual(lines, [], "본보기 스크립트가 노트를 덮거나 지운다")
        bad = []
        for p in sorted(ROOT.glob("commands/**/*.md")):
            for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if re.search(r"(?:^|[;&|{(`] *)(?:mv|ln|rm|find [^|]*-delete)\b(?! *\.)", line) and re.search(r"VAULT_PATH|SH_DIR|DESIGN|\$O\b|\$OLDF|KM_PROFILE", line):
                    bad.append("%s:%d" % (p.relative_to(ROOT), i))
        self.assertEqual(bad, [], "볼트의 파일을 셸로 옮기거나 지우는 줄")


if __name__ == "__main__":
    unittest.main()
