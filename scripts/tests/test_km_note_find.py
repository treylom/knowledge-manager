#!/usr/bin/env python3
"""test_km_note_find.py — 찾던 노트가 안 나온 까닭을 짚고, 허락한 것만 고치고, 색인까지 이어 다시 나오게 하는가. 지어낸 볼트와 임시 색인 자리만 쓴다.

안 나오던 노트가 고친 뒤 나옴 · 보기만 하면(= 거절하면) 파일이 글자까지 그대로 · 이미 나오는 노트에는 아무것도 권하지 않음 ·
뺀 폴더 · 낡은 색인 · 색인 없음 · 다른 볼트의 색인 · 없는 노트가 별칭보다 먼저 · 별칭 하나로 다른 노트가 밀리면 말함 · 되돌리기.
"""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(REPO, "scripts")
sys.path.insert(0, SCRIPTS)
import km_fts5_ws as fts  # noqa: E402
import km_index  # noqa: E402
import km_note_find  # noqa: E402

ASK = "동시 편집할 때 생기는 충돌은 어떻게 해결해?"
NOTE = "개념/CRDT 정리.md"
TEXT = "# CRDT 정리\n\n여러 사람이 한 문서를 고쳐도 모두 같은 글로 모이는 자료 구조.\n"
OTHERS = ["동시 접속 늘리기", "편집 도구 비교", "충돌 테스트 기록", "일정 충돌 줄이기", "문제 해결 순서", "동시 통역 준비", "영상 편집 배우기", "편집 규칙"]


def read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


