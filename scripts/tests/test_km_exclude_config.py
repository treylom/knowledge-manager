#!/usr/bin/env python3
"""뺀 폴더 목록(/km:index exclude)이 색인 «밖» 볼트 설정에도 있어, 색인을 못 찾는 환경에서도 지켜지는지 — 미끼 노트를 둔 합성 볼트.

재현한 꼴: 한 HOME(캐시 자리 A)에서 /km:index exclude add 로 폴더를 뺀 뒤, 다른 HOME·다른 XDG_CACHE_HOME(캐시 자리 B ·
색인 없음)에서 검색하면 예전에는 뺀 폴더 미끼가 디스크 글자 검색 후보로 올라왔다(목록이 색인 안 db_meta 에만 있었음).
정본 = 볼트 안 km-config.json 의 search.excludeDirs · 읽기 = 설정 ∪ 색인 목록.

  ① 색인 없음 · 다른 캐시: 최근 변경 보충 · 디스크 글자 검색 · 1단 확장 ② 같은 꼴 + 색인 끔(KM_BODY_FTS=off)
  ③ 깊은 검색 이음 대본(km_deep) — 대본이 넘긴 로컬 순위 · 미끼가 섞인 순위를 직접 넣어도 뺌
  ④ 캐시를 지운 뒤 ⑤ 셸 블록 거르개(drop-excluded) ⑥ 설정 ∪ 색인 · 깨진 설정 = 모름 → 아무 노트도 안 냄 + 경고 한 줄
  ⑦ /km:index exclude add·remove·clear 가 설정과 색인을 둘 다 고침(다른 키 그대로 · 임시 파일 안 남음 · 깨진 설정은 안 덮음)
  ⑧ 옛 색인에만 목록이 있는 사용자 → rebuild 때 설정으로 옮겨 적음 ⑨ NFD 로 적힌 설정 · NFD 이름 폴더 · 뜻을 알 수 없는 줄이 하나라도 있으면 모름(줄마다의 표 = fixtures/exclude-lines.json)
  ⑩ 대소문자·한글 꼴이 다르게 적은 폴더 = 같은 폴더(비슷한 이름은 안 빠짐) ⑪ 색인을 지은 «뒤»에 정한 목록도 바로 지킴
  ⑫ 못 읽는 설정: 색인이 있든 없든 볼트 노트 0 + 한 줄 — 색인을 지은 뒤에 뺀 폴더가 거기 없을 수 있다(글이 끝까지 있고 목록이 없는 것이 보이는 깨진 파일은 전처럼)
  ⑬ 링크인 설정: 볼트 안 파일이면 링크는 두고 그 파일을 고침 · 볼트 밖이거나 없으면 안 고침
  대조: 설정도 색인도 없으면 같은 길에서 미끼가 «보인다» — 시험이 새는 것을 볼 수 있다는 증거.
네트워크 0 · 실제 Obsidian 0 · HOME·캐시는 임시 폴더에만.
"""
import base64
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
DEEP = os.path.join(ROOT, "scripts", "km_deep.py")
RULES = os.path.join(ROOT, "scripts", "km_rules_route.py")
TAGMAP = os.path.join(ROOT, "scripts", "km_tag_map.py")
BAIT = "bait-zq"
BODY = "뺀글속낱말"  # 뺀 폴더 노트의 본문에만 있는 낱말
NFD_DIR = unicodedata.normalize("NFD", "비밀")
EXCLUDES = ["90-정답", "Projects/private", "비밀"]


def write(path, text, mtime=None, encoding="utf-8"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding=encoding) as f:
        f.write(text)
    if mtime:
        os.utime(path, (mtime, mtime))


