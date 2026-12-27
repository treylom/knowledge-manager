#!/usr/bin/env python3
"""test_km_first_fetch.py — 문서 변환 도구(kordoc)를 처음 받는 컴퓨터에서만 한 줄 알리고, 받아 둔 컴퓨터에서는 전과 같은지.

진짜 npm · npx 를 부르지 않는다(가짜 둘을 PATH 에 둔다). 인터넷에 나가지 않는다. 볼트와 HOME 은 지어낸 것."""
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(ROOT, "scripts")
LOOK, PLAN = os.path.join(SCRIPTS, "km_first_fetch.py"), os.path.join(SCRIPTS, "km_bulk_plan.py")
PY = os.path.dirname(sys.executable)


def text(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def put(path, body="", run=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(body)
    if run:
        os.chmod(path, 0o755)
    return path


@unittest.skipUnless(os.name == "posix", "셸로 도는 칸")
class FirstFetch(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory(prefix="km first ")
        self.addCleanup(self.box.cleanup)
        d = self.d = os.path.realpath(self.box.name)
        self.log = d + "/log.txt"
        put(d + "/bin/npm", '#!/bin/sh\necho "npm $*" >> "%s"\ncat "%s/npm-says" 2>/dev/null || echo undefined\n' % (self.log, d), True)
        put(d + "/bin/npx", '#!/bin/sh\necho "npx $*" >> "%s"\n' % self.log, True)
        self.save = d + "/save"
        os.makedirs(self.save)
        os.makedirs(d + "/home")
        self.env = {"HOME": d + "/home", "PATH": d + "/bin:" + PY + ":/usr/bin:/bin", "LANG": "en_US.UTF-8"}

    def calls(self):
        try:
            with open(self.log, encoding="utf-8") as f:
                return f.read().splitlines()
        except OSError:
            return []

    def have(self, cache):
        put(cache + "/_npx/0a1b/node_modules/kordoc/package.json", "{}")

    def look(self, **env):
        r = subprocess.run([sys.executable, "-I", "-B", LOOK, self.save], env={**self.env, **env}, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.stderr, "")
        return r.returncode, r.stdout

    def test_a_already_here(self):
        self.have(self.d + "/home/.npm")
        self.assertEqual(self.look(), (0, ""))
        self.assertEqual(self.calls(), [], "받아 둔 컴퓨터에서 npm 까지 부르면 저장이 느려진다")

    def test_b_other_cache_places(self):
        self.have(self.d + "/다른 곳")
        self.assertEqual(self.look(npm_config_cache=self.d + "/다른 곳"), (0, ""))
        self.assertEqual(self.look(NPM_CONFIG_CACHE=self.d + "/다른 곳"), (0, ""))
        self.assertEqual(self.calls(), [])
        put(self.d + "/npm-says", self.d + "/다른 곳\n")
        self.assertEqual(self.look(), (0, ""))
        self.assertEqual(self.calls(), ["npm config get cache"])

    def test_c_first_time_says_it_once(self):
        rc, out = self.look()
        self.assertEqual((rc, out.count("\n")), (1, 1))
        for word in ("처음", "kordoc", "몇 분"):
            self.assertIn(word, out)
        self.assertEqual(self.look(), (0, ""), "두 번째에는 받으러 가야 한다")
        os.makedirs(self.d + "/home/.npm/_npx/0a1b/node_modules/kordoc")           # 받다가 끊긴 자리
        self.save = self.d + "/save-2"
        os.makedirs(self.save)
        self.assertEqual(self.look()[0], 1)

    def test_d_no_node(self):
        os.unlink(self.d + "/bin/npx")
        for tool in ("npx", "npm"):                                                # 이 컴퓨터의 진짜 것이 보이면 이 칸은 못 잰다
            for place in self.env["PATH"].split(":")[1:]:
                if os.path.exists(place + "/" + tool):
                    self.env["PATH"] = self.d + "/bin:/usr/bin:/bin"
        if any(os.path.exists(p + "/npx") for p in ("/usr/bin", "/bin")):
            self.skipTest("이 컴퓨터는 /usr/bin 에 npx 가 있음")
        self.assertEqual(self.look(), (0, ""), "Node 가 없으면 받는다는 말을 하지 않는다 — 다음 줄의 오류가 까닭을 말한다")

    def line(self, rel):
        got = re.findall(r"^(cp -- .*input\.pdf.*)$", text(rel), re.M)
        self.assertEqual(len(got), 1, rel)
        return got[0].replace("<KM_SAVE>", self.save).replace("<KM_DIR>", SCRIPTS)

    def test_e_the_line_in_the_command(self):
        put(self.save + "/file.txt", put(self.d + "/받은 글.pdf", "%PDF") + "\n")
        want = "npx -y kordoc@latest %s/input.pdf -d %s/doc --no-header-footer" % (self.save, self.save)
        for rel in ("commands/knowledge-manager.md", "agents/knowledge-manager.md"):
            for shell in ("/bin/bash", "/bin/zsh"):
                if not os.path.exists(shell):
                    continue
                with self.subTest(text=rel, shell=shell):
                    go = lambda: subprocess.run([shell, "-c", self.line(rel)], env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=60)
                    for p in (self.log, self.save + "/kordoc-first"):
                        if os.path.exists(p):
                            os.unlink(p)
                    r = go()                                                      # 처음: 받지 않고 한 줄 · 실패로 찍히지 않음
                    self.assertEqual((r.returncode, r.stderr), (0, ""))
                    self.assertIn("처음", r.stdout)
                    self.assertNotIn(want, self.calls())
                    r = go()                                                      # 같은 줄을 한 번 더: 받으며 바꾼다
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
                    self.assertEqual(self.calls().count(want), 1)
        self.have(self.d + "/home/.npm")                                           # 받아 둔 컴퓨터: 한 번에 · 찍는 글 없음 · 부르는 것도 전과 같음
        os.unlink(self.save + "/kordoc-first")
        os.unlink(self.log)
        r = subprocess.run(["/bin/bash", "-c", self.line("commands/knowledge-manager.md")], env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual((r.returncode, r.stdout, r.stderr, self.calls()), (0, "", "", [want]))

    def test_e2_every_pdf_line_keeps_page_edges(self):
        """kordoc 은 그냥 부르면 쪽 맨 위와 맨 아래의 본문 줄까지 머리글로 보고 지우는 때가 있다"""
        root, seen = os.path.dirname(SCRIPTS), 0
        for top in ("commands", "agents", "skills", ".agent/skills"):
            for here, _, names in os.walk(os.path.join(root, *top.split("/"))):
                for name in (n for n in names if n.endswith(".md")):
                    rel = os.path.relpath(os.path.join(here, name), root).replace(os.sep, "/")
                    for call in re.findall(r'kordoc@\S+ "(?:<KM_SAVE>/input[^"]*\.pdf|<원본>)"[^`;→\n]*', text(rel)):
                        seen += 1
                        self.assertIn(" --no-header-footer", call, rel)
        self.assertEqual(seen, 12)

    def plan(self, *more):
        r = subprocess.run([sys.executable, "-I", "-B", PLAN, self.d + "/원본", *more], env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return r.stdout

    def test_f_bulk_plan(self):
        put(self.d + "/원본/글.md", "# 글\n")
        self.assertNotIn("처음", self.plan())                                      # PDF 가 없으면 말하지 않음
        put(self.d + "/원본/문서.pdf", "%PDF")
        first = self.plan()
        self.assertEqual(len([x for x in first.splitlines() if "처음" in x]), 1)
        self.assertNotIn("처음", self.plan("--json"))
        self.have(self.d + "/home/.npm")
        self.assertEqual(self.plan(), "".join(x for x in first.splitlines(True) if "처음" not in x))

    def test_g_time_limit_is_written_where_it_runs(self):
        for rel in ("commands/knowledge-manager.md", "commands/bulk.md", "agents/knowledge-manager.md", "agents/bulk-worker.md", "skills/km-content-extraction.md", ".agent/skills/km-content-extraction/SKILL.md"):
            with self.subTest(text=rel):
                self.assertIn("10분" if rel.startswith(".agent") else "600000", text(rel), "2분이 넘는 변환이 중간에 끊긴다")


if __name__ == "__main__":
    unittest.main()
