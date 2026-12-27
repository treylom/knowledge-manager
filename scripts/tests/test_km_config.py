#!/usr/bin/env python3
"""test_km_config.py — km-config.json 을 읽고 쓰는 한 곳(scripts/km_config.py)과, 그것으로 쓰는 명령들 · 설정을 화면에 내는 블록(명령 글 넷).

셋업 시험은 두 셋업 글(/km:setup · Codex km-setup)의 블록을 글자 그대로 꺼내 bash 와 zsh 로 친다(`< >` 자리만 답으로 바꿈).
임시 폴더와 빈 HOME 만 쓴다 · 모델 0 · 서버 0 · 토큰 자리는 자리표시 글자.
실행: python3 -I -B scripts/tests/test_km_config.py
"""
import contextlib
import copy
import importlib.util
import io
import itertools
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SCRIPT = os.path.join(REPO, "scripts", "km_config.py")
SETUP, CODEX = "commands/knowledge-manager-setup.md", ".agent/skills/km-setup/SKILL.md"
SHOWS = ("commands/search.md", ".agent/skills/km-search/SKILL.md", "skills/km-storage-abstraction.md", ".agent/skills/km-storage-abstraction/SKILL.md")   # 설정을 화면에 내는 글
SHELLS = ["/bin/bash"] + ([shutil.which("zsh")] if shutil.which("zsh") else [])
TOKEN = "PLACEHOLDER-NOT-A-TOKEN"

spec = importlib.util.spec_from_file_location("km_config", SCRIPT)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def raw(path):
    with open(path, "rb") as f:
        return f.read()


def save(path, data, mode=0o644):
    """data = 바이트 · 글 · 설정(dict). 앞서 있던 것이 무엇이든 새로 둔다."""
    if os.path.lexists(path):
        os.unlink(path)
    data = json.dumps(data, ensure_ascii=False) if isinstance(data, (dict, list)) else data
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
    os.chmod(path, mode)


