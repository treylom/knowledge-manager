#!/usr/bin/env python3
"""test_km_note_name.py — 저장할 노트의 이름이 그 폴더의 이름 모양과 다를 때만 알맞은 이름을 하나 권하는가. 지어낸 볼트만 쓴다.

맞는 이름 · 틀린 이름 · 모양이 없는 볼트(말이 나오면 불합격) · 한꺼번에 저장 · 어느 경우에도 볼트의 파일을 고치지 않는지.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest

sys.dont_write_bytecode = True
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(REPO, "scripts", "km_note_name.py")
TODAY = datetime.datetime.now()
DATED = ["2026-0%d-1%d %s" % (i, i, t) for i, t in enumerate(("여행 준비", "독서 모임", "운동 기록", "회의", "예산 정리", "이사 준비"), 1)]
HYPHEN = ["프롬프트-기초", "검색-엔진-비교", "노트-정리-방법", "MCP-서버-설치", "요약-연습", "회의-기록-틀"]
PLAIN = ["여행 준비", "독서 모임", "운동 기록 앱", "회의", "예산 정리 표", "이사 준비", "Claude Code 시작"]


def read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


class Names(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="km name "))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.vault = os.path.join(self.tmp, "내 볼트")
        os.makedirs(self.vault)

    def put(self, rel, text="# 글\n"):
        p = os.path.join(self.vault, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def folder(self, name, stems):
        for s in stems:
            self.put("%s/%s.md" % (name, s))

    def tree(self):
        out = {}
        for top, _, files in os.walk(self.vault):
            for f in files:
                with open(os.path.join(top, f), "rb") as h:
                    out[os.path.join(top, f)] = h.read()
        return out

    def run_it(self, *args, code=0):
        before = self.tree()
        p = subprocess.run([sys.executable, "-I", "-B", SCRIPT, "--vault", self.vault, *args], cwd=self.tmp, capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        self.assertEqual(self.tree(), before, "볼트를 고치면 안 됨")
        return p.stdout.splitlines() if code == 0 else p.stderr

    def ask(self, *rels, more=()):
        files = []
        for i, r in enumerate(rels, 1):
            files.append(os.path.join(self.tmp, "place-%d.txt" % i))
            with open(files[-1], "w", encoding="utf-8") as f:
                f.write(r + "\n")
        return self.run_it("--from", *files, *more)

    def suggested(self, rel, *more):
        out = self.ask(rel, more=more)
        self.assertEqual(out[0], "NAME=suggest", out)
        self.assertEqual([x.split("=")[0] for x in out[1:]], ["NAME_NOW", "NAME_TRY", "NAME_WHY"])
        self.assertEqual(out[1], "NAME_NOW=" + rel)
        return out[2][len("NAME_TRY="):], out[3]

    def config(self, value, where=None, whole=None):
        path = os.path.join(where or self.tmp, "km-config.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(whole or json.dumps({"storage": {"obsidian": {"noteName": value}}}, ensure_ascii=False))
        return path

    # ---------- 맞는 이름 ----------

    def test_a_name_that_fits_is_left_alone(self):
        self.folder("일지", DATED)
        self.folder("기술", HYPHEN)
        for rel in ("일지/2026-12-24 새 노트.md", "기술/링크-거는-법.md", "기술/색인.md"):
            self.assertEqual(self.ask(rel), ["NAME=ok"], rel)

    # ---------- 틀린 이름 ----------

    def test_a_missing_date_is_offered(self):
        self.folder("일지", DATED)
        new, why = self.suggested("일지/치과 예약.md")
        self.assertEqual(new, "일지/%s 치과 예약.md" % TODAY.strftime("%Y-%m-%d"))
        self.assertIn("6개 가운데 6개", why)
        self.assertIn("«YYYY-MM-DD 제목»", why)

    def test_a_date_written_another_way_keeps_its_day(self):
        self.folder("일지", DATED)
        for stem in ("20261105-치과 예약", "치과 예약_2026.11.05", "2026-11-05_치과 예약", "261105 치과 예약", "치과 예약 - 2026-11-05-1430"):
            self.assertEqual(self.suggested("일지/%s.md" % stem)[0], "일지/2026-11-05 치과 예약.md", stem)

    def test_a_date_at_the_end(self):
        self.folder("회의", ["%s-2026010%d" % (t, i) for i, t in enumerate(("주간회의", "기획", "예산", "점검", "면담"), 1)])
        self.assertEqual(self.suggested("회의/2026-11-05 송년회.md")[0], "회의/송년회-20261105.md")

    def test_the_letter_between_words(self):
        self.folder("기술", HYPHEN)
        new, why = self.suggested("기술/링크 거는 법.md")
        self.assertEqual((new, "낱말 사이에 «-»" in why), ("기술/링크-거는-법.md", True))
        self.folder("보통", PLAIN)
        self.assertEqual(self.suggested("보통/링크_거는_법.md")[0], "보통/링크 거는 법.md")
        self.assertEqual(self.suggested("보통/링크-거는-법.md")[0], "보통/링크 거는 법.md")

    def test_both_at_once_and_one_note_that_does_not_follow(self):
        self.folder("일지", ["2026-0%d-11-%s" % (i, t) for i, t in enumerate(HYPHEN, 1)] + ["메모 모음"])
        self.assertEqual(self.suggested("일지/링크 거는 법.md")[0], "일지/%s-링크-거는-법.md" % TODAY.strftime("%Y-%m-%d"))

    # ---------- 모양이 없거나 애매하면 조용히 ----------

    def quiet(self, rel, *more):
        out = self.ask(rel, more=more)
        self.assertEqual(len(out), 1, out)
        self.assertRegex(out[0], r"^NAME=(ok|quiet\(.+\))$", rel)

    def test_a_vault_without_a_form_says_nothing(self):
        self.quiet("새 폴더/아무 이름.md")
        self.quiet("맨 위 노트.md")
        self.folder("넷", DATED[:4])                                   # 노트가 적음
        self.quiet("넷/치과 예약.md")
        self.folder("섞임", DATED[:3] + PLAIN[:3])                      # 반반
        self.quiet("섞임/링크 거는 법.md")
        self.folder("보통", PLAIN)                                     # 날짜를 안 쓰는 폴더에 날짜를 쓴 것은 사용자의 뜻
        self.quiet("보통/2026-12-24 치과 예약.md")
        self.folder("번호", ["0%d-%s" % (i, t) for i, t in enumerate(HYPHEN, 1)])   # 다음 번호를 지어 줄 수 없음
        self.quiet("번호/링크 거는 법.md")
        self.folder("하루", ["2026-12-0%d" % i for i in range(1, 8)])     # 날짜뿐인 하루 기록
        self.quiet("하루/치과 예약.md")
        self.folder("일지", DATED)
        self.quiet("일지/20261105.md")                                # 제목이 없음

    def test_a_hyphen_inside_a_word_is_not_a_gap(self):
        self.folder("보통", PLAIN)
        for stem in ("AI-Safety", "GPT-5-4-mini", "e-book 읽기"):
            self.quiet("보통/%s.md" % stem)

    def test_an_underscore_inside_a_word_is_not_a_gap(self):
        self.folder("기술", HYPHEN)
        for stem in ("글-dev_roach-메모리-시스템", "통화-01012345678_20260918140658"):
            self.quiet("기술/%s.md" % stem)
        self.assertEqual(self.suggested("기술/링크_거는_법.md")[0], "기술/링크-거는-법.md")

    def test_a_name_that_starts_with_a_number_gets_no_date(self):
        self.folder("일지", DATED)
        for stem in ("00-프로젝트 소개", "2026-봄 특강", "3. 준비물"):
            self.quiet("일지/%s.md" % stem)
        self.suggested("일지/3월 준비물.md")

    def test_a_note_that_guides_the_folder_gets_no_date(self):
        self.folder("일지", DATED)
        for stem in ("README", "INDEX", "MOC 일지", "일지-MOC"):
            self.quiet("일지/%s.md" % stem)

    def test_notes_that_are_not_counted_or_not_renamed(self):
        self.folder("일지", DATED)
        self.quiet("일지/일지-MOC.md")
        self.put("일지/치과 예약.md")
        self.assertEqual(self.ask("일지/치과 예약.md"), ["NAME=quiet(이미 있는 노트)"])
        self.put("일지/%s 새 노트.md" % TODAY.strftime("%Y-%m-%d"))
        self.assertEqual(self.ask("일지/새 노트.md"), ["NAME=quiet(권할 이름의 노트가 이미 있음)"])
        self.folder("넷", DATED[:4] + ["넷-MOC", "_틀"])
        self.quiet("넷/치과 예약.md")

    def test_outside_the_vault(self):
        os.makedirs(os.path.join(self.tmp, "밖"))
        for s in DATED:
            open(os.path.join(self.tmp, "밖", s + ".md"), "w").close()
        self.assertEqual(self.ask("../밖/치과 예약.md"), ["NAME=quiet(볼트 밖)"])
        self.assertIn("못 봄", self.run_it("--from", os.path.join(self.tmp, "없음.txt"), code=2))

    def test_names_as_the_mac_writes_them(self):
        self.folder("기술", [unicodedata.normalize("NFD", x) for x in HYPHEN])
        self.assertEqual(self.suggested("기술/링크 거는 법.md")[0], "기술/링크-거는-법.md")

    # ---------- 설정 ----------

    def test_the_setting_comes_first(self):
        self.folder("일지", DATED)
        path = self.config("제목 (YYYYMMDD)")
        new, why = self.suggested("일지/치과 예약.md", "--config", path)
        self.assertEqual(new, "일지/치과 예약 (%s).md" % TODAY.strftime("%Y%m%d"))
        self.assertIn("«제목 (YYYYMMDD)»", why)
        self.assertEqual(self.ask("새 폴더/치과 예약 (20261105).md", more=("--config", path)), ["NAME=ok"])
        self.assertEqual(self.suggested("새 폴더/2026-11-05 치과 예약.md", "--config", path)[0], "새 폴더/치과 예약 (20261105).md")

    def test_the_setting_can_turn_it_off_and_a_broken_one_is_ignored(self):
        self.folder("일지", DATED)
        self.assertEqual(self.ask("일지/치과 예약.md", more=("--config", self.config(False))), ["NAME=quiet(설정에서 끔)"])
        self.assertIn("«제목» 자리", self.ask("일지/치과 예약.md", more=("--config", self.config("YYYY-MM-DD")))[0])
        for v, whole in (("", None), (None, None), ("", "{깨진 설정")):
            self.assertEqual(self.ask("일지/치과 예약.md", more=("--config", self.config(v, whole=whole)))[0], "NAME=suggest", (v, whole))

    def test_the_vault_config_is_read_when_none_is_named(self):
        self.config(False, self.vault)
        self.folder("일지", DATED)
        self.assertEqual(self.ask("일지/치과 예약.md"), ["NAME=quiet(설정에서 끔)"])

    # ---------- 여럿 ----------

    def test_several_notes_in_one_save(self):
        self.folder("일지", DATED)
        out = self.ask("일지/치과 예약.md", "일지/2026-12-24 새 노트.md", "새 폴더/가.md")
        self.assertEqual([x for x in out if x.startswith("NAME=")], ["NAME=suggest", "NAME=ok", "NAME=ok"])

    def bulk(self, made, missing=()):
        run = os.path.join(self.tmp, "run")
        os.makedirs(run, exist_ok=True)
        for rel in made:
            self.put(rel)
        with open(os.path.join(run, "run.json"), "w", encoding="utf-8") as f:
            json.dump({"tasks": [{"note_path": p} for p in [*made, *missing]]}, f, ensure_ascii=False)
        return self.run_it("--run", run)

    def test_bulk_says_how_many_once(self):
        self.folder("일지", DATED)
        made = ["일지/가 나 %d.md" % i for i in range(20)] + ["일지/2026-12-24 다.md"]   # 새 노트가 더 많아도 전부터 있던 노트의 모양으로 본다
        out = self.bulk(made, ["일지/못 넣은 것.md"])
        self.assertEqual(out[0], "NAME=suggest")
        self.assertEqual(len(out), 2)
        self.assertIn("넣은 노트 21개 가운데 20개", out[1])
        self.assertIn("바꾸지 않았습니다", out[1])

    def test_bulk_into_a_new_folder_says_nothing(self):
        self.assertEqual(self.bulk(["새 폴더/가 나 %d.md" % i for i in range(8)]), ["NAME=ok"])


class Written(unittest.TestCase):
    """명령 글이 이 대본을 부르는 자리와, 권하기만 한다는 약속."""

    def test_the_save_command(self):
        text = read("commands/knowledge-manager.md")
        part = text[text.index("### 5-0-1."):]
        part = part[:part.index("\n### ", 5)] if "\n### " in part[5:] else part
        self.assertEqual(text.count("km_note_name.py"), 1)
        for must in ('"<KM_DIR>/km_note_name.py" --vault "<VAULT_PATH>" --from "<KM_SAVE>/place.txt"', "NAME=suggest", "한 번 묻는다", "다시 묻지 않는다", "저장을 멈추지 않는다", "이미 있는 노트의 이름은 바꾸지 않는다"):
            self.assertIn(must, part)
        self.assertLess(text.index("5-0-1"), text.index("### 5-0-1."), "STEP 3.5 가 이름을 쓰기 전에 가리킴")

    def test_bulk_and_the_codex_copy(self):
        text = read("commands/bulk.md")
        self.assertIn('km_note_name.py" --vault "<VAULT_PATH>" --run "<KM_RUN>"', text)
        self.assertLess(text.index("### 4-1. "), text.index("km_note_name.py"))
        self.assertIn("km_note_name.py", read(".agent/skills/km-workflow/SKILL.md"))
        self.assertIn("noteName", json.loads(read("km-config.example.json"))["storage"]["obsidian"])
        self.assertRegex(read("scripts/install-to-project.sh"), r"(?m)^INSTALL_SCRIPTS=\(.*\bkm_note_name\.py\b")


if __name__ == "__main__":
    unittest.main()
