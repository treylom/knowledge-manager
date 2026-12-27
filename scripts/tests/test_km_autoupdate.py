#!/usr/bin/env python3
"""test_km_autoupdate.py — «자동 업데이트를 켜시겠습니까?» 를 물을 때만 묻고, «예»일 때만 settings.json 을 고치는가.

모두 가짜 HOME 에서 돈다. 이 컴퓨터의 관리자 설정도 보지 않게 그 자리를 가짜로 바꾼다. 표준 라이브러리만.
"""
import contextlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.environ.get("KM_AUTOUPDATE_SCRIPT") or os.path.join(REPO, "scripts", "km_autoupdate.py")   # 시험의 시험(고장 낸 판)용

spec = importlib.util.spec_from_file_location("km_autoupdate", SCRIPT)
au = importlib.util.module_from_spec(spec)
spec.loader.exec_module(au)

SOURCES = {"knowledge-manager": {"source": "github", "repo": "treylom/knowledge-manager"},
           "tofukyung-plugins": {"source": "git", "url": "https://github.com/treylom/tofukyung-plugins.git"}}
KM, TP = "knowledge-manager", "tofukyung-plugins"


def dump(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def raw(path):
    with open(path, "rb") as f:
        return f.read()


class Home(unittest.TestCase):
    """마켓 하나(knowledge-manager)에서 KM 과 다른 플러그인 하나를 받은 컴퓨터."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="km au "))
        self.addCleanup(self.clean)
        self.home = os.path.join(self.tmp, "home")
        self.config = os.path.join(self.home, ".claude")
        self.settings = os.path.join(self.config, "settings.json")
        self.plugins = os.path.join(self.config, "plugins")
        self.admin = os.path.join(self.tmp, "admin")
        self.work = os.path.join(self.tmp, "work")
        os.makedirs(os.path.join(self.work, ".git"))   # 프로젝트 설정 찾기가 여기서 멈춤
        before = os.getcwd()
        os.chdir(self.work)
        self.addCleanup(os.chdir, before)
        saved = au.mb.MANAGED, au.MANAGED_PLISTS
        au.mb.MANAGED, au.MANAGED_PLISTS = self.admin, []
        self.addCleanup(lambda: (setattr(au.mb, "MANAGED", saved[0]), setattr(au, "MANAGED_PLISTS", saved[1])))
        clean = mock.patch.dict(os.environ, {"HOME": self.home, "PATH": os.environ.get("PATH", "")}, clear=True)
        clean.start()
        self.addCleanup(clean.stop)
        self.env = os.environ
        self.root = self.install([KM])

    def clean(self):
        for top, dirs, files in os.walk(self.tmp):
            for d in dirs:
                os.chmod(os.path.join(top, d), 0o700)
        shutil.rmtree(self.tmp)

    def install(self, markets, others=("helper",)):
        record, known = {}, {}
        for m in markets:
            root = os.path.join(self.plugins, "cache", m, "km", "2.0.0")
            os.makedirs(root, exist_ok=True)
            record[f"km@{m}"] = [{"scope": "user", "installPath": root, "version": "2.0.0"}]
            known[m] = {"source": SOURCES[m], "installLocation": os.path.join(self.plugins, "marketplaces", m)}
        for name in others:
            record[f"{name}@{markets[0]}"] = [{"scope": "user", "installPath": "/nowhere"}]
        record["stranger@other-market"] = [{"scope": "user", "installPath": "/nowhere"}]
        dump(os.path.join(self.plugins, "installed_plugins.json"), {"version": 2, "plugins": record})
        dump(os.path.join(self.plugins, "known_marketplaces.json"), known)
        return os.path.join(self.plugins, "cache", markets[0], "km", "2.0.0")

    def known(self, market, **extra):
        path = os.path.join(self.plugins, "known_marketplaces.json")
        d = json.loads(raw(path))
        d[market].update(extra)
        dump(path, d)

    def state(self):
        return au.ask(self.root)["state"]

    def read(self):
        return json.loads(raw(self.settings))

    def backups(self, folder=None):
        folder = folder or self.config
        top = os.path.join(folder, ".km-kept")
        return [os.path.join(".km-kept", d, x) for d in (os.listdir(top) if os.path.isdir(top) else []) if d[0] != "." for x in os.listdir(os.path.join(top, d)) if x.endswith(".kept")]

    def marked(self):
        path = au.mark_path()
        return raw(path).decode().split()[-1] if os.path.isfile(path) else None

    def user_file(self):
        """사람이 손댄 설정 — 네 칸 들여쓰기 · 다른 키 · 권한 0640."""
        text = json.dumps({"model": "opus", "env": {"A": "1"}, "extraKnownMarketplaces": {
            "other": {"source": {"source": "github", "repo": "a/b"}},
            KM: {"source": SOURCES[KM]}}, "메모": "한글", "hooks": {}}, ensure_ascii=False, indent=4) + "\n"
        dump(self.settings, text)
        os.chmod(self.settings, 0o640)
        return text

    # ---------- 묻기 ----------

    def test_ask_says_what_it_must(self):
        r = au.ask(self.root)
        self.assertEqual((r["state"], r["markets"]), ("ask", [KM]))
        self.assertTrue(r["question"].startswith("자동 업데이트를 켜시겠습니까?"), r["question"])
        for must in (KM, "다른 플러그인도 함께 업데이트", "(helper)", "다음에 Claude Code 를 켤 때", "Turn off auto-update"):
            self.assertIn(must, r["question"])
        self.assertNotIn("stranger", r["question"])
        self.assertTrue(r["yes"].startswith("예") and r["no"] == "아니오" and r["yes_why"] and r["no_why"])
        self.assertFalse(os.path.exists(self.settings), "check 는 아무것도 안 씀")
        self.assertIsNone(self.marked(), "무응답이면 아무것도 안 남김")

    def test_yes_changes_one_key_and_keeps_the_rest(self):
        text = self.user_file()
        inode = os.stat(self.settings).st_ino
        lines = "\n".join(au.turn_on(self.root))
        new = self.read()
        want = json.loads(text)
        want["extraKnownMarketplaces"][KM]["autoUpdate"] = True
        self.assertEqual(new, want)
        self.assertEqual(list(new), list(want), "키 차례")
        self.assertIn('\n    "model": "opus"', raw(self.settings).decode(), "네 칸 들여쓰기")
        self.assertIn("한글", raw(self.settings).decode())
        self.assertEqual(stat.S_IMODE(os.stat(self.settings).st_mode), 0o640)
        [backup] = self.backups()
        self.assertRegex(backup, r"^\.km-kept/\d{8}-\d{6}-[0-9a-f]{8}/settings\.json\.kept$")
        self.assertEqual(os.stat(os.path.join(self.config, backup)).st_ino, inode, "베낀 것이 아니라 그 파일")
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.config, ".km-kept")).st_mode), 0o700)
        self.assertEqual(raw(os.path.join(self.config, backup)).decode(), text)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.config, backup)).st_mode), 0o640)
        for must in (self.settings, backup, "Turn off auto-update"):
            self.assertIn(must, lines)
        self.assertEqual(sorted(os.listdir(self.config)), sorted(["plugins", "settings.json", ".km-kept"]), "임시 파일이 안 남음")
        self.assertEqual((self.state(), self.marked()), ("on", "yes"))

    def test_no_writes_only_the_answer(self):
        text = self.user_file()
        lines = "\n".join(au.remember_no(self.root))
        self.assertIn("Turn on auto-update", lines)
        self.assertEqual((raw(self.settings).decode(), self.backups(), self.marked()), (text, [], "no"))
        self.assertEqual(self.state(), "answered")

    def test_after_answering_no_it_is_never_asked_again(self):
        au.remember_no(self.root)
        for version in ("2.0.0", "2.0.6", "3.0.0"):   # 업데이트로 플러그인 폴더가 바뀌어도
            root = os.path.join(self.plugins, "cache", KM, "km", version)
            os.makedirs(root, exist_ok=True)
            path = os.path.join(self.plugins, "installed_plugins.json")
            d = json.loads(raw(path))
            d["plugins"][f"km@{KM}"][0].update(installPath=root, version=version)
            dump(path, d)
            r = au.ask(root)
            self.assertEqual((r["state"], r["question"]), ("answered", ""), version)
        self.assertFalse(os.path.exists(self.settings))

    def test_answered_no_but_yes_still_works(self):
        au.remember_no(self.root)
        self.assertEqual(au.ask(self.root)["question"], "")
        au.turn_on(self.root)
        self.assertTrue(self.read()["extraKnownMarketplaces"][KM]["autoUpdate"])

    def test_no_settings_file_is_made_with_the_registered_source(self):
        lines = "\n".join(au.turn_on(self.root))
        self.assertEqual(self.read(), {"extraKnownMarketplaces": {KM: {"source": SOURCES[KM], "autoUpdate": True}}})
        self.assertIn("사본은 없습니다", lines)
        self.assertEqual(self.backups(), [])

    def test_entry_missing_in_settings_gets_the_registered_source(self):
        dump(self.settings, {"model": "opus"})
        au.turn_on(self.root)
        self.assertEqual(self.read()["extraKnownMarketplaces"][KM], {"source": SOURCES[KM], "autoUpdate": True})
        self.assertEqual(self.read()["model"], "opus")

    def test_the_other_spelling_of_the_key_is_not_shadowed(self):
        mine = {"other": {"source": {"source": "github", "repo": "a/b"}}}
        dump(self.settings, {"additionalMarketplaces": mine})
        au.turn_on(self.root)
        d = self.read()
        self.assertNotIn("extraKnownMarketplaces", d, "정식 이름을 더하면 옛 이름의 항목이 안 읽힘")
        self.assertEqual(sorted(d["additionalMarketplaces"]), [KM, "other"])
        self.assertEqual(self.state(), "on")

    # ---------- 이미 켜짐 ----------

    def test_on_by_settings(self):
        dump(self.settings, {"extraKnownMarketplaces": {KM: {"source": SOURCES[KM], "autoUpdate": True}}})
        self.assertEqual(self.state(), "on")

    def test_on_by_the_toggle_record_alone(self):
        dump(self.settings, {"extraKnownMarketplaces": {KM: {"source": SOURCES[KM]}}})
        self.known(KM, autoUpdate=True)
        self.assertEqual(self.state(), "on")
        self.assertIn("이미 켜져", au.turn_on(self.root)[0])
        self.assertEqual(self.backups(), [])

    def test_a_setting_that_says_off_beats_the_toggle_record(self):
        dump(self.settings, {"extraKnownMarketplaces": {KM: {"source": SOURCES[KM], "autoUpdate": False}}})
        self.known(KM, autoUpdate=True)
        self.assertEqual(self.state(), "ask")

    def test_a_project_file_that_says_off_is_told(self):
        dump(os.path.join(self.work, ".claude", "settings.json"), {"extraKnownMarketplaces": {KM: {"source": SOURCES[KM], "autoUpdate": False}}})
        lines = au.turn_on(self.root)
        self.assertTrue(self.read()["extraKnownMarketplaces"][KM]["autoUpdate"])
        self.assertIn("아직 꺼져", lines[-1])

    # ---------- 마켓 둘 ----------

    def test_two_markets_one_question_both_turned_on(self):
        self.install([KM, TP], others=())
        r = au.ask(self.root)
        self.assertEqual(r["markets"], [KM, TP])
        self.assertIn(f"{KM}·{TP}", r["question"])
        au.turn_on(self.root)
        block = self.read()["extraKnownMarketplaces"]
        self.assertEqual({m: block[m] for m in block}, {m: {"source": SOURCES[m], "autoUpdate": True} for m in (KM, TP)})
        self.assertEqual(self.state(), "on")

    def test_two_markets_only_the_one_still_off(self):
        self.install([KM, TP])
        self.known(KM, autoUpdate=True)
        self.assertEqual(au.ask(self.root)["markets"], [TP])
        au.turn_on(self.root)
        self.assertEqual(list(self.read()["extraKnownMarketplaces"]), [TP])

    # ---------- 못 고치는 파일 ----------

    def check_left_alone(self, text):
        dump(self.settings, text)
        before = raw(self.settings)
        lines = "\n".join(au.turn_on(self.root))
        self.assertEqual(raw(self.settings), before)
        self.assertEqual(sorted(os.listdir(self.config)), ["plugins", "settings.json"], "사본·임시 파일도 안 남김")
        self.assertIn("고치지 않았습니다", lines)
        self.assertIn("/plugin → Marketplaces", lines)

    def test_broken_json(self):
        self.check_left_alone('{"model": "opus",\n  // 손으로 적은 설명\n}\n')

    def test_not_an_object(self):
        self.check_left_alone('["opus"]\n')

    def test_a_block_that_is_not_an_object(self):
        self.check_left_alone('{"extraKnownMarketplaces": ["a"]}\n')

    def test_a_number_that_cannot_be_written_back(self):
        self.check_left_alone('{"a": 1e999}\n')

    def test_an_entry_that_is_not_an_object(self):
        self.check_left_alone(json.dumps({"extraKnownMarketplaces": {KM: "x"}}))

    @unittest.skipIf(os.name != "posix" or os.geteuid() == 0, "권한 비트가 막지 않는 곳")
    def test_read_only_file(self):
        self.user_file()
        os.chmod(self.settings, 0o400)
        before = raw(self.settings)
        lines = "\n".join(au.turn_on(self.root))
        self.assertEqual((raw(self.settings), self.backups()), (before, []))
        self.assertIn("/plugin → Marketplaces", lines)

    @unittest.skipIf(os.name != "posix" or os.geteuid() == 0, "권한 비트가 막지 않는 곳")
    def test_read_only_folder(self):
        text = self.user_file()
        os.chmod(self.config, 0o500)
        lines = "\n".join(au.turn_on(self.root))
        os.chmod(self.config, 0o700)
        self.assertEqual((raw(self.settings).decode(), self.backups()), (text, []))
        self.assertIn("고치지 않았습니다", lines)
        self.assertIn("/plugin → Marketplaces", lines)

    def test_a_change_made_meanwhile_is_not_overwritten(self):
        theirs, real = b'{"model": "theirs"}\n', os.urandom

        def someone_else_writes(n):
            with open(self.settings, "wb") as f:
                f.write(theirs)
            return real(n)

        for there in (False, True):   # 없던 파일이 생김 · 있던 파일이 바뀜
            with self.subTest(there=there), mock.patch.object(os, "urandom", someone_else_writes):
                self.user_file() if there else None
                lines = "\n".join(au.turn_on(self.root))
                self.assertEqual(raw(self.settings), theirs)
                self.assertIn("바뀌었습니다", lines)

    def test_a_late_save_and_a_disk_that_cannot_swap(self):
        """Claude Code 가 열어 둔 파일에 나중에 쓴 글은 남긴 파일에 있다 · 서로 바꾸는 기능이 없으면 고치지 않고 넣을 내용만 말한다(파일의 속은 안 찍음)."""
        text = self.user_file()
        with mock.patch.object(sys, "platform", "없는 컴퓨터"):
            lines = "\n".join(au.turn_on(self.root))
        self.assertEqual((raw(self.settings).decode(), self.backups()), (text, []))
        self.assertIn('"autoUpdate": true', lines)
        self.assertIn("/plugin → Marketplaces", lines)
        self.assertNotIn("opus", lines)
        self.assertEqual(au.piece(["m"], {"m": {"source": {"source": "git", "url": "https://me:PLACEHOLDER@host/r.git"}}}), [], "주소에 열쇠가 섞일 수 있는 꼴은 안 찍는다")
        with open(self.settings, "r+b", buffering=0) as held:
            au.turn_on(self.root)
            held.write(b'{"model": "late"}')
        self.assertTrue(raw(os.path.join(self.config, self.backups()[0])).startswith(b'{"model": "late"}'))
        self.assertTrue(self.read()["extraKnownMarketplaces"][KM]["autoUpdate"])

    @unittest.skipIf(os.name != "posix", "심볼릭 링크")
    def test_a_link_stays_a_link_and_its_file_changes(self):
        dots = os.path.join(self.tmp, "dotfiles")
        real = os.path.join(dots, "claude.json")
        dump(real, {"model": "opus"})
        os.symlink(real, self.settings)
        lines = "\n".join(au.turn_on(self.root))
        self.assertTrue(os.path.islink(self.settings))
        self.assertEqual(os.readlink(self.settings), real)
        self.assertTrue(json.loads(raw(real))["extraKnownMarketplaces"][KM]["autoUpdate"])
        self.assertEqual((len(self.backups()), os.listdir(dots)), (1, ["claude.json"]), "사본은 ~/.claude 에 · 남의 저장소에는 안 만듦")
        self.assertIn(real, lines)

    def test_a_mark_that_cannot_be_written_does_not_stop_the_rest(self):
        dump(os.path.join(self.tmp, "blocked"), "파일")
        self.env["XDG_STATE_HOME"] = os.path.join(self.tmp, "blocked")
        au.turn_on(self.root)
        self.assertEqual(self.state(), "on")
        os.remove(self.settings)
        self.assertEqual(len(au.remember_no(self.root)), 1)

    # ---------- 관리자 설정 ----------

    def check_managed(self):
        self.assertEqual(self.state(), "managed")
        lines = "\n".join(au.turn_on(self.root))
        self.assertIn("관리자", lines)
        self.assertFalse(os.path.exists(self.settings))
        self.assertIsNone(self.marked())

    def test_managed_file(self):
        dump(os.path.join(self.admin, "managed-settings.json"), {"extraKnownMarketplaces": {KM: {"source": SOURCES[KM]}}})
        self.check_managed()

    def test_managed_drop_in(self):
        dump(os.path.join(self.admin, "managed-settings.d", "50-x.json"), {"extraKnownMarketplaces": {KM: {"source": SOURCES[KM], "autoUpdate": False}}})
        self.check_managed()

    def test_managed_by_the_console(self):
        dump(os.path.join(self.config, "remote-settings.json"), {"extraKnownMarketplaces": {KM: {"source": SOURCES[KM]}}})
        self.check_managed()

    def test_managed_by_mdm(self):
        import plistlib
        path = os.path.join(self.tmp, "mdm.plist")
        with open(path, "wb") as f:
            plistlib.dump({"extraKnownMarketplaces": {KM: {"source": SOURCES[KM]}}}, f)
        au.MANAGED_PLISTS = [path]
        self.check_managed()

    def test_managed_as_claude_code_recorded_it(self):
        self.known(KM, declaredByManagedSettings=True)
        self.check_managed()

    def test_managed_one_of_two_leaves_the_other(self):
        self.install([KM, TP])
        dump(os.path.join(self.admin, "managed-settings.json"), {"extraKnownMarketplaces": {KM: {"source": SOURCES[KM]}}})
        au.turn_on(self.root)
        self.assertEqual(list(self.read()["extraKnownMarketplaces"]), [TP])

    def test_managed_and_already_on_is_on(self):
        dump(os.path.join(self.admin, "managed-settings.json"), {"extraKnownMarketplaces": {KM: {"source": SOURCES[KM], "autoUpdate": True}}})
        self.assertEqual(self.state(), "on")

    # ---------- 묻지 않는 곳 ----------

    def check_silent(self, root, state):
        r = au.ask(root)
        self.assertEqual((r["state"], r["question"]), (state, ""))
        au.turn_on(root)
        self.assertFalse(os.path.exists(self.settings))
        self.assertIsNone(self.marked())

    def test_git_clone(self):
        clone = os.path.join(self.tmp, "clone")
        os.makedirs(os.path.join(clone, ".git"))
        self.check_silent(clone, "not-plugin")
        os.makedirs(os.path.join(self.root, ".git"))   # 캐시 안이어도 .git 이 있으면 git 으로 올리는 것
        self.check_silent(self.root, "not-plugin")

    def test_project_install(self):
        root = os.path.join(self.work, ".claude")
        os.makedirs(root)
        self.check_silent(root, "not-plugin")

    def test_codex(self):
        self.env["CODEX_THREAD_ID"] = "x"
        self.check_silent(self.root, "not-claude")
        self.env["CLAUDECODE"] = "1"   # Claude Code 안에서 Codex 값이 섞여 온 것은 Claude Code
        self.assertEqual(self.state(), "ask")
        self.check_silent(os.path.join(self.home, ".codex", "plugins", "cache", KM, "km", "2.0.0"), "not-claude")

    def test_unknown_without_records(self):
        os.remove(os.path.join(self.plugins, "known_marketplaces.json"))
        self.check_silent(self.root, "unknown")
        self.install([KM])
        os.remove(os.path.join(self.plugins, "installed_plugins.json"))
        self.check_silent(self.root, "unknown")

    def test_an_error_inside_never_reaches_the_caller(self):   # 셋업이 import 해서 부른다
        def boom(*a):
            raise PermissionError("x")

        real, au.all_docs = au.all_docs, boom
        self.addCleanup(setattr, au, "all_docs", real)
        self.assertEqual(self.state(), "unknown")
        self.assertIn("Marketplaces", au.turn_on(self.root)[-1])
        au.look, look = boom, au.look
        self.addCleanup(setattr, au, "look", look)
        self.assertEqual(len(au.remember_no(self.root)), 1)
        self.assertEqual(self.marked(), "no")

    def test_the_higher_managed_source_wins(self):
        dump(os.path.join(self.admin, "managed-settings.json"), {"extraKnownMarketplaces": {KM: {"source": SOURCES[KM], "autoUpdate": True}}})
        dump(os.path.join(self.config, "remote-settings.json"), {"extraKnownMarketplaces": {KM: {"source": SOURCES[KM], "autoUpdate": False}}})
        self.assertEqual(self.state(), "managed")

    def test_off_by_env(self):
        for name in ("DISABLE_AUTOUPDATER", "DISABLE_UPDATES", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"):
            with self.subTest(name):
                self.env[name] = "1"
                self.check_silent(self.root, "off-by-env")
                self.assertIn(name, au.turn_on(self.root)[0])
                self.env["FORCE_AUTOUPDATE_PLUGINS"] = "1"
                self.assertEqual(self.state(), "ask")
                del self.env[name], self.env["FORCE_AUTOUPDATE_PLUGINS"]
        self.env["DISABLE_AUTOUPDATER"] = "0"
        self.assertEqual(self.state(), "ask")
        self.env["DISABLE_AUTOUPDATER"], self.env["CLAUDE_CODE_AUTOUPDATER_DISABLED_BY_HOST"] = "1", "1"
        self.assertEqual(self.state(), "ask", "앱이 Claude Code 판만 붙든 것은 플러그인을 안 끔")

    def test_off_by_the_env_block_of_a_settings_file(self):
        dump(self.settings, {"env": {"DISABLE_AUTOUPDATER": "1"}})
        before = raw(self.settings)
        self.assertEqual(self.state(), "off-by-env")
        au.turn_on(self.root)
        self.assertEqual(raw(self.settings), before)

    def test_off_by_the_old_global_switch(self):
        path = os.path.join(self.home, ".claude.json")
        dump(path, {"autoUpdates": False})
        self.assertEqual(self.state(), "off-by-env")
        dump(path, {"autoUpdates": False, "installMethod": "native", "autoUpdatesProtectedForNative": True})
        self.assertEqual(self.state(), "ask")

    # ---------- 옮긴 폴더 · 명령줄 ----------

    def test_moved_folders(self):
        moved = os.path.join(self.tmp, "cfg")
        shutil.move(self.config, moved)
        self.env["CLAUDE_CONFIG_DIR"] = moved
        self.root = os.path.join(moved, "plugins", "cache", KM, "km", "2.0.0")
        self.assertEqual(self.state(), "ask")
        au.turn_on(self.root)
        self.assertTrue(os.path.isfile(os.path.join(moved, "settings.json")))
        self.assertFalse(os.path.exists(self.config))
        elsewhere = os.path.join(self.tmp, "plug")
        shutil.move(os.path.join(moved, "plugins"), elsewhere)
        os.remove(os.path.join(moved, "settings.json"))
        os.remove(au.mark_path())
        self.env["CLAUDE_CODE_PLUGIN_CACHE_DIR"] = elsewhere
        self.root = os.path.join(elsewhere, "cache", KM, "km", "2.0.0")
        self.assertEqual(self.state(), "ask")

    def run_cli(self, *args, script=SCRIPT):
        p = subprocess.run([sys.executable, "-I", "-B", script, *args], cwd=self.work, env=self.env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        return p.stdout.splitlines()

    def test_command_line(self):
        # 다른 프로세스라 이 컴퓨터의 관리자 설정도 보인다 — 가짜 마켓 이름이 아니라 KM 것만 쓰므로 겹치지 않는다
        out = self.run_cli("check", "--root", self.root)
        self.assertEqual([x.split("=")[0] for x in out], ["AUTOUPDATE", "QUESTION", "YES", "YES_WHY", "NO", "NO_WHY"])
        self.assertEqual(out[0], "AUTOUPDATE=ask")
        self.assertIn("켰습니다", self.run_cli("yes", "--root", self.root)[0])
        self.assertEqual(self.run_cli("check", "--root", self.root), ["AUTOUPDATE=on"])
        os.remove(self.settings)
        self.assertEqual(len(self.run_cli("no", "--root", self.root)), 1)
        self.assertEqual(self.run_cli("check", "--root", self.root), ["AUTOUPDATE=answered"])

    def test_command_line_finds_its_own_plugin_folder(self):
        scripts = os.path.join(self.root, "scripts")
        os.makedirs(scripts)
        for name in ("km_autoupdate.py", "km_memory_bank.py"):
            shutil.copy(os.path.join(os.path.dirname(SCRIPT), name), scripts)
        self.assertEqual(self.run_cli("check", script=os.path.join(scripts, "km_autoupdate.py"))[0], "AUTOUPDATE=ask")

    # ---------- /km:km-update 의 글 ----------

    def test_the_update_command_asks_the_way_it_is_written(self):
        """명령 글의 블록을 Claude Code 처럼 자리만 바꿔 넣고 두 셸에서 친다. 대본이 없는 자리(프로젝트 설치 · 안 바꿔 주는 곳)에서는 조용하다."""
        with open(os.path.join(REPO, "commands", "km-update.md"), encoding="utf-8") as f:
            text = f.read()
        [block] = [b for b in re.findall(r"(?ms)^```bash\n(.*?)^```", text) if "km_autoupdate.py" in b]
        scripts = os.path.join(self.root, "scripts")
        os.makedirs(scripts)
        for name in ("km_autoupdate.py", "km_memory_bank.py"):
            shutil.copy(os.path.join(os.path.dirname(SCRIPT), name), scripts)
        for shell in filter(shutil.which, ("bash", "zsh")):
            for root, first in ((self.root, "AUTOUPDATE=ask"), (os.path.join(self.work, ".claude"), "AUTOUPDATE=not-plugin"), (None, "AUTOUPDATE=not-plugin")):
                with self.subTest(shell=shell, root=root):
                    p = subprocess.run([shell, "-c", block.replace("${CLAUDE_PLUGIN_ROOT}", root) if root else block], cwd=self.work, env=self.env, capture_output=True, encoding="utf-8")
                    self.assertEqual((p.returncode, p.stderr, p.stdout.splitlines()[0]), (0, "", first))
        for line in ("km_autoupdate.py\" yes", "«아니오»를 골랐으면", "답이 없으면 아무것도 고치지 않고", "claude -p"):
            self.assertIn(line, text)
        self.assertIn("AskUserQuestion", text.split("---")[1])
        self.assertFalse(os.path.exists(self.settings))


if __name__ == "__main__":
    unittest.main()