def rj(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def rb(path):
    with open(path, "rb") as f:
        return f.read()


def twice(vault):
    """search 칸을 두 번 적은 볼트 설정 — 앞 칸에 끔과 뺀 폴더가 있다."""
    write(os.path.join(vault, "km-config.json"), '{"search": {"graphrag": false, "excludeDirs": ["비밀"]}, "search": {"memoryBank": false}}')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ExcludeConfig(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="km-exclude-config-")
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
        self.cfg = os.path.join(self.v, "km-config.json")
        # 캐시 자리를 HOME·XDG_CACHE_HOME 으로 가름(KM_BODY_FTS_CACHE_DIR·KM_BODY_FTS_DB 안 씀 — 사용자 기기 꼴 그대로)
        self.envA = self._env("A")
        self.envB = self._env("B")

    def _env(self, tag):
        h = os.path.join(self.base, "home" + tag)
        os.makedirs(h, exist_ok=True)
        return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": h, "LANG": "en_US.UTF-8",
                "XDG_CACHE_HOME": os.path.join(self.base, "cache" + tag), "CLAUDE_PLUGIN_ROOT": ROOT}

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def run_py(self, args, env, stdin=None):
        return subprocess.run([sys.executable, "-I", "-B"] + args, env=env, input=stdin,
                              capture_output=True, text=True, timeout=120)

    def index(self, *args, env=None):
        r = self.run_py([INDEX] + list(args) + ["--vault", self.v], env or self.envA)
        return r

    def exclude_on_A(self):
        r = self.index("exclude", "add", *EXCLUDES)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.touch_after_index()

    def touch_after_index(self):
        later = time.time() + 30  # 색인 «뒤»에 고친 것으로 보이게(최근 변경 보충이 보는 노트)
        for b in self.baits:
            write(b, "사과나무 가지치기 정답 고침 사과나무 가지치기 [[사과]]\n", later)
        write(os.path.join(self.v, "10-노트", "새-사과.md"), "새 메모 사과나무 가지치기\n", later)

    def stage(self, env, extra=None):
        e = dict(env)
        e.update(extra or {})
        r = self.run_py([STAGE, "--vault-path", self.v, "--vault-mode", "same", "--keywords", "사과나무 가지치기",
                         "--query", "사과나무 가지치기 방법"], e)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def leaks(self, out):
        return [l for l in out.splitlines() if BAIT in l]

    # ── 대조: 설정도 색인도 없으면 같은 길에서 미끼가 보인다 ──
    def test_control_nothing_set_baits_show(self):
        self.touch_after_index()
        out = self.stage(self.envB)
        self.assertTrue(self.leaks(out), "대조 실패: 뺀 폴더가 없을 때도 미끼가 안 보임")
        off = self.stage(self.envB, {"KM_BODY_FTS": "off"})
        self.assertTrue(re.search(r"(?m)^\[cli\] .*%s" % BAIT, off), "대조 실패: 디스크 글자 검색에 미끼가 안 보임")

    # ── ① 색인 없음 · 다른 HOME·다른 캐시 ──
    def test_other_home_no_index_keeps_excluded_out(self):
        self.exclude_on_A()
        self.assertFalse(os.path.isdir(os.path.join(self.base, "cacheB")))
        out = self.stage(self.envB)
        self.assertEqual(self.leaks(out), [])
        self.assertIn("EXCLUDE_DIRS=90-정답/ · Projects/private/ · 비밀/", out)
        self.assertRegex(out, r"(?m)^\[(?:cli|fresh:local)\] 10-노트/(?:새-)?사과\.md$")  # 양성 대조
        self.assertRegex(out, r"(?m)^\[bl\] ")  # 1단 확장이 실제로 돌았다

    # ── ② 같은 꼴 + 색인 끈 디스크 글자 검색 ──
    def test_other_home_fts_off_keeps_excluded_out(self):
        self.exclude_on_A()
        out = self.stage(self.envB, {"KM_BODY_FTS": "off"})
        self.assertIn("FTS_STATE=off", out)
        self.assertRegex(out, r"(?m)^\[cli\] 10-노트/사과\.md$")
        self.assertEqual(self.leaks(out), [])

    # ── ③ 깊은 검색 이음 대본 ──
    def test_deep_script_drops_excluded(self):
        self.exclude_on_A()
        out = self.stage(self.envB, {"KM_LOCAL_RANK_JSON": "on"})
        b64 = re.search(r"(?m)^LOCAL_RANK_B64=(\S*)$", out).group(1)
        self.assertNotIn(BAIT, base64.b64decode(b64).decode("utf-8"))
        r = self.run_py([DEEP, "--question", "사과나무 가지치기", "--vault-path", self.v, "--vault-mode", "same",
                         "--local-rank-b64", b64, "--api", "", "--mode", "DEEP"], self.envB)
        self.assertEqual(r.returncode, 0, r.stderr)
        rank = json.loads(re.search(r"(?m)^DEEP_RANK_JSON=(.*)$", r.stdout).group(1))
        self.assertTrue(rank)
        self.assertFalse([p for p in rank if BAIT in p], rank)
        # 미끼가 섞인 순위(서버·옛 대본이 넘긴 꼴)를 직접 넣어도 뺀다
        mixed = ["90-정답/bait-zq90-answer.md", "10-노트/사과.md", "Projects/private/bait-zq77-private.md",
                 unicodedata.normalize("NFD", "비밀/bait-zq55-nfd.md")]
        r = self.run_py([DEEP, "--question", "q", "--vault-path", self.v, "--vault-mode", "same",
                         "--local-rank-json", json.dumps(mixed, ensure_ascii=False), "--api", "", "--mode", "DEEP"], self.envB)
        self.assertEqual(r.returncode, 0, r.stderr)
        rank = json.loads(re.search(r"(?m)^DEEP_RANK_JSON=(.*)$", r.stdout).group(1))
        self.assertEqual(rank, ["10-노트/사과.md"])

    # ── ④ 캐시를 지운 뒤 ──
    def test_cache_deleted_keeps_excluded_out(self):
        self.exclude_on_A()
        shutil.rmtree(os.path.join(self.base, "cacheA"))
        out = self.stage(self.envA)
        self.assertEqual(self.leaks(out), [])
        self.assertIn("EXCLUDE_DIRS=", out)

    # ── ⑤ 셸 블록 거르개 ──
    def test_drop_excluded_without_index(self):
        self.exclude_on_A()
        lines = ["10-노트/사과.md", "90-정답/x.md", "Projects/private/z.md", unicodedata.normalize("NFD", "비밀/w.md"),
                 os.path.join(self.v, "90-정답", "abs.md")]
        r = self.run_py([FTS, "drop-excluded", "--vault", self.v], self.envB, "\n".join(lines) + "\n")
        self.assertEqual(r.stdout.splitlines(), ["10-노트/사과.md"])

    # ── ⑥ 설정 ∪ 색인 · 깨진 설정 ──
    def test_union_and_broken_config(self):
        old = dict(os.environ)
        os.environ.clear()
        os.environ.update(self.envB)
        try:
            fts = load("km_fts5_ws_cfg_t", FTS)
            self.assertEqual(fts.exclude_dirs_for_vault(self.v), [])            # 둘 다 없음
            write(self.cfg, json.dumps({"search": {"excludeDirs": ["90-정답"]}}))
            self.assertEqual(fts.exclude_dirs_for_vault(self.v), ["90-정답"])   # 설정만
            r = self.run_py([FTS, "build", "--vault", self.v, "--exclude", "Projects/private"], self.envB)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(fts.exclude_dirs_for_vault(self.v), ["90-정답", "Projects/private"])  # 둘 다 → 합침
            os.unlink(self.cfg)
            self.assertEqual(fts.exclude_dirs_for_vault(self.v), ["Projects/private"])  # 색인만
            write(self.cfg, "{ 깨진")
            r = self.run_py([FTS, "drop-excluded", "--vault", self.v], self.envB, "90-정답/a.md\nProjects/private/b.md\n10-노트/c.md\n")
            self.assertEqual(r.stdout, "")  # 깨진 설정 = 모름 — 색인에 적힌 목록만으로는 그 뒤에 뺀 폴더를 놓친다
            self.assertEqual(len([l for l in r.stderr.splitlines() if l.startswith("KM_EXCLUDE_WARN=")]), 1, r.stderr)
            write(self.cfg, json.dumps({"search": {"excludeDirs": "90-정답"}}))
            self.assertEqual(fts.config_exclude_dirs(self.v)[0], [])
            self.assertTrue(fts.config_exclude_dirs(self.v)[1])
        finally:
            os.environ.clear()
            os.environ.update(old)

    # ── ⑦ exclude add·remove·clear 가 설정과 색인을 둘 다 고침 ──
    def test_index_command_writes_both(self):
        write(self.cfg, json.dumps({"storage": {"obsidian": {"vaultPath": "/x"}}, "search": {"graphrag": False}, "z": [1, 2]},
                                   ensure_ascii=False, indent=2))
        os.chmod(self.cfg, 0o600)
        self.exclude_on_A()
        data = rj(self.cfg)
        self.assertEqual(list(data), ["storage", "search", "z"])                 # 다른 키·차례 그대로
        self.assertEqual(data["search"], {"graphrag": False, "excludeDirs": EXCLUDES})
        self.assertEqual(data["storage"], {"obsidian": {"vaultPath": "/x"}})
        self.assertEqual(os.stat(self.cfg).st_mode & 0o777, 0o600)
        self.assertFalse([f for f in os.listdir(self.v) if f.endswith(".tmp")])
        lst = json.loads(self.index("exclude", "list", "--format", "json").stdout)
        self.assertEqual((lst["config_exclude_dirs"], lst["index_exclude_dirs"], lst["exclude_dirs"]), (EXCLUDES, EXCLUDES, EXCLUDES))
        r = self.index("exclude", "remove", "Projects/private")
        self.assertEqual(r.returncode, 0, r.stdout)
        want = ["90-정답", "비밀"]
        lst = json.loads(self.index("exclude", "list", "--format", "json").stdout)
        self.assertEqual((lst["config_exclude_dirs"], lst["index_exclude_dirs"]), (want, want))
        r = self.index("exclude", "clear")
        self.assertEqual(r.returncode, 0, r.stdout)
        lst = json.loads(self.index("exclude", "list", "--format", "json").stdout)
        self.assertEqual((lst["config_exclude_dirs"], lst["index_exclude_dirs"], lst["exclude_dirs"]), ([], [], []))
        self.assertEqual(rj(self.cfg)["z"], [1, 2])
        # 깨진 설정은 덮어쓰지 않고 rc 2 · 색인도 그대로
        write(self.cfg, "{ 깨진")
        before = rb(self.cfg)
        r = self.index("exclude", "add", "90-정답")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual(rb(self.cfg), before)
        lst = json.loads(self.index("exclude", "list", "--format", "json").stdout)
        self.assertEqual(lst["index_exclude_dirs"], [])

    # ── ⑧ 옛 색인에만 목록 → rebuild 때 설정으로 옮겨 적음 ──
    def test_search_written_twice(self):
        """search 칸을 두 번 적은 볼트 설정 — 앞 칸의 뺀 폴더도 빠지고, 폴더를 더 빼도 앞 칸의 끔이 남는다."""
        twice(self.v)
        r = self.index("exclude", "add", "90-정답")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        got = rj(self.cfg)["search"]
        self.assertEqual((got["graphrag"], got["memoryBank"], sorted(got["excludeDirs"])), (False, False, ["90-정답", "비밀"]))

    def test_old_index_only_list_moves_to_config(self):
        args = [FTS, "build", "--vault", self.v]
        for d in EXCLUDES:
            args += ["--exclude", d]
        r = self.run_py(args, self.envA)  # 옛 판이 만든 꼴: 목록이 색인에만
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.cfg))
        r = self.index("rebuild")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("옮겨 적음", r.stdout)
        self.assertEqual(rj(self.cfg), {"search": {"excludeDirs": EXCLUDES}})
        self.touch_after_index()
        self.assertEqual(self.leaks(self.stage(self.envB)), [])
        # 두 번째 rebuild 는 설정을 다시 쓰지 않음
        m = os.stat(self.cfg).st_mtime_ns
        self.assertNotIn("옮겨 적음", self.index("rebuild").stdout)
        self.assertEqual(os.stat(self.cfg).st_mtime_ns, m)

    # ── ⑨ NFD 로 적힌 설정 ──
    def test_nfd_config_entry(self):
        write(self.cfg, json.dumps({"search": {"excludeDirs": [NFD_DIR + "/", "./90-정답"]}}, ensure_ascii=False))
        self.touch_after_index()
        out = self.stage(self.envB)
        self.assertIn("EXCLUDE_DIRS=비밀/ · 90-정답/", out)
        self.assertFalse([l for l in self.leaks(out) if "zq55" in l or "zq90" in l or "zq91" in l], out)
        self.assertTrue([l for l in self.leaks(out) if "zq77" in l], "대조: 목록에 없는 Projects/private 는 보여야 함")
        for odd in ("../밖", 3):  # 뜻을 알 수 없는 줄이 하나라도 있으면 나머지 줄도 믿지 않는다
            write(self.cfg, json.dumps({"search": {"excludeDirs": ["90-정답", odd]}}, ensure_ascii=False))
            out = self.stage(self.envB)
            self.assertEqual([l for l in out.splitlines() if ".md" in l and l.startswith("[")], [], odd)
            self.assertIn("EXCLUDE_DIRS=알 수 없음", out)
            self.assertNotIn("../밖", out)

    # ── ⑩ 대소문자·한글 꼴이 다르게 적은 폴더 ──
    def test_same_folder_whatever_the_case_or_form(self):
        write(os.path.join(self.v, "Projects", "private2", "이웃.md"), "사과나무 가지치기 이웃 폴더\n")
        r = self.index("exclude", "add", "PROJECTS/Private", NFD_DIR, unicodedata.normalize("NFD", "90-정답"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("그런 폴더 없음", r.stdout)
        self.touch_after_index()
        for env in (self.envA, self.envB):  # 색인으로 · 색인 없이
            for extra in ({}, {"KM_BODY_FTS": "off"}):
                out = self.stage(env, extra)
                self.assertEqual(self.leaks(out), [])
                self.assertIn("Projects/private2/이웃.md", out)  # 이름이 비슷한 다른 폴더는 그대로
        for other in ("projects/private", "Projects/PRIVATE/"):  # 같은 폴더를 다르게 적어 다시 넣어도 하나
            self.assertEqual(self.index("exclude", "add", other).returncode, 0)
        self.assertEqual(rj(self.cfg)["search"]["excludeDirs"], ["PROJECTS/Private", "비밀", "90-정답"])
        r = self.index("exclude", "remove", "projects/private", "비밀")
        self.assertEqual((r.returncode, "원래 빼 두지 않았던" in r.stdout), (0, False), r.stdout)
        self.assertEqual(rj(self.cfg)["search"]["excludeDirs"], ["90-정답"])
        r = self.run_py([FTS, "drop-excluded", "--vault", self.v], self.envB, "90-정답/a.md\nProjects/private/b.md\n")
        self.assertEqual(r.stdout, "Projects/private/b.md\n")  # 뺀 목록에서 지운 폴더는 다시 나온다

    # ── ⑪ 색인을 지은 «뒤»에 정한 목록 ──
    def test_list_set_after_the_index_was_built(self):
        for i in range(12):  # 순위 앞자리를 뺄 폴더가 다 차지하는 볼트
            write(os.path.join(self.v, "90-정답", "bait-zq-%02d.md" % i), "# 사과나무 가지치기\n" + ("사과나무 가지치기 %s " % BODY) * 9 + "\n")
        self.assertEqual(self.index("rebuild").returncode, 0)
        fts = lambda out: [l for l in out.splitlines() if l.startswith(("[fts] ", "[fts-snip] "))]
        rank = lambda out: base64.b64decode(re.search(r"(?m)^LOCAL_RANK_B64=(\S*)$", out).group(1)).decode("utf-8")
        on = {"KM_LOCAL_RANK_JSON": "on", "KM_BODY_FTS_SNIPPET": "on"}
        # 봐주는 것은 하나뿐: 보이는 노트(사과.md)의 발췌에 실린, 그 노트가 적어 둔 링크 글자. 뺀 노트의 경로 · 본문 · 발췌는 어디에 나오든 샌 것
        own = lambda l: l.replace("[[bait-zq90-answer]]", "", 1) if l.startswith("[fts-snip] 10-노트/사과.md | ") else l
        shown = lambda out: [l for l in map(own, out.splitlines()) if BAIT in l or BODY in l]
        out = self.stage(self.envA, on)
        self.assertTrue([l for l in shown(out) if l.startswith("[fts] ") and BAIT in l], "대조 실패: 목록을 정하기 전에도 미끼의 경로가 안 보임")
        self.assertTrue([l for l in shown(out) if l.startswith("[fts-snip] ") and BODY in l], "대조 실패: 목록을 정하기 전에도 미끼의 본문이 안 보임")
        self.assertIn(BAIT, rank(out))
        write(self.cfg, json.dumps({"search": {"excludeDirs": ["90-정답", "projects/Private", "비밀"]}}, ensure_ascii=False))
        out = self.stage(self.envA, on)
        self.assertEqual(shown(out), [])
        self.assertNotIn(BAIT, rank(out))
        for name in ("10-노트/사과.md", "Projects/공개/계획.md"):  # 밀려나 있던 노트가 빈 자리를 채운다
            self.assertTrue([l for l in fts(out) if name in l], out)
        q = [FTS, "query", "--vault", self.v, "--q", "사과나무 가지치기", "--top-k", "3"]
        hits = [h[0] for h in json.loads(self.run_py(q, self.envA).stdout)["hits"]]
        self.assertTrue(hits and not [h for h in hits if BAIT in h], hits)

    # ── ⑫ 못 읽는 설정 ──
    def unreadable(self):
        """설정 파일이 있는데 거기 적힌 목록을 쓰지 못하는 꼴들 → (이름, 만들기)"""
        text = json.dumps({"search": {"excludeDirs": EXCLUDES}}, ensure_ascii=False)
        yield "쉼표가 남음", lambda: write(self.cfg, text[:-2] + ",}}")
        yield "UTF-16", lambda: write(self.cfg, text, encoding="utf-16")
        yield "목록이 아님", lambda: write(self.cfg, json.dumps({"search": {"excludeDirs": "90-정답"}}))
        yield "가리키는 파일이 없는 링크", lambda: os.symlink(os.path.join(self.base, "없음", "km-config.json"), self.cfg)
        yield "폴더", lambda: os.mkdir(self.cfg)
        if hasattr(os, "geteuid") and os.geteuid():
            yield "열 수 없음", lambda: (write(self.cfg, text), os.chmod(self.cfg, 0))

    def drop_cfg(self):
        if os.path.isdir(self.cfg) and not os.path.islink(self.cfg):
            os.rmdir(self.cfg)
        elif os.path.lexists(self.cfg):
            os.unlink(self.cfg)

    def test_config_that_does_not_parse(self):
        self.closed_when_unreadable("쉼표가 남음", "UTF-16", "목록이 아님")

    def test_config_that_cannot_be_opened(self):
        self.closed_when_unreadable("가리키는 파일이 없는 링크", "폴더", "열 수 없음")

    def closed_when_unreadable(self, *names):
        paths = lambda out: [l for l in out.splitlines() if ".md" in l and l.startswith("[")]
        warns = lambda r: [l for l in r.stderr.splitlines() if l.startswith("KM_EXCLUDE_WARN=")]
        self.exclude_on_A()
        for name, make in self.unreadable():
            if name not in names:
                continue
            with self.subTest(name):
                self.drop_cfg()
                make()
                before = os.lstat(self.cfg)
                for env, extra in ((self.envA, {}), (self.envB, {}), (self.envB, {"KM_BODY_FTS": "off"})):  # 색인이 있든(A) 없든(B) 볼트의 노트를 하나도 내지 않고 까닭을 말한다
                    out = self.stage(env, dict(extra, KM_LOCAL_RANK_JSON="on"))
                    self.assertEqual(paths(out), [])
                    self.assertEqual(out.count("EXCLUDE_DIRS=알 수 없음"), 1, out)
                    self.assertNotIn(".md", re.search(r"(?m)^LOCAL_RANK_JSON=(.*)$", out).group(1))
                r = self.run_py([FTS, "drop-excluded", "--vault", self.v], self.envB, "10-노트/사과.md\n90-정답/a.md\n")
                self.assertEqual((r.stdout, len(warns(r))), ("", 1), r.stderr)
                self.assertIn("그때까지 이 볼트의 노트를 보여 주지 않음", warns(r)[0])
                lst = json.loads(self.index("exclude", "list", "--format", "json", env=self.envB).stdout)
                self.assertEqual((lst["exclude_dirs"], lst["unknown"], bool(lst["config_warning"])), ([], True, True))
                self.assertIn("알 수 없음", self.index("exclude", "list", env=self.envB).stdout)
                for cmd in (("rebuild",), ("exclude", "add", "10-노트"), ("exclude", "remove", "90-정답"), ("exclude", "clear")):
                    self.assertEqual(self.index(*cmd, env=self.envB).returncode, 2, cmd)
                self.assertFalse(os.path.exists(os.path.join(self.base, "cacheB")))  # 다 넣은 색인을 짓지 않았다
                r = self.run_py([TAGMAP, "build", "--vault-path", self.v, "--out", os.path.join(self.base, "TAG-Map.md")], self.envB)
                self.assertEqual((r.returncode != 0, os.path.exists(os.path.join(self.base, "TAG-Map.md"))), (True, False), r.stdout)
                r = self.run_py(["-c", "import importlib.util as u, sys; s = u.spec_from_file_location('r', sys.argv[1]); m = u.module_from_spec(s); s.loader.exec_module(m); "
                                 "print(m.vault_index(sys.argv[2]) == (False, m.NO_LIST, []))", RULES, self.v], self.envB)
                self.assertEqual(r.stdout, "True\n", r.stdout + r.stderr)
                after = os.lstat(self.cfg)
                self.assertEqual((after.st_ino, after.st_mode, after.st_size), (before.st_ino, before.st_mode, before.st_size))
        self.drop_cfg()

    def test_broken_config_that_names_no_folder_is_as_before(self):
        self.touch_after_index()
        write(self.cfg, '{"storage": {"obsidian": {}},}')  # 글이 끝까지 있고, 뺄 폴더 칸이 없는 것이 보인다
        out = self.stage(self.envB)
        self.assertNotIn("EXCLUDE_DIRS=", out)
        self.assertTrue(self.leaks(out) and "10-노트/사과.md" in out)
        self.assertEqual(self.index("rebuild", env=self.envB).returncode, 0)
        for cut in ('{"storage": {"obsidian": ', "", "  \n"):  # 중간에 잘린 파일 · 빈 파일 — 뺄 폴더 칸이 잘려 나갔을 수 있다
            write(self.cfg, cut)
            out = self.stage(self.envB)
            self.assertIn("EXCLUDE_DIRS=알 수 없음", out, repr(cut))
            self.assertEqual([l for l in out.splitlines() if ".md" in l and l.startswith("[")], [], repr(cut))

    # ── ⑬ 링크인 설정 ──
    def test_config_that_is_a_link(self):
        other = {"storage": {"primary": "obsidian"}, "search": {"graphrag": False}, "z": 7}
        real = os.path.join(self.v, "_meta", "내-설정.json")
        write(real, json.dumps(other))
        os.symlink(os.path.join("_meta", "내-설정.json"), self.cfg)
        self.exclude_on_A()
        self.assertTrue(os.path.islink(self.cfg))
        self.assertEqual(rj(real), dict(other, search={"graphrag": False, "excludeDirs": EXCLUDES}))
        self.assertEqual(self.leaks(self.stage(self.envB)), [])
        outside = os.path.join(self.base, "dotfiles", "km-config.json")  # 볼트 밖 파일은 읽기만 한다
        write(outside, json.dumps(other))
        self.drop_cfg()
        os.symlink(outside, self.cfg)
        before = rb(outside)
        r = self.index("exclude", "add", "10-노트")
        self.assertEqual((r.returncode, os.path.islink(self.cfg), rb(outside)), (2, True, before), r.stdout)
        self.assertIn(os.path.realpath(outside), r.stdout)
        self.assertEqual(sorted(os.listdir(os.path.dirname(outside))), ["km-config.json"])
        write(outside, json.dumps({"search": {"excludeDirs": EXCLUDES}}, ensure_ascii=False))
        self.assertEqual(self.leaks(self.stage(self.envB)), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
