#!/usr/bin/env python3
"""km_llm_transport.py 시험 — 실제 모델 호출 0.

`claude` 는 가짜(stub) 실행 파일로 바꿔 끼운다: 받은 인자와 환경 «이름»(값은 적지 않음)을 파일에 남기고
정해 둔 stream-json 한 줄을 낸다. SDK 는 가짜 클라이언트로 바꿔 끼운다.
실행: python3 -I -B scripts/tests/test_km_llm_transport.py
"""
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "km_llm_transport.py")


def load():
    spec = importlib.util.spec_from_file_location("km_llm_transport", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


T = load()

STUB = r'''#!/usr/bin/env python3
import json, os, sys
rec = os.environ["KM_STUB_RECORD"]
with open(rec, "a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "env_names": sorted(os.environ), "stdin_len": len(sys.stdin.buffer.read())}) + "\n")
sys.stdout.write(os.environ.get("KM_STUB_OUT", ""))
sys.exit(int(os.environ.get("KM_STUB_RC", "0")))
'''

DECOY = {"ANTHROPIC_API_KEY": "decoy-not-a-key", "ANTHROPIC_AUTH_TOKEN": "decoy-not-a-token",
         "ANTHROPIC_BASE_URL": "http://127.0.0.1:9", "CLAUDE_CODE_SOMETHING": "1", "CLAUDECODE": "1"}


def line(**kw):
    base = {"type": "result", "subtype": "success", "is_error": False, "num_turns": 1,
            "result": "answer", "stop_reason": "end_turn", "usage": {"input_tokens": 11, "output_tokens": 3}}
    base.update(kw)
    return json.dumps({"type": "system"}) + "\n" + json.dumps(base) + "\n"


class Stub:
    def __init__(self, out=None, rc=0):
        self.dir = tempfile.TemporaryDirectory(prefix="km-llm-test-")
        self.exe = os.path.join(self.dir.name, "claude")
        with open(self.exe, "w", encoding="utf-8") as f:
            f.write(STUB.replace("#!/usr/bin/env python3", "#!" + sys.executable, 1))
        os.chmod(self.exe, os.stat(self.exe).st_mode | stat.S_IXUSR)
        self.record = os.path.join(self.dir.name, "record.jsonl")
        self.environ = dict(DECOY)
        self.environ.update({"PATH": self.dir.name + os.pathsep + os.environ.get("PATH", ""),
                             "KM_STUB_RECORD": self.record, "KM_STUB_OUT": line() if out is None else out,
                             "KM_STUB_RC": str(rc)})

    def calls(self):
        if not os.path.exists(self.record):
            return []
        with open(self.record, encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]

    def close(self):
        self.dir.cleanup()


class SubscriptionPath(unittest.TestCase):
    def setUp(self):
        self.s = Stub()
        self.addCleanup(self.s.close)

    def test_one_call_ok(self):
        r = T.call("subscription-cli", "hello", environ=self.s.environ)
        self.assertEqual((r["state"], r["text"], r["mode"]), ("ok", "answer", "subscription-cli"))
        self.assertEqual(r["usage"], {"input_tokens": 11, "output_tokens": 3})
        calls = self.s.calls()
        self.assertEqual(len(calls), 1)                       # 한 번 부르기 = 프로세스 한 번
        self.assertEqual(calls[0]["stdin_len"], 5)            # 프롬프트는 표준 입력으로

    def test_child_env_has_no_key_or_address(self):
        T.call_subscription("x", environ=self.s.environ)
        names = set(self.s.calls()[0]["env_names"])
        for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDECODE", "CLAUDE_CODE_SOMETHING"):
            self.assertNotIn(k, names)
        for k in T.LOCK_ENV:                                  # «다시 보내지 않기» 값은 들어 있다
            self.assertIn(k, names)

    def test_env_check_would_catch_a_missing_drop(self):
        """보호 줄을 지운 판에서는 열쇠 이름이 자식 환경에 보인다 — 위 시험이 그 판을 잡는다는 증거."""
        saved = T.DROP_KEYS
        T.DROP_KEYS = tuple(k for k in saved if not k.startswith("ANTHROPIC_"))
        try:
            T.call_subscription("x", environ=self.s.environ)
        finally:
            T.DROP_KEYS = saved
        self.assertIn("ANTHROPIC_API_KEY", self.s.calls()[0]["env_names"])

    def test_bare_never_in_argv(self):
        T.call_subscription("x", environ=self.s.environ)
        argv = self.s.calls()[0]["argv"]
        self.assertNotIn("--bare", argv)
        self.assertEqual(argv[0], "-p")
        self.assertIn("--no-session-persistence", argv)

    def test_bare_in_extra_args_is_refused_before_any_call(self):
        for extra in (["--bare"], ["--bare=1"], ["--verbose", "--bare"]):
            with self.assertRaises(T.TransportRefused):
                T.call_subscription("x", environ=self.s.environ, extra_args=extra)
        self.assertEqual(self.s.calls(), [])                  # 거절 = 프로세스 0

    def test_bare_guard_would_catch_a_missing_rule(self):
        saved = T.FORBIDDEN_ARGS
        T.FORBIDDEN_ARGS = ()
        try:
            T.call_subscription("x", environ=self.s.environ, extra_args=["--bare"])
        finally:
            T.FORBIDDEN_ARGS = saved
        self.assertIn("--bare", self.s.calls()[0]["argv"])

    def test_claude_not_found(self):
        env = dict(self.s.environ, PATH="/nonexistent-km-path")
        r = T.call_subscription("x", environ=env)
        self.assertEqual((r["state"], r["detail"]), ("unavailable", "claude_not_found"))
        self.assertEqual(self.s.calls(), [])

    def test_spawn_failure_is_a_state_not_an_exception(self):
        def boom(*a):
            raise OSError("cannot exec")
        r = T.call_subscription("x", environ=self.s.environ, run=boom)
        self.assertEqual((r["state"], r["detail"], r["text"]), ("unavailable", "spawn_failed", ""))

    def test_unknown_mode_refused(self):
        with self.assertRaises(T.TransportRefused):
            T.call("pool", "x", environ=self.s.environ)
        self.assertEqual(self.s.calls(), [])


class CliClassification(unittest.TestCase):
    def check(self, out, state, rc=0):
        s = Stub(out=out, rc=rc)
        self.addCleanup(s.close)
        r = T.call_subscription("x", environ=s.environ)
        self.assertEqual(r["state"], state, r)
        return r

    def test_resent_is_not_an_answer(self):
        r = self.check(line(num_turns=2), "resent")
        self.assertEqual(r["text"], "")

    def test_refusal(self):
        self.assertEqual(self.check(line(stop_reason="refusal", result=""), "refused")["text"], "")

    def test_empty(self):
        self.check(line(result="  "), "empty")

    def test_truncated_keeps_text(self):
        self.assertEqual(self.check(line(stop_reason="max_tokens"), "truncated")["text"], "answer")

    def test_error_line(self):
        r = self.check(line(is_error=True, subtype="error_during_execution", api_error="rate_limit"), "error", rc=1)
        self.assertEqual((r["detail"], r["text"]), ("rate_limit", ""))

    def test_error_detail_never_carries_free_text(self):
        r = self.check(line(is_error=True, api_error="some long message with spaces"), "error")
        self.assertEqual(r["detail"], "error")

    def test_no_result_line(self):
        self.check("not json\n", "error", rc=1)

    def test_timeout_is_unknown_delivery(self):
        r = T.call_subscription("x", claude_bin="/bin/echo", run=lambda *a: (None, "", True))
        self.assertEqual(r["state"], "timeout")


class FakeBlock:
    def __init__(self, text):
        self.type, self.text = "text", text


class FakeMsg:
    def __init__(self, text="answer", stop="end_turn"):
        self.content = [FakeBlock(text)] if text is not None else []
        self.stop_reason = stop
        self.usage = type("U", (), {"input_tokens": 7, "output_tokens": 2})()


class FakeClient:
    def __init__(self, msg=None, exc=None):
        self.calls, self.msg, self.exc = [], msg or FakeMsg(), exc
        self.messages = self

    def create(self, **kw):
        self.calls.append(kw)
        if self.exc:
            raise self.exc
        return self.msg


class ApiPath(unittest.TestCase):
    def test_one_request_ok(self):
        c = FakeClient()
        r = T.call("api-sdk", "hello", "claude-haiku-5-5", client_factory=lambda: c)
        self.assertEqual((r["state"], r["text"], r["mode"]), ("ok", "answer", "api-sdk"))
        self.assertEqual(r["usage"], {"input_tokens": 7, "output_tokens": 2})
        self.assertEqual(len(c.calls), 1)
        self.assertEqual(c.calls[0]["messages"], [{"role": "user", "content": "hello"}])
        self.assertEqual(c.calls[0]["model"], "claude-haiku-5-5")

    def test_error_is_not_retried_and_text_not_copied(self):
        c = FakeClient(exc=RuntimeError("secret-looking message"))
        r = T.call_api("x", client_factory=lambda: c)
        self.assertEqual((r["state"], r["detail"], len(c.calls)), ("error", "RuntimeError", 1))

    def test_refusal_and_truncation(self):
        self.assertEqual(T.call_api("x", client_factory=lambda: FakeClient(FakeMsg("", "refusal")))["state"], "refused")
        r = T.call_api("x", client_factory=lambda: FakeClient(FakeMsg("part", "max_tokens")))
        self.assertEqual((r["state"], r["text"]), ("truncated", "part"))
        self.assertEqual(T.call_api("x", client_factory=lambda: FakeClient(FakeMsg(None)))["state"], "empty")

    def test_sdk_missing_means_no_call(self):
        def missing():
            raise ImportError("no sdk")
        self.assertEqual(T.call_api("x", client_factory=missing)["detail"], "sdk_not_installed")


BLOCKER = r'''
import importlib.util, json, sys
class Block:
    def find_spec(self, name, path=None, target=None):
        if name == "anthropic" or name.startswith("anthropic."):
            raise ImportError("blocked in test: " + name)
        return None
sys.meta_path.insert(0, Block())
spec = importlib.util.spec_from_file_location("km_llm_transport", sys.argv[1])
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
r = m.call(sys.argv[2], "x")
print(json.dumps({"state": r["state"], "detail": r["detail"], "sdk_loaded": "anthropic" in sys.modules}))
'''


class SubscriptionNeverLoadsSdk(unittest.TestCase):
    def run_blocked(self, mode, s):
        p = subprocess.run([sys.executable, "-I", "-B", "-c", BLOCKER, SCRIPT, mode], env=s.environ,
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr[-400:])
        return json.loads(p.stdout.strip().splitlines()[-1])

    def test_subscription_works_with_sdk_import_blocked(self):
        s = Stub()
        self.addCleanup(s.close)
        r = self.run_blocked("subscription-cli", s)
        self.assertEqual((r["state"], r["sdk_loaded"]), ("ok", False))
        self.assertEqual(len(s.calls()), 1)

    def test_api_path_is_the_one_that_needs_the_sdk(self):
        s = Stub()
        self.addCleanup(s.close)
        r = self.run_blocked("api-sdk", s)                    # 같은 막이에서 유료 길은 못 감 — 막이가 실제로 막는다는 증거
        self.assertEqual((r["state"], r["detail"]), ("unavailable", "sdk_not_installed"))
        self.assertEqual(s.calls(), [])


if __name__ == "__main__":
    unittest.main(verbosity=1)
