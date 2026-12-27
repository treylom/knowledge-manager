#!/usr/bin/env python3
"""Tier 1 서버 주소 — 정한 주소 한 곳에만 1회(2.0 · 되돌아가기 없음).

commands/search.md 와 .agent/skills/km-search/SKILL.md 에서 주소 정하기 블록(SEARCH_ENDPOINT=…)과 Tier 1 블록(gr_fetch)을 뽑아
가짜 curl(부를 때마다 주소를 기록 · FAKE_CURL=fail 이면 연결 거부 rc 7)로 실제 bash 로 돌린다. 네트워크 0.

  ① 환경값만 준 주소가 실패 → 요청 = 그 주소 1건 · 기본 주소 0건 · GRAPHRAG_STATE=absent · ENDPOINT_SWITCHED=none
  ② 설정 주소가 실패 → 같음
  ③ 아무것도 안 줌 → 기본 주소 1건
  ④ 성공 → 1건 · GRAPHRAG_STATE=ok
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DOCS = [os.path.join(ROOT, "commands", "search.md"), os.path.join(ROOT, ".agent", "skills", "km-search", "SKILL.md")]
DEFAULT = "http://127.0.0.1:8400"


def blocks(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    got = re.findall(r"```bash\n(.*?)```", text, re.S)
    ep = [b for b in got if 'SEARCH_ENDPOINT="${CONFIG_ENDPOINT:-' in b]
    t1 = [b for b in got if "gr_fetch()" in b]
    return ep, t1


class Tier1Endpoint(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="km-t1-endpoint-")
        self.bin = os.path.join(self.base, "bin")
        os.makedirs(self.bin)
        self.log = os.path.join(self.base, "curl.log")
        curl = os.path.join(self.bin, "curl")
        with open(curl, "w") as f:
            f.write('#!/bin/sh\n'
                    'for a in "$@"; do case "$a" in http*) echo "$a" >> "%s";; esac; done\n'
                    'if [ "$FAKE_CURL" = fail ]; then exit 7; fi\n'
                    'printf \'{"results":[]}\\n200\'\n' % self.log)
        os.chmod(curl, 0o755)
        os.makedirs(os.path.join(self.base, "home"))

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def run_blocks(self, doc, *, env_url=None, config_url=None, fail=True, vault=True):
        ep, t1 = blocks(doc)
        self.assertEqual((len(ep), len(t1)), (1, 1), doc)
        self.assertNotIn("gr_fetch http", t1[0], "기본 주소로 다시 보내는 줄이 남음")
        self.assertNotIn("KM_CFG_ENDPOINT_SET", t1[0])
        pre = 'QUERY="시험 질의"; TOP_K=5; TARGET_STATUS=unspecified\n'
        if vault:   # 어느 볼트인지 모르면 묻지 않는다(2.0.6)
            pre += 'VAULT_PATH="%s"\n' % self.base
        if config_url:   # 주소는 대본이 설정 파일에서 읽는다 — 앞에서 모델이 읽은 값(CONFIG_ENDPOINT)은 다른 볼트의 것일 수 있어 쓰지 않는다
            with open(os.path.join(self.base, "km-config.json"), "w") as f:
                f.write('{"linking": {"semantic_adapter": {"endpoint": "%s"}}}' % config_url)
            pre += 'CONFIG_ENDPOINT="http://another-vault.invalid:1"\n'
        env = {"PATH": self.bin + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin"),
               "HOME": os.path.join(self.base, "home"), "LANG": "en_US.UTF-8", "CLAUDE_PLUGIN_ROOT": ROOT, "FAKE_CURL": "fail" if fail else "ok"}
        if env_url:
            env["GRAPHRAG_API_URL"] = env_url
        if os.path.exists(self.log):
            os.unlink(self.log)
        r = subprocess.run(["bash", "-c", pre + ep[0] + "\n" + t1[0]], cwd=self.base, env=env,
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        urls = open(self.log).read().split() if os.path.exists(self.log) else []
        return r.stdout, urls

    def test_env_url_failure_no_fallback(self):
        for doc in DOCS:
            out, urls = self.run_blocks(doc, env_url="http://remote.invalid:9")
            self.assertEqual(len(urls), 1, (doc, urls))
            self.assertTrue(urls[0].startswith("http://remote.invalid:9/api/search?"), urls)
            self.assertFalse(any(u.startswith(DEFAULT) for u in urls), urls)
            self.assertIn("GRAPHRAG_STATE=absent endpoint=http://remote.invalid:9 rc=7", out)
            self.assertIn("ENDPOINT_SWITCHED=none", out)

    def test_config_url_failure_no_fallback(self):
        for doc in DOCS:
            out, urls = self.run_blocks(doc, config_url="http://cfg.invalid:7")
            self.assertEqual([u.split("/api/")[0] for u in urls], ["http://cfg.invalid:7"], doc)
            self.assertIn("ENDPOINT_SWITCHED=none", out)

    def test_nothing_given_default_once(self):
        for doc in DOCS:
            out, urls = self.run_blocks(doc)
            self.assertEqual([u.split("/api/")[0] for u in urls], [DEFAULT], doc)

    def test_no_vault_no_request(self):
        for doc in DOCS:
            out, urls = self.run_blocks(doc, env_url="http://remote.invalid:9", vault=False)
            self.assertEqual(urls, [], doc)
            self.assertIn("검색 서버에 묻지 않음 — 어느 볼트인지 모름", out)

    def test_success_once(self):
        for doc in DOCS:
            out, urls = self.run_blocks(doc, env_url="http://remote.invalid:9", fail=False)
            self.assertEqual(len(urls), 1, doc)
            self.assertIn("GRAPHRAG_STATE=ok endpoint=http://remote.invalid:9", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