def mode(path):
    return os.stat(path).st_mode & 0o777


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="km-config-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.work, self.vault, self.home = (os.path.join(self.tmp, d) for d in ("작업", "내 볼트 (Kim's)", "home"))
        for d in (self.work, self.vault, self.home):
            os.makedirs(d)
        self.path = os.path.join(self.work, "km-config.json")
        self.addCleanup(os.umask, os.umask(0o022))

    def files(self, folder=None):
        return sorted(f for f in os.listdir(folder or self.work) if f != ".km-kept")      # 바꾸고 나온 앞 파일의 자리(km_swap)

    def run_(self, args, **env):
        return subprocess.run(args, cwd=self.work, env={"PATH": os.environ["PATH"], "HOME": self.home, "KM_WINDOWS_USERS": os.path.join(self.tmp, "없는 폴더"), **env}, capture_output=True, encoding="utf-8", timeout=120)


# ---------------------------------------------------------------- 쓰기
class Write(Case):
    def write(self, cfg, path=None):
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            C.write_config(path or self.path, cfg)
        return said.getvalue()

    def test_permissions(self):
        # 원래 권한 그대로 · 새 파일은 0600 · 토큰이 든 파일만 좁히고 그렇다고 말한다(값은 안 찍음)
        for before, token, after, told in ((0o600, "", 0o600, False), (0o640, "", 0o640, False), (0o644, "", 0o644, False), (None, "", 0o600, False),
                                           (0o600, TOKEN, 0o600, False), (0o640, TOKEN, 0o600, True), (0o644, TOKEN, 0o600, True), (None, TOKEN, 0o600, False)):
            with self.subTest(before=before and oct(before), token=bool(token)):
                cfg = {"storage": {"notion": {"enabled": True, "token": token}}}
                if os.path.lexists(self.path):
                    os.unlink(self.path)
                if before is not None:
                    save(self.path, {}, before)
                while_writing = []
                sync = os.fsync
                with mock.patch.object(C.os, "fsync", lambda fd: (while_writing.append(os.fstat(fd).st_mode & 0o777), sync(fd))):
                    said = self.write(cfg)
                self.assertEqual((mode(self.path), set(while_writing)), (after, {0o600}))
                self.assertEqual("Notion 토큰" in said, told, said)
                self.assertNotIn(TOKEN, said)
                self.assertEqual(json.loads(read(self.path)), cfg)
                self.assertEqual(self.files(), ["km-config.json"])

    def test_group(self):
        save(self.path, {}, 0o640)
        mine = os.stat(self.path).st_gid
        for gid in (g for g in os.getgroups() if g != mine):
            with contextlib.suppress(OSError):
                os.chown(self.path, -1, gid)
                break
        gid = os.stat(self.path).st_gid
        self.write({"a": 1})
        self.assertEqual((os.stat(self.path).st_gid, mode(self.path)), (gid, 0o640))
        with mock.patch.object(C.os, "chown", side_effect=PermissionError):   # 원래 그룹으로 못 두면 다른 그룹에 열지 않는다
            self.write({"a": 2})
        self.assertEqual(mode(self.path), 0o600)

    def test_somebody_changes_it_between_reading_and_writing(self):
        """읽은 뒤 적기 전에 다른 창이 고치거나 새로 만들면 그것을 읽어 다시 한다 — 둘 다 남는다. 끝없이 바뀌면 덮지 않고 까닭을 말한다."""
        for before, command, often in itertools.product(({"a": 1}, None), ("setup", "endpoint"), (False, True)):
            if before is None and command == "endpoint":
                continue   # 설정이 없으면 만들지 않는다
            with self.subTest(before=before, command=command, often=often):
                if os.path.lexists(self.path):
                    os.unlink(self.path)
                if before is not None:
                    save(self.path, {"storage": {"obsidian": {"vaultPath": self.vault}}})
                sync, said, times = os.fsync, io.TextIOWrapper(io.BytesIO(), encoding="utf-8"), []

                def late(fd):   # 임시 파일을 다 쓴 때 — 바꿔치기 바로 앞
                    if often or not times:
                        times.append(1)
                        save(self.path, {"storage": {"obsidian": {"vaultPath": self.vault}}, "search": {"graphrag": False}, "다른 창": len(times)})
                    sync(fd)
                args = ["setup", "--config", self.path, "--vault", self.vault, "--obsidian", "off"] if command == "setup" else ["endpoint", "--config", self.path, "--vault", self.vault, "--api", "http://127.0.0.1:18401"]
                with mock.patch.object(C.os, "fsync", late), mock.patch.dict(os.environ, {"HOME": self.home, "GRAPHRAG_API_URL": ""}), contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                    rc = C.main(args)
                said.flush()
                said = said.buffer.getvalue().decode("utf-8")
                now = json.loads(read(self.path))
                ours = "primary" in now["storage"] if command == "setup" else C.at(now, "linking", "semantic_adapter", "endpoint") == "http://127.0.0.1:18401"
                self.assertEqual((now["search"]["graphrag"], now["다른 창"], ours, "다른 창에서 바뀌어" in said), (False, len(times), not often, often), said)
                self.assertEqual(rc, 2 if command == "setup" and often else 0)
                self.assertEqual([f for f in self.files() if f.endswith(".tmp")], [])

    def test_search_written_twice_keeps_the_off(self):
        """search 칸을 두 번 적은 파일 — 셋업이나 서버 주소 적기가 앞 칸의 끔을 지우지 않는다."""
        text = '{"storage": {"obsidian": {"vaultPath": %s}}, "search": {"graphrag": false, "excludeDirs": ["비밀"]}, "search": {"memoryBank": false}}' % json.dumps(self.vault)
        for args in (["setup", "--vault", self.vault, "--obsidian", "off"], ["endpoint", "--vault", self.vault, "--api", "http://127.0.0.1:18401"]):
            save(self.path, text)
            p = self.run_([sys.executable, "-I", "-B", SCRIPT, *args, "--config", self.path])
            with self.subTest(args[0]):
                self.assertEqual(json.loads(read(self.path))["search"], {"graphrag": False, "excludeDirs": ["비밀"], "memoryBank": False}, p.stdout + p.stderr)
                self.assertNotEqual(read(self.path), text)

    def test_stopped_halfway(self):
        save(self.path, {"old": "그대로"}, 0o600)
        before = raw(self.path)
        sw = C.km_swap
        for where, name, error, disk in ((C.os, "fsync", OSError(28, "No space left on device"), True), (sw, "exchange", PermissionError(1, "x"), True), (sw, "exchange", KeyboardInterrupt(), True),
                                         (C.os, "fsync", OSError(28, "No space left on device"), False), (sw, "place", PermissionError(1, "x"), False), (sw, "place", KeyboardInterrupt(), False)):
            with self.subTest(name=name, error=type(error).__name__, disk=disk), contextlib.nullcontext() if disk else mock.patch.object(sw, "_call", lambda *a: None), mock.patch.object(where, name, side_effect=error):
                with self.assertRaises(sw.NotPlaced if name == "place" and isinstance(error, OSError) else type(error)):
                    self.write({"new": 1})
            self.assertEqual((raw(self.path), self.files()), (before, ["km-config.json"]))
        # 정말로 죽여도 옛 파일은 그대로다(남는 임시 파일은 이 사용자만 읽는다)
        code = "import os,signal,sys\nsys.path.insert(0, sys.argv[1])\nimport km_config as C\nC.os.fsync = lambda fd: os.kill(os.getpid(), signal.SIGKILL)\nC.write_config(sys.argv[2], {'new': 1})"
        p = self.run_([sys.executable, "-I", "-B", "-c", code, os.path.dirname(SCRIPT), self.path])
        self.assertEqual(p.returncode, -signal.SIGKILL)
        self.assertEqual(raw(self.path), before)
        self.assertEqual({mode(os.path.join(self.work, f)) for f in self.files()}, {0o600})

    def test_links(self):
        cfg = {"storage": {"obsidian": {"vaultPath": self.vault}}, "new": 1}
        inside, outside = os.path.join(self.vault, "km-config.json"), os.path.join(self.tmp, "settings.json")
        for name, real in (("이 폴더 안", os.path.join(self.work, "real.json")), ("볼트의 설정", inside)):
            with self.subTest(name):
                save(real, {"old": 1}, 0o600)
                os.symlink(real, self.path)
                self.write(cfg)
                self.assertTrue(os.path.islink(self.path))
                self.assertEqual((json.loads(read(real)), mode(real)), (cfg, 0o600))
                os.unlink(self.path)
        save(outside, {"old": 1})
        os.symlink(outside, self.path)
        before, folder = raw(outside), self.files()
        with self.assertRaises(C.LinkRefused) as e:
            self.write(cfg)
        self.assertIn(outside, C.reason(e.exception))
        self.assertEqual((raw(outside), self.files(), os.path.islink(self.path)), (before, folder, True))
        os.unlink(outside)
        for do in (lambda: self.write(cfg), lambda: C.read_config(self.path)):
            with self.assertRaises(C.LinkRefused):
                do()
        self.assertFalse(os.path.exists(outside))

    def test_links_when_the_file_names_no_vault(self):
        # 설정에 볼트 경로가 없으면 부르는 쪽이 준 볼트로 본다 · 적혀 있으면 적힌 것이 먼저 · 둘 다 아닌 곳을 가리키면 거절
        in_vault, outside = os.path.join(self.vault, "km-config.json"), os.path.join(self.tmp, "settings.json")
        silent, other = {"new": 1}, {"storage": {"obsidian": {"vaultPath": self.home}}}
        for real, cfg, vault, follows in ((in_vault, silent, self.vault, True), (in_vault, silent, "", False), (in_vault, other, self.vault, False),
                                          (outside, silent, self.vault, False), (outside, other, self.vault, False)):
            with self.subTest(real=real, cfg=cfg, vault=vault):
                save(real, {"old": 1}, 0o600)
                os.symlink(real, self.path)
                if follows:
                    C.write_config(self.path, cfg, vault)
                else:
                    with self.assertRaises(C.LinkRefused):
                        C.write_config(self.path, cfg, vault)
                self.assertEqual((os.path.islink(self.path), json.loads(read(real)), mode(real)), (True, cfg if follows else {"old": 1}, 0o600))
                os.unlink(self.path)

    def test_the_text(self):
        self.write({"가": ["나"], "a": 1})
        self.assertEqual(read(self.path), '{\n  "가": [\n    "나"\n  ],\n  "a": 1\n}\n')
        save(self.path, b"\xef\xbb\xbf" + b'{"a": 1}')   # 메모장이 앞에 붙이는 표시
        self.assertEqual(C.read_config(self.path), {"a": 1})
        self.assertEqual(C.read_config(os.path.join(self.tmp, "없음.json")), {})
        for bad in (b"", b"[1]", b'{"a": 1,}', '{"a": 1}'.encode("utf-16")):
            save(self.path, bad)
            with self.assertRaises(ValueError):
                C.read_config(self.path)


# ---------------------------------------------------------------- 설정에 쓰는 다른 명령들
class Commands(Case):
    WRITERS = {"길 고르기": ("km_tofugraph_wizard.py", ["backend", "--set", "subscription-cli"]),
               "고지에 답하기": ("km_tofugraph_wizard.py", ["consent", "--decline"]),
               "뺄 폴더": ("km_index.py", ["exclude", "add", "비공개"])}

    def command(self, name):
        script, args = self.WRITERS[name]
        where = ["--vault", self.vault] if script == "km_index.py" else ["--config", self.at[name]]
        return self.run_([sys.executable, "-I", "-B", os.path.join(REPO, "scripts", script), *args, *where])

    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.vault, "비공개"))
        save(os.path.join(self.vault, "가.md"), "# 가\n")
        self.at = dict.fromkeys(self.WRITERS, self.path)
        self.at["뺄 폴더"] = os.path.join(self.vault, "km-config.json")   # 이 명령은 볼트의 설정에 쓴다

    def test_permissions_and_links(self):
        for name, path in self.at.items():
            with self.subTest(name):
                p = self.command(name)
                self.assertEqual((p.returncode, mode(path)), (0, 0o600), p.stdout + p.stderr)   # 새 파일
                cfg = {"storage": {"obsidian": {"vaultPath": self.vault}, "notion": {"token": ""}}, "내 칸": 1}
                save(path, cfg, 0o600)
                p = self.command(name)
                new = json.loads(read(path))
                self.assertEqual((p.returncode, mode(path)), (0, 0o600), p.stdout + p.stderr)
                self.assertNotEqual(new, cfg)
                self.assertEqual({k: new[k] for k in cfg}, cfg)
                cfg["storage"]["notion"]["token"] = TOKEN
                save(path, cfg, 0o644)
                p = self.command(name)
                self.assertEqual(mode(path), 0o600)
                self.assertIn("CONFIG_NOTE=", p.stderr)
                self.assertNotIn(TOKEN, p.stdout + p.stderr)
                outside = os.path.join(self.tmp, "밖.json")
                save(outside, cfg)
                os.unlink(path)
                os.symlink(outside, path)
                before = raw(outside)
                p = self.command(name)
                self.assertEqual((p.returncode, p.stderr), (2, ""), p.stdout)
                self.assertIn(outside, p.stdout)   # 어느 파일인지 말한다
                self.assertEqual((raw(outside), os.path.islink(path)), (before, True))
                os.unlink(path)


