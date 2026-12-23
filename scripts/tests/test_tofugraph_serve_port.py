#!/usr/bin/env python3
"""2.0.3: /km:tofugraph serve 가 쓰는 포트를 말한다 — 3-10 촬영에서 안쪽 모델이 기본 8400 을 기다린 일(서버는 다른 포트).
양성: serve_engine 이 시작 전에 `serve: port=<E_PORT 또는 8400>` 한 줄을 찍고, 명령 글 사용법에 serve 줄이 그 줄을 보라고 적음.
음성: 2.0.2 판 serve_engine 몸체(포트 줄 없음)는 판별식이 거짓으로 본다."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def serve_body(sh):
    m = re.search(r"\nserve_engine\(\) \{\n(.*?)\n\}\n", sh, re.S)
    return m.group(1) if m else ""


def has_port_line(body):
    i = body.find('echo "serve: port=${E_PORT:-8400}')
    j = body.find('bash "$E_INSTALLER" --serve')
    return 0 <= i < j


OLD_BODY = (
    '  local vault; vault=$(vault_path)\n'
    '  model_env\n'
    '  GRAPHRAG_VAULT_PATH="$vault" GRAPHRAG_PORT="${E_PORT:-8400}" \\\n'
    '    GRAPHRAG_INDEX_DIR="$E_INDEX" GRAPHRAG_DB_PATH="$E_DB" bash "$E_INSTALLER" --serve'
)


class ServePort(unittest.TestCase):
    def test_serve_says_its_port_before_starting(self):
        self.assertTrue(has_port_line(serve_body(read("scripts/graphrag-ops/tofugraph.sh"))))

    def test_usage_lists_serve_and_points_at_that_line(self):
        self.assertRegex(read("commands/tofugraph.md"), r"\n/km:tofugraph serve +→ .*serve: port=")

    def test_old_body_has_no_port_line(self):
        self.assertFalse(has_port_line(OLD_BODY))


if __name__ == "__main__":
    unittest.main()
