#!/usr/bin/env python3
"""뺄 폴더 목록(볼트 km-config.json 의 search.excludeDirs)의 줄 하나가 어느 폴더를 빼는지 — 표 = fixtures/exclude-lines.json.

검색 서버 엔진도 같은 표로 시험한다. KM 이 빼는 폴더와 엔진이 빼는 폴더가 다르면 한쪽 길로 뺀 노트가 나온다.
덧: 뜻을 알 수 없는 줄은 적힌 글자를 옮기지 않고 몇 번째 줄인지로 말한다 · 설정이 어느 볼트 것인지 모를 때 · 윈도우의 두 가지 경로 꼴.
네트워크 0 · 임시 폴더에만.
"""
import importlib.util
import json
import ntpath
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FTS = ROOT / "scripts" / "km_fts5_ws.py"
INDEX = ROOT / "scripts" / "km_index.py"
TABLE = json.loads((HERE / "fixtures" / "exclude-lines.json").read_text(encoding="utf-8"))


def load():
    spec = importlib.util.spec_from_file_location("km_fts5_ws_lines_t", FTS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ExcludeLines(unittest.TestCase):
    def setUp(self):
        self.home = pathlib.Path(tempfile.mkdtemp(prefix="km-exclude-lines-")).resolve()
        self.v, self.out = self.home / "vault", self.home / "outside"
        self.out.mkdir()
        for d in TABLE["folders"]:
            (self.v / d).mkdir(parents=True)
        for name, to in TABLE["links"].items():
            os.symlink(self.real(to), self.v / name)
        self.cfg = self.v / "km-config.json"
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.home), "LANG": "en_US.UTF-8",
                    "KM_BODY_FTS_CACHE_DIR": str(self.home / "cache")}
        patch = mock.patch.dict(os.environ, self.env, clear=True)
        patch.start()
        self.addCleanup(shutil.rmtree, self.home, True)
        self.addCleanup(patch.stop)
        self.fts = load()

    def real(self, x):
        return x.replace("<볼트>", str(self.v)).replace("<밖>", str(self.out)) if isinstance(x, str) else x

    def state(self, got):
        self.cfg.write_text(json.dumps({"search": {"excludeDirs": got}}, ensure_ascii=False, indent=2), encoding="utf-8")
        return self.fts.exclude_state(str(self.v))

    def check(self, got, want, name):
        dirs, why = self.state(got)
        if want is None:
            self.assertEqual((dirs, bool(why)), ([], True), name)
            self.assertEqual(self.fts.exclude_dirs_for_vault(str(self.v)), [self.fts.EVERYTHING], name)
        else:
            fold = self.fts.fold_path
            self.assertEqual((sorted(map(fold, dirs)), why), (sorted(map(fold, want)), ""), name)
        return why

    def test_every_line_of_the_table(self):
        self.assertGreater(len([r for r in TABLE["lines"] if r["want"]]), 15)   # 표가 비거나 한쪽으로 쏠리지 않았다
        self.assertGreater(len([r for r in TABLE["lines"] if r["want"] is None]), 15)
        for row in TABLE["lines"]:
            with self.subTest(row["note"], line=row["line"]):
                line = self.real(row["line"])
                why = self.check([line], row["want"], row)
                if row["want"] is None:   # 적힌 글자는 옮기지 않고, 몇 번째 줄인지로 말한다
                    said = why.replace(str(self.cfg), "")
                    self.assertIn("km-config.json 파일의 ", said)
                    if isinstance(line, str) and len(line) > 3:
                        self.assertNotIn(line, said)

    def test_every_list_of_the_table(self):
        for row in TABLE["lists"]:
            with self.subTest(row["note"]):
                self.check(row["excludeDirs"], row["want"], row)

    def test_the_line_number_is_the_one_in_the_file(self):
        self.cfg.write_text('{\n  "search": {\n    "excludeDirs": [\n      "90-정답",\n      "../비밀이름",\n      "Projects/Private", "Priv*"\n    ]\n  }\n}\n', encoding="utf-8")
        why = self.fts.exclude_state(str(self.v))[1]
        self.assertIn("km-config.json 파일의 5번째 줄 — ", why)
        self.assertIn("km-config.json 파일의 6번째 줄(목록의 4번째) — ", why)
        self.assertNotIn("비밀이름", why)
        self.assertNotIn("Priv*", why)

    def test_the_command_that_other_scripts_ask(self):
        run = lambda *a: subprocess.run([sys.executable, "-I", "-B", str(FTS), "drop-excluded", *a, "--vault", str(self.v)], input="Projects/Private/a.md\nProjects/Open/b.md\n",
                                        env=self.env, capture_output=True, text=True, timeout=30)
        self.state(["Projects/Private"])
        self.assertEqual((run("--check").returncode, run("--check").stdout, run().stdout), (0, "", "Projects/Open/b.md\n"))
        self.state(["Projects/Private", "../비밀이름"])
        r = run("--check")
        self.assertEqual((r.returncode, "비밀이름" in r.stdout, len(r.stdout.splitlines())), (3, False, 1), r.stdout)
        r = run()
        self.assertEqual((r.stdout, "비밀이름" in r.stderr), ("", False))
        self.assertIn("KM_EXCLUDE_WARN=", r.stderr)

    def test_a_folder_that_is_not_there_is_only_told(self):
        self.state(["Projects/Private", "Projects/Privte"])
        self.assertEqual(self.fts.absent_exclude_lines(str(self.v)), ["km-config.json 파일의 5번째 줄"])
        r = subprocess.run([sys.executable, "-I", "-B", str(INDEX), "exclude", "list", "--vault", str(self.v)], env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"(?m)^- 볼트에 없는 뺄 폴더 1줄: km-config\.json 파일의 5번째 줄")

    # ── 어느 볼트인지 모를 때: 지금 폴더의 설정에 목록이 적혀 있으면 «뺀 폴더 없음»이 아니다 ──
    def test_a_list_without_a_vault_is_not_known(self):
        work = self.home / "work"
        work.mkdir()
        cfg = work / "km-config.json"
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(work)
        say = lambda search, vault="": (cfg.write_text(json.dumps({"storage": {"obsidian": {"vaultPath": vault}}, "search": search}), encoding="utf-8"),
                                        self.fts.exclude_state(vault))[1]
        for vault in ("", str(self.home / "no-such-vault")):
            self.assertEqual(say({}, vault), ([], ""), vault)                                    # 뺀 것이 있다는 흔적이 없으면 전처럼
            self.assertEqual(say({"excludeDirs": ["", "  "]}, vault), ([], ""), vault)
            dirs, why = say({"excludeDirs": ["Projects/Private"]}, vault)
            self.assertEqual((dirs, "쓸 볼트를 모름" in why, "Projects/Private" in why), ([], True, False), why)
            self.assertIn("vaultPath", why)
            self.assertTrue(say({"excludeDirs": "Projects/Private"}, vault)[1])                   # 못 읽는 목록
        with mock.patch.dict(os.environ, {"KM_CONFIG": str(cfg)}):                               # tofugraph.sh 는 다른 폴더에서 부른다
            os.chdir(self.home)
            self.assertIn("쓸 볼트를 모름", say({"excludeDirs": ["Projects/Private"]})[1])
        self.assertEqual(self.fts.exclude_state("")[1], "")                                      # 설정이 없는 폴더

    def test_another_vault_on_this_computer_leaves_folders_out(self):
        (self.v / "Projects" / "Open" / "a.md").write_text("사과\n", encoding="utf-8")
        r = subprocess.run([sys.executable, "-I", "-B", str(FTS), "build", "--vault", str(self.v), "--exclude", "Projects/Private"], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.home)
        dirs, why = self.fts.exclude_state("")
        self.assertEqual((dirs, "Projects/Private" in why, str(self.v) in why), ([], False, False), why)  # 다른 볼트의 이름과 자리는 말하지 않는다
        self.assertIn("폴더를 빼 둔 볼트가 있음", why)

    # ── 메모장으로 고친 설정(맨 앞에 BOM) ──
    def test_a_config_saved_with_a_byte_order_mark(self):
        self.cfg.write_text(json.dumps({"search": {"excludeDirs": ["90-정답"]}}, ensure_ascii=False), encoding="utf-8-sig")
        self.assertEqual(self.fts.exclude_state(str(self.v)), (["90-정답"], ""))

    # ── 윈도우: C:\… 와 Git Bash 의 /c/… (윈도우의 경로 함수를 끼워서 글자만 본다 — 실제 윈도우에서 잰 것은 아니다) ──
    def test_windows_ways_to_write_the_same_place(self):
        with mock.patch.object(self.fts.os, "name", "nt"), mock.patch.object(self.fts.os, "path", ntpath):
            for vault in ("C:/Users/a/내 볼트", "C:\\Users\\a\\내 볼트", "c:/users/A/내 볼트/"):
                for path, want in (("/c/Users/a/내 볼트/Projects/Private", "Projects/Private"), ("C:\\Users\\a\\내 볼트\\Projects\\Private", "Projects/Private"),
                                   ("C:/Users/a/내 볼트", "")):
                    self.assertEqual(self.fts.rel_in_vault(path, vault), want, (path, vault))
        self.assertIsNone(self.fts.rel_in_vault("/c/Users/a/Vault/Projects", "/Users/a/Vault"))   # 맥 · 리눅스에서는 /c 도 보통 폴더다


if __name__ == "__main__":
    unittest.main(verbosity=2)
