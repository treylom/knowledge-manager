#!/usr/bin/env python3
"""2.0.3: /km:tofugraph serve 가 쓰는 포트를 말한다 — 3-10 촬영에서 안쪽 모델이 기본 8400 을 기다린 일(서버는 다른 포트).
양성: serve_engine 이 시작 전에 `serve: port=<E_PORT 또는 8400>` 한 줄을 찍고, 명령 글 사용법에 serve 줄이 그 줄을 보라고 적음.
음성: 2.0.2 판 serve_engine 몸체(포트 줄 없음)는 판별식이 거짓으로 본다."""
import json
import os
import re
import shutil
import subprocess
import tempfile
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


# 가짜 설치 대본 — 엔진 1.6.1 처럼 GRAPHRAG_PORT_AUTO=1 이고 그 번호를 남이 쓰면(BUSY) 다음 번호로 켜고 engine.env 에 적는다. 1.6.0 처럼(OLD) 이면 7 로 끝난다.
INSTALLER = """#!/bin/bash
echo "PORT=$GRAPHRAG_PORT AUTO=${GRAPHRAG_PORT_AUTO:-unset}" >> "$T/called"
if [ -n "${BUSY:-}" ] && [ "$GRAPHRAG_PORT" = "$BUSY" ]; then
  if [ -n "${OLD:-}" ] || [ "${GRAPHRAG_PORT_AUTO:-0}" != 1 ]; then echo "port occupied" >&2; exit 7; fi
  { grep -v '^GRAPHRAG_PORT=' "$T/engine.env"; echo "GRAPHRAG_PORT=$((BUSY + 1))"; } > "$T/e" && mv "$T/e" "$T/engine.env"
fi
"""


