#!/usr/bin/env python3
"""km_cli_stage 7판(2.0) — 기본 경로에서 Obsidian CLI 를 한 번도 띄우지 않는지 · 줄 꼴이 그대로인지.

가짜 obsidian-cli(불리면 표식 파일에 한 줄 남기고 rc 1)를 PATH 맨 앞·--cli·OBSIDIAN_CLI 세 곳에 둔다.
연습 볼트는 임시 폴더에 직접 만든다(한글 NFD 파일 이름 1 · .obsidian · .trash · 링크·태그·머리말).
본문 색인 DB 는 임시 KM_BODY_FTS_CACHE_DIR 에만 짓는다. 네트워크 0 · 실제 Obsidian 0.

  ⓐ 기본 = 표식 파일 0 · KM_STAGES calls=0 c_*=0 src=local
  ⓑ 줄 꼴 = CLI_VAULT · CLI_STATE · [cli] · [prop] · [bl] · [ln] · [tag:#] · [type:] · EXT_STATE · 끝 줄 · KM_STAGES
  ⓒ 색인 없음(안내 줄 + 디스크 글자 검색) · 색인 있음(FTS 결과 · 안내 줄 없음 · [fts] 와 [cli] 겹침 없음)
  ⓓ 명시로 켬(--obsidian-cli on · KM_OBSIDIAN_CLI=on)일 때만 가짜가 불림 · --cli 경로만으로는 안 켜짐
  ⓔ 선택 순위 줄 LOCAL_RANK_JSON = 볼트 상대 · NFC · «/» · .md (NFD 파일 이름 → NFC)
  ⓕ commands/search.md Phase 2.5-B 블록도 기본 = 가짜 0 · 켜면 가짜 1회 · Tier 1-S 블록 문법(bash -n)
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
STAGE = os.path.join(ROOT, "scripts", "km_cli_stage.py")
FTS = os.path.join(ROOT, "scripts", "km_fts5_ws.py")
SEARCH_MD = os.path.join(ROOT, "commands", "search.md")

NFD_NAME = unicodedata.normalize("NFD", "검색-증강.md")
NFC_REL = unicodedata.normalize("NFC", "20-개념/검색-증강.md")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def make_vault(base):
    v = os.path.join(base, "vault")
    os.makedirs(os.path.join(v, ".obsidian"))
    write(os.path.join(v, "20-개념", NFD_NAME),
          "---\ntype: concept\ntags: [검색, rag/hybrid]\naliases:\n  - RAG\n---\n# 검색 증강\n"
          "검색 증강 생성은 [[임베딩]] 과 [[10-논문/논문-A|A]] 를 쓴다. #메모\n")
    write(os.path.join(v, "20-개념", "임베딩.md"), "---\ntype: concept\ntags:\n  - 검색\n---\n임베딩 설명. [[검색-증강]]\n")
    write(os.path.join(v, "10-논문", "논문-A.md"), "---\ntype: paper\nstatus: done\n---\n검색 증강 논문. [[검색-증강]]\n")
    write(os.path.join(v, ".trash", "버린.md"), "검색 증강 [[검색-증강]]\n")
    return v


class StageLocal(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="km-stage-local-")
        self.vault = make_vault(self.base)
        self.bin = os.path.join(self.base, "bin")
        os.makedirs(self.bin)
        self.mark = os.path.join(self.base, "CLI_CALLED")
        self.fake = os.path.join(self.bin, "obsidian-cli")
        write(self.fake, '#!/bin/sh\necho "$@" >> "%s"\nexit 1\n' % self.mark)
        os.chmod(self.fake, 0o755)
        os.symlink(self.fake, os.path.join(self.bin, "obsidian"))
        self.env = {"PATH": self.bin + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin"),
                    "HOME": self.base, "KM_BODY_FTS_CACHE_DIR": os.path.join(self.base, "cache"),
                    "OBSIDIAN_CLI": self.fake, "LANG": "en_US.UTF-8"}

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def calls(self):
        if not os.path.exists(self.mark):
            return 0
        with open(self.mark, encoding="utf-8") as f:
            return len([x for x in f if x.strip()])

    def stage(self, *extra, env=None):
        e = dict(self.env)
        e.update(env or {})
        r = subprocess.run([sys.executable, "-I", "-B", STAGE, "--vault-path", self.vault, "--cli", self.fake,
                            "--vault-mode", "same", "--keywords", "검색 증강", "--query", "검색 증강이 뭐야"] + list(extra),
                           env=e, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr, "")
        return r.stdout.splitlines()

    def build_index(self):
        r = subprocess.run([sys.executable, "-I", "-B", FTS, "build", "--vault", self.vault],
                           env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)

    def assert_shapes(self, out):
        has = lambda rx: any(re.match(rx, ln) for ln in out)
        self.assertTrue(has(r"^CLI_VAULT=\S+ \(local\) run=[0-9a-f]{10}$"), out)
        self.assertTrue(has(r"^CLI_STATE=ok cli_hits=[1-9]\d* cli_q=검색 증강 run=[0-9a-f]{10}$"), out)
        self.assertTrue(has(r"^\[prop\] 검색-증강 — type=concept · tags=검색,rag/hybrid · aliases=\S"), out)
        self.assertTrue(has(r"^\[bl\] 검색-증강 — 역링크 2건$"), out)
        self.assertTrue(has(r"^\[bl\] 10-논문/논문-A\.md$"), out)
        self.assertTrue(has(r"^\[ln\] 20-개념/임베딩\.md$"), out)
        self.assertTrue(has(r"^\[tag:#검색\] 20-개념/임베딩\.md$"), out)
        self.assertTrue(has(r"^\[type:concept\] "), out)
        self.assertTrue(has(r"^EXT_STATE=done ext_calls=0 EXT_SRC=\w+ run=[0-9a-f]{10}$"), out)
        self.assertTrue(has(r"^끝 줄\(그대로 베껴 쓰기\): 검색: .+ · 로컬 ok\(\d+건\) \+ 구조 문서\(\d/3 참조 · 허브 \d+ · VS \d+줄\) \+ 태그 추천\(.+\)"), out)
        self.assertFalse(any(".trash/" in ln for ln in out), out)
        last = out[-1]
        self.assertTrue(last.startswith("KM_STAGES vault=local "), last)
        for k in ("calls=0", "timeouts=0", "c_vault=0", "c_search=0", "c_props=0", "c_bl=0", "c_ln=0", "c_tag=0",
                  "retry=0", "cli_try=0", "src=local"):
            self.assertIn(" " + k + " ", last + " ")
        self.assertRegex(last, r" src=local run=[0-9a-f]{10}$")

    def test_a_default_no_index_disk_search(self):
        out = self.stage()
        self.assertEqual(self.calls(), 0, "기본 경로에서 가짜 obsidian 이 불림")
        self.assert_shapes(out)
        self.assertIn("FTS_STATE=absent fts_hits=0", "\n".join(out))
        self.assertTrue(any(ln.startswith("본문 색인 없음 — /km:index rebuild") for ln in out), out)
        self.assertTrue(any("검색: 로컬 글자 검색 · 로컬 ok(" in ln for ln in out), out)

    def test_b_default_with_index(self):
        self.build_index()
        out = self.stage()
        self.assertEqual(self.calls(), 0)
        self.assert_shapes(out)
        text = "\n".join(out)
        self.assertRegex(text, r"FTS_STATE=ok fts_hits=[1-9]")
        self.assertNotIn("본문 색인 없음", text)
        self.assertIn("검색: 로컬 본문 색인(FTS5) · 로컬 ok(", text)
        fts = {ln[6:].split(" § ")[0] for ln in out if ln.startswith("[fts] ") and "… 외" not in ln}
        cli = {ln[6:] for ln in out if ln.startswith("[cli] ") and "… 외" not in ln}
        self.assertTrue(fts)
        self.assertFalse(fts & cli, "이미 [fts] 로 보인 경로를 [cli] 로 다시 찍음")
        self.assertRegex(out[-1], r" fts=ok:[1-9]\d* src=local ")

    def test_c_opt_in_calls_fake_and_path_alone_does_not(self):
        self.stage()
        self.stage(env={"OBSIDIAN_CLI": self.fake})
        self.assertEqual(self.calls(), 0, "--cli/OBSIDIAN_CLI 경로만으로 켜짐")
        out = self.stage("--obsidian-cli", "on")
        n1 = self.calls()
        self.assertGreaterEqual(n1, 1, "켰는데 가짜가 안 불림")
        self.assertIn(" src=cli ", out[-1] + " ")
        self.assertNotIn(" calls=0 ", out[-1])
        self.stage(env={"KM_OBSIDIAN_CLI": "on"})
        self.assertGreater(self.calls(), n1, "KM_OBSIDIAN_CLI=on 인데 가짜가 안 불림")

    def test_d_rank_json_relative_nfc(self):
        out = self.stage("--rank-json", "on")
        self.assertEqual(self.calls(), 0)
        self.assertTrue(out[-1].startswith("KM_STAGES "))
        line, b64 = out[-3], out[-2]
        self.assertTrue(line.startswith("LOCAL_RANK_JSON="), out[-4:])
        rank = json.loads(line[len("LOCAL_RANK_JSON="):])
        self.assertRegex(b64, r"^LOCAL_RANK_B64=[A-Za-z0-9+/=]+$")
        self.assertEqual(json.loads(base64.b64decode(b64[len("LOCAL_RANK_B64="):]).decode("utf-8")), rank)
        self.assertIn(NFC_REL, rank)
        self.assertNotIn(unicodedata.normalize("NFD", NFC_REL), rank)
        for p in rank:
            self.assertTrue(p.endswith(".md") and not p.startswith(("/", "./")) and "\\" not in p, p)
            self.assertTrue(unicodedata.is_normalized("NFC", p), p)
        off = self.stage()
        self.assertFalse(any(ln.startswith(("LOCAL_RANK_JSON=", "LOCAL_RANK_B64=")) for ln in off), "끈 판에 순위 줄")

    def search_block(self, heading):
        with open(SEARCH_MD, encoding="utf-8") as f:
            s = f.read()
        sec = s.split(heading, 1)[1]
        return re.search(r"```bash\n(.*?)```", sec, re.S).group(1)

    def test_e_search_md_backlinks_block(self):
        blk = os.path.join(self.base, "blk.sh")
        write(blk, self.search_block("### B. backlinks 1-hop"))
        def run(extra):
            e = {"PATH": self.env["PATH"], "HOME": self.base, "OBSIDIAN_CLI": self.fake, "VAULT_PATH": self.vault,
                 "NOTE_PATH": "10-논문/논문-A.md"}
            e.update(extra)
            r = subprocess.run(["bash", blk], env=e, capture_output=True, text=True, timeout=60)
            return r.stdout
        out = run({})
        self.assertEqual(self.calls(), 0, "2.5-B 기본에서 가짜가 불림")
        self.assertIn("BL_SRC=grep", out)
        run({"KM_OBSIDIAN_CLI": "on"})
        self.assertEqual(self.calls(), 1, "2.5-B 를 켰는데 가짜가 안 불림")

    def test_g_tag_map_build_default_local(self):
        tm = os.path.join(ROOT, "scripts", "km_tag_map.py")
        out = os.path.join(self.base, "tm", "TAG-Map.md")
        def build(*extra, env=None):
            e = dict(self.env)
            e.update(env or {})
            return subprocess.run([sys.executable, "-I", "-B", tm, "build", "--out", out] + list(extra),
                                  env=e, capture_output=True, text=True, timeout=60)
        r = build("--vault-path", self.vault)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.calls(), 0, "TAG-Map 짓기 기본에서 가짜 obsidian 이 불림")
        summary = json.loads(r.stdout)
        self.assertEqual(summary["source"], "local scan (볼트 직접 읽기)")
        with open(os.path.join(self.base, "tm", "TAG-Map.tags.tsv"), encoding="utf-8") as f:
            rows = dict(ln.split("\t")[:2] for ln in f.read().splitlines()[1:] if ln)
        self.assertEqual(rows.get("검색"), "2")  # 머리말 tags 두 노트 · .trash 뺌
        self.assertEqual(rows.get("rag/hybrid"), "1")
        self.assertEqual(rows.get("메모"), "1")    # 본문 #태그
        s = subprocess.run([sys.executable, "-I", "-B", tm, "suggest", "--map", out, "--keywords", "검색"],
                           env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(s.stdout)["tags"][0]["tag"], "#검색")
        self.assertEqual(build().returncode, 3)  # --in·--vault-path 없음 = 멈춤(CLI 로 넘어가지 않음)
        self.assertEqual(self.calls(), 0)
        build(env={"KM_OBSIDIAN_CLI": "on"})
        self.assertGreaterEqual(self.calls(), 1, "켰는데 tags counts 를 CLI 로 안 부름")

    def test_h_save_and_setup_docs_do_not_run_cli_by_default(self):
        with open(os.path.join(ROOT, "commands", "knowledge-manager.md"), encoding="utf-8") as f:
            km = f.read()
        gate = [ln for ln in km.splitlines() if ln.startswith('case "${KM_OBSIDIAN_CLI:-off}"') and "version" in ln]
        self.assertEqual(len(gate), 1, "저장 길 감지의 CLI version 줄이 손잡이 뒤에 있지 않음")
        sh = os.path.join(self.base, "gate.sh")
        write(sh, gate[0] + "\n")
        def run(extra):
            e = {"PATH": self.env["PATH"], "OBSIDIAN_CLI": self.fake}
            e.update(extra)
            return subprocess.run(["bash", sh], env=e, capture_output=True, text=True, timeout=30).stdout
        self.assertIn("OBSIDIAN_CLI_STATE=off", run({}))
        self.assertEqual(self.calls(), 0)
        run({"KM_OBSIDIAN_CLI": "on"})
        self.assertEqual(self.calls(), 1)
        with open(os.path.join(ROOT, "commands", "knowledge-manager-setup.md"), encoding="utf-8") as f:
            setup = f.read()
        self.assertNotRegex(setup, r"obsidian-cli version|Obsidian\.com\" version",
                            "setup 이 Obsidian CLI version 을 실행하라고 시킴")

    def test_i_nfd_file_on_strict_filesystem(self):
        """Linux ext4 처럼 이름 꼴(NFC/NFD)을 가리는 파일 시스템 흉내 — 실제 디스크 이름 그대로가 아니면 못 연다."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("km_stage_under_test", STAGE)
        st = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(st)
        real_guard = st.load_module("km_search_guard")

        class StrictGuard:
            WIKILINK = real_guard.WIKILINK
            MAX_BYTES = real_guard.MAX_BYTES

            @staticmethod
            def read_nofollow(root, rel):
                cur = root
                for part in rel.split("/"):
                    if part not in os.listdir(cur):
                        raise FileNotFoundError(rel)
                    cur = os.path.join(cur, part)
                return real_guard.read_nofollow(root, rel)

        L = st.LocalVault(self.vault, st.load_module("km_wikilink_resolver"), StrictGuard, st.load_module("km_fts5_ws"))
        self.assertIn(NFC_REL, L.paths())
        props = L.props(NFC_REL)
        self.assertEqual((props or {}).get("type"), "concept", "NFD 이름 파일을 NFC 경로로 못 읽음")
        self.assertIn("20-개념/임베딩.md", L.outlinks(NFC_REL))

    def test_f_search_md_freshness_block_syntax(self):
        blk = os.path.join(self.base, "fresh.sh")
        write(blk, self.search_block("#### Tier 1-S"))
        r = subprocess.run(["bash", "-n", blk], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(blk, encoding="utf-8") as f:
            self.assertIn('[ "$KM_OCLI" = on ] && [ -x "$FRESH_CLI" ]', f.read())


    def end_line(self, out):
        ends = [ln for ln in out if ln.startswith("끝 줄(그대로 베껴 쓰기): ")]
        self.assertEqual(len(ends), 1, out)
        return ends[0]

    def test_i_end_line_names_the_lane_actually_used(self):
        # 기본(로컬 읽기) = 끝 줄에 «CLI » 0번 · «로컬 ok(» · 색인이 있어도 같음
        for build in (False, True):
            if build:
                self.build_index()
            line = self.end_line(self.stage())
            self.assertEqual(line.count("CLI "), 0, line)
            self.assertIn(" · 로컬 ok(", line)
        self.assertEqual(self.calls(), 0)
        # 명시로 켬 + 답하는 가짜 obsidian = 끝 줄 «CLI ok(» · «· 로컬 » 0번 · 표지 변수 이름은 그대로
        ok = os.path.join(self.bin, "obsidian-ok")
        write(ok, '#!/bin/sh\necho "$@" >> "%s"\n'
                  'for a in "$@"; do case "$a" in info=path) echo "%s"; exit 0;; esac; done\n'
                  'for a in "$@"; do case "$a" in search) echo \'["20-개념/임베딩.md"]\'; exit 0;; esac; done\n'
                  'echo "[]"\nexit 0\n' % (self.mark, self.vault))
        os.chmod(ok, 0o755)
        e = dict(self.env)
        e.update({"OBSIDIAN_CLI": ok, "KM_OBSIDIAN_CLI": "on"})
        r = subprocess.run([sys.executable, "-I", "-B", STAGE, "--vault-path", self.vault, "--cli", ok,
                            "--vault-mode", "same", "--keywords", "검색 증강", "--query", "검색 증강이 뭐야"],
                           env=e, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = r.stdout.splitlines()
        self.assertGreater(self.calls(), 0, "켰는데 가짜가 안 불림")
        line = self.end_line(out)
        self.assertIn(" · CLI ok(", line)
        self.assertNotIn("· 로컬 ", line)
        self.assertTrue(any(ln.startswith("CLI_STATE=ok cli_hits=") for ln in out), out)
        self.assertIn(" src=cli ", out[-1] + " ")

if __name__ == "__main__":
    unittest.main(verbosity=1)