# ---------------------------------------------------------------- 화면에 내기
class Show(Case):
    """토큰 자리는 *** · 나머지는 그대로 · 가릴 수 없는 파일은 글을 내지 않고 까닭만. 값은 모두 자리표시 글자다."""

    def show(self, data=None):
        if data is not None:
            save(self.path, data, 0o600)
        p = self.run_([sys.executable, "-I", "-B", SCRIPT, "show"])
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        self.assertNotIn(TOKEN, p.stdout)
        return p.stdout

    def test_what_is_veiled(self):
        cfg = {"storage": {"obsidian": {"vaultPath": self.vault}, "notion": {"enabled": True, "token": TOKEN, "defaultDatabaseId": "db-1"}}, "search": {"excludeDirs": ["비공개"]}}
        want = copy.deepcopy(cfg)
        want["storage"]["notion"]["token"] = "***"
        for text in (json.dumps(cfg, ensure_ascii=False), json.dumps(cfg, ensure_ascii=False, indent=2), json.dumps(cfg)):   # 한 줄로 적었든 나눠 적었든
            self.assertEqual(json.loads(self.show(text)), want)
            self.assertEqual(json.loads(self.show(b"\xef\xbb\xbf" + text.encode("utf-8"))), want)   # 메모장으로 고친 파일
        for value in (TOKEN + '"끝', 'a\\"' + TOKEN, "a, \"b\": " + TOKEN):   # 값 안의 따옴표에서 끊기지 않는다
            self.assertEqual(json.loads(self.show({"storage": {"notion": {"token": value}}})), {"storage": {"notion": {"token": "***"}}})
        for name in ("apiKey", "api_key", "clientSecret", "PASSWORD", "authorization", "credentials", "내 token"):
            for value, hidden in ((TOKEN, "***"), ({"a": TOKEN, "b": [TOKEN, ""]}, {"a": "***", "b": ["***", ""]}), ([TOKEN], ["***"]), (TOKEN.encode().hex(), "***")):
                self.assertEqual(json.loads(self.show({"x": {name: value}})), {"x": {name: hidden}}, name)

    def test_what_is_shown_as_it_is(self):
        for text in ('{ "storage" : {"notion": {"token": ""}},\n\n  "a": [1,2 ]}', '{"_token_help": "여기에 토큰", "token": null, "useKey": false}', '{"storage": {"obsidian": {"vaultPath": "/x"}},}'):
            self.assertEqual(self.show(text), text)   # 가릴 것이 없으면 적힌 글자 그대로(문법이 틀린 파일도 — 어디가 틀렸는지 보이게)

    def test_the_same_name_twice(self):
        for text in ('{"storage": {"notion": {"token": "%s", "token": ""}}}', '{"storage": {"notion": {"token": "", "token": "%s"}}}'):   # 빈 값은 앞에 적은 값을 못 지운다
            self.assertEqual(json.loads(self.show(text % TOKEN)), {"storage": {"notion": {"token": "***"}}})

    def test_what_cannot_be_veiled(self):
        for text, why in (('{"storage": {\n "notion": {"token": "%s"}},}' % TOKEN, "2번째 줄에서 문법이 틀림"), ('{"token": "%s' % TOKEN, "문법이 틀림"), ('"%s"' % TOKEN, "객체"), ("[1]", "객체"),
                          (json.dumps({"token": TOKEN}).encode("utf-16"), "UnicodeDecodeError")):
            out = self.show(text)
            self.assertEqual((out.count("\n"), out.startswith("KM_CONFIG=읽지 못함 — ")), (1, True), out)
            self.assertIn(why, out)
        os.unlink(self.path)
        self.assertEqual(self.show(), "KM_CONFIG=현재 폴더에 없음\n")
        os.symlink(os.path.join(self.tmp, "없음.json"), self.path)
        self.assertIn("KM_CONFIG=읽지 못함", self.show())
        self.assertIn("가리키는 파일이 없는 링크", self.show())

    def block(self, guide):
        got = [b for b in re.findall(r"(?ms)^[ \t]*```bash\n(.*?)^[ \t]*```", read(os.path.join(REPO, guide))) if '"$KM_CFG" show' in b]
        self.assertEqual(len(got), 1, guide)
        return re.sub(r"(?m)^[ \t]+", "", got[0])

    def test_the_block_of_the_guides(self):
        blocks = {self.block(guide) for guide in SHOWS}
        self.assertEqual(len(blocks), 1)   # 네 글이 같은 블록
        block = blocks.pop()
        cache = os.path.join(self.home, ".claude", "plugins", "cache", "some-market", "km", "2.0.3", "scripts")
        mine, here = os.path.join(self.work, ".claude", "scripts"), os.path.join(self.work, "scripts")
        ways = {"플러그인": ((), {"CLAUDE_PLUGIN_ROOT": REPO}, True), "프로젝트에 깖": ((mine,), {}, True), "저장소 폴더를 엶": ((here,), {}, True), "그 밖 하네스": ((cache,), {}, True),
                "대본이 없음": ((), {}, False), "옛 판을 프로젝트에 깖": ((cache,), {"옛 판": mine}, False)}   # 옛 판 = 뒤의 블록이 옛 대본을 먼저 잡는다 — 다른 자리의 새 대본으로 이어 가지 않는다
        save(self.path, {"storage": {"obsidian": {"vaultPath": self.vault}, "notion": {"token": TOKEN}}}, 0o600)
        for name, (folders, env, shown) in ways.items():
            old = env.pop("옛 판", "")
            for folder in folders:
                os.makedirs(folder)
                shutil.copy(SCRIPT, folder)
                for near in ("km_where.py", "km_swap.py"):   # 설정을 푸는 곳과 파일을 바꾸는 곳(늘 같이 깔린다)
                    shutil.copy(os.path.join(REPO, "scripts", near), folder)
            if old:
                os.makedirs(old)
                save(os.path.join(old, "km_cli_stage.py"), "")
            for shell in SHELLS:
                with self.subTest(name, shell=shell):
                    p = self.run_([shell, "-c", block], **env)
                    self.assertNotIn(TOKEN, p.stdout + p.stderr)
                    self.assertEqual((self.vault in p.stdout, "KM_CONFIG=읽지 못함 — 대본(km_config.py)을 찾지 못함" in p.stdout), (shown, not shown), p.stdout + p.stderr)
            for folder in (os.path.join(self.home, ".claude"), os.path.join(self.work, ".claude"), here):
                shutil.rmtree(folder, True)

    def test_the_guides_open_the_file_only_this_way(self):
        # 설정 파일을 cat · Read 로 여는 줄이 다시 들어오면 토큰이 화면에 나온다
        bad = []
        for top in ("commands", "skills", "agents", ".agent"):
            for here, _dirs, files in os.walk(os.path.join(REPO, top)):
                for f in files:
                    if f.endswith((".md", ".txt")):
                        for n, line in enumerate(read(os.path.join(here, f)).splitlines(), 1):
                            if re.search(r"(?<![\w-])(?:cat|head|tail|less|bat)\s+[^|;&`]*km-config\.json|Read\([^)]*km-config\.json", line):
                                bad.append("%s:%d %s" % (os.path.relpath(os.path.join(here, f), REPO), n, line.strip()[:160]))
        self.assertEqual(bad, [])


