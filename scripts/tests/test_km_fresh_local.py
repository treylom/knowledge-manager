#!/usr/bin/env python3
"""최근 수정 노트 보강(km_cli_stage stage_fresh · 2.0) — 로컬 본문 색인 «뒤»에 고친 노트를 Obsidian CLI 없이 덧붙이는지.

연습 볼트는 임시 폴더에 직접 만든다. 색인은 임시 KM_BODY_FTS_CACHE_DIR 에만 짓는다(km_index.py rebuild).
가짜 obsidian·obsidian-cli(불리면 표식 파일에 한 줄)를 PATH 맨 앞·--cli·OBSIDIAN_CLI 에 두고 표식 0 을 본다.

  ⓐ 색인 뒤 고친 노트 = [fresh:local] · 색인 앞 노트 = 안 잡힘 · since=index · 색인 시각 = db_meta.built_at(짓기 시작 시각)
  ⓑ 색인 없음 = 최근 24시간 창(since=24h · 이틀 전 노트는 recent 에 안 셈)
  ⓒ VAULT_MODE=other(서버가 다른 볼트의 것이거나 모름) 여도 이 볼트의 최근 노트는 그대로 나온다
  ⓓ 이미 보인 경로(Tier 1 경로)는 빼고 · 볼트 밖을 가리키는 심볼릭 링크 노트는 안 따라감
  ⓔ 상한(읽기 건수)을 넘으면 partial(max-read) 표지
  ⓕ 옛 색인(built_at 없음) = 파일 수정 시각으로(since=index-mtime) · /km:index status 의 «마지막으로 만든 시각»도 같은 함수
"""
import importlib.util
import io
import contextlib
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
STAGE = os.path.join(ROOT, "scripts", "km_cli_stage.py")
IDX = os.path.join(ROOT, "scripts", "km_index.py")
FTS = os.path.join(ROOT, "scripts", "km_fts5_ws.py")
DAY = 24 * 3600


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def age(path, seconds):
    t = time.time() - seconds
    os.utime(path, (t, t))


