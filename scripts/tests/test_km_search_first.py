#!/usr/bin/env python3
"""«Search first» (scripts/km_route_detect.py) — nothing until turned on, one note when on, quiet again when off.

The real hook command from hooks/hooks.json runs in an empty HOME and a made-up vault. No model, no network.
Usage: python3 -I -B scripts/tests/test_km_search_first.py
"""
import json
import os
import re
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as _f:
    HOOK = json.load(_f)["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
ASK = "지난번에 정한 워크숍 참가비 얼마였지?"


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="km-first-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.work, self.home = os.path.join(self.tmp, "내 일"), os.path.join(self.tmp, "home")
        os.makedirs(self.work)
        os.makedirs(self.home)
        self.path = os.path.join(self.work, "km-config.json")

    def config(self, **routing):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"storage": {"obsidian": {"vaultPath": self.work}}, "routing": routing}, f, ensure_ascii=False)

    def run_in(self, cmd, cwd=None, given=None, **env):
        env = {"PATH": os.environ["PATH"], "HOME": self.home, "CLAUDE_PLUGIN_ROOT": ROOT, "PYTHONDONTWRITEBYTECODE": "1", **env}
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd or self.work, env=env, encoding="utf-8", start_new_session=True) as p:
            try:
                out, err = p.communicate(given, timeout=30)
            except BaseException:
                os.killpg(p.pid, signal.SIGKILL)      # the Python under the shell too: it would go on alone at full speed
                raise
        return subprocess.CompletedProcess(cmd, p.returncode, out, err)

    def hook(self, prompt, cwd=None, **env):
        p = self.run_in(["sh", "-c", HOOK], cwd, json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": prompt}, ensure_ascii=False), **env)
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        return json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"] if p.stdout.strip() else ""

    def switch(self, want, cwd=None):
        p = self.run_in([sys.executable, "-I", "-B", os.path.join(ROOT, "scripts", "km_config.py"), "search-first", want], cwd)
        self.assertEqual(p.stderr, "")
        return p.returncode, p.stdout

    def test_on_and_off_with_one_line(self):
        with open(os.path.join(ROOT, "km-config.example.json"), encoding="utf-8") as f:
            self.assertIs(json.load(f)["routing"]["searchFirst"], False)
        self.config(auto=True)
        self.assertEqual(self.hook(ASK), "")
        self.assertEqual(self.switch("status"), (0, "SEARCH_FIRST=off %s\n" % self.path))
        self.assertEqual(self.switch("on"), (0, "SEARCH_FIRST=on %s\n" % self.path))
        self.assertIn("<km-search-first>", self.hook(ASK))
        self.assertIn("<km-search-first>", self.hook("Why did we move the club meeting to Sunday?"))
        self.assertIn("<km-search-first>", self.hook("참가비 얼마?"))
        self.assertEqual(self.switch("off"), (0, "SEARCH_FIRST=off %s\n" % self.path))
        self.assertEqual(self.hook(ASK), "")
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"storage": {"obsidian": {"vaultPath": self.work}}, "routing": {"auto": True, "searchFirst": False}})

    def test_off_is_off_however_the_file_is_written(self):
        on, off = '"routing": {"searchFirst": true}', '"routing": {"searchFirst": false}'
        for text in ("{%s, %s}" % (on, off), "{%s, %s}" % (off, on), '{"routing": {"searchFirst": true, "searchFirst": false}}',
                     '{"routing": {"searchFirst": false, "searchFirst": true}}', '{"searchFirst": true, "routing": {}}', "{%s," % on, "[%s]" % on):
            with self.subTest(text=text):
                with open(self.path, "w") as f:
                    f.write(text)
                self.switch("off")
                self.assertEqual(self.hook(ASK), "")
                if self.switch("on")[0] == 0:      # a file that can be read is turned on again
                    self.assertIn("<km-search-first>", self.hook(ASK))

    def test_a_long_paste_ends_soon(self):
        """The real hook command on up to a million characters: under one second of CPU, on or off; a request at the start or the end is still seen."""
        ask, shapes = "이 글 볼트에 저장해 줘", {"산문": "회의에서 정한 내용을 정리하면 참가비는 만 원이고 장소는 강당입니다. ", "prose": "The meeting notes say the fee is ten dollars and the place is the main hall. ", "줄": "저장\n정리\n",
            "code": "const value = items.map((x) => x.id); // note\n", "블록": "```\nnote\n```\n", "표": "| 2026-12-27 | 12,000 | 저장 |\n", "숫자": "7", "점": "1.1,", "빈칸": " ", "꺾쇠": "<", "여는 태그": "<channel ", "«": "«", "“": "“", "「": "「", '"': '"', "`": "`", "```": "``` "}
        for auto in ({"auto": True}, {"auto": True, "searchFirst": True}):
            self.config(**auto)
            for name, bit in shapes.items():
                for size in (20000, 1000000):
                    text = "노트 " + (bit * (size // len(bit) + 1))[:size]
                    begun = resource.getrusage(resource.RUSAGE_CHILDREN)
                    said = self.hook(text)
                    ended = resource.getrusage(resource.RUSAGE_CHILDREN)
                    with self.subTest(name, size=size, **auto):
                        self.assertLess(ended.ru_utime + ended.ru_stime - begun.ru_utime - begun.ru_stime, 1)
                        self.assertNotIn("km-route-suggestion", said)
            for text in ("%s\n\n%s", "%s %s"):
                for body in (shapes["산문"] * 500, shapes["code"] * 500):
                    self.assertIn("/km:knowledge-manager", self.hook(text % (ask, body)))
                    self.assertIn("/km:knowledge-manager", self.hook(text % (body, ask)))

    def test_commands_in_the_note_exist(self):
        self.config(searchFirst=True)
        names = re.findall(r"/km:([a-z-]+)", self.hook(ASK))
        self.assertEqual(sorted(names), ["knowledge-manager", "search", "search-q", "search-w"])
        for n in names:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "commands", n + ".md")), n)

    def test_quiet(self):
        self.config(searchFirst=True)
        bot = '<channel source="slack" user="U1" sender_is_bot="true">\n%s\n</channel>' % ASK
        for text in ("네", "계속해 줘", "/clear", "! ls -al", "# 기억할 것", "<task-notification>끝</task-notification>", bot):
            with self.subTest(text=text):
                self.assertNotIn("km-search-first", self.hook(text))

    def test_never_two_notes(self):
        self.config(searchFirst=True)
        said = self.hook("볼트에서 지난번 워크숍 참가비 찾아줘")
        self.assertIn("km-route-suggestion", said)
        self.assertNotIn("km-search-first", said)
        self.config(searchFirst=True, auto=False)     # the older suggestions are off: the note still comes
        self.assertIn("km-search-first", self.hook("볼트에서 지난번 워크숍 참가비 찾아줘"))

    def test_which_settings_file(self):
        self.config(searchFirst=True)
        below = os.path.join(self.work, "회의", "2026")
        os.makedirs(below)
        self.assertNotIn("KM settings", self.hook(ASK))
        self.assertIn(self.path, self.hook(ASK, below))                       # a folder inside: says where the settings are
        self.assertEqual(self.switch("status", below), (0, "SEARCH_FIRST=on %s\n" % self.path))
        self.assertEqual(self.hook(ASK, self.home), "")                       # another folder
        self.assertIn(self.path, self.hook(ASK, self.home, KM_CONFIG=self.path))
        with open(os.path.join(below, "km-config.json"), "w") as f:           # the nearest file counts
            f.write('{"routing": {"searchFirst": false}}')
        self.assertEqual(self.hook(ASK, below), "")

    def test_no_settings_or_broken_settings(self):
        self.assertEqual(self.hook(ASK), "")
        code, said = self.switch("on")
        self.assertEqual((code, said.split()[0], os.path.exists(self.path)), (2, "CONFIG=failed", False))
        with open(self.path, "w") as f:
            f.write('{"routing": {"searchFirst": false},')
        self.assertEqual(self.hook(ASK), "")
        code, said = self.switch("on")
        self.assertEqual((code, said.split()[0]), (2, "CONFIG=failed"))
        with open(self.path) as f:
            self.assertEqual(f.read(), '{"routing": {"searchFirst": false},')


if __name__ == "__main__":
    unittest.main()
