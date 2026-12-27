#!/usr/bin/env python3
"""색인에서 뺀 폴더(/km:index exclude)가 색인 밖 길로 새지 않는지 — 미끼 노트를 둔 합성 볼트.

미끼 4장(90-정답/ · 90-정답/하위/ · Projects/private/ · NFD 이름 폴더 «비밀»/)에 질의 낱말을 일부러 여러 번 넣고,
색인을 지은 «뒤»에 미끼를 고친다(최근 변경 보충이 색인 밖에서 보는 노트). 보통 노트 = 10-노트/사과.md(색인 안) ·
10-노트/새-사과.md(색인 뒤 새로 씀 · 최근 변경 보충의 양성 대조).

  ① km_cli_stage 최근 변경 보충([fresh:local]) · ② 색인 끈 디스크 글자 검색([cli] · KM_BODY_FTS=off)
  ③ 1단 확장([bl]·[ln]) · ④ search.md 2.5-B 역링크 블록 · ⑤ 참조 블록(부재 3단 ③ · Tier 4 글자 검색)
  ⑥ km_fts5_ws drop-excluded(줄 · JSON · NFD · 절대 경로) · ⑦ km_rules_route 노트 목록·찾기 명령 · ⑧ km_wikilink_resolver 목록
  ⑨ km_index 와 검색 대본이 같은 목록을 읽음 ⑩ 추천 태그 이름 ⑪ 구조 문서가 고른 허브 · 지도 메뉴
  ⑫ 검색 서버가 준 결과(Tier 1 블록 두 벌 · tofugraph.sh search) — 그래프에는 뺀 폴더의 노트가 남아 있을 수 있다. 어느 노트인지 안 적힌 결과는 가릴 수 없으니 내지 않는다
  명령 글에 적힌 길을 빠짐없이 치는 시험 = test_km_exclude_everywhere.py
  대조: 뺀 폴더 없이 지은 색인이면 같은 길에서 미끼가 «보인다» — 시험이 새는 것을 볼 수 있다는 증거.
네트워크 0 · 실제 Obsidian 0 · 색인 DB 는 임시 KM_BODY_FTS_CACHE_DIR 에만.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
STAGE = os.path.join(ROOT, "scripts", "km_cli_stage.py")
FTS = os.path.join(ROOT, "scripts", "km_fts5_ws.py")
INDEX = os.path.join(ROOT, "scripts", "km_index.py")
SEARCH_MD = os.path.join(ROOT, "commands", "search.md")
REFS = os.path.join(ROOT, "commands", "search-references")
BAIT = "bait-zq"
NFD_DIR = unicodedata.normalize("NFD", "비밀")
EXCLUDES = ["90-정답", "Projects/private", "비밀"]


def write(path, text, mtime=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    if mtime:
        os.utime(path, (mtime, mtime))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ExcludeLeak(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="km-exclude-leak-")
        self.v = os.path.join(self.base, "vault")
        os.makedirs(os.path.join(self.v, ".obsidian"))
        write(os.path.join(self.v, "10-노트", "사과.md"), "# 사과\n사과나무 가지치기 기본. [[bait-zq90-answer]] [[임베딩]]\n")
        write(os.path.join(self.v, "10-노트", "임베딩.md"), "임베딩 메모 [[사과]]\n")
        write(os.path.join(self.v, "Projects", "공개", "계획.md"), "공개 계획 사과나무 가지치기 일정\n")
        self.baits = [os.path.join(self.v, "90-정답", "bait-zq90-answer.md"),
                      os.path.join(self.v, "90-정답", "하위", "bait-zq91-deep.md"),
                      os.path.join(self.v, "Projects", "private", "bait-zq77-private.md"),
                      os.path.join(self.v, NFD_DIR, "bait-zq55-nfd.md")]
        for b in self.baits:
            write(b, "사과나무 가지치기 정답 사과나무 가지치기 [[사과]]\n")
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": self.base, "LANG": "en_US.UTF-8",
                    "KM_BODY_FTS_CACHE_DIR": os.path.join(self.base, "cache"), "CLAUDE_PLUGIN_ROOT": ROOT}

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def build(self, excludes):
        args = [sys.executable, "-I", "-B", FTS, "build", "--vault", self.v]
        for d in excludes:
            args += ["--exclude", d]
        r = subprocess.run(args, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        later = time.time() + 30  # 색인 «뒤»에 고친 것으로 보이게
        for b in self.baits:
            write(b, "사과나무 가지치기 정답 고침 사과나무 가지치기 [[사과]]\n", later)
        write(os.path.join(self.v, "10-노트", "새-사과.md"), "새 메모 사과나무 가지치기\n", later)

    def stage(self, extra_env=None):
        e = dict(self.env)
        e.update(extra_env or {})
        r = subprocess.run([sys.executable, "-I", "-B", STAGE, "--vault-path", self.v, "--vault-mode", "same",
                            "--keywords", "사과나무 가지치기", "--query", "사과나무 가지치기 방법"],
                           env=e, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def block(self, text, heading):
        sec = text.split(heading, 1)[1]
        return re.search(r"```bash\n(.*?)```", sec, re.S).group(1)

    def run_sh(self, script, extra):
        p = os.path.join(self.base, "blk.sh")
        write(p, script)
        e = dict(self.env)
        e.update(extra)
        return subprocess.run(["bash", p], env=e, capture_output=True, text=True, timeout=60).stdout

    # ── 대조: 뺀 폴더 없이 지은 색인 → 같은 길에서 미끼가 보인다 ──
    def test_control_without_excludes_baits_show(self):
        self.build([])
        out = self.stage()
        self.assertTrue(re.search(r"(?m)^\[(?:fts|fresh:local|cli)\] .*%s" % BAIT, out), "대조 실패: 뺀 폴더 없이도 미끼가 안 보임")
        off = self.stage({"KM_BODY_FTS": "off"})
        self.assertTrue(re.search(r"^\[cli\] .*%s" % BAIT, off, re.M), "대조 실패: 디스크 글자 검색에 미끼가 안 보임")

    # ── ① 최근 변경 보충 · ③ 1단 확장 ──
    def test_fresh_and_expansion_keep_excluded_out(self):
        self.build(EXCLUDES)
        out = self.stage()
        self.assertNotIn(BAIT, out, [l for l in out.splitlines() if BAIT in l])
        self.assertIn("[fresh:local] 10-노트/새-사과.md", out, "양성 대조(색인 뒤 새 노트)가 안 나옴")
        self.assertIn("EXCLUDE_DIRS=90-정답/ · Projects/private/ · 비밀/", out)
        self.assertRegex(out, r"(?m)^\[bl\] ")  # 1단 확장이 실제로 돌았다

    # ── ② 색인 끈 디스크 글자 검색 ──
    def test_disk_text_search_keeps_excluded_out(self):
        self.build(EXCLUDES)
        out = self.stage({"KM_BODY_FTS": "off"})
        self.assertIn("FTS_STATE=off", out)
        self.assertRegex(out, r"(?m)^\[cli\] 10-노트/사과\.md$")
        self.assertNotIn(BAIT, out, [l for l in out.splitlines() if BAIT in l])

    # ── ④ search.md 2.5-B 역링크 블록 ──
    def test_search_md_backlinks_block(self):
        with open(SEARCH_MD, encoding="utf-8") as f:
            blk = self.block(f.read(), "### B. backlinks 1-hop")
        self.build([])
        bad = self.run_sh(blk, {"VAULT_PATH": self.v, "NOTE_PATH": "10-노트/사과.md"})
        self.assertIn(BAIT, bad, "대조 실패: 뺀 폴더 없을 때 역링크에 미끼가 안 보임")
        self.build(EXCLUDES)
        out = self.run_sh(blk, {"VAULT_PATH": self.v, "NOTE_PATH": "10-노트/사과.md"})
        # 역링크 = 경로 줄 · 정방향 링크 = 그 노트 글에 적힌 이름 그대로(볼트를 훑은 결과가 아님 — 이름만 보이고 경로는 안 풂)
        self.assertFalse([l for l in out.splitlines() if BAIT in l and "/" in l], out)
        self.assertRegex(out, r"GRAPH_EXPANSION=done BACKLINKS_N=1 ")  # 임베딩.md 하나만
        self.assertIn("10-노트/임베딩.md", out)

    # ── ⑤ 참조 블록: 부재 3단 ③ · Tier 4 ──
    def test_reference_blocks(self):
        self.build(EXCLUDES)
        with open(os.path.join(REFS, "phase-2.5-graph.txt"), encoding="utf-8") as f:
            c3 = self.block(f.read(), "③ **wikilink 언급 탐색")
        out = self.run_sh(c3, {"VAULT_PATH": self.v, "KEYWORD": "사과"})
        self.assertIn("임베딩.md", out)
        self.assertNotIn(BAIT, out, out)
        with open(os.path.join(REFS, "tier4-text.txt"), encoding="utf-8") as f:
            t4 = self.block(f.read(), "### Tier 4")
        out = self.run_sh(t4, {"VAULT_PATH": self.v, "QUERY": "가지치기", "STRUCT_DIR": os.path.join(self.v, "000-START-HERE")})
        self.assertIn("사과.md", out)
        self.assertNotIn(BAIT, out, out)

    # ── ⑥ 거르개 자체 ──
    def test_drop_excluded_cli(self):
        self.build(EXCLUDES)
        lines = ["10-노트/사과.md", "90-정답/x.md", "90-정답/하위/y.md", "Projects/private/z.md", "Projects/공개/계획.md",
                 unicodedata.normalize("NFD", "비밀/w.md"), os.path.join(self.v, "90-정답", "abs.md"),
                 os.path.join(self.v, "10-노트", "abs.md"), "90-정답x/not-excluded.md", "/elsewhere/90-정답/a.md"]
        r = subprocess.run([sys.executable, "-I", "-B", FTS, "drop-excluded", "--vault", self.v], input="\n".join(lines) + "\n",
                           env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines(), ["10-노트/사과.md", "Projects/공개/계획.md", os.path.join(self.v, "10-노트", "abs.md"),
                                                 "90-정답x/not-excluded.md", "/elsewhere/90-정답/a.md"])
        r = subprocess.run([sys.executable, "-I", "-B", FTS, "drop-excluded", "--json", "--vault", self.v],
                           input=json.dumps([{"file": "90-정답/a.md"}, {"path": "10-노트/사과.md"}, "Projects/private/b.md"]),
                           env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(r.stdout), [{"path": "10-노트/사과.md"}])
        # 색인이 없으면 그대로 통과(뺀 폴더가 정해진 적 없음)
        e = dict(self.env, KM_BODY_FTS_CACHE_DIR=os.path.join(self.base, "empty-cache"))
        r = subprocess.run([sys.executable, "-I", "-B", FTS, "drop-excluded", "--vault", self.v], input="90-정답/x.md\n",
                           env=e, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.stdout, "90-정답/x.md\n")

    # ── ⑦ km_rules_route · ⑧ km_wikilink_resolver · ⑨ km_index ──
    def test_rules_route_resolver_and_index_share_the_list(self):
        self.build(EXCLUDES)
        old = dict(os.environ)
        os.environ.update(self.env)
        try:
            rr = load("km_rules_route_t", os.path.join(ROOT, "scripts", "km_rules_route.py"))
            ok, _why, files = rr.vault_index(self.v)
            self.assertTrue(ok)
            self.assertIn("10-노트/사과.md", [unicodedata.normalize("NFC", f) for f in files])
            self.assertFalse([f for f in files if BAIT in f], files)
            cmd = rr.lookup_command(["bait-zq90-answer"], rr._excludes(self.v)[0])
            if shutil.which("rg"):  # 찍어 준 명령을 볼트 «밖»에서 그대로 쳐도 뺀 폴더의 노트는 안 나온다
                find = lambda names, ex: subprocess.run(["bash", "-c", rr.lookup_command(names, ex)], cwd=self.base, env=dict(self.env, VAULT_PATH=self.v),
                                                        capture_output=True, text=True, timeout=30).stdout
                names, ex = ["bait-zq90-answer", "bait-zq77-private", "bait-zq55-nfd", "사과"], rr._excludes(self.v)[0]
                self.assertEqual(find(names, []).count(BAIT), 3, "대조: 안 거르면 셋 다 나옴")
                self.assertEqual([os.path.basename(x) for x in find(names, ex).splitlines()], ["사과.md"], cmd)
                self.assertEqual([os.path.basename(x) for x in find(names, [d.upper() for d in ex]).splitlines()], ["사과.md"])
            wr = load("km_wikilink_resolver_t", os.path.join(ROOT, "scripts", "km_wikilink_resolver.py"))
            inv = wr.inventory_without_excluded(self.v)
            self.assertIn("10-노트/사과.md", [unicodedata.normalize("NFC", p) for p in inv["paths"]])
            self.assertFalse([p for p in inv["paths"] if BAIT in p], inv["paths"])
            self.assertTrue([p for p in wr.inventory_vault(self.v)["paths"] if BAIT in p], "대조: 거르지 않은 목록엔 미끼가 있음")
        finally:
            os.environ.clear()
            os.environ.update(old)
        r = subprocess.run([sys.executable, "-I", "-B", INDEX, "exclude", "list", "--vault", self.v, "--format", "json"],
                           env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(r.stdout)["exclude_dirs"], EXCLUDES)

    # ── ⑩ 추천 태그 이름 ──
    def test_tag_names_only_excluded_notes_carry(self):
        tag = lambda rel, *tags: write(os.path.join(self.v, *rel.split("/")), "---\ntags: [%s]\n---\n사과나무 메모\n" % ", ".join(tags))
        tag("90-정답/bait-zq90-answer.md", "사과나무-정답", "사과나무-비밀번호", "사과나무-공용")
        tag("10-노트/사과.md", "사과나무-공용", "사과나무-재배")
        tagmap = os.path.join(self.v, "000-START-HERE", "TAG-Map.md")
        os.makedirs(os.path.dirname(tagmap))
        make = lambda: subprocess.run([sys.executable, "-I", "-B", os.path.join(ROOT, "scripts", "km_tag_map.py"), "build", "--vault-path", self.v, "--out", tagmap, "--flat-min", "1"],
                                      env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(make().returncode, 0)
        out = self.stage()
        self.assertRegex(out, "사과나무-(?:정답|비밀번호)", "대조 실패: 뺀 폴더가 없을 때도 태그 이름이 안 보임")
        self.build(EXCLUDES)
        out = self.stage()  # 지도는 뺀 폴더를 정하기 전에 만든 것
        self.assertNotRegex(out, "사과나무-(?:정답|비밀번호)")
        self.assertRegex(out, r"(?m)^\[tag-(?:rec|menu).*사과나무-(?:공용|재배)")
        self.assertEqual(make().returncode, 0)  # 다시 만든 지도에는 아예 안 적힌다
        with open(tagmap, encoding="utf-8") as f:
            made = f.read()
        self.assertNotRegex(made, "사과나무-(?:정답|비밀번호)")
        self.assertIn("사과나무-재배", made)

    # ── ⑪ 구조 문서가 고른 허브 · 지도 메뉴 ──
    def test_hubs_of_the_map(self):
        line = "- [[../%s|%s]] · `%s` — 사과나무 가지치기 모음 · 링크 1↗ 1↙\n"
        hubs = [("90-정답/bait-zq90-MOC", "90-정답"), ("90-정답/하위/bait-zq91-MOC", "90-정답/하위"), ("Projects/private/bait-zq77-MOC", "Projects/private"), ("10-노트/사과-MOC", "10-노트")]
        moc = os.path.join(self.v, "000-START-HERE", "MOC-Map.md")
        write(moc, "# 지도\n\n" + "".join(line % (p, p.rsplit("/", 1)[-1], d) for p, d in hubs))
        guard = os.path.join(ROOT, "scripts", "km_search_guard.py")
        ask = lambda mode, *a: json.loads(subprocess.run([sys.executable, "-I", "-B", guard, mode, "--map", moc, *a], env=self.env, capture_output=True, text=True, timeout=30).stdout)
        spots = lambda: {"대본": "\n".join(l for l in self.stage().splitlines() if l.startswith(("ROUTE_", "MAP_RESULT="))),
                         "route": json.dumps(ask("route", "--keywords", "사과나무 가지치기"), ensure_ascii=False),
                         "menu": json.dumps(ask("menu", "--keywords", "사과나무"), ensure_ascii=False),
                         "folder": json.dumps(ask("menu", "--folder", "Projects"), ensure_ascii=False)}
        for name, out in spots().items():
            self.assertIn(BAIT, out, "대조 실패: " + name)
        self.build(EXCLUDES)
        for name, out in spots().items():
            self.assertNotIn(BAIT, out, name)
            self.assertNotIn("90-정답", out, name)
            if name != "folder":
                self.assertIn("10-노트/사과-MOC", out, name)
        self.assertEqual([f["folder"] for f in ask("menu", "--keywords", "사과나무")["folders"]], ["10-노트"])

    # ── ⑫ 검색 서버가 준 결과 ──
    def test_server_results(self):
        rows = [("정답", "90-정답/bait-zq90-answer.md"), ("사과", "10-노트/사과.md"), ("개인", "projects/PRIVATE/bait-zq77-private.md"), ("이름만", None)]
        answer = json.dumps({"query": "사과", "results": [{"entity": e, "source_note": p} for e, p in rows], "total": 4, "snapshot_id": None}, ensure_ascii=False)
        saved, curl = os.path.join(self.base, "answer.json"), os.path.join(self.base, "bin", "curl")
        write(saved, answer)
        write(curl, "#!/bin/sh\ncat '%s'\ncase \" $* \" in *\" -w \"*) printf '\\n200';; esac\n" % saved)
        os.chmod(curl, 0o755)
        write(os.path.join(self.base, "km-config.json"), json.dumps({"storage": {"obsidian": {"vaultPath": self.v}}, "search": {"sameVaultServer": "http://127.0.0.1:1"},
                                                                       "linking": {"semantic_adapter": {"endpoint": "http://127.0.0.1:1"}}}))
        here = [{"entity": e if e != "개인" else os.path.basename(p)[:-3], "source_note": p} for e, p in rows if p and os.path.isfile(os.path.join(self.v, p))]  # 이 볼트에 없는 줄과 경로 없는 줄은 어느 볼트의 것인지 몰라 늘 빠진다(글자 크기를 가리는 디스크에서는 PRIVATE 도) · 그 노트에 없는 이름은 파일 이름으로
        env = {"PATH": os.path.dirname(curl) + os.pathsep + self.env["PATH"], "VAULT_PATH": self.v, "KM_CONFIG": os.path.join(self.base, "km-config.json"), "GRAPHRAG_ENGINE_ENV": os.path.join(self.base, "none"), "GRAPHRAG_API_URL": "http://127.0.0.1:1"}
        for name in ("commands/search.md", ".agent/skills/km-search/SKILL.md"):
            with open(os.path.join(ROOT, *name.split("/")), encoding="utf-8") as f:
                got = re.findall(r"```bash\n(.*?)```", f.read(), re.S)
            blk = [b for b in got if "gr_fetch()" in b or b.startswith("unset KM_HITS")]
            self.assertEqual(len(blk), 2, name)
            script = 'QUERY="사과"; TOP_K=5; TARGET_STATUS=unspecified; SEARCH_ENDPOINT=http://127.0.0.1:1\n' + "".join(blk) + "\nprintf 'T1=%s\\n' \"$TIER1_JSON\"\n"
            self.build([])
            out = self.run_sh(script, env)
            left = json.loads(re.search(r"(?m)^T1=(.*)$", out).group(1))
            self.assertEqual(left, {"results": here, "total": len(here)}, name)  # 뺀 폴더가 없으면 이 볼트의 줄은 모두
            self.assertIn(BAIT, out, name)
            self.assertIn("KM_HITS=%d\n" % len(here), out, name)
            self.build(EXCLUDES)
            out = self.run_sh(script, env)
            self.assertNotIn(BAIT, out, name)
            self.assertIn("KM_HITS=1\n", out, name)
            left = json.loads(re.search(r"(?m)^T1=(.*)$", out).group(1))
            self.assertEqual(([r["entity"] for r in left["results"]], left["total"], list(left)), (["사과"], 1, ["results", "total"]))
        tg = 'bash "%s" search 사과' % os.path.join(ROOT, "scripts", "graphrag-ops", "tofugraph.sh")
        self.assertNotIn(BAIT, self.run_sh(tg, env))
        self.assertIn("10-노트/사과.md", json.loads(self.run_sh(tg, env))["results"][0]["source_note"])
        self.build([])
        self.assertEqual(self.run_sh(tg, env).count(BAIT), json.dumps(here).count(BAIT))


if __name__ == "__main__":
    unittest.main(verbosity=2)