# ---------------------------------------------------------------- 셋업
def section(guide):
    text = read(os.path.join(REPO, guide))
    return text[re.search("^##+ .*km-config.json.*$", text, re.M).start():]


class Setup(Case):
    def old(self):
        return {"_내 메모": "지우지 말 것",
                "search": {"graphrag": False, "memoryBank": False, "excludeDirs": ["비공개"]},
                "storage": {"primary": "obsidian",
                            "obsidian": {"enabled": True, "vaultPath": self.vault, "defaultFolder": "노트", "zettelkastenRoot": "Library/Zettelkasten"},
                            "notion": {"enabled": True, "token": TOKEN, "defaultDatabaseId": "db-1"},
                            "local": {"enabled": True, "outputPath": "./km-notes"}},
                "linking": {"semantic_adapter": {"type": "vault-search", "endpoint": "http://127.0.0.1:18400"}},
                "graphrag": {"embedModel": "my/embed", "rerankerModel": "my/rerank", "deepQueryBackend": "subscription-cli"},
                "routing": {"auto": False}, "browser": {"provider": "aside"}, "defaults": {"detailLevel": 3},
                "내가 만든 칸": {"a": [1, {"b": None}], "c": ""}}

    def setup_(self, *extra, guide=SETUP, shell="/bin/bash", vault=None, obsidian="on", notion=None, **env):
        b = re.search("```bash\n(.*?)\n```", section(guide), re.S)[1].replace("${CLAUDE_PLUGIN_ROOT}", REPO)
        for name, answer in (("vault", self.vault if vault is None else vault), ("obsidian", obsidian), ("notion", notion)):   # 답이 없으면 그 인자를 뺀다
            b = re.sub(r""" --%s ('<[^>]*>'|"<[^>]*>"|<[^>]*>)""" % name, lambda m: " --%s %s" % (name, shlex.quote(answer)) if answer else "", b)
        self.assertNotRegex(b, r"<[^>]*>")
        p = self.run_([shell, "-c", " ".join([b, *extra])], **env)
        p.lines = dict(x.split("=", 1) for x in p.stdout.splitlines() if x.startswith("CONFIG") and not x.startswith("CONFIG_NOTE="))
        p.notes = [x for x in (p.stdout + p.stderr).splitlines() if x.startswith("CONFIG_NOTE=")]
        return p

    def new(self):
        return json.loads(read(self.path))

    def test_what_was_not_asked_stays(self):
        want = self.old()
        want["defaults"]["connectionLevel"] = "normal"   # 없던 칸만 기본값으로 채운다
        ways = [(SETUP, ["--backup"]), (SETUP, []), (CODEX, [])]
        for guide, extra in ways:
            for shell in SHELLS:
                with self.subTest(guide=guide, extra=extra, shell=shell):
                    for f in self.files():
                        os.unlink(os.path.join(self.work, f))
                    save(self.path, self.old(), 0o600)
                    p = self.setup_(*extra, guide=guide, shell=shell)
                    self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
                    self.assertEqual(self.new(), want)
                    self.assertEqual(list(self.new()), list(want))   # 차례도 그대로
                    self.assertEqual(mode(self.path), 0o600)
                    self.assertEqual("CONFIG_BACKUP" in p.lines, "--backup" in extra or guide == CODEX)
                    first = raw(self.path)
                    self.setup_(*extra, guide=guide, shell=shell)
                    self.assertEqual(raw(self.path), first)   # 같은 답으로 한 번 더 = 아무것도 안 바뀜

    def test_first_setup(self):
        def want(on):
            return {"storage": {"primary": "obsidian" if on else "local",
                                "obsidian": {"enabled": on, "vaultPath": self.vault, "defaultFolder": "Zettelkasten"},
                                "notion": {"enabled": False, "token": ""},
                                "local": {"enabled": True, "outputPath": "./km-notes" if on else self.vault}},
                    "browser": {"provider": "auto"}, "defaults": {"detailLevel": 2, "connectionLevel": "normal"}}
        for guide in (SETUP, CODEX):
            for on in (True, False):
                for before in (None, {}, {"storage": {}}, {"storage": None}):
                    with self.subTest(guide=guide, on=on, before=before):
                        for f in self.files():
                            os.unlink(os.path.join(self.work, f))
                        if before is not None:
                            save(self.path, before)
                        p = self.setup_(guide=guide, obsidian="on" if on else "off", notion="off")
                        self.assertEqual((p.returncode, p.notes, "CONFIG_KEPT" in p.lines), (0, [], False), p.stdout + p.stderr)
                        self.assertEqual(self.new(), want(on))
                        self.assertEqual("CONFIG_BACKUP" in p.lines, guide == CODEX and before is not None)

    def test_answers(self):
        def storage(**change):
            save(self.path, self.old())
            self.setup_(**change)
            return self.new()["storage"]
        was = self.old()["storage"]
        self.assertEqual(storage(obsidian="off"), {**was, "primary": "local", "obsidian": {**was["obsidian"], "enabled": False}, "local": {"enabled": True, "outputPath": self.vault}})
        self.assertEqual(storage(notion="off")["notion"], {**was["notion"], "enabled": False})   # 토큰은 묻지 않았으니 남는다
        self.assertEqual(storage(notion="on")["notion"], was["notion"])
        self.assertEqual(storage(notion="on", KM_NOTION_TOKEN=" NEW-PLACEHOLDER\n")["notion"], {**was["notion"], "token": "NEW-PLACEHOLDER"})
        self.assertEqual(storage(notion="off", KM_NOTION_TOKEN="NEW-PLACEHOLDER")["notion"]["token"], TOKEN)
        self.assertEqual(storage(obsidian=None), was)   # Obsidian 을 묻지 않았으면 그대로
        self.assertEqual(storage(vault=""), was)
        save(self.path, {"storage": {**was, "primary": "notion"}})   # 손으로 고른 저장소는 셋업이 묻지 않는다
        self.setup_(obsidian="off")
        self.assertEqual(self.new()["storage"]["primary"], "notion")
        by_hand = {**was, "primary": "local", "obsidian": {**was["obsidian"], "enabled": False}, "local": {"enabled": True, "outputPath": "./내-노트"}}
        save(self.path, {"storage": by_hand})   # 파일로 저장하던 사람이 손으로 바꾼 저장 자리 — 같은 답이면 그대로
        self.setup_(obsidian="off")
        self.assertEqual(self.new()["storage"], by_hand)

    def test_no_folder_named(self):
        # 노트 폴더를 정하지 않고 파일로 저장 = 전처럼 ./km-notes · Obsidian 으로 저장하려면 볼트가 있어야 한다
        for guide in (SETUP, CODEX):
            p = self.setup_(guide=guide, vault="", obsidian="off")
            st = self.new()["storage"]
            self.assertEqual((p.returncode, st["primary"], st["obsidian"]["enabled"], st["obsidian"]["vaultPath"], st["local"]["outputPath"]), (0, "local", False, "", "./km-notes"), p.stdout + p.stderr)
            self.assertEqual(len(p.notes), 1)
            self.assertIn("./km-notes", p.notes[0])
            os.unlink(self.path)
            p = self.setup_(guide=guide, vault="", obsidian="on")
            self.assertEqual((p.returncode, self.files()), (2, []), p.stdout + p.stderr)
            self.assertIn("CONFIG=failed Obsidian 으로 저장하려면 볼트 경로가 있어야 합니다", p.stdout)

    def test_another_folder(self):
        other = os.path.join(self.tmp, "새 볼트")
        os.makedirs(other)
        old = {**self.old(), "obsidianCli": {"path": "/x/obsidian", "vault": "내 볼트"}}
        old["search"]["ruleCorpus"] = {"root": os.path.join(self.vault, "규칙")}
        old["storage"]["local"]["outputPath"] = self.vault
        save(self.path, old, 0o600)
        p = self.setup_(vault=other)
        new, want = self.new(), copy.deepcopy(old)
        want["defaults"]["connectionLevel"] = "normal"
        want["storage"]["obsidian"]["vaultPath"] = want["storage"]["local"]["outputPath"] = other
        want["obsidianCli"]["vault"] = ""   # 옛 볼트의 이름 — 비면 새 폴더의 이름을 쓴다
        self.assertEqual(new, want)
        self.assertEqual(len(p.notes), 1)
        self.assertIn("search.ruleCorpus", p.notes[0])   # 옛 폴더를 가리키는 칸은 고치지 않고 이름을 말한다
        self.assertNotIn(self.vault, p.stdout + p.stderr)
        same = os.path.join(self.tmp, "링크로 본 볼트")
        os.symlink(self.vault, same)
        for again in (self.vault + "/", same):   # 적는 법만 다르면 같은 폴더다
            save(self.path, old, 0o600)
            p = self.setup_(vault=again)
            self.assertEqual((p.notes, self.new()["obsidianCli"], self.new()["storage"]["obsidian"]["vaultPath"]), ([], old["obsidianCli"], again))

    def test_broken_file(self):
        rows = (('{"search": {"memoryBank": false, "excludeDirs": ["비공개"]},}', {"memoryBank": False}, True, "excludeDirs"), ('{"linking": {"scheme": "v1값"},}', None, False, "scheme"),
                ("", None, False, ""), ("[1, 2]", None, False, ""), ('{"storage": "local", "search": {"memoryBank": "ask"}}', {"memoryBank": "ask"}, False, ""),
                ('{"storage": {"notion": {"token": "%s"}}, "routing": {"auto": false}, "note": "",}' % TOKEN, None, False, "token · auto"),
                ('{"search": {"memoryBank": false, "excludeDirs": ["a"]}}'.encode("utf-16"), {"memoryBank": False}, True, "excludeDirs"))
        for text, search, folders, lost in rows:
            with self.subTest(text=text):
                for f in self.files():
                    os.unlink(os.path.join(self.work, f))
                save(self.path, text, 0o600)
                before = raw(self.path)
                p = self.setup_()   # 백업을 고르지 않아도 사본을 둔다
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                bak = os.path.join(self.work, p.lines["CONFIG_BACKUP"])
                self.assertEqual((raw(bak), mode(bak), mode(self.path)), (before, 0o600, 0o600))
                self.assertEqual(self.new()["storage"]["obsidian"], {"enabled": True, "vaultPath": self.vault, "defaultFolder": "Zettelkasten"})
                self.assertEqual(self.new().get("search"), search)
                self.assertNotIn("CONFIG_KEPT", p.lines)
                self.assertEqual(len(p.notes), 1)
                self.assertIn(os.path.basename(bak), p.notes[0])
                self.assertEqual("뺀 폴더" in p.notes[0], folders)
                self.assertEqual((re.findall("새 파일에는 없는 칸: (.*?) — ", p.notes[0]) or [""])[0], lost)   # 이름만 — 값은 옛 파일에 있다
                self.assertFalse([v for v in (TOKEN, "v1값", "비공개") if v in p.stdout + p.stderr])

    def test_refused(self):
        def link(to):
            os.symlink(to, self.path)
        def look():
            s = os.lstat(self.path)
            return s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, raw(outside)
        gone, outside = os.path.join(self.tmp, "없음.json"), os.path.join(self.tmp, "밖.json")
        save(outside, self.old())
        for name, make in (("열 수 없음", lambda: save(self.path, self.old(), 0)), ("폴더", lambda: os.mkdir(self.path)), ("끊어진 링크", lambda: link(gone)), ("밖을 가리키는 링크", lambda: link(outside))):
            with self.subTest(name):
                make()
                if name == "열 수 없음" and os.access(self.path, os.R_OK):   # root 는 다 읽는다
                    os.unlink(self.path)
                    continue
                before = look()
                p = self.setup_("--backup")
                self.assertEqual((p.returncode, list(p.lines)), (2, ["CONFIG"]), p.stdout + p.stderr)
                self.assertTrue(p.lines["CONFIG"].startswith("failed "), p.stdout)
                self.assertEqual((look(), self.files(), os.path.exists(gone)), (before, ["km-config.json"], False))
                (os.rmdir if name == "폴더" else os.unlink)(self.path)

    def three_backups(self):
        # 이름의 시각이 세계 표준시와 이 기기의 시각으로 섞여 이름순과 실제 차례가 다르다
        names = ["km-config.backup.2026-12-22T20-39-11-402Z.json", "km-config.backup.2026-12-23T04-10-00.json", "km-config.backup.2026-12-23T05-39-11.json"]
        for i, name in enumerate(names):
            save(os.path.join(self.work, name), {"search": {"graphrag": bool(i % 2), "memoryBank": True}, "linking": {"scheme": "old-%d" % i}})
        return names

    def test_a_changed_notes_folder_always_leaves_a_copy(self):
        # 재설정 물음을 빠뜨려 --backup 없이 와도, 노트 폴더가 바뀌는 재설정은 옛 설정으로 돌아갈 수 있어야 한다
        copies = lambda: [f for f in self.files() if f.startswith("km-config.backup.")]
        other = os.path.join(self.tmp, "다른 볼트")
        os.makedirs(other)
        for guide in (SETUP, CODEX):
            for f in self.files():
                os.unlink(os.path.join(self.work, f))
            p = self.setup_(guide=guide)
            self.assertEqual((p.returncode, copies()), (0, []), "첫 셋업")
            if guide == SETUP:
                self.setup_(guide=guide)
                self.assertEqual(copies(), [], "같은 폴더로 다시")
            before, had = raw(self.path), copies()
            p = self.setup_(guide=guide, vault=other)
            new = [f for f in copies() if f not in had]
            self.assertEqual(len(new), 1, "폴더가 바뀜")
            self.assertEqual(raw(os.path.join(self.work, new[0])), before)
            self.assertEqual(os.path.basename(p.lines["CONFIG_BACKUP"]), new[0])
            self.assertEqual(self.new()["storage"]["obsidian"]["vaultPath"], other)

    def test_from_the_folder_it_had_without_a_vault(self):
        copies = lambda: [f for f in self.files() if f.startswith("km-config.backup.")]
        for start in ({}, {"storage": {"obsidian": {"enabled": False, "vaultPath": ""}, "local": {"enabled": True, "outputPath": self.vault}}}):   # 노트 폴더를 안 정해 ./km-notes 에 쓰던 사람 · 볼트가 아닌 폴더에 쓰던 사람
            for f in self.files():
                os.unlink(os.path.join(self.work, f))
            save(self.path, start) if start else self.setup_(vault="", obsidian="off")
            before, new = raw(self.path), os.path.join(self.tmp, "새 볼트")
            os.makedirs(new, exist_ok=True)
            self.assertEqual(copies(), [])
            self.setup_(vault=new)
            self.assertEqual([raw(os.path.join(self.work, f)) for f in copies()], [before])

    def test_setup_looks_for_old_settings_before_the_first_question(self):
        text = read(os.path.join(REPO, SETUP))
        first = text[:text.index("AskUserQuestion:")]
        self.assertIn("km-config.json", first)
        self.assertIn("«재설정»", first)

    def test_backups_are_not_read(self):
        names = self.three_backups()
        now = self.old()
        now["search"] = {"graphrag": True, "excludeDirs": ["비공개"]}
        for extra in ("--backup", ""):
            save(self.path, now, 0o600)
            p = self.setup_(extra)
            self.assertEqual((self.new()["search"], self.new()["linking"], p.notes), (now["search"], now["linking"], []))
        # 설정 파일을 지우고 다시 하면 처음 상태다 — 백업은 있다고 알리기만 한다
        os.unlink(self.path)
        for f in set(self.files()) - set(names):
            os.unlink(os.path.join(self.work, f))
        p = self.setup_("--backup")
        self.assertEqual((list(p.lines), sorted(self.new()), len(p.notes)), (["CONFIG"], ["browser", "defaults", "storage"], 1))
        for name in names:
            self.assertIn(name, p.notes[0])

    def test_again_after_it_was_cut_off(self):
        # 사본을 만든 다음, 새 설정을 다 쓰기 전에 죽음 → 옛 설정이 그 자리에 그대로 있고, 다시 하면 그것을 바탕으로 한다
        save(self.path, self.old(), 0o600)
        before = raw(self.path)
        code = """import os, signal, sys
sys.path.insert(0, sys.argv.pop(1))
import km_config as C
sync, calls = os.fsync, []
C.os.fsync = lambda fd: (calls.append(1), os.kill(os.getpid(), signal.SIGKILL) if len(calls) == 2 else sync(fd))
sys.exit(C.main())"""
        p = self.run_([sys.executable, "-I", "-B", "-c", code, os.path.dirname(SCRIPT), "setup", "--backup", "--vault", self.vault, "--obsidian", "on"])
        self.assertEqual((p.returncode, raw(self.path)), (-signal.SIGKILL, before))
        copies = [f for f in self.files() if f.startswith("km-config.backup.")]
        self.assertEqual([raw(os.path.join(self.work, f)) for f in copies], [before])
        p = self.setup_("--backup")
        self.assertEqual((p.returncode, self.new()["search"], self.new()["graphrag"]), (0, self.old()["search"], self.old()["graphrag"]))
        self.assertEqual(len([f for f in self.files() if f.startswith("km-config.backup.")]), 2)

    def test_the_copy(self):
        save(self.path, self.old(), 0o644)
        with mock.patch.object(C.time, "strftime", lambda form: "km-config.backup.2026-12-23T05-39-11"):   # 같은 초에 세 번
            copies = [os.path.basename(C.keep_copy(self.path)) for _ in range(3)]
        self.assertEqual(self.files(), sorted(copies + ["km-config.json"]))
        self.setup_("--backup")
        copies = [f for f in self.files() if f != "km-config.json"]
        self.assertEqual(len(copies), 4)
        for f in copies:
            self.assertRegex(f, r"^km-config\.backup\.\d{4}-\d\d-\d\dT\d\d-\d\d-\d\d(-\d+)?\.json$")
            self.assertEqual(mode(os.path.join(self.work, f)), 0o600)   # 원래 파일보다 넓지 않다
        self.assertEqual(json.loads(read(os.path.join(self.work, copies[0]))), self.old())

    def test_the_screen(self):
        save(self.path, self.old(), 0o600)
        p = self.setup_()
        self.assertEqual(p.lines["CONFIG_KEPT"], "search.graphrag · search.memoryBank · search.excludeDirs · linking.semantic_adapter · graphrag.embedModel · graphrag.rerankerModel · graphrag.deepQueryBackend · routing.auto 외 6개")
        for value in (TOKEN, "18400", "my/embed", "my/rerank", "비공개", "db-1", "Library/Zettelkasten", "지우지 말 것"):
            self.assertNotIn(value, p.stdout + p.stderr)
        shutil.copy(os.path.join(REPO, "km-config.example.json"), self.path)
        p = self.setup_()
        self.assertEqual(p.lines["CONFIG_KEPT"].count(" · "), 7)
        self.assertNotIn("_", p.lines["CONFIG_KEPT"].replace("semantic_adapter", ""))   # 도움말 칸은 말하지 않는다

    def test_a_folder_name_the_shell_would_change(self):
        odd = os.path.join(self.tmp, "$HOME `메모` \\n")
        os.makedirs(odd)
        for guide in (SETUP, CODEX):
            for shell in SHELLS:
                self.assertEqual(self.setup_(guide=guide, shell=shell, vault=odd).returncode, 0)
                self.assertEqual(self.new()["storage"]["obsidian"]["vaultPath"], odd, (guide, shell))
            self.assertRegex(section(guide), r"--vault '<[^>]+>'")   # 글이 작은따옴표로 적으라고 한다

    def test_the_guides(self):
        for guide in (SETUP, CODEX):
            text = read(os.path.join(REPO, guide))
            self.assertNotRegex(text, r"mv [^\n]*(km-config\.json|\.mcp\.json)", guide)
            self.assertNotRegex(text, r'Write\(\s*(\{\s*file_path: )?"km-config\.json"', guide)
        again = read(os.path.join(REPO, SETUP))
        again = again[again.index("\n## 재설정\n"):]
        self.assertEqual(re.findall(r'(?:label|description|question): "(.+)"', again),
                         ["기존 설정 파일이 발견됐어요. 어떻게 할까요?", "기존 설정 유지", "아무것도 변경하지 않아요", "기존 설정 백업 후 재설정", "기존 파일을 .backup으로 저장하고 새로 설정",
                          "기존 설정 덮어쓰기", "백업 없이, 이번에 답한 것만 바꾸고 나머지 설정은 그대로 둠"])


if __name__ == "__main__":
    unittest.main()
