#!/usr/bin/env python3
"""/km:index(km_index.py) — status · rebuild · exclude 가 km_fts5_ws 재료 그대로 돌고, /km:search 가 찾는 자리에 짓는지.

연습 볼트는 임시 폴더에 직접 만든다(노트 4 · 그 가운데 «비공개/» 1). 색인은 임시 KM_BODY_FTS_CACHE_DIR 에만 짓는다.
가짜 obsidian·obsidian-cli(불리면 표식 파일에 한 줄)를 PATH 맨 앞과 OBSIDIAN_CLI 에 둔다 — 끝까지 표식 0 이어야 한다.

  ⓐ 색인 없음 status = rc 0 · 안내 줄(/km:index rebuild) · json db_exists false
  ⓑ rebuild = 노트 4 · 그 자리를 km_cli_stage(검색 Tier 2 대본)가 FTS_STATE=ok 로 읽음
  ⓒ exclude add '비공개' = 곧바로 다시 지음 · 노트 3 · 그 폴더 글자 0건 · list 에 보임 · rebuild 뒤에도 유지
  ⓓ exclude remove / clear = 노트 4 로 돌아옴 · 안 빼 둔 폴더 remove = 안내 줄
  ⓔ 잘못된 폴더(절대 경로 · ..) = rc 2 · 색인 그대로 · 볼트 모름 = rc 3
  ⓕ 볼트 찾기 = --config 로 준 km-config.json 의 storage.obsidian.vaultPath · 현재 폴더 km-config.json
  ⓖ commands/index.md 의 bash 블록을 꼴만 바꿔 그대로 치면 같은 결과(CLAUDE_PLUGIN_ROOT = 이 저장소)
  ④ 저장 명령 끝 자동 갱신(rebuild --if-exists --background):
  ⓗ 색인 없음 = skip(missing) · 새로 안 지음 ⓘ 뒤에서 짓고 곧바로 돌아옴 · 새 노트 들어감 · 뺀 폴더 그대로
  ⓙ 살아 있는 잠금 = queued(.again) · 색인 안 건드림 ⓚ 죽은 pid · 30분 넘은 잠금 = 넘겨받아 지음
  ⓛ 짓는 사이 새 요청 = 끝난 뒤 한 번 더(최대 3회) · 잠금 지움
  search(질문으로 찾기 · 읽기만):
  ⓟ 순위 = 같은 질문으로 km_fts5_ws.py query 를 직접 부른 것과 같음 · 볼트와 색인 그대로 ⓠ 색인 없음 = rebuild 를 권하고 끝 · 새로 안 지음 · 볼트를 훑지 않음
  ⓡ 볼트 모름 = rc 3 ⓢ 따옴표와 셸 글자가 든 질문 = 명령 글의 블록 그대로 ⓣ 뺀 폴더의 노트 = 안 나옴 · 뺀 폴더를 모르면 하나도 안 나옴
"""
import contextlib
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
IDX = os.path.join(ROOT, "scripts", "km_index.py")
STAGE = os.path.join(ROOT, "scripts", "km_cli_stage.py")
CMD = os.path.join(ROOT, "commands", "index.md")
# ④ 저장이 끝난 뒤 색인을 뒤에서 새로 고치는 명령(친절 명세 §3-1) — 같은 블록을 하나씩 가진다
REFRESH_DOCS = ["knowledge-manager.md", "bulk.md", "reform.md"]


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class KmIndex(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="km-index-")
        v = self.vault = os.path.join(self.base, "vault")
        os.makedirs(os.path.join(v, ".obsidian"))
        write(os.path.join(v, "20-개념", "임베딩.md"), "# 임베딩\n임베딩 설명 문장.\n")
        write(os.path.join(v, "20-개념", "검색.md"), "# 검색\n검색 증강 설명.\n")
        write(os.path.join(v, "10-논문", "논문-A.md"), "# 논문 A\n검색 논문.\n")
        write(os.path.join(v, "비공개", "일기.md"), "# 일기\n고구마케이크 기록.\n")
        self.cache = os.path.join(self.base, "cache")
        self.bin = os.path.join(self.base, "bin")
        self.mark = os.path.join(self.base, "OBSIDIAN_CALLED")
        fake = os.path.join(self.bin, "obsidian-cli")
        write(fake, '#!/bin/sh\necho "$@" >> "%s"\nexit 1\n' % self.mark)
        os.chmod(fake, 0o755)
        os.symlink(fake, os.path.join(self.bin, "obsidian"))
        self.env = {"PATH": self.bin + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin"), "HOME": self.base,
                    "KM_BODY_FTS_CACHE_DIR": self.cache, "OBSIDIAN_CLI": fake, "LANG": "en_US.UTF-8"}

    def tearDown(self):
        self.assertFalse(os.path.exists(self.mark), "Obsidian 가짜가 불렸다")
        shutil.rmtree(self.base, ignore_errors=True)

    def run_idx(self, *args, cwd=None):
        r = subprocess.run([sys.executable, "-I", "-B", IDX] + list(args), env=self.env, cwd=cwd or self.base,
                           capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def status(self):
        rc, out = self.run_idx("status", "--vault", self.vault, "--format", "json")
        self.assertEqual(rc, 0, out)
        return json.loads(out)

    def db_count_hits(self, word):
        st = self.status()
        con = sqlite3.connect(st["db_path"])
        try:
            return con.execute("SELECT count(*) FROM notes_fts_uni WHERE notes_fts_uni MATCH ?", (word,)).fetchone()[0]
        finally:
            con.close()

    def test_a_status_without_index(self):
        rc, out = self.run_idx("status", "--vault", self.vault)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("build 를 먼저", out)  # 대본 자체 CLI 낱말(build)이 /km:index 사용자에게 새지 않음
        self.assertIn("/km:index rebuild 로 먼저 만드세요", out)
        self.assertIn("/km:index rebuild", out)
        self.assertFalse(self.status()["db_exists"])
        self.assertFalse(os.path.exists(self.cache) and os.listdir(self.cache), "status 가 색인을 지었다")

    def test_b_rebuild_is_where_search_looks(self):
        rc, out = self.run_idx("rebuild", "--vault", self.vault)
        self.assertEqual(rc, 0, out)
        self.assertIn("노트 4개", out)
        st = self.status()
        self.assertTrue(st["valid"], st)
        self.assertTrue(st["db_path"].startswith(self.cache), st["db_path"])
        r = subprocess.run([sys.executable, "-I", "-B", STAGE, "--vault-path", self.vault, "--query", "임베딩",
                            "--keywords", "임베딩"], env=self.env, capture_output=True, text=True, timeout=120)
        self.assertRegex(r.stdout, r"FTS_STATE=ok fts_hits=[1-9]", r.stdout[-1500:])

    def test_c_exclude_add_persists(self):
        self.assertEqual(self.run_idx("rebuild", "--vault", self.vault)[0], 0)
        self.assertEqual(self.db_count_hits("고구마케이크"), 1)
        rc, out = self.run_idx("exclude", "add", "비공개", "--vault", self.vault)
        self.assertEqual(rc, 0, out)
        self.assertIn("뺄 폴더 바꿈: 없음 → 비공개/", out)
        self.assertIn("노트 3개", out)
        self.assertEqual(self.db_count_hits("고구마케이크"), 0)
        rc, out = self.run_idx("exclude", "--vault", self.vault)
        self.assertIn("색인에서 뺀 폴더: 비공개/", out)
        rc, out = self.run_idx("rebuild", "--vault", self.vault)
        self.assertIn("노트 3개", out)
        self.assertIn("색인에서 뺀 폴더: 비공개/", out)
        self.assertEqual(self.db_count_hits("고구마케이크"), 0)
        rc, out = self.run_idx("exclude", "add", "./비공개/", "10-논문", "--vault", self.vault)
        self.assertIn("비공개/ → 비공개/ · 10-논문/", out)  # 같은 폴더 두 번 = 한 번
        self.assertIn("노트 2개", out)

    def test_d_exclude_remove_and_clear(self):
        self.run_idx("exclude", "add", "비공개", "10-논문", "--vault", self.vault)
        self.assertEqual(self.status()["meta"]["note_count"], "2")
        rc, out = self.run_idx("exclude", "remove", "10-논문", "없는폴더", "--vault", self.vault)
        self.assertEqual(rc, 0, out)
        self.assertIn("원래 빼 두지 않았던 폴더: 없는폴더/", out)
        self.assertIn("노트 3개", out)
        rc, out = self.run_idx("exclude", "clear", "--vault", self.vault)
        self.assertIn("노트 4개", out)
        self.assertEqual(self.db_count_hits("고구마케이크"), 1)
        rc, out = self.run_idx("exclude", "list", "--vault", self.vault)
        self.assertIn("색인에서 뺀 폴더: 없음", out)

    def test_e_bad_input(self):
        self.run_idx("rebuild", "--vault", self.vault)
        before = self.status()["meta"]["note_count"]
        for bad in ("/etc", "../밖", "비공개/../.."):
            rc, out = self.run_idx("exclude", "add", bad, "--vault", self.vault)
            self.assertEqual(rc, 2, (bad, out))
            self.assertIn("볼트 안 폴더 이름", out)
        self.assertEqual(self.status()["meta"]["note_count"], before)
        rc, out = self.run_idx("status")  # 볼트 인자도 km-config.json 도 없음
        self.assertEqual(rc, 3, out)
        self.assertIn("/km:setup", out)
        rc, out = self.run_idx("rebuild", "--vault", os.path.join(self.base, "없음"))
        self.assertEqual(rc, 3, out)
        rc, out = self.run_idx("exclude", "add", "--vault", self.vault)
        self.assertEqual(rc, 2, out)  # 폴더 없이 add = argparse 오류

    def test_f_vault_from_config(self):
        cfg_dir = os.path.join(self.base, "proj")
        write(os.path.join(cfg_dir, "km-config.json"),
              json.dumps({"storage": {"obsidian": {"vaultPath": self.vault}}}, ensure_ascii=False))
        rc, out = self.run_idx("rebuild", cwd=cfg_dir)
        self.assertEqual(rc, 0, out)
        self.assertIn("볼트: " + self.vault, out)
        other = os.path.join(self.base, "other.json")
        write(other, json.dumps({"storage": {"obsidian": {"vaultPath": os.path.join(self.base, "없음")}}}))
        rc, out = self.run_idx("status", "--config", other, cwd=cfg_dir)  # 앞에 준 파일이 이김
        self.assertEqual(rc, 3, out)

    # ── ④ 저장 명령 끝 자동 갱신: rebuild --if-exists --background ──
    def wait_refresh(self, db, limit=60):
        lock = db + ".refresh.lock"
        t0 = time.time()
        while os.path.exists(lock) and time.time() - t0 < limit:
            time.sleep(0.2)
        self.assertFalse(os.path.exists(lock), "뒤에서 짓기가 %d초 안에 안 끝남" % limit)

    def test_h_if_exists_skips_without_index(self):
        rc, out = self.run_idx("rebuild", "--if-exists", "--background", "--vault", self.vault)
        self.assertEqual(rc, 0, out)
        self.assertIn("INDEX_REFRESH=skip(missing)", out)
        self.assertFalse(self.status()["db_exists"], "색인이 없는데 새로 지었다")
        rc, out = self.run_idx("status", "--if-exists", "--vault", self.vault)
        self.assertEqual(rc, 2, out)  # rebuild 밖에는 안 붙음

    def test_i_background_refresh_keeps_excludes(self):
        self.run_idx("exclude", "add", "비공개", "--vault", self.vault)
        db = self.status()["db_path"]
        write(os.path.join(self.vault, "30-새", "새노트.md"), "# 새 노트\n두리안스무디 기록.\n")
        self.assertEqual(self.db_count_hits("두리안스무디"), 0)
        t0 = time.time()
        rc, out = self.run_idx("rebuild", "--if-exists", "--background", "--vault", self.vault)
        self.assertEqual(rc, 0, out)
        self.assertIn("INDEX_REFRESH=started", out)
        self.assertLess(time.time() - t0, 10)
        self.wait_refresh(db)
        self.assertEqual(self.db_count_hits("두리안스무디"), 1)
        self.assertEqual(self.db_count_hits("고구마케이크"), 0)  # 뺀 폴더 그대로
        self.assertEqual(self.status()["meta"]["note_count"], "4")
        with open(db + ".refresh.log", encoding="utf-8") as f:
            self.assertIn("노트 4개", f.read())

    def test_j_live_lock_queues(self):
        self.run_idx("rebuild", "--vault", self.vault)
        db = self.status()["db_path"]
        before = os.path.getmtime(db)
        write(db + ".refresh.lock", "%d %d\n" % (os.getpid(), int(time.time())))  # 살아 있는 pid
        try:
            rc, out = self.run_idx("rebuild", "--if-exists", "--background", "--vault", self.vault)
            self.assertEqual(rc, 0, out)
            self.assertIn("INDEX_REFRESH=queued", out)
            self.assertTrue(os.path.exists(db + ".refresh.again"))
            self.assertEqual(os.path.getmtime(db), before)
        finally:
            os.unlink(db + ".refresh.lock")

    def test_k_dead_or_old_lock_taken_over(self):
        self.run_idx("rebuild", "--vault", self.vault)
        db = self.status()["db_path"]
        dead = subprocess.Popen([sys.executable, "-c", "pass"])
        dead.wait()
        for content, age in (("%d 0\n" % dead.pid, 0), ("%d 0\n" % os.getpid(), 3600)):
            write(db + ".refresh.lock", content)
            if age:
                old = time.time() - age
                os.utime(db + ".refresh.lock", (old, old))
            rc, out = self.run_idx("rebuild", "--if-exists", "--background", "--vault", self.vault)
            self.assertIn("INDEX_REFRESH=started", out, content)
            self.wait_refresh(db)

    def test_l_queued_request_runs_again(self):
        """짓는 동안 .again 이 생기면 끝난 뒤 한 번 더 짓고(최대 3회), 끝나면 잠금을 지운다 — 짓는 쪽(run_worker)을 직접.
        뺄 폴더를 모르면 그 까닭도 짓는 쪽에 넘긴다(빠뜨리면 뺀 폴더까지 넣고 짓는다)."""
        spec = importlib.util.spec_from_file_location("km_index_under_test", IDX)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        db = os.path.join(self.cache, "t.db")
        os.makedirs(self.cache)
        lock, again, _log = mod.refresh_paths(db)
        config = os.path.join(self.vault, "km-config.json")
        for asks, want, unknown in ((1, 2, False), (0, 1, False), (9, 3, False), (1, 2, True)):
            calls = []
            if unknown:
                write(config, "{깨진 설정")

            def fake_build(fts, vault, dbp, excludes, fmt, head="", why="", asks=asks, **_more):
                calls.append((dbp, excludes, config in why))
                if len(calls) <= asks:
                    open(again, "w").close()  # 짓는 사이 들어온 새 요청
                return 0

            write(lock, "0 0\n")
            orig = mod.do_build
            mod.do_build = fake_build
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(mod.run_worker(mod.load_fts(), self.vault, db), 0)
            finally:
                mod.do_build = orig
            self.assertEqual(calls, [(db, [], unknown)] * want, asks)
            self.assertFalse(os.path.exists(lock))
            if os.path.exists(again):
                os.unlink(again)

    def test_m_save_commands_refresh_block(self):
        """저장 명령 문서마다 같은 갱신 블록 1개 — 색인 없음 = skip(missing) · 있음 = started → 새 노트 들어감."""
        blocks = []
        for name in REFRESH_DOCS:
            with open(os.path.join(ROOT, "commands", name), encoding="utf-8") as f:
                found = [b for b in re.findall(r"```bash\n(.*?)```", f.read(), re.S)
                         if "rebuild --if-exists --background" in b]
            self.assertEqual(len(found), 1, name)
            self.assertIsNone(re.search(r"\$[0-9]", found[0]), name)
            blocks.append(found[0])
        self.assertEqual(len(set(blocks)), 1, "문서마다 블록이 다름")
        script = "VAULT_PATH=%s\n" % shlex.quote(self.vault) + blocks[0].replace("${CLAUDE_PLUGIN_ROOT}", ROOT)

        def run():
            r = subprocess.run(["bash", "-c", script], env=self.env, cwd=self.base, capture_output=True, text=True,
                               timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            return r.stdout

        self.assertIn("INDEX_REFRESH=skip(missing)", run())
        self.assertFalse(self.status()["db_exists"])
        self.run_idx("rebuild", "--vault", self.vault)
        db = self.status()["db_path"]
        write(os.path.join(self.vault, "30-새", "저장본.md"), "# 저장본\n람부탄샐러드 기록.\n")
        self.assertIn("INDEX_REFRESH=started", run())
        self.wait_refresh(db)
        self.assertEqual(self.db_count_hits("람부탄샐러드"), 1)

    def test_n_setup_asks_then_builds(self):
        """셋업은 명세 질문을 글자 그대로 묻고, «예» 블록은 색인이 없어도 짓는다(--if-exists · --background 없음)."""
        with open(os.path.join(ROOT, "commands", "knowledge-manager-setup.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("«빠른 로컬 본문 색인(SQLite)도 지금 바로 만들까요? (권장: 예)»", text)
        found = [b for b in re.findall(r"```bash\n(.*?)```", text, re.S) if "km_index.py" in b]
        self.assertEqual(len(found), 1)
        self.assertNotIn("--if-exists", found[0])
        self.assertNotIn("--background", found[0])
        self.assertIsNone(re.search(r"\$[0-9]", found[0]))
        cfg_dir = os.path.join(self.base, "proj")
        write(os.path.join(cfg_dir, "km-config.json"), json.dumps({"storage": {"obsidian": {"vaultPath": self.vault}}}))
        script = found[0].replace("${CLAUDE_PLUGIN_ROOT}", ROOT)  # VAULT_PATH 비움 → 방금 만든 km-config.json
        r = subprocess.run(["bash", "-c", script], env=self.env, cwd=cfg_dir, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("색인 만들기 완료", r.stdout)
        self.assertIn("노트 4개", r.stdout)
        self.assertTrue(self.status()["valid"])

    def test_g_command_block_runs(self):
        with open(CMD, encoding="utf-8") as f:
            text = f.read()
        self.assertIsNone(re.search(r"\$[0-9]", text), "위치 인자 꼴")
        block = re.search(r"```bash\n(.*?)```", text, re.S).group(1)
        self.assertIn("<위 꼴>", block)
        cfg_dir = os.path.join(self.base, "proj")
        write(os.path.join(cfg_dir, "km-config.json"), json.dumps({"storage": {"obsidian": {"vaultPath": self.vault}}}))
        for form, want in (("rebuild", "노트 4개"), ("exclude add '비공개'", "노트 3개"), ("status", "노트 3개")):
            script = block.replace("${CLAUDE_PLUGIN_ROOT}", ROOT).replace("<위 꼴>", form)
            r = subprocess.run(["bash", "-c", script], env=self.env, cwd=cfg_dir, capture_output=True, text=True,
                               timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(want, r.stdout, (form, r.stdout))

    # ── search ──
    def ask(self, text, *more, cwd=None):
        q = os.path.join(self.base, "ask.txt")
        write(q, text + "\n")
        return self.run_idx("search", "--from", q, *(more or ("--vault", self.vault)), cwd=cwd)

    def direct(self, text):
        """km_fts5_ws.py 를 직접 부른 순위."""
        r = subprocess.run([sys.executable, "-I", "-B", os.path.join(ROOT, "scripts", "km_fts5_ws.py"), "query", "--vault", self.vault, "--q", text],
                           env=self.env, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return [h[0] for h in json.loads(r.stdout)["hits"]]

    @staticmethod
    def ranks(out):
        return [m[1] for m in re.finditer(r"(?m)^\d+\. (.+?\.md)(?: § .*)?$", out)]

    def bytes_of(self, top):
        out = {}
        for d, _, files in os.walk(top):
            for n in files:
                with open(os.path.join(d, n), "rb") as f:
                    out[os.path.join(d, n)] = f.read()
        return out

    def test_p_search_rank_is_the_same_as_calling_the_script(self):
        for i in range(14):
            write(os.path.join(self.vault, "40-기록", "검색 기록 %02d.md" % i), "# 기록 %d\n%s임베딩 이야기.\n" % (i, "검색 증강 " * (i % 5)))
        self.run_idx("rebuild", "--vault", self.vault)
        before = self.bytes_of(self.vault), self.bytes_of(self.cache)
        for q in ("검색 증강이 뭐야?", "임베딩", "논문", '"검색 증강" 임베딩'):
            rc, out = self.ask(q)
            self.assertEqual(rc, 0, out)
            self.assertEqual(self.ranks(out), self.direct(q), q)
            self.assertTrue(self.ranks(out), q)
        self.assertRegex(out, r"노트 18개 · 마지막으로 지은 시각 \d{4}-\d\d-\d\d \d\d:\d\d")
        rc, out = self.ask("임베딩", "--vault", self.vault, "--format", "json")
        self.assertEqual([h["note"] for h in json.loads(out)["hits"]], self.direct("임베딩"))
        rc, out = self.ask("두리안스무디")
        self.assertEqual((rc, self.ranks(out)), (0, []))
        self.assertIn("찾지 못했습니다", out)
        self.assertEqual((self.bytes_of(self.vault), self.bytes_of(self.cache)), before, "읽기만 해야 한다")

    def test_q_search_without_index_suggests_rebuild_and_stops(self):
        rc, out = self.ask("임베딩")
        self.assertEqual(rc, 0, out)
        self.assertIn("/km:index rebuild", out)
        self.assertEqual(self.ranks(out), [])
        self.assertFalse(self.status()["db_exists"], "묻지 않고 새로 지었다")
        spec = importlib.util.spec_from_file_location("km_index_no_walk", IDX)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.run_idx("rebuild", "--vault", self.vault)
        real, seen = os.walk, []
        os.walk = lambda *a, **k: seen.append(a) or real(*a, **k)
        old = {k: os.environ.get(k) for k in ("HOME", "KM_BODY_FTS_CACHE_DIR")}
        os.environ.update(HOME=self.base, KM_BODY_FTS_CACHE_DIR=self.cache)
        try:
            with contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(mod.main(["search", "--from", os.path.join(self.base, "ask.txt"), "--vault", self.vault]), 0)
        finally:
            os.walk = real
            for k, v in old.items():
                os.environ.pop(k) if v is None else os.environ.__setitem__(k, v)
        self.assertTrue(self.ranks(said.getvalue()))
        self.assertEqual(seen, [], "볼트를 훑었다")

    def test_r_search_without_vault_or_question(self):
        self.run_idx("rebuild", "--vault", self.vault)
        rc, out = self.ask("임베딩", "--format", "lines")
        self.assertEqual(rc, 3, out)
        self.assertIn("/km:setup", out)
        self.assertEqual(self.ask("")[0], 2)
        self.assertEqual(self.run_idx("search", "--vault", self.vault)[0], 2)
        rc, out = self.run_idx("search", "임베딩", "--vault", self.vault)
        self.assertEqual(rc, 2, out)
        self.assertIn("--from", out)   # 질문은 파일로만
        for form in ("status", "rebuild"):
            self.assertEqual(self.run_idx(form, "--from", os.path.join(self.base, "ask.txt"), "--vault", self.vault)[0], 2)

    def test_s_search_block_with_quotes_and_shell_letters(self):
        with open(CMD, encoding="utf-8") as f:
            text = f.read()
        blocks = re.findall(r"```bash\n(.*?)```", text, re.S)
        block = [b for b in blocks if " search " in b]
        self.assertEqual(len(block), 1)
        self.assertNotRegex(text[text.index("## 찾기"):], r"(?m)^\s*(?:find|grep|rg|ls) ")
        self.run_idx("rebuild", "--vault", self.vault)
        cfg_dir = os.path.join(self.base, "proj")
        write(os.path.join(cfg_dir, "km-config.json"), json.dumps({"storage": {"obsidian": {"vaultPath": self.vault}}}))
        q = "\"$(touch %s/x)\" `touch %s/y` '; touch %s/z' $HOME 임베딩 \\" % ((self.base,) * 3)
        save = os.path.join(self.base, "km-save.a")
        write(os.path.join(save, "ask.txt"), q + "\n")
        r = subprocess.run(["bash", "-c", block[0].replace("${CLAUDE_PLUGIN_ROOT}", ROOT).replace("<KM_SAVE>", save)], env=self.env, cwd=cfg_dir, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.ranks(r.stdout), self.direct(q))
        self.assertIn("20-개념/임베딩.md", self.ranks(r.stdout))
        self.assertEqual([n for n in "xyz" if os.path.exists(os.path.join(self.base, n))], [])

    def test_t_search_keeps_left_out_folders_out(self):
        self.run_idx("rebuild", "--vault", self.vault)
        self.assertEqual(self.ranks(self.ask("고구마케이크")[1]), ["비공개/일기.md"])
        write(os.path.join(self.vault, "km-config.json"), json.dumps({"search": {"excludeDirs": ["비공개"]}}, ensure_ascii=False))
        self.assertNotIn("일기", self.ask("고구마케이크")[1])   # 색인을 지은 뒤에 뺀 폴더도
        write(os.path.join(self.vault, "km-config.json"), "{깨진 설정")
        rc, out = self.ask("임베딩")
        self.assertEqual((rc, self.ranks(out)), (2, []), out)
        self.assertIn("어느 폴더를 빼야 하는지", out)

    def test_u_command_text_says_when_to_use_search(self):
        with open(CMD, encoding="utf-8") as f:
            text = f.read()
        head = text[:text.index("\n---", 4)]
        for w in ("search", "로컬 색인으로 찾아", "로컬 SQLite 색인"):
            self.assertIn(w, head)
        for w in ("다른 방법으로 다시 찾지 않는다", "sqlite3", "Write"):
            self.assertIn(w, text[text.index("## 찾기"):])

    def test_o_status_words_for_broken_index(self):
        """색인 파일이 깨졌을 때도 안내 글은 /km:index 낱말 — «build 를 다시» 0 · «/km:index rebuild 로 다시» 1 · 판정(json)은 그대로."""
        db = self.status()["db_path"]
        os.makedirs(os.path.dirname(db), exist_ok=True)
        with open(db, "wb") as f:
            f.write(b"not a sqlite file" * 64)
        rc, out = self.run_idx("status", "--vault", self.vault)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("build 를", out)
        self.assertIn("/km:index rebuild 로 다시 만드세요", out)
        st = self.status()
        self.assertFalse(st["valid"], st)
        self.assertNotEqual(st["reason"], "missing", st)

if __name__ == "__main__":
    unittest.main(verbosity=2)
