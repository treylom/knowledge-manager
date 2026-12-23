#!/usr/bin/env python3
"""km_llm_transport.redact — 노트 발췌가 모델로 나가기 전 열쇠 꼴 가리기(KM 2.0.3). 소켓·모델 0.
양성: 다섯 꼴(sk- · AKIA · gh?_ · xox?- · PRIVATE KEY 덩어리)은 [REDACTED] 로 바뀐다.
음성: 비슷하지만 열쇠가 아닌 글(task-…, sk- 짧은 것, 낱말 안의 AKIA, 일반 한국어)은 한 글자도 안 바뀐다.
이음: call() 로 보낸 글(가짜 실행기가 받은 표준 입력)에 원값이 없다 · 돌려준 값에 가린 수만 있다.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import km_llm_transport as T  # noqa: E402

# 시험용 가짜 값(실제 열쇠 아님 · 꼴만 맞춤)
FAKE = {
    "anthropic": "sk-ant-" + "A1b2C3d4E5f6G7h8I9j0K1l2",
    "openai": "sk-proj-" + "abcdefghijklmnopqrstuvwx",
    "aws": "AKIA" + "ABCDEFGHIJKLMNOP",
    "github": "ghp_" + "a" * 36,
    "slack": "xoxb-" + "123456789012-abcdefghij",
    "pem": "-----BEGIN RSA PRIVATE KEY-----\nMIIEow" + "Q" * 40 + "\n-----END RSA PRIVATE KEY-----",
}


class Redact(unittest.TestCase):
    def test_positive_each_form(self):
        for name, v in FAKE.items():
            out, n = T.redact("앞 글 %s 뒤 글" % v)
            self.assertEqual(n, 1, name)
            self.assertEqual(out, "앞 글 [REDACTED] 뒤 글", name)

    def test_negative_lookalikes_untouched(self):
        for text in ("task-notification 을 받았다", "sk-learn 으로 학습", "sk-" + "a" * 10,
                     "MYAKIA" + "ABCDEFGHIJKLMNOP", "ghp_short", "xoxb-1", "BEGIN 이라는 낱말과 PRIVATE KEY 설명",
                     "캐시 히트는 앞부분이 그대로일 때 생긴다.", "https://example.com/sk-guide"):
            self.assertEqual(T.redact(text), (text, 0), text)

    def test_several_in_one_text(self):
        out, n = T.redact(" | ".join(FAKE.values()))
        self.assertEqual(n, len(FAKE))
        for v in FAKE.values():
            self.assertNotIn(v, out)

    def test_call_sends_redacted_and_reports_count_only(self):
        seen = []

        def run(argv, data, work, env, timeout):
            seen.append(data.decode("utf-8"))
            return 0, json.dumps({"type": "result", "subtype": "success", "result": "검색어", "num_turns": 1,
                                  "usage": {"input_tokens": 1, "output_tokens": 1}}), False
        prompt = "발췌: %s 와 %s" % (FAKE["github"], FAKE["aws"])
        r = T.call("subscription-cli", prompt, claude_bin="/bin/echo", run=run)
        self.assertEqual(len(seen), 1)
        for v in FAKE.values():
            self.assertNotIn(v, seen[0])
        self.assertIn("[REDACTED]", seen[0])
        self.assertEqual(r.get("redacted"), 2)
        self.assertNotIn(FAKE["github"], json.dumps(r, ensure_ascii=False))

    def test_call_without_secrets_unchanged(self):
        seen = []

        def run(argv, data, work, env, timeout):
            seen.append(data)
            return 0, json.dumps({"type": "result", "subtype": "success", "result": "x", "num_turns": 1}), False
        T.call("subscription-cli", "task-notification 그대로", claude_bin="/bin/echo", run=run)
        self.assertEqual(seen, ["task-notification 그대로".encode("utf-8")])
        r = T.call("subscription-cli", "평범한 글", claude_bin="/bin/echo", run=run)
        self.assertNotIn("redacted", r)

    def test_unknown_mode_still_refused_before_any_call(self):
        with self.assertRaises(T.TransportRefused):
            T.call("nope", FAKE["aws"])


if __name__ == "__main__":
    unittest.main()