class ServeAddress(unittest.TestCase):
    """서버가 다른 번호로 켜지면 KM 이 이 볼트의 설정에 그 주소를 스스로 적는다. 사람이 적은 주소와 다른 볼트의 설정은 그대로 둔다."""

    def setUp(self):
        self.t = os.path.realpath(tempfile.mkdtemp(prefix="km-serve-"))
        self.addCleanup(shutil.rmtree, self.t, True)
        self.vault, self.work, self.home = (os.path.join(self.t, d) for d in ("볼트 (Kim's)", "작업", "home"))
        for d in (self.vault, self.work, self.home, os.path.join(self.t, "engine")):
            os.makedirs(d)
        for name in ("cli.py", "python"):
            self.put(os.path.join(self.t, "engine", name), "#!/bin/sh\n")
        os.chmod(os.path.join(self.t, "engine", "python"), 0o755)
        self.put(os.path.join(self.t, "install.sh"), INSTALLER)
        self.port(None)
        self.mine = self.config(self.work)

    @staticmethod
    def put(path, text):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    @staticmethod
    def get(path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def port(self, n):
        self.put(os.path.join(self.t, "engine.env"), "GRAPHRAG_ENGINE_SCRIPTS=%s/engine\nGRAPHRAG_ENGINE_PYTHON=%s/engine/python\nGRAPHRAG_INSTALLER=%s/install.sh\nGRAPHRAG_DB_PATH=%s/i/g.db\nGRAPHRAG_INDEX_DIR=%s/i\n"
                 % ((self.t,) * 5) + ("GRAPHRAG_PORT=%s\n" % n if n else ""))

    def config(self, folder, vault=None, linking=0, **more):
        cfg = {"storage": {"obsidian": {"vaultPath": self.vault if vault is None else vault}, "notion": {"token": "자리표시"}}, "내 칸": [1, {"b": None}], **more}
        if linking != 0:
            cfg["linking"] = linking
        return self.put(os.path.join(folder, "km-config.json"), json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")

    def serve(self, rc=0, **env):
        p = subprocess.run(["/bin/bash", os.path.join(ROOT, "scripts", "graphrag-ops", "tofugraph.sh"), "serve"], cwd=self.work, capture_output=True, encoding="utf-8", timeout=120,
                           env={"PATH": os.environ["PATH"], "HOME": self.home, "T": self.t, "GRAPHRAG_ENGINE_ENV": os.path.join(self.t, "engine.env"), "KM_BODY_FTS_CACHE_DIR": os.path.join(self.t, "cache"), **env})
        self.assertEqual(p.returncode, rc, p.stdout + p.stderr)
        self.assertNotIn("자리표시", p.stdout + p.stderr)
        return p.stdout + p.stderr

    def at(self, path=None):
        return (json.loads(self.get(path or self.mine)).get("linking") or {}).get("semantic_adapter") or {}

    def test_a_usual_port_changes_nothing(self):
        before = self.get(self.mine)
        out = self.serve()
        self.assertEqual(self.get(self.mine), before)
        self.assertEqual([x for x in out.splitlines() if x.startswith("serve")], ["serve: port=8400 api=http://127.0.0.1:8400"])

    def test_b_another_port_is_written_down_once(self):
        old = json.loads(self.get(self.mine))
        out = self.serve(BUSY="8400")
        said = [x for x in out.splitlines() if x.startswith("serve")]
        self.assertEqual(said[:2], ["serve: port=8400 api=http://127.0.0.1:8400", "serve: port=8401 api=http://127.0.0.1:8401"])
        self.assertEqual((len(said), self.mine in said[2]), (3, True), said)
        self.assertEqual(self.at()["endpoint"], "http://127.0.0.1:8401")
        new = json.loads(self.get(self.mine))
        del new["linking"]
        self.assertEqual(new, old)                                      # 다른 칸은 그대로
        kept = self.get(self.mine)
        out = self.serve(BUSY="8400")                                  # 다시 켜도 같은 번호 · 새 말 0
        self.assertEqual([x for x in out.splitlines() if x.startswith("serve")], ["serve: port=8401 api=http://127.0.0.1:8401"])
        self.assertEqual(self.get(self.mine), kept)

    def test_c_what_km_wrote_follows_the_server(self):
        self.serve(BUSY="8400")
        self.serve(BUSY="8401")
        self.assertEqual(self.at()["endpoint"], "http://127.0.0.1:8402")
        self.port(None)                                                 # 엔진을 새로 깔아 8400 으로 돌아옴
        self.serve()
        self.assertEqual(self.at()["endpoint"], "http://127.0.0.1:8400")

    def test_d_an_address_the_user_wrote_stays(self):
        for mine in ("http://192.168.0.9:8400", "http://127.0.0.1:8400", "http://localhost:9000/"):
            self.port(None)
            self.config(self.work, linking={"semantic_adapter": {"type": "vault-search", "endpoint": mine}})
            before = self.get(self.mine)
            out = self.serve(BUSY="8400")
            self.assertEqual(self.get(self.mine), before)
            self.assertIn(mine, out)                                    # 그대로 두었다고 말한다
        self.config(self.work, linking={"semantic_adapter": {"endpoint": "http://localhost:8401/"}})
        before = self.get(self.mine)
        self.assertEqual(len([x for x in self.serve().splitlines() if x.startswith("serve")]), 1)   # 같은 곳이면 말도 없음
        self.assertEqual(self.get(self.mine), before)
        self.port(None)
        self.config(self.work)
        before = self.get(self.mine)
        self.assertIn("http://10.0.0.5:8400", self.serve(BUSY="8400", GRAPHRAG_API_URL="http://10.0.0.5:8400"))
        self.assertEqual(self.get(self.mine), before)                   # 환경 변수로 정해 둔 사람

    def test_e_after_the_user_changes_what_km_wrote(self):
        self.serve(BUSY="8400")
        cfg = json.loads(self.get(self.mine))
        cfg["linking"]["semantic_adapter"]["endpoint"] = "http://192.168.0.9:8400"
        self.put(self.mine, json.dumps(cfg))
        self.serve(BUSY="8401")
        self.assertEqual(self.at()["endpoint"], "http://192.168.0.9:8400")

    def test_f_only_the_settings_of_this_vault(self):
        other = os.path.join(self.t, "다른 볼트")
        os.makedirs(other)
        mine = self.config(self.vault, vault="")                        # 볼트 맨 위의 설정(볼트 경로 칸은 비어 있음)
        self.serve(BUSY="8400")
        self.assertEqual((self.at()["endpoint"], self.at(mine)["endpoint"]), ("http://127.0.0.1:8401",) * 2)
        self.port(None)
        self.config(self.work, vault=other)
        before = self.get(self.mine)
        self.config(self.vault, vault="")
        self.serve(BUSY="8400", GRAPHRAG_VAULT_PATH=self.vault)         # 이번만 볼트를 정해 부름 — 이 폴더의 설정은 다른 볼트 것
        self.assertEqual(self.get(self.mine), before)
        self.assertEqual(self.at(mine)["endpoint"], "http://127.0.0.1:8401")

    def test_g_odd_shapes(self):
        for linking, ok in ((None, True), ({"semantic_adapter": None, "maxLinks": 3}, True), ("글", False), ({"semantic_adapter": [1]}, False)):
            self.port(None)
            self.config(self.work, linking=linking)
            before = self.get(self.mine)
            out = self.serve(BUSY="8400")
            if ok:
                self.assertEqual(self.at()["endpoint"], "http://127.0.0.1:8401")
            else:
                self.assertEqual(self.get(self.mine), before)
                self.assertIn("http://127.0.0.1:8401", out.splitlines()[-1])
        os.chmod(self.mine, 0o600)
        self.config(self.work)
        self.port(None)
        self.serve(BUSY="8400")
        self.assertEqual(os.stat(self.mine).st_mode & 0o777, 0o600)

    def test_h_an_older_engine_stops_as_before(self):
        before = self.get(self.mine)
        out = self.serve(rc=7, BUSY="8400", OLD="1")
        self.assertEqual(self.get(self.mine), before)
        self.assertEqual(len([x for x in out.splitlines() if x.startswith("serve")]), 1)

    def test_i_search_asks_the_new_address(self):
        self.serve(BUSY="8400")
        p = subprocess.run(["python3", "-I", "-B", os.path.join(ROOT, "scripts", "km_config.py"), "show", "./km-config.json"], cwd=self.work, capture_output=True, encoding="utf-8")
        self.assertEqual(json.loads(p.stdout)["linking"]["semantic_adapter"]["endpoint"], "http://127.0.0.1:8401")


if __name__ == "__main__":
    unittest.main()