class Find(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="km find "))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.vault = os.path.join(self.tmp, "내 볼트")
        self.env = mock.patch.dict(os.environ, {"HOME": self.tmp, "KM_BODY_FTS_CACHE_DIR": os.path.join(self.tmp, "cache"), "KM_BODY_FTS_DB": ""})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(fts.close_cached_searchers)
        self.put(NOTE, TEXT)
        for s in OTHERS:
            self.put("기록/%s.md" % s, "# %s\n\n%s 에 대해 적은 글. 충돌 해결과 동시 편집도 조금 다룬다.\n" % (s, s))
        self.put("개념/개념-MOC.md", "---\ntype: moc\n---\n# 개념\n\n## 노트\n\n- [[편집 규칙]]\n- [[문제 해결 순서]]\n\n## 할 일\n\n적을 것.\n")
        self.rebuild()

    def put(self, rel, text):
        p = os.path.join(self.vault, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode())

    def get(self, rel):
        with open(os.path.join(self.vault, rel), "rb") as f:
            return f.read()

    def call(self, main, args, code=0):
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            got = main(args)
        out.seek(0)
        said = out.read()
        self.assertEqual(got, code, said)
        return said

    def rebuild(self, *more):
        self.call(km_index.main, [*(more or ["rebuild"]), "--vault", self.vault])

    def tree(self):
        return {r: self.get(r) for t, _, fs in os.walk(self.vault) for f in fs for r in [os.path.relpath(os.path.join(t, f), self.vault)]}

    def say(self, name, text):
        p = os.path.join(self.tmp, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        return p

    def run_it(self, *args, code=0):
        return self.call(km_note_find.main, list(args), code)

    def look(self, note=NOTE, ask=ASK, code=0):
        before = self.tree()
        out = self.run_it("look", "--vault", self.vault, "--ask", self.say("ask.txt", ask), "--note", self.say("note.txt", note), code=code)
        self.assertEqual(self.tree(), before, "보기만 했으면 볼트의 파일이 글자까지 그대로여야 함")
        return out

    def fix(self, note=NOTE, ask=ASK, code=0, **what):
        args = [x for k, v in what.items() for x in ("--" + k, self.say(k + ".txt", v))]
        return self.run_it("fix", "--vault", self.vault, "--ask", self.say("ask.txt", ask), "--note", self.say("note.txt", note), *args, code=code)

    @staticmethod
    def val(out, key):
        return re.findall(r"(?m)^%s=(.*)$" % key, out)

    def state(self, out):
        return self.val(out, "FIND")[0]

    # ── 못 찾은 노트 ──
    def test_missed_note_gets_all_three_kinds_of_help(self):
        out = self.look()
        self.assertEqual(self.state(out), "low")
        self.assertEqual(self.val(out, "FIND_NOTE"), [NOTE])
        self.assertEqual(self.val(out, "FIND_RANK"), ["없음"])
        self.assertEqual(len(self.val(out, "FIND_TOP")), 5)
        for w in ("동시", "편집", "충돌"):
            self.assertIn(w, self.val(out, "FIND_LACKS")[0])
            self.assertIn(w, self.val(out, "FIND_ALIAS")[0])
        self.assertEqual(self.val(out, "FIND_MOC"), ["개념/개념-MOC.md"])
        self.assertEqual(self.val(out, "FIND_LINE"), ["- [[CRDT 정리]]"])
        self.assertTrue(self.val(out, "FIND_LINK")[0].startswith("기록/"))

    def test_not_one_letter_of_a_note_changes_before_the_user_agrees(self):
        stamp = lambda: {r: os.stat(os.path.join(self.vault, r)).st_mtime_ns for r in self.tree()}
        before = self.tree(), stamp()
        for note in (NOTE, "편집 규칙", "없는 노트", "개념-MOC"):
            self.look(note=note)
        self.assertIn("FIX=no", self.fix(code=1), "고른 것이 하나도 없으면")
        self.assertEqual((self.tree(), stamp()), before)

    def test_alias_fix_makes_it_found_and_undo_puts_every_byte_back(self):
        out = self.fix(alias="동시 편집 충돌 해결")
        self.assertEqual(self.val(out, "FIX"), ["done"])
        self.assertEqual(self.val(out, "FIX_CHANGED"), [NOTE])
        self.assertEqual(self.get(NOTE).decode(), '---\naliases:\n  - "동시 편집 충돌 해결"\n---\n\n' + TEXT)
        self.assertRegex(self.val(out, "FIX_RANK")[0], r"^없음 → [1-5]$")
        self.assertEqual(self.state(self.look()), "ok")
        self.assertIn(NOTE, self.val(self.look(), "FIND_TOP")[:5])
        keep = self.val(out, "FIX_UNDO")[0]
        self.assertFalse(keep.startswith(self.vault), "사본이 볼트 안에 있으면 노트로 검색에 나온다")
        self.assertEqual(self.val(self.run_it("undo", "--at", keep), "UNDO"), ["done"])
        self.assertEqual(self.get(NOTE).decode(), TEXT)
        self.assertEqual(self.state(self.look()), "low")

    def test_moc_and_link_lines(self):
        moc, rel = self.get("개념/개념-MOC.md").decode(), "기록/편집 규칙.md"
        old = self.get(rel).decode()
        out = self.fix(moc="개념/개념-MOC.md", link=rel)
        self.assertEqual(self.val(out, "FIX_CHANGED"), ["개념/개념-MOC.md", rel])
        self.assertEqual(self.get("개념/개념-MOC.md").decode(), moc.replace("- [[문제 해결 순서]]\n", "- [[문제 해결 순서]]\n- [[CRDT 정리]]\n"))
        self.assertEqual(self.get(rel).decode(), old + "\n## 관련 노트\n\n- [[CRDT 정리]]\n")
        self.assertEqual(self.get(NOTE).decode(), TEXT)
        self.assertEqual(self.val(self.fix(moc="개념/개념-MOC.md"), "FIX"), ["same"], "이미 있는 줄을 또 넣지 않는다")
        again = self.look()
        self.assertEqual(self.val(again, "FIND_MOC") + self.val(again, "FIND_LINK"), [])

    def test_a_line_goes_after_what_hangs_under_the_last_item(self):
        head, moc = "---\ntype: moc\n---\n# 개념\n\n", "개념/개념-MOC.md"
        for old, new in (
            ("- [[개요]]\n  - [[세부 1]]\n  - [[세부 2]]\n", "- [[개요]]\n  - [[세부 1]]\n  - [[세부 2]]\n- [[CRDT 정리]]\n"),
            ("- [[개요]]\n\t- [[세부]]\n\n\t  덧붙인 글\n\n끝 글\n", "- [[개요]]\n\t- [[세부]]\n\n\t  덧붙인 글\n- [[CRDT 정리]]\n\n끝 글\n"),
            ("- [[개요]]\n  - [[세부]]", "- [[개요]]\n  - [[세부]]\n- [[CRDT 정리]]\n"),
            ("- [[개요]]\n이어 쓴 글\n둘째 줄\n\n끝 글\n", "- [[개요]]\n이어 쓴 글\n둘째 줄\n- [[CRDT 정리]]\n\n끝 글\n"),
            ("- [[개요]]\n## 다음\n", "- [[개요]]\n- [[CRDT 정리]]\n## 다음\n"),
            ("- [[개요]]\n1. 순서\n", "- [[개요]]\n- [[CRDT 정리]]\n1. 순서\n"),
            ("- [[개요]]\n> 인용\n", "- [[개요]]\n- [[CRDT 정리]]\n> 인용\n"),
            ("````\n```\n- [[가]]\n- [[나]]\n````\n\n- [[개요]]\n", "````\n```\n- [[가]]\n- [[나]]\n````\n\n- [[개요]]\n- [[CRDT 정리]]\n"),
            ("* [[개요]]\n* [[둘]]\n\n    들여쓴 글\n", "* [[개요]]\n* [[둘]]\n\n    들여쓴 글\n* [[CRDT 정리]]\n"),
        ):
            with self.subTest(old=old):
                self.put(moc, head + old)
                self.rebuild()
                self.fix(moc=moc)
                self.assertEqual(self.get(moc).decode(), head + new)

    def test_a_line_never_goes_into_the_front_matter(self):
        moc = "개념/개념-MOC.md"
        for head in ("---\ntype: moc\nrelated:\n- \"[[하나]]\"\n- \"[[둘]]\"\n- \"[[셋]]\"\n---\n", "---\ntype: moc\n# 노트\nrelated:\n- \"[[하나]]\"\n...\n"):
            for old, new in (("# 개념\n\n- [[개요]]\n", "# 개념\n\n- [[개요]]\n- [[CRDT 정리]]\n"), ("글만 있음\n", "글만 있음\n\n- [[CRDT 정리]]\n")):
                with self.subTest(head=head, old=old):
                    self.put(moc, head + old)
                    self.rebuild()
                    self.fix(moc=moc)
                    self.assertEqual(self.get(moc).decode(), head + new)

    def test_same_name_twice_links_by_path(self):
        self.put("다른 곳/CRDT 정리.md", "# 다른 글\n")
        self.rebuild()
        self.assertEqual(self.val(self.look(), "FIND_LINE"), ["- [[개념/CRDT 정리|CRDT 정리]]"])
        out = self.look(note="CRDT 정리")
        self.assertEqual(self.state(out), "which")
        self.assertEqual(sorted(self.val(out, "FIND_NOTE")), sorted([NOTE, "다른 곳/CRDT 정리.md"]))

    # ── 이미 나오는 노트 ──
    def test_note_already_in_the_top_five_gets_no_alias(self):
        out = self.look(note="편집 규칙", ask="편집 규칙")
        self.assertEqual(self.state(out), "ok")
        self.assertEqual(self.val(out, "FIND_ALIAS") + self.val(out, "FIND_MOC") + self.val(out, "FIND_LINK"), [])

    # ── 별칭보다 먼저 볼 까닭 ──
    def test_note_in_a_left_out_folder(self):
        self.rebuild("exclude", "add", "개념")
        out = self.look()
        self.assertEqual(self.state(out), "hidden")
        self.assertEqual(self.val(out, "FIND_FOLDER"), ["개념"])
        self.assertNotIn("FIND_ALIAS", out)
        before = self.tree()
        self.assertIn("뺀 폴더", self.fix(alias="동시 편집 충돌 해결", code=1))
        self.assertEqual(self.tree(), before)

    def test_unknown_left_out_list_says_so(self):
        self.put("km-config.json", '{"search": {"excludeDirs": ["../밖"]}}')
        out = self.look()
        self.assertEqual(self.state(out), "unknown")
        self.assertNotIn("FIND_TOP", out)

    def test_note_newer_than_the_index(self):
        self.put("개념/새 노트.md", "# 새 노트\n동시 편집 충돌 해결.\n")
        self.assertEqual(self.state(self.look(note="새 노트")), "stale")
        self.put(NOTE, TEXT + "동시 편집\n")
        self.assertEqual(self.state(self.look()), "stale")
        self.rebuild()
        self.assertNotEqual(self.state(self.look()), "stale")

    def test_no_index_and_index_of_another_vault(self):
        db = fts.default_db_path(self.vault)
        kept = db + ".kept"
        os.rename(db, kept)
        self.assertEqual(self.state(self.look()), "no-index")
        other = os.path.join(self.tmp, "남의 볼트")
        os.makedirs(other)
        with open(os.path.join(other, "글.md"), "w", encoding="utf-8") as f:
            f.write("# 글\n")
        os.environ["KM_BODY_FTS_DB"] = db
        self.call(km_index.main, ["rebuild", "--vault", other])
        self.assertEqual(self.state(self.look()), "other-index")

    def test_note_that_is_not_in_the_vault(self):
        out = self.look(note="없는 노트")
        self.assertEqual(self.state(out), "missing")
        self.assertIn(self.vault, out)
        out = self.look(note="crdt정리")
        self.assertEqual((self.state(out), self.val(out, "FIND_NOTE")), ("low", [NOTE]), "띄어쓰기나 대소문자가 달라도 하나뿐이면 그 노트")

    # ── 별칭이 다른 노트를 밀 때 ──
    def test_alias_that_is_another_notes_name_is_refused(self):
        before = self.tree()
        self.assertIn("다른 노트", self.fix(alias="편집 규칙", code=1))
        self.put("기록/별칭 있는 글.md", '---\naliases: ["공동 문서"]\n---\n글\n')
        self.rebuild()
        self.assertIn("다른 노트", self.fix(alias="공동 문서", code=1))
        self.assertEqual({k: v for k, v in self.tree().items() if "별칭 있는" not in k}, before)

    def test_pushed_note_is_named(self):
        self.put("기록/충돌.md", "# 짧은 글\n\n아무 말.\n")
        self.rebuild()
        out = self.fix(alias="충돌 충돌 충돌")
        self.assertEqual(self.val(out, "FIX_PUSHED"), ["기록/충돌.md · 제 이름으로 찾을 때 1위 → 2위"])
        self.assertEqual(fts.search_ws_uni(fts.default_db_path(self.vault), "충돌", top_k=2)[1][0], "기록/충돌.md")

    def test_good_alias_pushes_nobody(self):
        self.assertEqual(self.val(self.fix(alias="동시 편집 충돌 해결"), "FIX_PUSHED"), [])

    # ── 머리말 꼴 ──
    def test_front_matter_forms(self):
        for old, new in (
            ("---\ntags: [a]\n---\n글\n", '---\ntags: [a]\naliases:\n  - "새 이름"\n---\n글\n'),
            ("---\naliases: [하나, 둘]\ntags: a\n---\n글\n", '---\naliases: [하나, 둘, "새 이름"]\ntags: a\n---\n글\n'),
            ("---\naliases: []\n---\n글\n", '---\naliases: ["새 이름"]\n---\n글\n'),
            ("---\naliases:\n- 하나\n- 둘\ntags: a\n---\n글\n", '---\naliases:\n- 하나\n- 둘\n- "새 이름"\ntags: a\n---\n글\n'),
            ("---\naliases:\n    - 하나\n---\n글\n", '---\naliases:\n    - 하나\n    - "새 이름"\n---\n글\n'),
            ("---\naliases:\ntags: a\n---\n글\n", '---\naliases:\n  - "새 이름"\ntags: a\n---\n글\n'),
            ("---\nalias: 하나\n---\n글\n", '---\nalias:\n  - 하나\n  - "새 이름"\n---\n글\n'),
            ("---\r\ntags: a\r\n---\r\n글\r\n", '---\r\ntags: a\r\naliases:\r\n  - "새 이름"\r\n---\r\n글\r\n'),
            ("글만 있음", '---\naliases:\n  - "새 이름"\n---\n\n글만 있음'),
            ("# 제목\r\n\r\n글\r\n", '---\r\naliases:\r\n  - "새 이름"\r\n---\r\n\r\n# 제목\r\n\r\n글\r\n'),
            ("", '---\naliases:\n  - "새 이름"\n---\n\n'),
        ):
            with self.subTest(old=old):
                self.put(NOTE, old)
                self.rebuild()
                self.fix(alias="새 이름")
                self.assertEqual(self.get(NOTE).decode(), new)

    def test_front_matter_it_cannot_edit_safely_is_left_alone(self):
        for old in (b"---\naliases: [a,\n  b]\n---\n\xea\xb8\x80\n", b"---\naliases: [a] # x\n---\n\xea\xb8\x80\n", b"\xff\xfe\x00", "﻿---\ntags: a\n---\n글\n".encode(), b"---\n" + b"k: v\n" * 130 + b"---\n"):
            with self.subTest(old=old[:30]):
                self.put(NOTE, old)
                self.rebuild()
                self.assertIn("FIX=no", self.fix(alias="새 이름", code=1))
                self.assertEqual(self.get(NOTE), old)

    def test_bad_words_are_refused_before_any_file_changes(self):
        before = self.tree()
        for what in ({"alias": "가"}, {"alias": "하나\n둘"}, {"alias": 'a", "b'}, {"alias": "[[x]]"}, {"alias": "가" * 61}, {"moc": "../밖.md"}, {"moc": "없는-MOC.md"},
                     {"alias": "좋은 별칭", "moc": "없는-MOC.md"}, {"link": NOTE}):
            with self.subTest(what=what):
                self.assertIn("FIX=no", self.fix(code=1, **what))
                self.assertEqual(self.tree(), before)

    def test_a_note_that_cannot_be_written(self):
        before, moc = self.tree(), os.path.join(self.vault, "개념/개념-MOC.md")
        os.chmod(moc, 0o444)
        out = self.fix(alias="새 이름", moc="개념/개념-MOC.md", code=1)
        self.assertIn("FIX=no", out)
        self.assertIn("개념/개념-MOC.md", out)
        self.assertEqual(self.tree(), before)

    def test_link_files_are_not_written_through(self):
        out = os.path.join(self.tmp, "밖.md")
        with open(out, "w", encoding="utf-8") as f:
            f.write("밖\n")
        os.symlink(out, os.path.join(self.vault, "개념/링크.md"))
        self.assertIn("FIX=no", self.fix(note="개념/링크.md", alias="새 이름", code=1))
        self.assertIn("FIX=no", self.fix(link="개념/링크.md", code=1))
        with open(out, encoding="utf-8") as f:
            self.assertEqual(f.read(), "밖\n")

    # ── 되돌리기 · 받은 글 ──
    def test_an_alias_that_would_not_read_back_is_not_written(self):
        old = "---\naliases: [둘]\nalias: 하나\n---\n글\n"   # 두 칸으로 나눠 적은 노트 — 더한 뒤 다시 읽으면 차례가 달라진다
        self.put(NOTE, old)
        self.rebuild()
        self.assertIn("FIX=no", self.fix(alias="새 이름", code=1))
        self.assertEqual(self.get(NOTE).decode(), old)

    def test_a_line_that_changes_anything_else_is_not_written(self):
        moc = "개념/개념-MOC.md"
        before = self.tree()
        for broken in (lambda t, line, h: t.replace("- [[편집 규칙]]\n", line + "\n"), lambda t, line, h: t.replace("type: moc\n", "type: moc\n" + line + "\n"), lambda t, line, h: line + "\n"):
            with mock.patch.object(km_note_find, "add_line", broken):
                self.assertIn("FIX=no", self.fix(moc=moc, code=1))
            self.assertEqual(self.tree(), before)

    def test_a_note_changed_meanwhile_stops_it_and_the_first_note_goes_back(self):
        moc, first = "개념/개념-MOC.md", self.get(NOTE)
        mine = self.get(moc) + "방금 내가 씀\n".encode()

        real = os.urandom

        def meanwhile(n):
            self.put(moc, mine)
            return real(n)
        with mock.patch.object(km_note_find.os, "urandom", meanwhile):
            self.assertIn("FIX=no", self.fix(alias="새 이름", moc=moc, code=1))
        self.assertEqual(self.get(moc), mine)      # 사용자가 방금 쓴 글을 덮지 않는다
        self.assertEqual(self.get(NOTE), first)    # 앞서 고친 노트도 원래 글로

    def test_the_others_go_back_when_one_cannot(self):
        """세 번째 노트에서 멈춰 앞의 둘을 되돌리는데 첫째에 방금 저장한 글이 있음 — 그 글은 두고 이름을 말하고, 둘째는 되돌린다."""
        moc, last = "개념/개념-MOC.md", "기록/편집 규칙.md"
        was, mine, n = self.get(moc), "방금 저장함\n".encode(), []
        real = km_note_find.write_note

        def write(root, rel, a, b):
            n.append(rel)
            if len(n) in (3, 4):
                self.put(rel, mine)
            return real(root, rel, a, b)
        with mock.patch.object(km_note_find, "write_note", write):
            out = self.fix(alias="새 이름", moc=moc, link=last, code=1)
        self.assertEqual(n, [NOTE, moc, last, NOTE, moc])
        self.assertEqual((self.val(out, "FIX_LEFT"), self.get(NOTE), self.get(moc), self.get(last)), ([NOTE], mine, was, mine), out)

    def test_undo_keeps_what_the_user_wrote_later(self):
        keep = self.val(self.fix(alias="동시 편집 충돌 해결", moc="개념/개념-MOC.md"), "FIX_UNDO")[0]
        mine = self.get(NOTE) + "내가 더 씀\n".encode()
        self.put(NOTE, mine)
        out = self.run_it("undo", "--at", keep)
        self.assertEqual(self.val(out, "UNDO_KEPT"), [NOTE])
        self.assertEqual(self.get(NOTE), mine)
        self.assertNotIn("CRDT", self.get("개념/개념-MOC.md").decode())

    def test_file_dates_and_mode_stay(self):
        p = os.path.join(self.vault, NOTE)
        os.chmod(p, 0o640)
        a = os.stat(p)
        self.fix(alias="동시 편집 충돌 해결")
        b = os.stat(p)
        self.assertEqual(a.st_mode, b.st_mode)
        if sys.platform == "darwin":
            tag = "com.apple.metadata:_kMDItemUserTags"
            os.utime(p, (1.7e9, 1.7e9))      # 만든 날이 오래된 노트
            subprocess.run(["xattr", "-w", tag, "빨강", p], check=True)
            born = os.stat(p).st_birthtime
            self.assertLess(born, 1.8e9)
            keep = self.val(self.fix(moc="개념/개념-MOC.md", alias="같이 고치기 충돌"), "FIX_UNDO")[0]
            for what in ("고침", "되돌림"):
                self.assertAlmostEqual(os.stat(p).st_birthtime, born, delta=0.001, msg=what)
                self.assertEqual(subprocess.run(["xattr", "-p", tag, p], capture_output=True, text=True).stdout.strip(), "빨강", what)
                self.assertGreater(os.stat(p).st_mtime, born + 1e6)
                self.run_it("undo", "--at", keep)

    def test_a_late_save_of_an_open_note(self):
        """편집기가 연 채로 있다가 고친 한참 뒤에 저장함 — 그 글이 볼트 어딘가에 남고, 다음 실행이 자리를 말한다."""
        late = "연 채로 있다가 나중에 저장한 글\n".encode()
        for step in ("고친 뒤", "되돌린 뒤"):
            self.put(NOTE, TEXT)
            self.rebuild()
            with open(os.path.join(self.vault, NOTE), "r+b", buffering=0) as held:
                out = self.fix(alias="동시 편집 충돌 해결")
                if step == "되돌린 뒤":
                    self.run_it("undo", "--at", self.val(out, "FIX_UNDO")[0])
                self.fix(alias="같이 고치기", moc="개념/개념-MOC.md")      # 다른 실행이 한 번 더
                held.write(late)
                held.truncate()
            with self.subTest(step=step):
                at = [r for r, b in self.tree().items() if b == late]
                self.assertEqual(len(at), 1, "나중에 저장한 글이 사라짐")
                out = self.look()
                self.assertTrue([x for x in self.val(out, "FIX_LATE") if at[0] in x], out)
                self.assertIn("FIX_LATE=", self.fix(alias="한 번 더"))
                self.assertNotIn("FIX_LATE=", self.look())
                self.assertEqual(self.tree()[at[0]], late)
            shutil.rmtree(os.path.join(self.vault, ".km-kept"))
            self.run_it("look", "--vault", self.vault, "--ask", self.say("ask.txt", ASK), "--note", self.say("note.txt", NOTE))

    def test_a_save_in_the_middle_of_a_fix(self):
        """고치기가 마지막으로 견준 바로 뒤에 사용자가 저장함 — 그 글이 노트에 그대로 있고, 고치지 않았다고 말한다."""
        p, n = os.path.join(self.vault, NOTE), 0
        was, mine = self.get(NOTE), self.get(NOTE) + "내가 방금 저장함\n".encode()

        class Raw(bytes):
            left = 0

            def look(self, other):
                same = bytes(self) == bytes(other)
                Raw.left -= 1
                if Raw.left == 0:
                    with open(p, "wb") as f:
                        f.write(mine)
                return same
            __hash__ = bytes.__hash__
            __eq__ = look
            __ne__ = lambda self, other: not self.look(other)
        for n in (1, 2):
            self.put(NOTE, was)
            Raw.left = n
            with contextlib.suppress(km_note_find.No):
                km_note_find.write_note(self.vault, NOTE, Raw(was), b"new\n")
            with self.subTest(n=n):
                self.assertIn(mine, self.tree().values())

    def test_a_note_that_cannot_be_swapped_is_only_shown(self):
        """하드 링크로 이어진 노트와, 서로 바꾸는 기능이 없는 디스크 · 윈도우에서는 고치지 않고 넣을 줄만 보여 준다. 앞에서 고친 노트는 되돌린다."""
        moc = "개념/개념-MOC.md"
        twin = os.path.join(self.tmp, "같은 글.md")
        for why in ("이어진 노트", "이어진 목차", "디스크"):
            was = {k: v for k, v in self.tree().items() if ".km-kept" not in k}
            on = mock.patch.object(km_note_find.km_swap, "_call", lambda *a: None) if why == "디스크" else contextlib.nullcontext()
            if why != "디스크":
                os.link(os.path.join(self.vault, NOTE if why == "이어진 노트" else moc), twin)
            with on, self.subTest(why=why):
                out = self.fix(alias="동시 편집 충돌 해결", moc=moc, code=1)
                self.assertIn("FIX=no", out)
                self.assertEqual({k: v for k, v in self.tree().items() if ".km-kept" not in k}, was)
                self.assertEqual([x for x in self.val(out, "FIX_LINE") if x.startswith(moc)], [moc + " · - [[CRDT 정리]]"], out)
                self.assertTrue([x for x in self.val(out, "FIX_LINE") if x.startswith(NOTE) and "동시 편집 충돌 해결" in x], out)
                self.assertNotIn("FIX_LEFT", out)
            if why != "디스크":
                os.unlink(twin)

    def test_shell_letters_in_the_question(self):
        out = self.look(ask="\"$(touch %s/x)\" `id` 'a' 동시 편집 충돌" % self.tmp)
        self.assertEqual(self.state(out), "low")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "x")))
        p = subprocess.run([sys.executable, "-I", "-B", os.path.join(SCRIPTS, "km_note_find.py"), "look", "--vault", self.vault, "--ask", os.path.join(self.tmp, "ask.txt"), "--note", os.path.join(self.tmp, "note.txt")],
                           capture_output=True, encoding="utf-8")
        self.assertEqual((p.returncode, p.stdout), (0, out), p.stderr)
        self.assertEqual(self.state(self.look(ask="?!")), "no-words")

    # ── 명령 글 ──
    def test_command_text(self):
        t = read("commands/reform.md")
        part = t[t.index("## 3-1. find"):t.index("## 4. ")]
        for w in ("AskUserQuestion", "거절", "km_note_find.py", "look", "fix", "undo", "stale", "hidden", "no-index", "FIX_PUSHED", "FIX_KEPT", "FIX_LATE", "FIX_LINE", "FIX_LEFT", ".km-kept"):
            self.assertIn(w, part)
        self.assertIn("find", t[:t.index("## 1. plan")])
        self.assertIn("AskUserQuestion", re.search(r"(?m)^allowedTools:.*$", t)[0])
        self.assertIn("안 나와", re.search(r"(?m)^description:.*$", t)[0])
        self.assertIn("km_note_find.py", read("scripts/install-to-project.sh"))
        self.assertIn("/km:reform find", read("docs/guide.ko.md"))
        self.assertIn("/km:reform find", read("docs/guide.en.md"))


if __name__ == "__main__":
    unittest.main()