class FreshLocal(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="km-fresh-")
        v = self.vault = os.path.join(self.base, "vault")
        os.makedirs(os.path.join(v, ".obsidian"))
        write(os.path.join(v, "20-개념", "옛노트.md"), "# 옛 노트\n망고스틴 주스 옛 기록.\n")
        write(os.path.join(v, "20-개념", "다른.md"), "# 다른\n상관없는 글.\n")
        for rel in ("20-개념/옛노트.md", "20-개념/다른.md"):
            age(os.path.join(v, rel), 2 * DAY)
        self.bin = os.path.join(self.base, "bin")
        self.mark = os.path.join(self.base, "OBSIDIAN_CALLED")
        self.fake = os.path.join(self.bin, "obsidian-cli")
        write(self.fake, '#!/bin/sh\necho "$@" >> "%s"\nexit 1\n' % self.mark)
        os.chmod(self.fake, 0o755)
        os.symlink(self.fake, os.path.join(self.bin, "obsidian"))
        self.cache = os.path.join(self.base, "cache")
        self.env = {"PATH": self.bin + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin"), "HOME": self.base,
                    "KM_BODY_FTS_CACHE_DIR": self.cache, "OBSIDIAN_CLI": self.fake, "LANG": "en_US.UTF-8"}

    def tearDown(self):
        self.assertFalse(os.path.exists(self.mark), "가짜 obsidian 이 불림")
        shutil.rmtree(self.base, ignore_errors=True)

    def stage(self, *extra, mode="same"):
        r = subprocess.run([sys.executable, "-I", "-B", STAGE, "--vault-path", self.vault, "--cli", self.fake,
                            "--vault-mode", mode, "--keywords", "망고스틴 주스", "--query", "망고스틴 주스 기록"]
                           + list(extra), env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.splitlines()

    def build(self):
        r = subprocess.run([sys.executable, "-I", "-B", IDX, "rebuild", "--vault", self.vault], env=self.env,
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = [f for f in os.listdir(self.cache) if f.endswith(".db")]
        self.assertEqual(len(files), 1, files)
        return os.path.join(self.cache, files[0])

    @staticmethod
    def fresh(out):
        return [ln for ln in out if ln.startswith("[fresh:local] ")]

    @staticmethod
    def mark_of(out):
        got = [ln for ln in out if ln.startswith("FRESH_STATE=")]
        return got[0] if got else ""

    def test_a_after_index_only(self):
        t_before = time.time()
        db = self.build()
        con = sqlite3.connect(db)
        built = float(con.execute("SELECT value FROM db_meta WHERE key='built_at'").fetchone()[0])
        con.close()
        self.assertGreaterEqual(built, t_before - 1)
        self.assertLessEqual(built, os.path.getmtime(db))  # 짓기 «시작» 시각 ≤ 다 지은 파일 시각
        new = os.path.join(self.vault, "30-새", "새노트.md")
        write(new, "# 새 노트\n망고스틴 주스 오늘 기록.\n")
        other = os.path.join(self.vault, "30-새", "딴새노트.md")
        write(other, "# 딴 새 노트\n질의와 상관없는 새 글.\n")  # 새로 고쳤어도 핵심어가 없으면 안 붙인다(1.8.24 와 같음)
        t = built + 5
        os.utime(new, (t, t))
        os.utime(other, (t, t))
        out = self.stage()
        m = self.mark_of(out)
        self.assertRegex(m, r"^FRESH_STATE=ok fresh_hits=1 since=index recent=2 fresh_q=망고스틴 주스 run=[0-9a-f]{10}$", out)
        self.assertEqual(len(self.fresh(out)), 1, out)
        self.assertTrue(self.fresh(out)[0].startswith("[fresh:local] 30-새/새노트.md (수정 "), out)
        self.assertFalse(any("옛노트" in ln for ln in self.fresh(out)), "색인 앞 노트를 잡음")
        # 결과 «아래» — 끝 줄·KM_STAGES 앞, 1단 확장보다 앞(순위 재배열 없음 = 앞 결과 줄은 그대로)
        i_fresh = out.index(self.fresh(out)[0])
        i_cli = max(i for i, ln in enumerate(out) if ln.startswith("CLI_STATE="))
        self.assertGreater(i_fresh, i_cli)
        self.assertTrue(out[-1].startswith("KM_STAGES "), out[-1])

    def test_b_no_index_24h_window(self):
        write(os.path.join(self.vault, "30-새", "오늘.md"), "# 오늘\n망고스틴 주스.\n")
        out = self.stage()
        m = self.mark_of(out)
        self.assertRegex(m, r" since=24h recent=1 ", out)  # 이틀 전 두 노트는 창 밖
        # 색인이 없어 디스크 글자 검색이 이미 [cli] 로 보였으면 [fresh:local] 로 다시 찍지 않는다
        cli = {ln[6:] for ln in out if ln.startswith("[cli] ")}
        for ln in self.fresh(out):
            self.assertNotIn(ln.split(" (수정 ")[0][len("[fresh:local] "):], cli)

    def test_c_other_server_does_not_hide_this_vaults_new_notes(self):
        t = os.path.getmtime(self.build()) + 5
        new = os.path.join(self.vault, "30-새", "새노트.md")
        write(new, "# 새\n망고스틴 주스.\n")
        os.utime(new, (t, t))
        for path in ("없는/경로.md", "30-새/새노트.md"):   # 서버가 준 다른 볼트의 경로가 이름만 같아도 이미 보인 것으로 치지 않는다
            out = self.stage("--tier1-paths", path, mode="other")
            self.assertRegex(self.mark_of(out), r"^FRESH_STATE=ok fresh_hits=1 ", out)
            self.assertTrue(self.fresh(out)[0].startswith("[fresh:local] 30-새/새노트.md (수정 "), out)

    def test_d_seen_paths_and_symlinks(self):
        db = self.build()
        built = os.path.getmtime(db)
        outside = os.path.join(self.base, "밖.md")
        write(outside, "# 밖\n망고스틴 주스 볼트 밖.\n")
        os.symlink(outside, os.path.join(self.vault, "링크.md"))
        new = os.path.join(self.vault, "30-새", "새노트.md")
        write(new, "# 새\n망고스틴 주스.\n")
        os.utime(new, (built + 5, built + 5))
        out = self.stage("--tier1-paths", "30-새/새노트.md")
        self.assertEqual(self.fresh(out), [], out)  # Tier 1 에 이미 있음
        self.assertRegex(self.mark_of(out), r"FRESH_STATE=empty fresh_hits=0 ")
        self.assertFalse(any("링크.md" in ln or "밖.md" in ln for ln in out if ln.startswith("[")), out)

    def test_e_partial_marker(self):
        self.build()
        for i in range(3):
            write(os.path.join(self.vault, "30-새", "n%d.md" % i), "# n\n망고스틴 주스 %d.\n" % i)
        spec = importlib.util.spec_from_file_location("km_cli_stage_under_test", STAGE)
        mod = importlib.util.module_from_spec(spec)
        old = dict(os.environ)
        os.environ.update(self.env)
        try:
            spec.loader.exec_module(mod)
            mod.FRESH_READ_MAX = 2
            o, _st, _R, _run = mod.main(["--vault-path", self.vault, "--cli", self.fake, "--vault-mode", "same",
                                         "--keywords", "망고스틴 주스", "--query", "망고스틴"])
        finally:
            os.environ.clear()
            os.environ.update(old)
        m = [ln for ln in o.lines if ln.startswith("FRESH_STATE=")][0]
        self.assertRegex(m, r"^FRESH_STATE=partial\(max-read\) fresh_hits=2 since=index recent=3 ")

    def test_f_old_index_uses_file_time_and_status_same_reader(self):
        db = self.build()
        con = sqlite3.connect(db)
        con.execute("DELETE FROM db_meta WHERE key='built_at'")
        con.commit()
        con.close()
        spec = importlib.util.spec_from_file_location("km_fts5_ws_under_test", FTS)
        fts = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fts)
        ts, src = fts.index_built_at(db)
        self.assertEqual(src, "mtime")
        self.assertAlmostEqual(ts, os.path.getmtime(db), places=3)
        new = os.path.join(self.vault, "30-새", "새노트.md")
        write(new, "# 새\n망고스틴 주스.\n")
        os.utime(new, (ts + 5, ts + 5))
        self.assertRegex(self.mark_of(self.stage()), r" since=index-mtime recent=1 ")
        r = subprocess.run([sys.executable, "-I", "-B", IDX, "status", "--vault", self.vault], env=self.env,
                           capture_output=True, text=True, timeout=60)
        want = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))
        self.assertIn("- 마지막으로 만든 시각: " + want, r.stdout)
        with open(STAGE, encoding="utf-8") as f:
            src_text = f.read()
        self.assertEqual(len(re.findall(r"index_built_at\(", src_text)), 1, "색인 시각을 읽는 곳이 하나가 아님")
        self.assertNotIn("getmtime(", src_text.split("def stage_fresh", 1)[1].split("\ndef ", 1)[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
