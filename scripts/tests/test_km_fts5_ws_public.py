#!/usr/bin/env python3
"""Public KM local body FTS5 (Whole+Section unicode61) contract & fallback tests.

Verifies the 3 public-release acceptance criteria:
  (a) Build a local DB from a user's own synthetic vault (outside vault & git).
  (b) Query examples return ranked notes + matched heading + <=160B UTF-8 snippets.
  (c) Toggle-off, missing DB, corrupt DB, empty vault, VAULT_MODE=other with no local vault, and
      missing SQLite FTS5 all fall back cleanly with exit 0 and zero crashes (VAULT_MODE=other with a
      local vault still searches it — 6.4판).

Usage:
  python3 -I -B scripts/tests/test_km_fts5_ws_public.py
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FTS_SCRIPT = os.path.join(ROOT, "scripts", "km_fts5_ws.py")
STAGE_SCRIPT = os.path.join(ROOT, "scripts", "km_cli_stage.py")


def load_fts_mod():
    spec = importlib.util.spec_from_file_location("km_fts5_ws_test", FTS_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_synthetic_vault(base_dir: str) -> str:
    vault = os.path.join(base_dir, "My Sample Vault")
    os.makedirs(os.path.join(vault, "Notes", "Search"), exist_ok=True)
    os.makedirs(os.path.join(vault, "Notes", "Agents"), exist_ok=True)
    os.makedirs(os.path.join(vault, ".obsidian"), exist_ok=True)
    os.makedirs(os.path.join(vault, ".git"), exist_ok=True)
    os.makedirs(os.path.join(vault, ".trash"), exist_ok=True)

    with open(os.path.join(vault, "Notes", "Search", "Hybrid-Retrieval-Guide.md"), "w", encoding="utf-8") as f:
        f.write(
            "---\n"
            "title: 하이브리드 검색 가이드\n"
            "aliases: [Hybrid Search, RRF Guide]\n"
            "tags: [search, fts5]\n"
            "---\n"
            "# 하이브리드 검색 가이드\n\n"
            "## 개요\n"
            "로컬 마크다운 볼트에서 전문 검색과 절 단위 검색을 합치는 방법입니다.\n\n"
            "## RRF 결합과 스니펫 절단\n"
            "Reciprocal Rank Fusion(k=60)으로 본문 전체와 H2/H3 소제목 순위를 1:1 결합하고,\n"
            "UTF-8 160바이트 이하 한 줄 근거 조각을 생성합니다. #검색최적화\n\n"
            "```python\n"
            "# 코드 블록 내부 주석은 헤딩으로 분리되면 안 됩니다\n"
            "## fake heading inside fence\n"
            "print('ok')\n"
            "```\n"
        )

    with open(os.path.join(vault, "Notes", "Agents", "Prompt-Caching-Notes.md"), "w", encoding="utf-8") as f:
        f.write(
            "---\n"
            "title: 프롬프트 캐시 설계\n"
            "tags:\n"
            "  - llm\n"
            "  - caching\n"
            "---\n"
            "# 프롬프트 캐시 설계\n\n"
            "## 지연 시간과 토큰 절감\n"
            "시스템 프롬프트 접두어를 고정하면 반복 호출 시 cache_read 적중률이 올라갑니다.\n\n"
            "### 운영 주의사항\n"
            "정확한 과금 절감액은 입력·출력·캐시 단가를 분리해 계산해야 합니다.\n"
        )

    with open(os.path.join(vault, "Notes", "Empty-Note.md"), "w", encoding="utf-8") as f:
        f.write("")

    # Files in skipped directories MUST NOT be indexed
    for skipped in (".obsidian/secret.md", ".git/ignored.md", ".trash/deleted.md"):
        with open(os.path.join(vault, skipped), "w", encoding="utf-8") as f:
            f.write("# SKIPPED_SENTINEL_TOKEN\nSKIPPED_SENTINEL_TOKEN\n")

    return vault


class PublicBodyFtsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = self.tmp.name
        self.cache_dir = os.path.join(self.base, "local-cache")
        self.vault = make_synthetic_vault(self.base)
        self.env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": self.base,
            "KM_BODY_FTS_CACHE_DIR": self.cache_dir,
        }

    def tearDown(self):
        self.tmp.cleanup()

    def run_py(self, script, args, extra_env=None):
        env = dict(self.env)
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            [sys.executable, "-I", "-B", script] + list(args),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_a_build_from_user_vault_outside_vault_and_skips_hidden(self):
        r = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault])
        self.assertEqual(r.returncode, 0, r.stderr)
        meta = json.loads(r.stdout)
        self.assertEqual(meta["note_count"], 3)
        self.assertGreaterEqual(meta["section_count"], 4)
        self.assertEqual(meta["read_errors"], 0)
        db_path = meta["db_path"]
        self.assertTrue(os.path.isfile(db_path))
        # DB must live inside cache_dir, strictly outside the vault
        self.assertEqual(os.path.commonpath([os.path.realpath(self.cache_dir), os.path.realpath(db_path)]),
                         os.path.realpath(self.cache_dir))
        self.assertNotEqual(os.path.commonpath([os.path.realpath(self.vault), os.path.realpath(db_path)]),
                            os.path.realpath(self.vault))

        # Status subcommand reports healthy DB
        rs = self.run_py(FTS_SCRIPT, ["status", "--vault", self.vault])
        self.assertEqual(rs.returncode, 0, rs.stderr)
        st = json.loads(rs.stdout)
        self.assertTrue(st["fts5_available"])
        self.assertTrue(st["valid"])
        self.assertEqual(st["reason"], "ok")

        # Skipped directories (.obsidian/.git/.trash) must never appear in results
        rq = self.run_py(FTS_SCRIPT, ["query", "--vault", self.vault, "--q", "SKIPPED_SENTINEL_TOKEN"])
        self.assertEqual(rq.returncode, 0, rq.stderr)
        self.assertEqual(json.loads(rq.stdout)["n_hits"], 0)

    def test_b_query_examples_return_ranked_notes_headings_and_160b_snippets(self):
        rb = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault])
        self.assertEqual(rb.returncode, 0, rb.stderr)

        # Korean natural-language query with particles & endings
        rq1 = self.run_py(
            FTS_SCRIPT,
            ["query", "--vault", self.vault, "--q", "UTF-8 160바이트 스니펫 절단과 RRF 결합은 어떻게 하나요?"],
        )
        self.assertEqual(rq1.returncode, 0, rq1.stderr)
        d1 = json.loads(rq1.stdout)
        self.assertGreaterEqual(d1["n_hits"], 1)
        top_path, top_score, top_heading, top_snip = d1["hits"][0]
        self.assertEqual(top_path, "Notes/Search/Hybrid-Retrieval-Guide.md")
        self.assertGreater(top_score, 0.0)
        self.assertIn("RRF 결합과 스니펫 절단", top_heading)
        self.assertNotIn("fake heading inside fence", top_heading)
        self.assertTrue(top_snip)
        self.assertLessEqual(len(top_snip.encode("utf-8")), 160)
        self.assertNotIn("\n", top_snip)
        self.assertNotIn("\r", top_snip)

        # Mixed English/Korean query in lines format
        rq2 = self.run_py(
            FTS_SCRIPT,
            ["query", "--vault", self.vault, "--q", "cache_read 적중률과 과금 절감 주의사항", "--format", "lines"],
        )
        self.assertEqual(rq2.returncode, 0, rq2.stderr)
        self.assertIn("[fts] Notes/Agents/Prompt-Caching-Notes.md", rq2.stdout)
        self.assertIn("[fts-snip] Notes/Agents/Prompt-Caching-Notes.md | ", rq2.stdout)

        # Stage integration emits FTS_STATE=ok, [fts], and KM_STAGES fts=ok:<n> (snippets OFF by default)
        rst = self.run_py(
            STAGE_SCRIPT,
            [
                "--vault-path", self.vault,
                "--cli", "/nonexistent/obsidian-cli",
                "--vault-mode", "same",
                "--keywords", "RRF 스니펫",
                "--query", "RRF 결합과 스니펫 절단",
            ],
        )
        self.assertEqual(rst.returncode, 0, rst.stderr)
        self.assertEqual(rst.stderr, "")
        self.assertIn("FTS_STATE=ok", rst.stdout)
        self.assertIn("[fts] Notes/Search/Hybrid-Retrieval-Guide.md", rst.stdout)
        self.assertNotIn("[fts-snip]", rst.stdout)
        self.assertIn("검색: 로컬 본문 색인(FTS5)", rst.stdout)
        last_line = rst.stdout.strip().splitlines()[-1]
        self.assertTrue(last_line.startswith("KM_STAGES "))
        self.assertRegex(last_line, r"\bfts=ok:[1-9]\d*\b")

        # Opt-in snippet toggle ON emits [fts-snip] with <=160B UTF-8 payload
        rst_snip = self.run_py(
            STAGE_SCRIPT,
            [
                "--vault-path", self.vault,
                "--cli", "/nonexistent/obsidian-cli",
                "--vault-mode", "same",
                "--query", "RRF 결합과 스니펫 절단",
            ],
            extra_env={"KM_BODY_FTS_SNIPPET": "on"},
        )
        self.assertEqual(rst_snip.returncode, 0)
        self.assertIn("[fts] Notes/Search/Hybrid-Retrieval-Guide.md", rst_snip.stdout)
        snip_lines = [ln for ln in rst_snip.stdout.splitlines() if ln.startswith("[fts-snip] ")]
        self.assertGreaterEqual(len(snip_lines), 1)
        for sl in snip_lines:
            payload = sl.split(" | ", 1)[1]
            self.assertLessEqual(len(payload.encode("utf-8")), 160)

    def test_c_toggle_off_missing_corrupt_empty_other_and_no_fts5_fallback_cleanly(self):
        # 1. Missing DB (auto mode, DB not built yet) -> clean fallback, exit 0
        r_abs = self.run_py(
            STAGE_SCRIPT,
            [
                "--vault-path", self.vault,
                "--cli", "/nonexistent/obsidian-cli",
                "--vault-mode", "same",
                "--query", "RRF 결합",
            ],
        )
        self.assertEqual(r_abs.returncode, 0, r_abs.stderr)
        self.assertEqual(r_abs.stderr, "")
        self.assertIn("FTS_STATE=absent fts_hits=0", r_abs.stdout)
        self.assertIn("fts=absent:0", r_abs.stdout.strip().splitlines()[-1])

        # Build DB now, then test explicit toggle-off
        rb = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault])
        self.assertEqual(rb.returncode, 0, rb.stderr)
        built_db = json.loads(rb.stdout)["db_path"]
        r_off = self.run_py(
            STAGE_SCRIPT,
            [
                "--vault-path", self.vault,
                "--cli", "/nonexistent/obsidian-cli",
                "--vault-mode", "same",
                "--query", "RRF 결합",
            ],
            extra_env={"KM_BODY_FTS": "off"},
        )
        self.assertEqual(r_off.returncode, 0, r_off.stderr)
        self.assertIn("FTS_STATE=off fts_hits=0", r_off.stdout)
        self.assertNotIn("[fts]", r_off.stdout)
        self.assertIn("fts=off:0", r_off.stdout.strip().splitlines()[-1])

        # 2. Corrupt DB file -> clean error state, exit 0, zero crash
        bad_db = os.path.join(self.base, "corrupt.db")
        with open(bad_db, "wb") as f:
            f.write(b"not a valid sqlite database file at all")
        r_bad = self.run_py(
            STAGE_SCRIPT,
            [
                "--vault-path", self.vault,
                "--cli", "/nonexistent/obsidian-cli",
                "--vault-mode", "same",
                "--query", "RRF 결합",
                "--body-fts-db", bad_db,
            ],
        )
        self.assertEqual(r_bad.returncode, 0, r_bad.stderr)
        self.assertEqual(r_bad.stderr, "")
        self.assertIn("FTS_STATE=error(corrupt_db) fts_hits=0", r_bad.stdout)
        self.assertIn("fts=error:0", r_bad.stdout.strip().splitlines()[-1])

        # CLI query against corrupt DB exits cleanly with rc 2 + JSON error
        rq_bad = self.run_py(FTS_SCRIPT, ["query", "--db", bad_db, "--q", "RRF"])
        self.assertEqual(rq_bad.returncode, 2)
        self.assertEqual(json.loads(rq_bad.stdout)["error"], "corrupt_db")

        # 3. Empty vault -> builds and queries cleanly with 0 hits
        empty_vault = os.path.join(self.base, "EmptyVault")
        os.makedirs(empty_vault, exist_ok=True)
        r_eb = self.run_py(FTS_SCRIPT, ["build", "--vault", empty_vault])
        self.assertEqual(r_eb.returncode, 0, r_eb.stderr)
        self.assertEqual(json.loads(r_eb.stdout)["note_count"], 0)
        r_eq = self.run_py(FTS_SCRIPT, ["query", "--vault", empty_vault, "--q", "아무 질문"])
        self.assertEqual(r_eq.returncode, 0, r_eq.stderr)
        self.assertEqual(json.loads(r_eq.stdout)["n_hits"], 0)

        # 4. VAULT_MODE=other (6.4판 · 2026-12-13): the server indexes another vault, but VAULT_PATH is this
        #    user's own vault -> this vault is still searched locally (FTS runs) and the server is labelled hidden.
        r_other = self.run_py(
            STAGE_SCRIPT,
            [
                "--vault-path", self.vault,
                "--cli", "/nonexistent/obsidian-cli",
                "--vault-mode", "other",
                "--query", "RRF 결합",
            ],
        )
        self.assertEqual(r_other.returncode, 0, r_other.stderr)
        self.assertNotIn("STRUCT_STATE=skip(other)", r_other.stdout)
        self.assertIn("[fts]", r_other.stdout)
        self.assertIn("이 볼트 로컬 검색(", r_other.stdout)
        self.assertIn("연결된 서버는 다른 볼트 색인이라 숨김", r_other.stdout)
        self.assertRegex(r_other.stdout.strip().splitlines()[-1], r"fts=ok:[1-9]")
        # 4b. pair: VAULT_MODE=other with no local vault (empty VAULT_PATH) -> zero local reads, skips FTS cleanly
        r_other_nv = self.run_py(
            STAGE_SCRIPT,
            [
                "--vault-path", "",
                "--cli", "/nonexistent/obsidian-cli",
                "--vault-mode", "other",
                "--query", "RRF 결합",
            ],
        )
        self.assertEqual(r_other_nv.returncode, 0, r_other_nv.stderr)
        self.assertIn("STRUCT_STATE=skip(other)", r_other_nv.stdout)
        self.assertNotIn("[fts]", r_other_nv.stdout)
        self.assertIn("fts=skip:0", r_other_nv.stdout.strip().splitlines()[-1])

        # 5. Simulated missing SQLite FTS5 -> validate_db degrades cleanly
        mod = load_fts_mod()
        orig = mod.check_fts5_available
        try:
            mod.check_fts5_available = lambda: (False, "simulated no fts5")
            ok, reason, meta = mod.validate_db(built_db)
            self.assertFalse(ok)
            self.assertEqual(reason, "fts5_unavailable")
            self.assertEqual(meta, {})
        finally:
            mod.check_fts5_available = orig

    def test_d_portability_and_zero_private_leaks(self):
        with open(FTS_SCRIPT, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("import fcntl", src)
        leak_rx = re.compile(
            r"(/Users/|/home/|C:\\Users\\|\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d+\b)"
        )
        self.assertIsNone(leak_rx.search(src), "Unexpected hardcoded path or private IP in public script")

    def test_e_data_protection_symlinks_and_db_overwrite_guard(self):
        # 1. Symlinked markdown file pointing outside the vault MUST NOT be indexed
        outside_dir = os.path.join(self.base, "outside-secret")
        os.makedirs(outside_dir, exist_ok=True)
        outside_file = os.path.join(outside_dir, "secret.md")
        with open(outside_file, "w", encoding="utf-8") as f:
            f.write("# OUTSIDE_VAULT_SECRET_TOKEN\nOUTSIDE_VAULT_SECRET_TOKEN\n")
        if hasattr(os, "symlink"):
            os.symlink(outside_file, os.path.join(self.vault, "Notes", "escaped-link.md"))
            os.symlink(outside_dir, os.path.join(self.vault, "Notes", "escaped-dir"))
        rb = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault])
        self.assertEqual(rb.returncode, 0, rb.stderr)
        meta = json.loads(rb.stdout)
        self.assertEqual(meta["note_count"], 3)
        if hasattr(os, "symlink"):
            self.assertGreaterEqual(meta["skipped_symlinks"], 2)
        rq = self.run_py(FTS_SCRIPT, ["query", "--vault", self.vault, "--q", "OUTSIDE_VAULT_SECRET_TOKEN"])
        self.assertEqual(rq.returncode, 0, rq.stderr)
        self.assertEqual(json.loads(rq.stdout)["n_hits"], 0)

        # 2. --db refuses to overwrite an existing ordinary file
        plain_file = os.path.join(self.base, "precious.txt")
        with open(plain_file, "wb") as f:
            f.write(b"DO_NOT_OVERWRITE_USER_FILE\n")
        r_plain = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault, "--db", plain_file])
        self.assertEqual(r_plain.returncode, 2)
        self.assertIn("Refusing to overwrite", json.loads(r_plain.stdout)["error"])
        with open(plain_file, "rb") as f:
            self.assertEqual(f.read(), b"DO_NOT_OVERWRITE_USER_FILE\n")

        # 3. --db refuses to overwrite an existing unrelated SQLite database
        import sqlite3
        other_db = os.path.join(self.base, "other-app.sqlite")
        conn = sqlite3.connect(other_db)
        conn.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO accounts VALUES (1, 'keep-me')")
        conn.commit()
        conn.close()
        with open(other_db, "rb") as f:
            before_bytes = f.read()
        r_other = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault, "--db", other_db])
        self.assertEqual(r_other.returncode, 2)
        self.assertIn("Refusing to overwrite", json.loads(r_other.stdout)["error"])
        with open(other_db, "rb") as f:
            self.assertEqual(f.read(), before_bytes)

        # 4. Pre-existing sibling .tmp file is never deleted (mkstemp exclusive creation)
        km_db = meta["db_path"]
        sibling_tmp = km_db + ".tmp"
        with open(sibling_tmp, "wb") as f:
            f.write(b"KEEP_PREEXISTING_TMP\n")
        r_rebuild = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault, "--db", km_db])
        self.assertEqual(r_rebuild.returncode, 0, r_rebuild.stderr)
        self.assertEqual(json.loads(r_rebuild.stdout)["note_count"], 3)
        with open(sibling_tmp, "rb") as f:
            self.assertEqual(f.read(), b"KEEP_PREEXISTING_TMP\n")
        # No leftover mkstemp files remain in the cache dir
        leftovers = [fn for fn in os.listdir(os.path.dirname(km_db)) if ".tmp." in fn]
        self.assertEqual(leftovers, [])

    @unittest.skipUnless(os.name == "posix", "install-to-project.sh requires bash on POSIX")
    def test_f_install_to_project_end_to_end_without_global_plugin(self):
        proj = os.path.join(self.base, "fresh-project")
        os.makedirs(proj, exist_ok=True)
        installer = os.path.join(ROOT, "scripts", "install-to-project.sh")
        ri = subprocess.run(
            ["bash", installer, proj],
            env=self.env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(ri.returncode, 0, ri.stdout + ri.stderr)
        local_fts = os.path.join(proj, ".claude", "scripts", "km_fts5_ws.py")
        local_stage = os.path.join(proj, ".claude", "scripts", "km_cli_stage.py")
        self.assertTrue(os.path.isfile(local_fts))
        self.assertTrue(os.path.isfile(local_stage))

        # Build & search using ONLY the project-installed copies (zero global plugin cache in HOME)
        rb = self.run_py(local_fts, ["build", "--vault", self.vault])
        self.assertEqual(rb.returncode, 0, rb.stderr)
        rs = subprocess.run(
            [
                sys.executable, "-I", "-B", local_stage,
                "--vault-path", self.vault,
                "--cli", "/nonexistent/obsidian-cli",
                "--vault-mode", "same",
                "--query", "RRF 결합과 스니펫 절단",
            ],
            cwd=proj,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(rs.returncode, 0, rs.stderr)
        self.assertIn("FTS_STATE=ok", rs.stdout)
        self.assertIn("[fts] Notes/Search/Hybrid-Retrieval-Guide.md", rs.stdout)

        # 색인을 끈 로컬 디스크 검색(LocalVault → km_wikilink_resolver)도 프로젝트 설치만으로 동작한다
        rs_local = subprocess.run(
            [
                sys.executable, "-I", "-B", local_stage,
                "--vault-path", self.vault,
                "--cli", "/nonexistent/obsidian-cli",
                "--vault-mode", "same",
                "--keywords", "RRF 스니펫",
                "--query", "RRF 결합과 스니펫 절단",
            ],
            cwd=proj,
            env={**self.env, "KM_BODY_FTS": "off"},
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(rs_local.returncode, 0, rs_local.stderr)
        self.assertIn("[cli] Notes/Search/Hybrid-Retrieval-Guide.md", rs_local.stdout)


    def test_g_lines_format_for_build_status_and_exclude_folders(self):
        # 기본(json)은 그대로: 뺀 폴더 열쇠가 없고 JSON 으로 읽힌다
        r0 = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault])
        self.assertEqual(r0.returncode, 0, r0.stderr)
        base = json.loads(r0.stdout)
        self.assertNotIn("exclude_dirs", base)
        self.assertEqual(base["note_count"], 3)

        # 정답·원본 폴더를 하나 더 만들어 «뺄 폴더» 시험 — 같은 낱말이 두 곳에 있다
        for rel in ("90-정답", "00-원본/하위"):
            os.makedirs(os.path.join(self.vault, *rel.split("/")), exist_ok=True)
            with open(os.path.join(self.vault, *rel.split("/"), "x.md"), "w", encoding="utf-8") as f:
                f.write("# 비밀 정답\nANSWERMARK 정답 낱말\n")
        with open(os.path.join(self.vault, "Notes", "keep.md"), "w", encoding="utf-8") as f:
            f.write("# 남길 노트\nANSWERMARK 남는 낱말\n")

        def hits(extra=()):
            r = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault] + list(extra) + ["--format", "lines"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            q = self.run_py(FTS_SCRIPT, ["query", "--vault", self.vault, "--q", "ANSWERMARK", "--format", "lines"])
            self.assertEqual(q.returncode, 0, q.stderr)
            return r.stdout, [ln for ln in q.stdout.splitlines() if ln.startswith("[fts] ")]

        out_all, hits_all = hits()
        self.assertIn("색인 만들기 완료", out_all)
        self.assertIn("- 노트 6개", out_all)  # 3 + 90-정답/x + 00-원본/하위/x + Notes/keep
        self.assertNotIn("색인에서 뺀 폴더", out_all)  # 기본은 전부 넣음
        self.assertTrue(any("90-정답/x.md" in h for h in hits_all) and any("00-원본/하위/x.md" in h for h in hits_all), hits_all)

        out_ex, hits_ex = hits(["--exclude", "90-정답", "--exclude", "./00-원본/하위/", "--exclude", "없는폴더"])
        self.assertIn("- 노트 4개", out_ex)
        self.assertIn("색인에서 뺀 폴더: 90-정답/ · 00-원본/하위/ · 없는폴더/ (그런 폴더 없음)", out_ex)
        self.assertEqual(len(hits_ex), 1, hits_ex)
        self.assertIn("Notes/keep.md", hits_ex[0])
        self.assertIn("걸린 시간", out_ex)
        self.assertIn("색인 파일:", out_ex)

        # status 줄 글: FTS5 지원 · 노트·절 수 · 뺀 폴더
        rs = self.run_py(FTS_SCRIPT, ["status", "--vault", self.vault, "--format", "lines"])
        self.assertEqual(rs.returncode, 0, rs.stderr)
        self.assertIn("색인 상태: 정상", rs.stdout)
        self.assertIn("- FTS5 지원: 예", rs.stdout)
        self.assertIn("- 노트 4개 · 절 ", rs.stdout)
        self.assertIn("색인에서 뺀 폴더: 90-정답/", rs.stdout)
        self.assertNotIn("{", rs.stdout)  # JSON 이 아니다
        rsj = self.run_py(FTS_SCRIPT, ["status", "--vault", self.vault])
        self.assertTrue(json.loads(rsj.stdout)["valid"])  # 기본 json 그대로

        # --vault 없이 --db 로만 query 해도 색인에 적힌 exclude_dirs 가 적용된다(000-START-HERE 본문 발췌 가림 포함)
        os.makedirs(os.path.join(self.vault, "000-START-HERE"), exist_ok=True)
        with open(os.path.join(self.vault, "000-START-HERE", "MOC-Map.md"), "w", encoding="utf-8") as f:
            f.write("# 지도\n## 비밀목차\nMAPSECRETWORD 90-정답 안내\n")
        rb_map = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault, "--exclude", "90-정답"])
        self.assertEqual(rb_map.returncode, 0, rb_map.stderr)
        db_only = json.loads(rb_map.stdout)["db_path"]
        rq_db = self.run_py(FTS_SCRIPT, ["query", "--db", db_only, "--q", "MAPSECRETWORD"])
        self.assertEqual(rq_db.returncode, 0, rq_db.stderr)
        map_hits = [h for h in json.loads(rq_db.stdout)["hits"] if h[0] == "000-START-HERE/MOC-Map.md"]
        self.assertTrue(map_hits and map_hits[0][2] == "" and map_hits[0][3] == "", map_hits)

        # 색인이 없을 때 줄 글은 다음 할 일을 말한다
        rm = self.run_py(FTS_SCRIPT, ["status", "--db", os.path.join(self.base, "none.db"), "--format", "lines"])
        self.assertEqual(rm.returncode, 0)
        self.assertIn("build 를 먼저 치세요", rm.stdout)

        # 볼트 밖을 가리키는 값은 거절(종료 2) · 줄 글과 JSON 둘 다
        for bad in ("../밖", "/abs/path", "a/../b"):
            rb = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault, "--exclude", bad, "--format", "lines"])
            self.assertEqual(rb.returncode, 2, bad)
            self.assertIn("색인 만들기 실패", rb.stdout)
        rbj = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault, "--exclude", "../밖"])
        self.assertEqual(rbj.returncode, 2)
        self.assertIn("error", json.loads(rbj.stdout))

    def test_h_lines_format_zero_hits_prints_one_line(self):
        rb = self.run_py(FTS_SCRIPT, ["build", "--vault", self.vault, "--format", "lines"])
        self.assertEqual(rb.returncode, 0, rb.stderr)
        q = self.run_py(FTS_SCRIPT, ["query", "--vault", self.vault, "--q", "ZZNOSUCHWORDZZ", "--format", "lines"])
        self.assertEqual(q.returncode, 0, q.stderr)
        self.assertEqual(q.stdout.strip(), '검색 결과 0건 — "ZZNOSUCHWORDZZ"')
        qj = self.run_py(FTS_SCRIPT, ["query", "--vault", self.vault, "--q", "ZZNOSUCHWORDZZ"])
        self.assertEqual(json.loads(qj.stdout)["n_hits"], 0)  # 기본 json 그대로


if __name__ == "__main__":
    unittest.main(verbosity=2)
