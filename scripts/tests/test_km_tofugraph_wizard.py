#!/usr/bin/env python3
"""km_tofugraph_wizard.py 시험 — 모델 호출 0 · 실제 검색 서버 접촉 0.

검색 서버 확인은 이 시험이 띄운 임시 서버(빈 포트)와 닫힌 포트로만 본다. Claude Code 는 가짜 실행 파일.
실행: python3 -I -B scripts/tests/test_km_tofugraph_wizard.py
"""
import http.server
import importlib.util
import json
import os
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "km_tofugraph_wizard.py")
COMMAND = os.path.join(os.path.dirname(os.path.dirname(HERE)), "commands", "tofugraph.md")

spec = importlib.util.spec_from_file_location("km_tofugraph_wizard", SCRIPT)
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Health(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/health" else 404)
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *a):
        pass


def fake_claude(dirname, version_line):
    exe = os.path.join(dirname, "claude")
    with open(exe, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\necho '%s'\n" % version_line)
    os.chmod(exe, os.stat(exe).st_mode | stat.S_IXUSR)
    return {"PATH": dirname + os.pathsep + "/usr/bin:/bin"}


class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="km-wiz-test-")
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name

    def test_python(self):
        self.assertEqual(W.check_python((3, 12, 1))["level"], "OK")
        self.assertEqual(W.check_python((3, 8, 9))["level"], "FAIL")

    def test_disk_warns_and_never_offers_to_delete(self):
        self.assertEqual(W.check_disk(self.d, free_mb=W.MIN_FREE_MB)["level"], "OK")
        low = W.check_disk(self.d, free_mb=10)
        self.assertEqual(low["level"], "WARN")
        self.assertIn("지우지 않습니다", low["fix"])

    def test_claude_version_boundary(self):
        for line, level in (("2.1.293 (Claude Code)", "OK"), ("2.1.292 (Claude Code)", "WARN"),
                            ("3.0.0 (Claude Code)", "OK"), ("no number", "WARN")):
            sub = os.path.join(self.d, level + str(len(line)))
            os.makedirs(sub, exist_ok=True)
            self.assertEqual(W.check_claude(fake_claude(sub, line))["level"], level, line)

    def test_claude_missing_is_info_not_fail(self):
        r = W.check_claude({"PATH": os.path.join(self.d, "nowhere")})
        self.assertEqual(r["level"], "INFO")
        self.assertIn("api-sdk", r["text"])

    def test_vault(self):
        self.assertEqual(W.check_vault("")["level"], "FAIL")
        self.assertEqual(W.check_vault(os.path.join(self.d, "none"))["level"], "FAIL")
        v = os.path.join(self.d, "vault")
        os.makedirs(os.path.join(v, ".obsidian"))
        with open(os.path.join(v, ".obsidian", "hidden.md"), "w") as f:
            f.write("x")
        self.assertEqual(W.check_vault(v)["level"], "WARN")            # 숨은 폴더의 md 는 세지 않는다
        with open(os.path.join(v, "a.md"), "w") as f:
            f.write("# a")
        r = W.check_vault(v)
        self.assertEqual((r["level"], "1장" in r["text"]), ("OK", True))

    def test_local_index(self):
        self.assertEqual(W.check_local_index("v", probe=lambda v: (True, {"db_exists": True}))["level"], "OK")
        self.assertEqual(W.check_local_index("v", probe=lambda v: (True, {"db_exists": False}))["level"], "INFO")
        self.assertEqual(W.check_local_index("v", probe=lambda v: (True, None))["level"], "WARN")
        self.assertEqual(W.check_local_index("v", probe=lambda v: (False, None))["level"], "INFO")

    def test_local_index_real_script_on_empty_vault(self):
        v = os.path.join(self.d, "v2")
        os.makedirs(v)
        ran, st = W.local_index_status(v)
        if ran:                                                     # 곁 대본이 있는 저장소에서만
            self.assertIsInstance(st, dict)
            self.assertIn("db_exists", st)

    def test_sample(self):
        it, p = W.check_sample((os.path.join(self.d, "nope"), self.d))
        self.assertEqual((it["level"], p), ("OK", self.d))
        it, p = W.check_sample((os.path.join(self.d, "nope"),))
        self.assertEqual((it["level"], p), ("INFO", None))

    def test_server_up_and_down(self):
        srv = http.server.HTTPServer(("127.0.0.1", 0), Health)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            up = W.check_server("http://127.0.0.1:%d" % srv.server_address[1])
        finally:
            srv.shutdown()
            srv.server_close()
        self.assertEqual(up["level"], "OK")
        down = W.check_server("http://127.0.0.1:%d" % free_port())
        self.assertEqual(down["level"], "INFO")                      # 서버가 꺼져 있어도 실패가 아니다
        self.assertIn("계속 동작", down["text"])


class Backend(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="km-wiz-test-")
        self.addCleanup(self.tmp.cleanup)
        self.cfg = os.path.join(self.tmp.name, "km-config.json")

    def test_set_writes_only_the_mode_name_and_keeps_the_rest(self):
        before = {"storage": {"primary": "obsidian"}, "graphrag": {"other": 1}}
        with open(self.cfg, "w", encoding="utf-8") as f:
            json.dump(before, f)
        W.set_backend(self.cfg, "subscription-cli")
        with open(self.cfg, encoding="utf-8") as f:
            after = json.load(f)
        self.assertEqual(after, {"storage": {"primary": "obsidian"},
                                 "graphrag": {"other": 1, "deepQueryBackend": "subscription-cli"}})
        self.assertFalse(os.path.exists(self.cfg + ".tmp"))

    def test_set_creates_missing_file_and_switches(self):
        W.set_backend(self.cfg, "api-sdk")
        self.assertEqual(W.get_backend(W.read_config(self.cfg)), "api-sdk")
        W.set_backend(self.cfg, "subscription-cli")
        self.assertEqual(W.get_backend(W.read_config(self.cfg)), "subscription-cli")

    def test_unknown_mode_is_refused_and_file_untouched(self):
        with self.assertRaises(ValueError):
            W.set_backend(self.cfg, "pool")
        self.assertFalse(os.path.exists(self.cfg))

    def test_unknown_value_in_file_reads_as_not_chosen(self):
        self.assertIsNone(W.get_backend({"graphrag": {"deepQueryBackend": "something-else"}}))
        self.assertIsNone(W.get_backend({"graphrag": "x"}))

    def test_nothing_key_shaped_is_written_even_when_env_has_one(self):
        env = dict(os.environ, ANTHROPIC_API_KEY="decoy-not-a-key")
        p = subprocess.run([sys.executable, "-I", "-B", SCRIPT, "backend", "--config", self.cfg, "--set", "api-sdk"],
                           capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr[-300:])
        with open(self.cfg, encoding="utf-8") as f:
            body = f.read()
        self.assertNotIn("decoy-not-a-key", body + p.stdout)
        self.assertNotIn("ANTHROPIC", body)

    def test_broken_config_is_reported_not_overwritten(self):
        with open(self.cfg, "w", encoding="utf-8") as f:
            f.write("{broken")
        p = subprocess.run([sys.executable, "-I", "-B", SCRIPT, "backend", "--config", self.cfg, "--set", "api-sdk"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 2)
        with open(self.cfg, encoding="utf-8") as f:
            self.assertEqual(f.read(), "{broken")


class Consent(unittest.TestCase):
    """4단계 동의 기록 — 길 이름만으로는 켜지지 않고, 고지문이나 길이 바뀌면 꺼진다."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="km-wiz-test-")
        self.addCleanup(self.tmp.cleanup)
        self.cfg = os.path.join(self.tmp.name, "km-config.json")

    def state(self):
        return W.consent_state(W.read_config(self.cfg))

    def test_backend_name_alone_is_not_consent(self):
        self.assertEqual(W.consent_state({}), (False, "no_backend"))
        W.set_backend(self.cfg, "subscription-cli")
        self.assertEqual(self.state(), (False, "no_record"))

    def test_agree_needs_the_current_notice_digest(self):
        W.set_backend(self.cfg, "subscription-cli")
        for bad in (None, "", "0" * 16, W.notice_digest("api-sdk")):
            with self.assertRaises(W.ConsentRefused):
                W.set_consent(self.cfg, True, bad)
            self.assertEqual(self.state(), (False, "no_record"))
        W.set_consent(self.cfg, True, W.notice_digest("subscription-cli"))
        self.assertEqual(self.state(), (True, "ok"))

    def test_agree_without_a_backend_is_refused_and_writes_nothing(self):
        with self.assertRaises(W.ConsentRefused):
            W.set_consent(self.cfg, True, W.notice_digest("api-sdk"))
        self.assertFalse(os.path.exists(self.cfg))

    def test_decline_turns_it_off_and_keeps_the_backend_name(self):
        W.set_backend(self.cfg, "api-sdk")
        W.set_consent(self.cfg, True, W.notice_digest("api-sdk"))
        W.set_consent(self.cfg, False)
        self.assertEqual(self.state(), (False, "declined"))
        self.assertEqual(W.get_backend(W.read_config(self.cfg)), "api-sdk")

    def test_switching_the_backend_voids_the_old_consent(self):
        W.set_backend(self.cfg, "subscription-cli")
        W.set_consent(self.cfg, True, W.notice_digest("subscription-cli"))
        W.set_backend(self.cfg, "api-sdk")                      # 무료 길에 한 동의로 유료 길이 켜지면 안 된다
        self.assertEqual(self.state(), (False, "mode_changed"))

    def test_a_changed_notice_voids_the_old_consent(self):
        W.set_backend(self.cfg, "subscription-cli")
        W.set_consent(self.cfg, True, W.notice_digest("subscription-cli"))
        old = W.NOTICE_COMMON
        self.addCleanup(setattr, W, "NOTICE_COMMON", old)
        W.NOTICE_COMMON = old + ("새로 더한 고지 한 줄.",)
        self.assertEqual(self.state(), (False, "notice_changed"))
        W.NOTICE_COMMON = old
        self.assertEqual(self.state(), (True, "ok"))

    def test_hand_written_records_do_not_pass(self):
        d = W.notice_digest("api-sdk")
        for rec in (True, "yes", {"agreed": "true", "mode": "api-sdk", "notice": d},
                    {"agreed": 1, "mode": "api-sdk", "notice": d}, {"agreed": True, "mode": "api-sdk"},
                    {"agreed": True, "notice": d}):
            cfg = {"graphrag": {"deepQueryBackend": "api-sdk", "deepQueryConsent": rec}}
            self.assertFalse(W.consent_state(cfg)[0], rec)

    def test_record_holds_only_three_plain_fields_and_keeps_the_rest(self):
        with open(self.cfg, "w", encoding="utf-8") as f:
            json.dump({"storage": {"primary": "obsidian"}, "graphrag": {"other": 1}}, f)
        W.set_backend(self.cfg, "api-sdk")
        W.set_consent(self.cfg, True, W.notice_digest("api-sdk"))
        cfg = W.read_config(self.cfg)
        self.assertEqual(cfg["storage"], {"primary": "obsidian"})
        self.assertEqual(cfg["graphrag"], {"other": 1, "deepQueryBackend": "api-sdk", "deepQueryConsent": {
            "agreed": True, "mode": "api-sdk", "notice": W.notice_digest("api-sdk")}})

    def test_cli_round_trip_uses_the_digest_the_notice_printed(self):
        def run(*args):
            return subprocess.run([sys.executable, "-I", "-B", SCRIPT] + list(args),
                                  capture_output=True, text=True, timeout=60)
        self.assertEqual(run("backend", "--config", self.cfg, "--set", "subscription-cli").returncode, 0)
        out = run("notice", "--mode", "subscription-cli").stdout.splitlines()
        self.assertTrue(out[-1].startswith("고지문 지문: "), out[-1])
        digest = out[-1].split(": ", 1)[1]
        self.assertEqual(digest, W.notice_digest("subscription-cli"))
        p = run("consent", "--config", self.cfg)
        self.assertIn("= off", p.stdout)
        p = run("consent", "--config", self.cfg, "--agree", "0" * 16)
        self.assertEqual(p.returncode, 2)
        self.assertIn("= off", run("consent", "--config", self.cfg).stdout)
        p = run("consent", "--config", self.cfg, "--agree", digest)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("= on", p.stdout)
        p = run("consent", "--config", self.cfg, "--decline")
        self.assertIn("= off", p.stdout)

    def test_diagnose_says_calls_are_off_until_consent(self):
        W.set_backend(self.cfg, "subscription-cli")
        it = W.check_backend(W.read_config(self.cfg))
        self.assertEqual(it["level"], "INFO")
        self.assertIn("꺼져 있습니다", it["text"])
        W.set_consent(self.cfg, True, W.notice_digest("subscription-cli"))
        self.assertEqual(W.check_backend(W.read_config(self.cfg))["level"], "OK")


class Notice(unittest.TestCase):
    def test_both_modes_say_build_calls_no_model_and_what_is_sent(self):
        for mode in W.MODES:
            text = "\n".join(W.notice(mode))
            self.assertIn("구축은 모델을 부르지 않습니다", text)
            self.assertIn("발췌 조각", text)
            self.assertIn("Claude 호출(보충 질의 만들기)은 최대 %d번" % W.DEEP_MAX_CALLS, text)
            self.assertIn("위 횟수에 들어가지 않습니다", text)                  # 재순위 채점은 따로 센다
            self.assertNotIn("이 컴퓨터 안에서", text)                      # 재순위는 검색 서버에서 한다
            self.assertIn("다시 부르지 않고", text)
            self.assertIn(W.RERANKER, text)
            self.assertIn(mode, text)

    def test_notice_states_excerpt_and_server_ceilings(self):
        for mode in W.MODES:
            text = "\n".join(W.notice(mode))
            for s in ("노트 하나에 최대 1,199자", "노트 최대 5개", "최대 10개", "가림 처리 없이",
                      "검색 요청 최대 5번", "재순위 요청 최대 8번", "보충 질의", "노트 속 낱말",
                      "노트 경로와 본문은 그 서버로 보내지 않습니다"):
                self.assertIn(s, text, s)

    def test_notice_numbers_equal_the_deep_search_scripts(self):
        """고지문의 숫자가 실제로 보내는 쪽 대본의 상수와 같은가(대본이 없는 판에서는 건너뜀)."""
        import ast
        deep = os.path.join(os.path.dirname(SCRIPT), "km_deep.py")
        if not os.path.isfile(deep):
            self.skipTest("km_deep.py 가 이 판에 없음")
        consts = {}
        with open(deep, encoding="utf-8") as f:
            for node in ast.parse(f.read()).body:
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                        and isinstance(node.value, ast.Constant):
                    consts[node.targets[0].id] = node.value.value
        self.assertEqual(consts["EXCERPT_NOTES_ROUND1"], W.EXCERPT_NOTES_FIRST)
        self.assertEqual(consts["EXCERPT_NOTES_ROUND1"] + consts["EXCERPT_NOTES_ADDED_ROUND2"], W.EXCERPT_NOTES_SECOND)
        self.assertEqual(consts["EXCERPT_CHARS_PER_NOTE"], W.EXCERPT_CHARS_PER_NOTE)
        self.assertEqual(consts["RERANK_MAX_REQUESTS"], W.SERVER_RERANK_MAX)

    def test_subscription_notice_says_no_silent_paid_fallback(self):
        text = "\n".join(W.notice("subscription-cli"))
        self.assertIn("자동으로 넘어가지 않습니다", text)
        self.assertIn("한도", text)

    def test_api_notice_says_paid_and_key_not_stored(self):
        text = "\n".join(W.notice("api-sdk"))
        self.assertIn("유료", text)
        self.assertIn("열쇠를 적지 않습니다", text)

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            W.notice("pool")


class DiagnoseEndToEnd(unittest.TestCase):
    def test_cli_json_on_a_temp_vault_with_closed_port(self):
        with tempfile.TemporaryDirectory(prefix="km-wiz-test-") as d:
            v = os.path.join(d, "vault")
            os.makedirs(v)
            with open(os.path.join(v, "a.md"), "w") as f:
                f.write("# a")
            env = dict(fake_claude(d, "2.1.300 (Claude Code)"), HOME=d)
            p = subprocess.run([sys.executable, "-I", "-B", SCRIPT, "diagnose", "--vault", v, "--format", "json",
                                "--api", "http://127.0.0.1:%d" % free_port()],
                               capture_output=True, text=True, env=env, timeout=120)
            self.assertEqual(p.returncode, 0, p.stderr[-300:])
            rep = json.loads(p.stdout)
            levels = {i["name"]: i["level"] for i in rep["items"]}
            self.assertEqual(rep["version"], "2.0.0")
            self.assertEqual((levels["vault"], levels["claude"], levels["server"], levels["backend"]),
                             ("OK", "OK", "INFO", "INFO"))
            self.assertEqual(rep["fails"], 0)

    def test_missing_vault_fails_with_rc_1(self):
        p = subprocess.run([sys.executable, "-I", "-B", SCRIPT, "diagnose", "--vault", "/nonexistent-km-vault",
                            "--api", "http://127.0.0.1:%d" % free_port()], capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 1)
        self.assertIn("[FAIL]", p.stdout)


class CommandDocument(unittest.TestCase):
    """명령 문서가 마법사 다섯 단계와 지켜야 할 말을 담고 있는가(문서와 대본이 따로 놀지 않게)."""

    def setUp(self):
        with open(COMMAND, encoding="utf-8") as f:
            self.doc = f.read()

    def test_steps_and_helpers_are_named(self):
        for s in ("1단계", "2단계", "3단계", "4단계", "5단계", "km_tofugraph_wizard.py", "tofugraph.sh",
                  "subscription-cli", "api-sdk", W.VERSION):
            self.assertIn(s, self.doc, s)

    def test_document_states_the_same_call_ceiling_as_the_notice(self):
        self.assertEqual(W.DEEP_MAX_CALLS, 2)
        self.assertIn("최대 %d번" % W.DEEP_MAX_CALLS, self.doc)
        for s in ("노트 하나에 최대 1,199자", "노트 최대 %d개" % W.EXCERPT_NOTES_FIRST, "최대 %d개" % W.EXCERPT_NOTES_SECOND,
                  "검색 요청 최대 %d번" % W.SERVER_SEARCH_MAX, "재순위 요청 최대 %d번" % W.SERVER_RERANK_MAX):
            self.assertIn(s, self.doc, s)

    def test_document_tells_how_to_record_the_answer_and_that_a_backend_is_not_consent(self):
        for s in ("consent --config ./km-config.json --agree", "consent --config ./km-config.json --decline",
                  "길을 골랐다는 것은 동의가 아니다", "사용자를 대신해 동의하지 않는다"):
            self.assertIn(s, self.doc, s)

    def test_document_says_to_answer_in_korean_and_show_the_notice_as_printed(self):
        self.assertIn("사용자에게 하는 말은 한국어로 한다", self.doc)
        self.assertIn("고지문은 찍힌 글 그대로 보여 준다", self.doc)

    def test_old_verbs_still_documented(self):
        for verb in ("build", "search", "status", "heal", "auto", "guard-set", "doctor"):
            self.assertIn("/km:tofugraph " + verb, self.doc, verb)

    def test_document_does_not_tell_anyone_to_use_bare_or_store_a_key(self):
        for line in self.doc.splitlines():
            if "--bare" in line:
                self.assertRegex(line, "쓰지 않|금지|붙이지 않")
        self.assertNotRegex(self.doc, r"sk-ant-[A-Za-z0-9]")


if __name__ == "__main__":
    unittest.main(verbosity=1)
