#!/usr/bin/env python3
"""그래프 검색 서버에 묻기 앞뒤 — 규칙 셋(scripts/km_search_server.py 의 맨 앞 글)을 경우의 표 그대로 하나씩.

  표 1 설정 — 찾는 볼트의 설정만 본다: 지금 폴더의 종류 × 적힌 값 × 그 볼트의 값 × 셋업한 자리 × 모든 폴더용 파일. 서버에 묻는 줄은 명령 글에 적힌 그대로 쳐서 받은 요청을 센다
  표 2 화면에 나가는 글자 — 서버가 준 칸마다 표지를 넣고, 묻는 자리마다 화면에 그 표지가 없는지 본다
  표 3 색인 기록 — 어느 색인인가(듣는 프로세스가 연 파일) · 누구의 색인인가(색인에 적힌 기록) · 기록을 쓰는 build 와 record
글 두 벌(commands/search.md · .agent/skills/km-search/SKILL.md)을 늘 함께 친다. 서버 = 이 시험이 띄운 다른 프로세스(127.0.0.1) · 색인 = 이 시험이 지은 임시 파일 · 모델 0 · HOME 은 임시 폴더.
설정에 주소가 없을 때 진짜 8400 으로 가지 않게 GRAPHRAG_API_URL 은 늘 아무도 안 듣는 번호다.
"""
import argparse
import contextlib
import functools
import importlib.util
import io
import itertools
import json
import os
import pathlib
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unicodedata
import unittest
import unittest.mock

ROOT = pathlib.Path(os.environ.get("KM_TEST_ROOT") or pathlib.Path(__file__).resolve().parents[2])
SCRIPTS = ROOT / "scripts"
SHELLS = [s for s in ("bash", "zsh") if shutil.which(s)]
DOCS = ("commands/search.md", ".agent/skills/km-search/SKILL.md")
NOWHERE = "http://127.0.0.1:1"
os.environ["GRAPHRAG_API_URL"] = NOWHERE
sys.path.insert(0, str(SCRIPTS))


def module(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def block(rel, *needles):
    """그 글의 bash 블록 가운데 이 글자들이 든 것 하나."""
    got = [b for b in re.findall(r"```bash\n(.*?)\n```", (ROOT / rel).read_text(encoding="utf-8"), re.S) if all(n in b for n in needles)]
    assert len(got) == 1, (rel, needles, len(got))
    return got[0]


# 검색 서버인 척하는 다른 프로세스 — 진짜처럼 색인을 열어 둔 채 듣는다. 켜지면 번호를 한 줄 찍고, 받은 요청의 길을 파일에 적는다.
FAKE = r"""
import http.server, json, sqlite3, sys
spec = json.load(open(sys.argv[1], encoding="utf-8"))
held = sqlite3.connect(spec["open"], check_same_thread=False) if spec["open"] else None
if held:
    held.execute("SELECT count(*) FROM sqlite_master").fetchall()
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        with open(sys.argv[1] + ".asked", "a") as f:
            f.write(path + "\n")
        code, body = 200, b"{}"
        if path == "/ready":
            body = json.dumps({"ready": True, "db_path": spec["says"]}).encode()
        elif path == "/health":
            body = json.dumps({"status": "ok", "models_ready": True}).encode()
        elif path == "/api/search":
            code, body = spec["code"], spec["answer"].encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass
s = http.server.ThreadingHTTPServer((spec["host"], spec["port"]), H)
print(s.server_address[1], flush=True)
s.serve_forever()
"""


class Server:
    """rows = 답의 줄들(글이면 그 글이 그대로 답) · db = 열어 두는 색인 · says = /ready 가 말하는 색인(안 적으면 db)."""

    def __init__(self, folder, rows=(), db="", says=None, code=200, host="127.0.0.1", port=0):
        answer = rows if isinstance(rows, str) else json.dumps({"query": "q", "results": list(rows), "total": len(rows)}, ensure_ascii=False)
        fd, self.spec = tempfile.mkstemp(dir=folder, suffix=".server")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"open": str(db), "says": str(db if says is None else says), "answer": answer, "code": code, "host": host, "port": port}, f)
        self.p = subprocess.Popen([sys.executable, "-I", "-c", FAKE, self.spec], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        said = self.p.stdout.readline()
        if not said:
            self.close()
            raise ValueError("켜지지 않음")
        self.port = int(said)
        self.url = "http://127.0.0.1:%d" % self.port

    @property
    def asked(self):
        try:
            with open(self.spec + ".asked") as f:
                return f.read().split()
        except OSError:
            return []

    def forget(self):
        if os.path.exists(self.spec + ".asked"):
            os.unlink(self.spec + ".asked")

    def close(self):
        self.p.kill()
        self.p.wait()
        self.p.stdout.close()


def row(rel):
    return {"entity": pathlib.PurePath(rel).stem, "source_note": rel, "score": 0.9, "description": ""}


class Base(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = pathlib.Path(td.name).resolve()
        self.home, self.away = self.d / "home", self.d / "away"   # away = 볼트와 관계없는 폴더
        self.home.mkdir()
        self.away.mkdir()
        self.tick = 1_700_000_000

    def vault(self, name, notes):
        v = self.d / name
        v.mkdir(exist_ok=True)
        for rel, text in notes.items():
            self.note(v, rel, text)
        return v

    def note(self, v, rel, text):
        p = v / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        self.tick += 61.5
        os.utime(p, (self.tick, self.tick))

    def build(self, vault, index="index", record=True):
        """엔진이 하는 그대로 색인 하나에 쌓고, KM 의 build 처럼 기록을 적는다 → 색인 파일."""
        d = self.d / index
        d.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(d / "vault_graph.db")
        conn.execute("CREATE TABLE IF NOT EXISTS entities (id INTEGER PRIMARY KEY, name TEXT, name_ko TEXT, type TEXT, description TEXT, source_note TEXT, community_id INTEGER)")
        conn.execute("CREATE TABLE IF NOT EXISTS relationships (source_id INTEGER, target_id INTEGER, type TEXT, evidence_text TEXT, source_note TEXT)")
        conn.execute("CREATE TABLE IF NOT EXISTS note_graph_state (note_path TEXT PRIMARY KEY, content_hash TEXT, last_indexed TEXT DEFAULT (datetime('now')))")
        notes = []
        for p in sorted(vault.rglob("*.md")):
            rel, text = str(p.relative_to(vault)), p.read_text(encoding="utf-8")
            for name in [p.stem] + re.findall(r"\[\[([^\]|#]+)", text):
                conn.execute("INSERT INTO entities (name, type, description, source_note, community_id) VALUES (?, 'concept', ?, ?, 1)", (name, "설명 " + name, rel))
            conn.execute("INSERT OR REPLACE INTO note_graph_state (note_path, content_hash) VALUES (?, ?)", (rel, text))
            notes.append({"note_path": rel, "title": p.stem, "mtime": p.stat().st_mtime})
        conn.commit()
        conn.close()
        (d / "embedding_meta.json").write_text(json.dumps({"notes": notes}, ensure_ascii=False), encoding="utf-8")   # 엔진이 색인 곁에 적는 목록(KM 은 안 봄)
        if record and (SCRIPTS / "km_index_record.py").exists():
            module("km_index_record").write(str(d / "vault_graph.db"), str(vault), time.time() - 1, "build")
        return d / "vault_graph.db"

    def serve(self, rows=(), db="", **more):
        s = Server(self.d, rows if isinstance(rows, str) else [row(r) if isinstance(r, str) else r for r in rows], db, **more)
        self.addCleanup(s.close)
        return s

    def config(self, folder, vault, search=None, address="", keep=False):
        folder.mkdir(parents=True, exist_ok=True)
        cfg = {"storage": {"obsidian": {"vaultPath": str(vault)}}}
        if search:
            cfg["search"] = search
        if address:
            cfg["linking"] = {"semantic_adapter": {"endpoint": address}}
        p = folder / "km-config.json"
        p.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
        if keep:   # 셋업이 적어 둔 자리
            book = self.home / ".local/state/tofukyung-km/config-places.json"
            book.parent.mkdir(parents=True, exist_ok=True)
            book.write_text(json.dumps([str(p)]), encoding="utf-8")
        return p

    def env(self, **more):
        return {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin", "HOME": str(self.home), "LANG": "en_US.UTF-8", "TMPDIR": str(self.d),
                "CLAUDE_PLUGIN_ROOT": str(ROOT), "GRAPHRAG_ENGINE_ENV": str(self.d / "engine.env"), "GRAPHRAG_API_URL": NOWHERE, "PYTHONDONTWRITEBYTECODE": "1", **more}

    def sh(self, text, shell="bash", cwd=None, **more):
        r = subprocess.run([shell, "-c", text], cwd=cwd or self.away, env=self.env(**more), capture_output=True, text=True, timeout=120)
        return r.stdout + r.stderr

    def tier1(self, doc, vault, server, shell="bash", cwd=None, **more):
        """Tier 1 블록을 적힌 그대로 치고 → {찍은 칸들, "rows": 쓸 결과의 경로들, "out": 찍은 글}."""
        values = dict(VAULT_PATH=str(vault), SEARCH_ENDPOINT=server if isinstance(server, str) else server.url, QUERY="합성 검색", TOP_K="5")
        out = self.sh(block(doc, "KM_CFG_LINE=", "gr_fetch()") + "\nprintf 'ROWS=%s\\n' \"${TIER1_JSON:-}\"", shell, cwd, **{**values, **more})
        got = dict(re.findall(r"^([A-Z][A-Z0-9_]*)=(.*)$", out, re.M), out=out)
        try:
            got["rows"] = [r["source_note"] for r in json.loads(got.get("ROWS") or "{}").get("results", [])]
        except (ValueError, AttributeError):
            got["rows"] = None
        got["GRAPHRAG_STATE"] = got.get("GRAPHRAG_STATE", "").split(" ")[0]
        return got

    def mode(self, vault, server, **more):
        """두 글 × 두 셸이 같은 답을 내야 한다 → 그 답."""
        rows = [self.tier1(doc, vault, server, sh, **more) for doc in DOCS for sh in SHELLS]
        for r in rows[1:]:
            self.assertEqual((r.get("VAULT_MODE"), r["rows"], r["GRAPHRAG_STATE"]), (rows[0].get("VAULT_MODE"), rows[0]["rows"], rows[0]["GRAPHRAG_STATE"]), r["out"])
        return rows[0]


OURS = {"README.md": "# 우리 집\n[[장보기]]\n", "장보기.md": "두부 [[된장찌개]]\n", "된장찌개.md": "# 끓이기\n#요리\n", "일기/2026-12-24.md": "눈 [[썰매]]\n", "썰매.md": "[[언덕]]\n"}
THEIRS = {"회사/계획.md": "비밀 [[예산안]]\n", "회사/예산안.md": "[[회사/계획]] #대외비\n", "README.md": "# 회사\n[[인수 계획]]\n", "일기/2026-12-24.md": "[[연봉표]]\n", "장보기.md": "[[비품]]\n"}
SHARED = ["README.md", "일기/2026-12-24.md", "장보기.md"]


# ---------- 표 1 ----------

class Settings(Base):
    """찾는 볼트의 설정만 본다."""

    # 표 1-다 — 지금 폴더의 파일(종류, 값) → 찾는 볼트의 파일이 켬 · 끔 · 안 적음 · 못 읽음일 때. 셋업한 자리와 모든 폴더용은 비었다
    TABLE = """
        없음          -      on off on unknown
        이볼트        켬     on off on unknown
        이볼트        안적음 on off on unknown
        이볼트        끔     off off off off
        이볼트        못읽음 unknown off unknown unknown
        다른볼트      켬     on off on unknown
        다른볼트      끔     on off on unknown
        다른볼트      안적음 on off on unknown
        다른볼트      못읽음 on off on unknown
        이름없음      켬     on off on unknown
        이름없음      안적음 on off on unknown
        이름없음      끔     on off off unknown
        이름없음      못읽음 on off unknown unknown
        이름없음(A안) 켬     on off on unknown
        이름없음(A안) 끔     on off on unknown
        이름없음(A안) 못읽음 on off on unknown
    """

    def setUp(self):
        super().setUp()
        self.a, self.b = self.vault("A", {"a.md": "가\n"}), self.vault("B", {"b.md": "나\n"})
        for v in (self.a, self.b):
            (v / ".obsidian").mkdir()
        self.srv = module("km_search_server")

    def put(self, folder, vault, said):
        """said: 켬 · 끔 · 안적음 · 못읽음 · "" = 파일이 없음."""
        p = folder / "km-config.json"
        if p.exists():
            p.unlink()
        if not said:
            return p
        cfg = {"storage": {"obsidian": {"vaultPath": str(vault)}}} if vault else {}
        cfg["search"] = {"켬": {"graphrag": True}, "끔": {"graphrag": False}}.get(said, {"excludeDirs": []})
        text = json.dumps(cfg, ensure_ascii=False)
        folder.mkdir(parents=True, exist_ok=True)
        p.write_text(text[:-1] + "," if said == "못읽음" else text, encoding="utf-8")
        return p

    def ask(self, cwd, vault=None, env=()):
        env = {**{k: v for k, v in os.environ.items() if k not in ("KM_CONFIG", "CLAUDE_PROJECT_DIR", "CLAUDE_CONFIG_DIR", "XDG_STATE_HOME")}, **dict(env)}
        old = os.getcwd()
        os.chdir(cwd)
        try:
            with unittest.mock.patch.dict(os.environ, dict(env, HOME=str(self.home)), clear=True):
                return self.srv.choices(str(self.b if vault is None else vault))
        finally:
            os.chdir(old)

    def test_the_table_cell_by_cell(self):
        inside_a = self.a / "하위"
        inside_a.mkdir()
        cwds = {"없음": (self.away, None), "이볼트": (self.away, self.b), "다른볼트": (self.away, self.a), "이름없음": (self.away, None), "이름없음(A안)": (inside_a, None)}
        for line in filter(None, map(str.strip, self.TABLE.splitlines())):
            kind, said, *wants = line.split()
            cwd, named = cwds[kind]
            p = self.put(cwd, named, "" if said == "-" else said)
            for v, want in zip(("켬", "끔", "안적음", "못읽음"), wants):
                self.put(self.b, self.b, v)
                with self.subTest(cwd=kind, said=said, vault=v):
                    self.assertEqual(self.ask(cwd)["ask"], want)
            p.unlink(missing_ok=True)

    def test_every_place_together(self):
        """지금 폴더 × 볼트 × 셋업한 자리 × 모든 폴더용 — 모든 짝이 규칙 한 줄과 같다."""
        setup, every = self.d / "setup", self.home / ".config/km"
        book = self.home / ".local/state/tofukyung-km/config-places.json"
        book.parent.mkdir(parents=True)
        book.write_text(json.dumps([str(setup / "km-config.json")]), encoding="utf-8")
        values, wrong, n = ("", "켬", "끔", "못읽음"), [], 0
        for kind, named in (("mine", self.b), ("other", self.a), ("bare", None)):
            for here, v, s, e in itertools.product(values, repeat=4):
                self.put(self.away, named, here)
                self.put(self.b, self.b, v)
                self.put(setup, self.b, s)
                self.put(every, None, e)
                mine, general = [v, s] + [here] * (kind == "mine"), [e] + [here] * (kind == "bare")
                want = next((x for x in ("off" if "끔" in g else "unknown" if "못읽음" in g else "on" if "켬" in g else "" for g in (mine, general)) if x), "on")
                n += 1
                if self.ask(self.away)["ask"] != want:
                    wrong.append((kind, here, v, s, e, want))
        self.assertEqual((n, len(wrong), wrong[:3]), (768, 0, []))

    def test_whose_file_is_it(self):
        """표 1-가 — 적힌 볼트 · 있는 자리."""
        (self.d / "link").symlink_to(self.b)
        nfd, nfc = (self.d / unicodedata.normalize(form, "나의 볼트") for form in ("NFD", "NFC"))
        nfd.mkdir()
        cells = [("링크", self.d / "link", self.away, self.b, "이 볼트"), ("상대 경로", "../B", self.away, self.b, "이 볼트"),
                 ("다른 볼트", self.a, self.b, self.b, "다른 볼트"), ("없어진 폴더 · 볼트 밖", self.d / "gone", self.away, self.b, "다른 볼트"),
                 ("없어진 폴더 · 이 볼트 안(볼트를 옮긴 뒤)", self.d / "gone", self.b, self.b, "이 볼트"), ("다른 컴퓨터의 경로 · 이 볼트 안", "C:\\노트", self.b, self.b, "이 볼트"),
                 ("안 적힘 · 이 볼트 안", "", self.b, self.b, "이 볼트"), ("안 적힘 · 이 볼트의 하위", "", self.b / "x", self.b, "이 볼트"), ("안 적힘 · 다른 볼트 안", "", self.a, self.b, "다른 볼트"),
                 ("안 적힘 · 볼트 밖", "", self.away, self.b, "모두")]
        if nfc.exists():
            cells.append(("한글 두 꼴", nfd, self.away, nfc, "이 볼트"))
        for (name, vaultpath, where, vault, want), broken in itertools.product(cells, (False, True)):
            where.mkdir(exist_ok=True)
            p = where / "km-config.json"
            text = json.dumps({"storage": {"obsidian": {"vaultPath": str(vaultpath)}}}, ensure_ascii=broken)
            p.write_text(text[:-1] if broken else text, encoding="utf-8")
            with self.subTest(name, broken=broken):
                self.assertEqual(self.srv.km_where.whose(str(p), str(vault)), want)
            p.unlink()

    def test_the_other_values(self):
        """표 1-나 · 1-라 — 주소 · 보이기 · 믿는 서버도 다른 볼트의 파일에서 오지 않는다."""
        self.config(self.away, self.a, {"showOtherVaultIndex": True, "sameVaultServer": "http://a:1"}, "http://a:1")
        got = self.ask(self.away)
        self.assertEqual((got["address"], got["show"], got["trusted"]), (NOWHERE, False, ""))
        self.config(self.b, self.b, {"showOtherVaultIndex": True, "sameVaultServer": "http://b:1"}, "http://b:1")
        for cwd in (self.away, self.a, self.b):
            got = self.ask(cwd)
            self.assertEqual((got["address"], got["show"], got["trusted"]), ("http://b:1", True, "http://b:1"), cwd)
        # 모든 폴더용 파일: 주소와 보이기는 이 볼트의 파일이 말이 없을 때만, 믿는 서버는 아예 쓰지 않는다
        every = self.config(self.home / ".config/km", self.b, {"showOtherVaultIndex": True, "sameVaultServer": "http://c:1"}, "http://c:1")
        cfg = json.loads(every.read_text(encoding="utf-8"))
        every.write_text(json.dumps({k: cfg[k] for k in ("search", "linking")}), encoding="utf-8")
        self.assertEqual(self.ask(self.away)["address"], "http://b:1")
        (self.b / "km-config.json").unlink()
        got = self.ask(self.away)
        self.assertEqual((got["address"], got["show"], got["trusted"]), ("http://c:1", True, ""))

    def test_the_same_from_any_folder(self):
        """이 볼트를 적은 파일이 둘이어도 쓰는 주소는 지금 폴더에 따라 바뀌지 않는다 · 볼트의 위쪽 폴더에 둔 파일도 이 볼트의 것이면 본다."""
        self.config(self.d / "setup", self.b, {}, "http://setup:1", keep=True)
        self.config(self.away, self.b, {}, "http://here:1")
        for cwd in (self.away, self.home, self.b):
            self.assertEqual(self.ask(cwd)["address"], "http://setup:1", cwd)
        (self.home / ".local/state/tofukyung-km/config-places.json").unlink()   # 자리를 적기 전에 셋업한 사람
        (self.home / ".claude.json").write_text(json.dumps({"projects": {str(self.d / "setup"): {}}}), encoding="utf-8")
        for cwd in (self.away, self.home, self.b):
            self.assertEqual(self.ask(cwd)["address"], "http://setup:1", cwd)
        (self.d / "묶음").mkdir()
        inner = self.vault("묶음/안", {"c.md": "다\n"})
        self.config(self.d / "묶음", inner, {"graphrag": False})
        self.assertEqual(self.ask(self.home, inner)["ask"], "off")

    def test_where_it_was_set_up_before(self):
        """2.0.5 까지는 셋업한 자리를 적지 않았다 — Claude Code 를 켠 적이 있는 폴더의 목록에서 찾는다. 다른 볼트의 것은 여전히 안 본다."""
        self.config(self.d / "예전", self.b, {"graphrag": False}, "http://old:1")
        self.config(self.d / "남", self.a, {"graphrag": False}, "http://a:1")
        self.assertEqual(self.ask(self.away)["ask"], "on")
        (self.home / ".claude.json").write_text(json.dumps({"projects": {str(self.d / "남"): {}, str(self.d / "none"): {}, str(self.d / "예전"): {}}}), encoding="utf-8")
        got = self.ask(self.away)
        self.assertEqual((got["ask"], got["address"]), ("off", "http://old:1"))
        for bad, want in (("{}", "on"), ("[]", "unknown"), ('{"projects": 3}', "unknown")):      # 꼴이 다르면 거기 적힌 폴더를 모르는 것이다
            (self.home / ".claude.json").write_text(bad, encoding="utf-8")
            self.assertEqual(self.ask(self.away)["ask"], want, bad)

    def places(self):
        """표 1-바 — 설정 파일이 있을 수 있는 자리마다 (이름, 그 폴더, 환경값, 목록에 적는 일). 목록 = 셋업한 자리 · Obsidian 의 볼트 · Claude Code 를 켠 폴더."""
        home, far = self.home, self.d / "작업"
        book, claude = home / ".local/state/tofukyung-km/config-places.json", home / ".claude.json"
        obsidian = home / ".config/obsidian/obsidian.json"
        others = [str(self.d / ("셋업 %d" % i) / "km-config.json") for i in range(14)]

        def text(path, value):
            return lambda: (path.parent.mkdir(parents=True, exist_ok=True), path.write_text(json.dumps(value), encoding="utf-8"))
        return [("KM_CONFIG", far, {"KM_CONFIG": str(far / "km-config.json")}, None),
                ("지금 폴더", None, {}, None), ("지금 폴더의 위쪽", "up", {}, None),
                ("CLAUDE_PROJECT_DIR", far, {"CLAUDE_PROJECT_DIR": str(far)}, None), ("CLAUDE_PROJECT_DIR 의 위쪽", far, {"CLAUDE_PROJECT_DIR": str(far / "x/y")}, None),
                ("볼트의 맨 위", self.b, {}, None), ("볼트의 위쪽", self.b.parent, {}, None), ("모든 폴더용 자리", home / ".config/km", {}, None),
                ("셋업한 자리", far, {}, text(book, [str(far / "km-config.json")])), ("셋업한 자리 · 열다섯째", far, {}, text(book, others + [str(far / "km-config.json")])),
                ("셋업한 자리 · XDG_STATE_HOME", far, {"XDG_STATE_HOME": str(self.d / "xdg")}, text(self.d / "xdg/tofukyung-km/config-places.json", [str(far / "km-config.json")])),
                ("셋업한 자리 · 셋업한 뒤에 XDG_STATE_HOME 을 정함", far, {"XDG_STATE_HOME": str(self.d / "xdg")}, text(book, [str(far / "km-config.json")])),
                ("Obsidian 의 볼트", far, {}, text(obsidian, {"vaults": {"1": {"path": str(far)}}})), ("Obsidian 의 볼트의 위쪽", far, {}, text(obsidian, {"vaults": {"1": {"path": str(far / "x")}}})),
                ("Claude 를 켠 폴더", far, {}, text(claude, {"projects": {str(far): {}}})), ("Claude 를 켠 폴더의 위쪽", far, {}, text(claude, {"projects": {str(far / "x/y"): {}}})),
                ("Claude 를 켠 폴더 · CLAUDE_CONFIG_DIR", far, {"CLAUDE_CONFIG_DIR": str(self.d / "cc")}, text(self.d / "cc/.claude.json", {"projects": {str(far): {}}})),
                ("Claude 를 켠 폴더 · 그 뒤에 CLAUDE_CONFIG_DIR 을 정함", far, {"CLAUDE_CONFIG_DIR": str(self.d / "cc")}, text(claude, {"projects": {str(far): {}}}))]

    def test_off_is_found_wherever_it_is(self):
        """끔이 적힌 자리 하나 × 다른 자리들에 있는 것 × 치는 폴더 — 앞에서 찾은 파일이 뒤의 끔을 가리지 않는다."""
        wrong, n = [], 0
        fresh = self.d
        for i, (name, *_rest) in enumerate(self.places()):
            for around in ("없음", "다른 볼트", "이 볼트의 켬", "볼트가 안 적힌 켬"):
                for j, where in enumerate(("빈 폴더", "다른 볼트", "이 볼트")):
                    self.d = fresh / ("%d-%s-%d" % (i, around, j))
                    self.home = self.d / "home"
                    self.a, self.b = self.d / "가/A", self.d / "나/B"
                    for v in (self.a, self.b):
                        (v / ".obsidian").mkdir(parents=True)
                    cwd = {"빈 폴더": self.d / "빈/곳", "다른 볼트": self.a, "이 볼트": self.b}[where]
                    cwd.mkdir(parents=True, exist_ok=True)
                    rows = self.places()
                    _, folder, env, note = rows[i]
                    folder = {None: cwd, "up": cwd.parent}.get(folder, folder)
                    for _, f, _e, _n in rows if around != "없음" else ():
                        f = {None: cwd, "up": cwd.parent}.get(f, f)
                        if f != folder:
                            self.put(f, {"다른 볼트": self.a, "이 볼트의 켬": self.b}.get(around), "켬")
                    if around != "없음":   # 환경값이 가리키는 자리에도 먼저 찾히는 것이 있다
                        self.put(self.d / "먼저", {"다른 볼트": self.a, "이 볼트의 켬": self.b}.get(around), "켬")
                        env = {"KM_CONFIG": str(self.d / "먼저/km-config.json"), "CLAUDE_PROJECT_DIR": str(self.d / "먼저"), **env}
                    self.put(folder, self.b, "끔")
                    if note:
                        note()
                    n += 1
                    if self.ask(cwd, env=env)["ask"] != "off":
                        wrong.append((name, around, where))
        self.d = fresh
        self.maxDiff = None
        self.assertEqual((n, len(wrong), wrong), (18 * 4 * 3, 0, []))

    def roads(self, cwd=None):
        """표 1-사 — 볼트 B(나/B · 하위 폴더 일기)를 가리키는 경로의 꼴 (이름, 받은 경로). 링크는 여기서 만든다. cwd 를 주면 거기서 센 상대 경로도."""
        sub = self.b / "일기"
        sub.mkdir(exist_ok=True)
        (self.d / "모음").mkdir()
        made = {"볼트로 가는 링크": (self.d / "바로 볼트", self.b), "하위 폴더로 가는 링크": (self.d / "바로 일기", sub), "다른 볼트에서 하위 폴더로 가는 링크": (self.a / "shortcut", sub),
                "다른 볼트에서 볼트로 가는 링크": (self.a / "통째로", self.b), "링크를 가리키는 링크": (self.a / "두 번", self.d / "바로 일기"), "링크인 폴더 안의 링크": (self.a / "모음", self.d / "모음"), "상대 경로를 적은 링크": (self.a / "상대", os.path.relpath(sub, self.a))}
        for at, to in made.values():
            at.symlink_to(to)
        (self.d / "모음/속").symlink_to(sub)
        rows = [("그대로", self.b), ("하위 폴더", sub)] + [(name, at / "속" if name == "링크인 폴더 안의 링크" else at) for name, (at, _to) in made.items()]
        # `..` 는 링크를 푼 자리에서 올라간다 — 글자만 지우면 모두 A 나 딴 폴더가 된다
        rows += [(name + "/..", "%s/%s/.." % (self.a, link)) for name, link in (("다른 볼트의 링크", "shortcut"), ("링크의 링크", "두 번"), ("링크인 폴더 안의 링크", "모음/속"), ("상대 경로를 적은 링크", "상대"), ("링크/.", "shortcut/."))]
        rows += [("링크/../하위", "%s/shortcut/../일기" % self.a), ("하위 폴더/..", "%s/.." % sub), ("링크/../하위/..", "%s/shortcut/../일기/.." % self.a)]
        rows += [("상대 경로로 준 링크/..", os.path.relpath(self.a / "shortcut", cwd) + "/..")] if cwd else []
        loose = pathlib.Path(unicodedata.normalize("NFD", str(sub)))
        return rows + ([("한글 풀어쓰기", loose)] if loose.exists() else [])

    # 표 1-아 — 같은 칸을 두 번 적은 파일(이 볼트의 끔). JSON 은 뒤의 것만 남긴다
    TWICE = {"끔이 앞": '{"search": {"graphrag": false}, "storage": {"obsidian": {"vaultPath": %s}}, "search": {"excludeDirs": []}}',
             "끔이 뒤": '{"search": {"excludeDirs": []}, "storage": {"obsidian": {"vaultPath": %s}}, "search": {"graphrag": false}}',
             "끔 뒤에 켬": '{"search": {"graphrag": false, "graphrag": true}, "storage": {"obsidian": {"vaultPath": %s}}}',
             "켬 뒤에 끔": '{"search": {"graphrag": true, "graphrag": false}, "storage": {"obsidian": {"vaultPath": %s}}}',
             "끔 뒤에 null": '{"search": {"graphrag": false}, "storage": {"obsidian": {"vaultPath": %s}}, "search": null}',
             "경로가 앞(storage 가 둘)": '{"storage": {"obsidian": {"vaultPath": %s}}, "search": {"graphrag": false}, "storage": {"primary": "local"}}',
             "경로가 앞(obsidian 이 둘)": '{"storage": {"obsidian": {"vaultPath": %s}}, "search": {"graphrag": false}, "storage": {"obsidian": {"enabled": true}}}',
             "경로가 앞(뒤는 빈 값)": '{"storage": {"obsidian": {"vaultPath": %s, "vaultPath": ""}}, "search": {"graphrag": false}}',
             "경로가 뒤": '{"storage": {"primary": "local"}, "search": {"graphrag": false}, "storage": {"obsidian": {"vaultPath": %s}}}'}

    def test_off_by_any_road_and_written_twice(self):
        """위의 216칸(자리 18 × 다른 자리의 것 4 × 치는 폴더 3)마다 경로의 꼴 열아홉과 같은 칸 두 번 아홉 — 끔은 끔이고, 다른 볼트의 주소와 보이기를 고르지 않는다."""
        wrong, n, fresh = [], 0, self.d
        address = "http://a:1"
        for i, (name, *_rest) in enumerate(self.places()):
            for around in ("없음", "다른 볼트", "이 볼트의 켬", "볼트가 안 적힌 켬"):
                for j, where in enumerate(("빈 폴더", "다른 볼트", "이 볼트")):
                    self.d = fresh / ("%d-%s-%d" % (i, around, j))
                    self.home, self.a, self.b = self.d / "home", self.d / "가/A", self.d / "나/B"
                    for v in (self.a, self.b):
                        (v / ".obsidian").mkdir(parents=True)
                    cwd = {"빈 폴더": self.d / "빈/곳", "다른 볼트": self.a, "이 볼트": self.b}[where]
                    cwd.mkdir(parents=True, exist_ok=True)
                    roads, rows = self.roads(cwd), self.places()
                    _, folder, env, note = rows[i]
                    folder = {None: cwd, "up": cwd.parent}.get(folder, folder)
                    for _, f, _e, _n in rows if around != "없음" else ():
                        f = {None: cwd, "up": cwd.parent}.get(f, f)
                        if f != folder:
                            self.put(f, {"다른 볼트": self.a, "이 볼트의 켬": self.b}.get(around), "켬")
                    if folder != self.a:   # 다른 볼트는 늘 켬이고 제 주소와 보이기를 적어 두었다
                        self.config(self.a, self.a, {"graphrag": True, "showOtherVaultIndex": True, "sameVaultServer": address}, address)
                    off = self.put(folder, self.b, "끔")
                    if note:
                        note()
                    plain = off.read_text(encoding="utf-8")
                    cells = [(road, "한 번", path, plain) for road, path in roads] + [("그대로", twice, self.b, text % json.dumps(str(self.b), ensure_ascii=False)) for twice, text in self.TWICE.items()]
                    cells += [(road, "경로가 앞(storage 가 둘)", path, self.TWICE["경로가 앞(storage 가 둘)"] % json.dumps(str(self.b), ensure_ascii=False)) for road, path in roads[1:]]
                    for road, twice, path, text in cells:
                        for broken in (False, True):
                            off.write_text(text[:-1] + "," if broken else text, encoding="utf-8")
                            got = self.ask(cwd, path, env=env)
                            n += 1
                            if got["ask"] not in (("off", "unknown") if broken else ("off",)) or got["address"] == address or got["show"] or got["trusted"]:
                                wrong.append((name, around, where, road, twice, broken, got["ask"], got["address"]))
        self.d = fresh
        tally = {k: sum(w[3:6] == k for w in wrong) for k in dict.fromkeys(w[3:6] for w in wrong)}
        self.assertEqual((n, len(wrong), tally), (216 * 2 * (len(roads) * 2 - 1 + len(self.TWICE)), 0, {}))

    def test_the_road_does_not_carry_the_other_vault(self):
        """다른 볼트 A 안의 링크로 B 를 받았다 — A 의 끔도 B 의 것이 아니다. A 를 받으면 그대로 A 의 것이다."""
        for name, road in self.roads():
            self.put(self.a, self.a, "끔")
            self.assertEqual(self.ask(self.away, road)["ask"], "on", name)
            self.put(self.a, None, "끔")   # 볼트가 안 적힌 파일도 그 볼트 안에 있으면 그 볼트의 것
            self.assertEqual(self.ask(self.away, road)["ask"], "on", name)
            self.assertEqual(self.ask(self.away, self.a)["ask"], "off", name)

    def test_the_link_is_the_vault_people_know(self):
        """볼트가 링크이거나(~/vault → 클라우드 폴더) 볼트의 하위 폴더가 볼트 밖을 가리키는 링크인 사람 — 링크 곁과 위쪽에 둔 설정을 잃지 않는다."""
        cloud = self.d / "클라우드/노트"
        (cloud / ".obsidian").mkdir(parents=True)
        known = self.home / "vault"
        known.symlink_to(cloud)
        for folder, named in ((self.home, known), (self.home, cloud), (self.home, None), (cloud, None), (cloud, known), (cloud.parent, known), (cloud.parent, cloud)):
            p = self.put(folder, named, "끔")
            self.assertEqual(self.ask(self.away, known)["ask"], "off", (folder, named))
            if folder != self.home:   # 진짜 경로로 받으면 링크가 어디 있는지는 모른다
                self.assertEqual(self.ask(self.away, cloud)["ask"], "off", (folder, named))
            p.unlink()
        out = self.d / "밖의 자료"   # .obsidian 이 없는 보통 폴더 — 링크가 걸린 볼트의 것이다
        (out / "깊이").mkdir(parents=True)
        (self.b / "자료").symlink_to(out)
        self.put(self.a, self.a, "켬")
        for named in (self.b, None):
            self.put(self.b, named, "끔")
            for path in (self.b / "자료", self.b / "자료/깊이"):
                self.assertEqual(self.ask(self.away, path)["ask"], "off", (named, path))
        plain = self.d / "보통 폴더 볼트"   # .obsidian 없이 노트 폴더로 정한 자리도 설정이 가리키면 볼트다
        (plain / "글").mkdir(parents=True)
        (self.a / "보통").symlink_to(plain / "글")
        self.put(plain, plain, "끔")
        self.assertEqual(self.ask(self.away, self.a / "보통")["ask"], "off")
        self.config(plain, plain, {"graphrag": True}, "")
        self.config(self.a, self.a, {"graphrag": False, "showOtherVaultIndex": True}, "http://a:1")
        got = self.ask(self.away, self.a / "보통")
        self.assertEqual((got["ask"], got["show"], got["address"]), ("on", False, NOWHERE))

    def test_a_settings_file_reached_through_a_link(self):
        """설정 파일의 자리를 링크로 받아도(KM_CONFIG=A/shortcut/km-config.json) 그 파일이 정말 있는 볼트의 것이다 · 거기 적힌 상대 경로도 정말 있는 자리에서."""
        (self.b / "일기").mkdir()
        (self.a / "shortcut").symlink_to(self.b / "일기")
        env = {"KM_CONFIG": str(self.a / "shortcut/km-config.json")}
        for named in (None, "..", self.b):
            self.put(self.b / "일기", named, "끔")
            self.assertEqual((self.ask(self.away, self.b, env)["ask"], self.ask(self.away, self.a, env)["ask"]), ("off", "on"), named)

    def test_up_from_a_link(self):
        """`..` 앞에 링크가 있는 경로 — 같은 폴더(os.path.samefile)면 끔 · 주소 · 보이기 · 색인이 모두 같다. 볼트 · KM_CONFIG · 설정에 적은 볼트 · 색인 · 지금 폴더에서."""
        w, fts = self.srv.km_where, module("km_fts5_ws")

        def seen(cwd, vault):   # 까닭에 적히는 파일 이름은 받은 글자를 따른다
            return {k: v for k, v in self.ask(cwd, vault).items() if k != "why"}
        roads = self.roads()
        self.config(self.a, self.a, {"graphrag": True, "showOtherVaultIndex": True, "sameVaultServer": "http://a:1"}, "http://a:1")
        for search in ({"graphrag": False}, {"graphrag": True, "showOtherVaultIndex": True, "sameVaultServer": "http://b:1"}):
            self.config(self.b, self.b, search, "http://b:1")
            for name, road in roads:
                real = os.path.realpath(road)
                self.assertTrue(os.path.samefile(w.full(str(road)), real), name)
                self.assertEqual(seen(self.away, road), seen(self.away, real), name)
                self.assertEqual(fts.default_db_path(str(road)), fts.default_db_path(real), name)
                self.assertTrue(os.path.samefile(os.path.dirname(fts.vault_config_path(str(road))), real), name)
            for up, real in (("..", self.b), ("../일기", self.b / "일기"), (".", self.b / "일기")):   # 링크로 들어간 폴더에서
                self.assertEqual(seen(self.a / "shortcut", up), seen(self.away, real), up)
        for named in (None, "."):   # 안 적은 파일 · 제 폴더라고 적은 파일
            off = self.put(self.b, named, "끔")
            for env in ({"KM_CONFIG": "%s/shortcut/../km-config.json" % self.a}, {"CLAUDE_PROJECT_DIR": "%s/shortcut/.." % self.a}):
                self.assertEqual((self.ask(self.away, self.b, env)["ask"], self.ask(self.away, self.a, env)["ask"]), ("off", "on"), (named, env))
        off.unlink()
        for written in ("%s/shortcut/.." % self.a, os.path.relpath(self.a / "shortcut", self.away) + "/.."):   # 설정에 적은 볼트
            p = self.put(self.away, written, "끔")
            self.assertEqual((self.ask(self.away, self.b)["ask"], self.ask(self.away, self.a)["ask"]), ("off", "on"), written)
            self.assertTrue(os.path.samefile(module("km_index").vault_from_config([str(p)])[0], self.b), written)
        p.unlink()
        subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / "km_config.py"), "setup", "--vault", "%s/shortcut/.." % self.a, "--config", str(p)], check=True, capture_output=True)
        self.assertTrue(os.path.samefile(json.loads(p.read_text(encoding="utf-8"))["storage"]["obsidian"]["vaultPath"], self.b))
        # 볼트가 링크인 사람은 링크 곁의 설정을 잃지 않는다 — 링크가 아닌 폴더의 .. 는 받은 글자 그대로 한 칸 위다
        known = self.home / "vault"
        known.symlink_to(self.b)
        self.put(self.home, known, "끔")
        self.assertEqual((w.full("%s/일기/.." % known), self.ask(self.away, "%s/일기/.." % known)["ask"]), (str(known), "off"))
        self.assertEqual([w.full(x) for x in ("/가/./나//다/", "~/가", "/")], [os.path.abspath(os.path.expanduser(x)) for x in ("/가/./나//다/", "~/가", "/")])
        (self.home / "km-config.json").unlink()
        self.put(self.d / "옆", self.b, "끔")   # 상대 경로로 다른 링크를 가리키는 링크 — 거쳐 가는 링크의 곁도 본다
        (self.d / "옆/노트").symlink_to(self.b)
        (self.a / "거쳐").symlink_to(os.path.relpath(self.d / "옆/노트", self.a))
        self.assertEqual(self.ask(self.away, self.a / "거쳐")["ask"], "off")

    def broken(self):
        """B 를 거쳐 가다 끊긴 경로 — 운영체제는 못 여는데, `..` 를 글자로 지우면 있는 폴더(A 나 B)가 되는 꼴 (이름, 경로). 폴더의 이름을 바꾸면 이렇게 된다."""
        (self.b / "옛 이름").mkdir()
        (self.b / "글.md").write_text("글\n", encoding="utf-8")
        for name, to in (("shortcut", self.b / "옛 이름"), ("두 번", self.a / "shortcut"), ("돌고", self.a / "돌고"), ("상대", "../B/옛 이름")):
            (self.a / name).symlink_to(to)
        (self.b / "옛 이름").rename(self.b / "새 이름")
        return [("끊긴 링크/..", "%s/shortcut/.." % self.a), ("링크의 링크/..", "%s/두 번/.." % self.a), ("상대 경로를 적은 끊긴 링크/..", "%s/상대/.." % self.a),
                ("저를 가리키는 링크/..", "%s/돌고/.." % self.a), ("없는 폴더/..", "%s/없음/.." % self.b), ("파일/..", "%s/글.md/.." % self.b),
                ("없는 폴더/../하위/..", "%s/없음/../새 이름/.." % self.b), ("상대 경로로 준 끊긴 링크/..", os.path.relpath(self.a / "shortcut", self.away) + "/..")]

    def test_a_road_that_does_not_open_stays_closed(self):
        """full(p) 는 p 와 같은 것을 가리키거나, p 를 못 열면 full(p) 도 못 연다 — 조각 여덟을 다섯까지 이은 모든 경로에서. 못 여는 경로로 준 볼트는 «모름»이다."""
        w, fts = self.srv.km_where, module("km_fts5_ws")
        roads = self.broken()
        (self.a / "산 링크").symlink_to(self.b / "새 이름")
        dead = 0
        for n in range(1, 6):
            for parts in itertools.product(("..", "shortcut", "돌고", "없음", "산 링크", "글.md", "새 이름", "."), repeat=n):
                for start in (self.a, self.b):
                    if "글.md ." in " ".join(parts).split("..")[-1]:   # 파일/. — 같은 파일이다(os.path.abspath 도 이렇게 푼다)
                        continue
                    given = "/".join((str(start), *parts))
                    for got in (w.full(given), w.real_path(given)):
                        if os.path.exists(given):
                            if not os.path.samefile(got, given):
                                self.fail("%s 가 딴 것이 됨: %s" % (given, got))
                        elif ".." in parts and os.path.exists(got):
                            self.fail("못 여는 %s 를 %s 로 되살림" % (given, got))
                    dead += not os.path.exists(given)
        self.assertGreater(dead, 9000)
        for kind in ("켬", "끔"):
            self.config(self.a, self.a, {"graphrag": kind == "켬"}, "http://a:1")
            self.config(self.b, self.b, {"graphrag": kind == "켬", "showOtherVaultIndex": True, "sameVaultServer": "http://b:1"}, "http://b:1")
            for name, road in roads:
                got = self.ask(self.away, road)
                self.assertEqual((got["ask"], got["show"], got["trusted"]), ("unknown", False, ""), (kind, name))
                self.assertNotIn("http://b:1", str(got), name)
        for name, road in roads[:-1]:
            self.assertEqual((w.climb(road), w.spots(road), list(w.ups(road))), ([road], [road], []), name)
            self.assertFalse(fts.is_km_fts_db(road + "/x.db"))
            self.assertRaises(FileNotFoundError, fts.load_scan_rows, road + "/x.db")

    def test_nothing_is_written_through_a_broken_road_or_over_another_vault(self):
        """색인과 설정을 쓰는 모든 명령 — 받은 자리가 끊겼거나 다른 볼트의 것이면 0 아닌 종료로 멈추고, 있던 파일의 지문이 그대로이며 새 파일도 폴더도 없다."""
        fts, index = module("km_fts5_ws"), module("km_index")
        roads = self.broken()
        self.config(self.a, self.a, {"excludeDirs": ["숨김"]})
        self.config(self.b, self.b, {"excludeDirs": ["새 이름"]})
        ours = self.b / "body.db"
        fts.build_ws_uni_db(str(self.b), db_path=str(ours), exclude_dirs=["새 이름"])
        sqlite3.connect(self.b / "graph.db").close()
        (self.b / "graph.db").write_bytes(ours.read_bytes())
        engine = self.d / "engine"
        engine.mkdir()
        ask = self.d / "질문.txt"
        ask.write_text("나\n", encoding="utf-8")

        def everything():
            return {str(q): "링크" if q.is_symlink() else q.read_bytes() if q.is_file() else "폴더" for q in self.d.rglob("*")}

        def still(name, *cmd, db="", rc=(1, 2, 3)):
            was = everything()
            out = subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / cmd[0]), *map(str, cmd[1:])], capture_output=True, text=True, cwd=self.away, env=self.env(KM_BODY_FTS_DB=str(db)), stdin=subprocess.DEVNULL)
            if "--background" in cmd and out.returncode == 0:   # 뒤에서 짓는 것이 끝날 때까지
                time.sleep(2)
            now = everything()
            with self.subTest(name, cmd=cmd[:3], db=str(db)):
                self.assertIn(out.returncode, rc, out.stdout + out.stderr)
                self.assertEqual(sorted(k for k in {*was, *now} if was.get(k) != now.get(k)), [], out.stdout + out.stderr)
                self.assertNotIn("Traceback", out.stderr)
            return out.stdout
        for name, road in roads + [("다른 볼트", str(self.b))]:
            db = road + "/body.db"
            still(name, "km_fts5_ws.py", "build", "--vault", self.a, "--db", db)
            self.assertIn("INDEX_REFRESH=skip(unusable)", still(name, "km_index.py", "rebuild", "--if-exists", "--background", "--vault", self.a, db=db, rc=(0,)))   # 저장한 뒤에 치는 줄
            for more in (["rebuild"], ["rebuild", "--background"], ["rebuild", "--worker"], ["exclude", "add", "새"], ["exclude", "clear"], ["status"], ["search", "--from", ask]):
                still(name, "km_index.py", *more, "--vault", self.a, db=db)
            said = json.loads(still(name, "km_index.py", "exclude", "list", "--vault", self.a, "--format", "json", db=db, rc=(0,)))   # 그래프를 짓는 쪽이 읽는 답 — B 가 뺀 폴더는 없다
            self.assertEqual(said["exclude_dirs"], ["숨김"], name)
        for name, road in roads:
            for more in (["rebuild"], ["rebuild", "--background"], ["exclude", "add", "새"]):
                still(name, "km_index.py", *more, "--vault", road)
            still(name, "km_fts5_ws.py", "build", "--vault", road)
            still(name, "km_config.py", "setup", "--vault", self.b, "--config", road + "/km-config.json")
            still(name, "km_config.py", "setup", "--vault", road, "--config", self.a / "km-config.json")
            still(name, "km_config.py", "endpoint", "--vault", road, "--config", road + "/km-config.json", "--api", "http://127.0.0.1:20001", rc=(0,))   # 볼트의 설정이 없다고 말한다
            for verb in ("record", "build"):
                still(name, "km_index_record.py", verb, "--db", road + "/graph.db", "--vault", self.a, "--engine", engine, *(["--", sys.executable, "-c", ""] if verb == "build" else []))
            with unittest.mock.patch.dict(os.environ, {"HOME": str(self.home)}):
                was = everything()
                self.srv.km_where.remember(road + "/km-config.json")
                self.assertRaises(OSError, module("km_config").write_config, road + "/km-config.json", {})
                self.assertEqual(everything(), was, name)
        still("다른 볼트", "km_config.py", "endpoint", "--vault", self.a, "--config", self.b / "km-config.json", "--api", "http://127.0.0.1:8400", rc=(0,))
        self.assertTrue(index.db_for(fts, str(self.a)).startswith(fts.default_cache_dir()))

    def unmark(self, db):
        """2.0.5 까지 지은 색인처럼 — 어느 볼트의 것인지 적혀 있지 않다."""
        conn = sqlite3.connect(db)
        conn.execute("DELETE FROM db_meta WHERE key = 'vault'")
        conn.commit()
        conn.close()

    def cmd(self, name, *more, db=""):
        p = subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / name), *map(str, more)], capture_output=True, text=True, cwd=self.away, env=self.env(KM_BODY_FTS_DB=str(db), GRAPHRAG_API_URL=""), stdin=subprocess.DEVNULL)
        self.assertNotIn("Traceback", p.stderr)
        return p.returncode, p.stdout + p.stderr

    def look_for(self, vault, db, word):
        """이 볼트에서 찾는 모든 길 → 나온 글(까닭 줄까지)."""
        (self.d / "질문.txt").write_text(word + "\n", encoding="utf-8")
        (self.d / "노트.txt").write_text("README\n", encoding="utf-8")
        return "".join(self.cmd(*c, db=db)[1] for c in (
            ("km_cli_stage.py", "--vault-path", vault, "--query", word, "--keywords", word, "--vault-mode", "same", "--obsidian-cli", "off"),
            ("km_index.py", "search", "--vault", vault, "--from", self.d / "질문.txt"), ("km_index.py", "status", "--vault", vault),
            ("km_fts5_ws.py", "query", "--vault", vault, "--db", db, "--q", word), ("km_note_find.py", "look", "--vault", vault, "--ask", self.d / "질문.txt", "--note", self.d / "노트.txt")))

    def test_notes_in_common_do_not_make_it_ours(self):
        """직접 정한 자리의 색인은 적힌 볼트로만 가린다 — 두 볼트의 노트가 하나도 안 겹치든, 절반이든, 모두든(복사한 볼트) 답이 같다."""
        fts = module("km_fts5_ws")
        print_of = lambda p: (pathlib.Path(p).read_bytes(), os.stat(p).st_mtime_ns)
        for common in ("없음", "절반", "모두"):
            home = self.d / common
            a, b, db = home / "A", home / "B", home / "하나.db"
            for v, name in ((a, "비밀 A"), (b, "비밀 A" if common == "모두" else "우리 B")):
                v.mkdir(parents=True)
                (v / (name + ".md")).write_text("바나나 %s\n" % ("본문 A" if v == a else "본문 B"), encoding="utf-8")
                if common != "없음":
                    (v / "README.md").write_text("바나나\n", encoding="utf-8")
            fts.build_ws_uni_db(str(a), db_path=str(db))
            with self.subTest(common, index="A 의 것이라고 적힘 · A 의 이름을 바꿈"):
                a.rename(home / "옮긴 A")
                was = print_of(db)
                for v in (b, home / "옮긴 A"):
                    out = self.look_for(v, db, "바나나")
                    self.assertEqual(out.count("지금 없는 볼트(%s)의 색인" % a), 4 + (common != "없음"), out)   # 찾는 길마다 까닭 한 줄
                    self.assertNotIn("[fts]", out)
                    self.assertNotIn("본문 A", out)
                    for more in ([], ["--background"], ["--worker"]):
                        rc, out = self.cmd("km_index.py", "rebuild", *more, "--vault", v, db=db)
                        self.assertEqual((rc, print_of(db)), (2, was), out)
                        self.assertRegex(out, "그대로 두고 다른 자리에 지으세요")
                        self.assertNotIn("지우", out)
                (home / "옮긴 A").rename(a)
                self.assertEqual(fts.other_vault(str(db), str(a)), "")
            self.unmark(db)
            conn = sqlite3.connect(db)
            conn.execute("INSERT INTO db_meta VALUES ('exclude_dirs', '[\"뺀 곳\"]')")
            conn.commit()
            conn.close()
            self.assertEqual(fts.exclude_state(str(b), str(db)), (["뺀 곳"], ""))   # 어느 볼트의 것인지 모르면 빼는 쪽으로
            was = print_of(db)
            with self.subTest(common, index="안 적힘"):
                for v in (b, a):   # 찾기와 저장 뒤의 새로 고침은 쓰지도 옮기지도 않는다
                    out = self.look_for(v, db, "바나나")
                    self.assertEqual(out.count("어느 볼트의 것인지 적혀 있지 않은 색인"), 4 + (common != "없음"), out)
                    self.assertNotIn("[fts]", out)
                    self.assertNotIn("본문 A", out)
                    rc, out = self.cmd("km_index.py", "rebuild", "--if-exists", "--background", "--vault", v, db=db)
                    self.assertEqual((rc, out.split(" — ")[0]), (0, "INDEX_REFRESH=skip(unusable)"))
                    self.assertEqual((print_of(db), sorted(x.name for x in home.iterdir())), (was, ["A", "B", "하나.db"]))
                rc, out = self.cmd("km_index.py", "rebuild", "--vault", b, db=db)   # 사람이 직접 시킨 짓기
                kept = [x for x in home.iterdir() if ".before-" in x.name]
                self.assertEqual((rc, len(kept), print_of(kept[0])), (0, 1, was), out)
                self.assertIn(str(kept[0]), out)
                self.assertEqual((fts.other_vault(str(db), str(b)), fts.validate_db(str(db))[2]["vault"]), ("", str(b)))
                self.assertIn("[fts]", self.look_for(b, db, "바나나"))
                self.assertNotIn("[fts]", self.look_for(a, db, "바나나"))
                self.assertEqual(self.cmd("km_index.py", "rebuild", "--vault", b, db=db)[0], 0)   # 그 뒤로는 옆에 더 남기지 않는다
                self.assertEqual(len([x for x in home.iterdir() if ".before-" in x.name]), 1)

    def test_the_index_kept_beside_is_never_lost(self):
        """어느 볼트의 것인지 안 적힌 색인 옆에 남기기 — 짓다 끊김 · 옆에 남기고 바꾸기 전에 끊김 · 못 바꿈 · 하드 링크가 안 되는 디스크 · 같은 이름이 있음 · 곁 파일에 남은 내용. 옛 색인의 내용은 늘 어딘가에 온전하다."""
        fts = module("km_fts5_ws")
        db = self.d / "자리" / "하나.db"
        db.parent.mkdir()
        fts.build_ws_uni_db(str(self.a), db_path=str(db))
        self.unmark(db)
        was, kept = db.read_bytes(), lambda: sorted(x for x in db.parent.iterdir() if ".before-" in x.name)
        build = ("import os, signal, sys; sys.path.insert(0, %r)\nimport km_fts5_ws as F\ndead = lambda *a, **k: os.kill(os.getpid(), signal.SIGKILL)\ndef no(*a, **k): raise OSError(95, 'no')\nreal, aside = os.replace, F._put_aside\n"
                 "def after(db):\n    aside(db)\n    dead()\n%%s\nF.build_ws_uni_db(%r, db_path=%r, put_aside=True)" % (str(SCRIPTS), str(self.b), str(db)))
        run = lambda how: subprocess.run([sys.executable, "-I", "-B", "-c", build % how], capture_output=True, text=True).returncode
        nolink = "os.link = no\n"

        def reset():
            for x in db.parent.iterdir():
                x.unlink()
            db.write_bytes(was)
        self.assertEqual((run("F.parse_markdown = dead"), db.read_bytes(), kept()), (-9, was, []))   # 짓는 중
        reset()
        self.assertEqual((run("F._put_aside = after"), db.read_bytes(), [x.read_bytes() for x in kept()]), (-9, was, [was]))   # 제자리도 비지 않는다
        self.assertEqual((run(""), len(kept())), (0, 2))   # 그 뒤에 다시 지으면 된다
        self.assertEqual([x.read_bytes() for x in kept()], [was, was])
        reset()
        self.assertEqual((run(nolink + "F._put_aside = after"), db.read_bytes(), [x.read_bytes() for x in kept()]), (-9, was, [was]))   # 하드 링크가 없는 디스크 — 베끼므로 제자리도 그대로다
        reset()   # 이름을 고른 뒤에 같은 이름이 생겨도 덮지 않는다
        for link in ("", nolink):
            self.assertEqual((run(link + "import pathlib\nF.os.path.lexists = lambda p, r=os.path.lexists: '.before-' not in p and r(p)\nF.time.strftime = lambda *a: '.before-그때'\npathlib.Path(%r).write_text('남의 것')" % (str(db) + ".before-그때")), db.read_bytes()), (1, was), link)
            self.assertEqual([x.read_text(encoding="utf-8") for x in kept()], ["남의 것"], link)
        for link in ("", nolink):   # 다 지었는데 못 바꿈 → 제자리로
            reset()
            self.assertEqual((run(link + "os.replace = no"), db.read_bytes(), [x.name for x in db.parent.iterdir()]), (1, was, ["하나.db"]), link)
        for link in ("", nolink):   # 같은 이름이 이미 있음 → 다른 이름
            reset()
            theirs = pathlib.Path(str(db) + ".before-그때")
            theirs.write_text("남의 것", encoding="utf-8")
            self.assertEqual(run(link + "F.time.strftime = lambda *a: '.before-그때'"), 0)
            self.assertEqual((theirs.read_text(encoding="utf-8"), pathlib.Path(str(theirs) + "-2").read_bytes(), len(kept())), ("남의 것", was, 2), link)
        for link in ("", nolink):   # -wal 에만 있는 내용도 함께 남고, 새 색인에는 안 붙는다
            reset()
            conn = sqlite3.connect(db)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("INSERT INTO db_meta VALUES ('손본 것', '여기')")
            conn.commit()
            both = [pathlib.Path(str(db) + x).read_bytes() for x in ("", "-wal")]   # 닫으면 합쳐지므로 연 채로 뜬다
            conn.close()
            reset()
            for x, text in zip(("", "-wal"), both):
                pathlib.Path(str(db) + x).write_bytes(text)
            self.assertNotIn("여기".encode(), both[0])
            everything = lambda: {x.name: x.read_bytes() for x in db.parent.iterdir() if not x.name.endswith("-shm")}   # -shm = 읽기만 해도 생기는 잠금
            before = everything()
            self.assertEqual((run(link + "os.replace, moved = (lambda a, b: no() if b == %r else real(a, b)), 0" % str(db)), everything()), (1, before), link)   # 못 바꾸면 곁 파일까지 제자리로
            self.assertEqual((run("os.link, F.shutil.copyfileobj = no, lambda a, b, n: no() if a.name == %r else None" % str(db)), everything()), (1, before))   # 색인 파일을 못 남기면 만든 것만 치운다
            self.assertEqual(run(link), 0)
            old = next(x for x in kept() if not x.name.endswith(("-wal", "-shm")))
            conn = sqlite3.connect(old)
            self.assertEqual(conn.execute("SELECT value FROM db_meta WHERE key = '손본 것'").fetchall(), [("여기",)], link)
            conn.close()
            self.assertFalse(os.path.exists(str(db) + "-wal"))
            conn = sqlite3.connect(db)
            self.assertEqual((conn.execute("PRAGMA integrity_check").fetchall(), conn.execute("SELECT value FROM db_meta WHERE key = '손본 것'").fetchall()), ([("ok",)], []))
            conn.close()

    def child(self, name, args, how="", **env):
        """대본 하나를 다른 프로세스로 — how = 부르기 전에 끼워 넣을 글(real · wait · slow 를 쓸 수 있다)."""
        text = ("import os, sys, time\nsys.path.insert(0, %r)\nsys.argv = ['x'] + %r\nreal, here, go = os.replace, %r, %r\ndef wait():\n    open(here, 'w').close()\n    while not os.path.exists(go): time.sleep(0.02)\n"
                "def slow(end):\n    def f(a, b, **k):\n        if str(b).endswith(end): wait()\n        return real(a, b, **k)\n    os.replace = f\n"
                "    import km_swap as S\n    for name in ('exchange', 'shift'):\n        setattr(S, name, lambda a, b, was=getattr(S, name): (str(b).endswith(end) and wait(), was(a, b))[1])\n%s\nimport %s as M\nsys.exit(M.main())") % (
                    str(SCRIPTS), [str(a) for a in args], str(self.d / "here"), str(self.d / "go"), how, name)
        return subprocess.Popen([sys.executable, "-B", "-c", text], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=self.away, env=self.env(GRAPHRAG_API_URL="", **env))

    def overlap(self, first, second, end, kill=False, how="", also=None, **env):
        """첫째가 end 를 바꾸기 바로 앞에 멈춘 사이 둘째를 켠다. 둘째가 끝나거나 1.5초가 지나면 첫째를 놓아준다(kill = 그 자리에서 죽인다) → 둘의 (끝 번호, 글)."""
        for x in ("here", "go"):
            (self.d / x).unlink(missing_ok=True)
        a = self.child(*first, how=how + "\nslow(%r)" % end, **env)
        until = time.time() + 30
        while not (self.d / "here").exists() and a.poll() is None and time.time() < until:
            time.sleep(0.02)
        self.assertIsNone(a.poll(), "바꾸는 데까지 오지 않음")
        b = self.child(*second, how=how, **{**env, **(also or {})})   # also = 둘째 창에서만 다른 환경값
        with contextlib.suppress(subprocess.TimeoutExpired):
            b.wait(1.5)
        a.kill() if kill else (self.d / "go").touch()
        out = [(x.communicate(timeout=60)[0], x.returncode)[::-1] for x in (a, b)]
        self.assertNotIn("Traceback", "" if kill else out[0][1] + out[1][1])
        return out

    def test_two_windows_build_into_one_place(self):
        """한 자리에 두 프로세스가 동시에 지음 — 된다고 말한 쪽의 색인이 남고, 다른 볼트의 것은 말없이 사라지지 않는다. 쥔 채 죽어도 다음 것이 된다."""
        fts = module("km_fts5_ws")
        db = self.d / "자리" / "하나.db"
        db.parent.mkdir()
        (self.d / "다른 길").symlink_to(db.parent)
        fts.build_ws_uni_db(str(self.a), db_path=str(db))
        ours = db.read_bytes()
        self.unmark(db)
        old = db.read_bytes()
        kept = lambda: sorted(x for x in db.parent.iterdir() if ".before-" in x.name)

        def whole():
            with contextlib.closing(sqlite3.connect(db)) as conn:
                return fts.validate_db(str(db))[0], fts.other_vault(str(db), str(self.a)), conn.execute("PRAGMA integrity_check").fetchall()
        nodir = ("import km_where as W, stat, pwd\nseize = W.seize\nW.seize = lambda fd: None if stat.S_ISDIR(os.fstat(fd).st_mode) else seize(fd)\n"
                 "pwd.getpwuid = lambda u: type('P', (), {'pw_dir': %r})" % str(self.d / "계정의 집"))   # 폴더에 잠금을 걸 수 없는 디스크
        (self.d / "계정의 집").mkdir()
        others = {k: str(self.d / "다른 창" / k) for k in ("HOME", "TMPDIR", "XDG_STATE_HOME", "XDG_CONFIG_HOME", "XDG_RUNTIME_DIR")}
        for x in others.values():
            os.makedirs(x)

        def reset(was):
            for x in db.parent.iterdir():
                x.unlink()
            if was:
                db.write_bytes(was)
        rebuild = lambda v: ("km_index", ("rebuild", "--vault", v))
        by_hand = lambda v, at=db: ("km_fts5_ws", ("build", "--vault", v, "--db", at))
        for name, was in (("빈 자리", b""), ("어느 볼트의 것인지 안 적힘", old), ("이미 A 의 것", ours)):
            for first, second, how in ((rebuild(self.a), rebuild(self.b), ""), (by_hand(self.a), by_hand(self.b, self.d / "다른 길" / "하나.db"), ""), (rebuild(self.a), rebuild(self.b), nodir)):   # 끝의 것은 둘째 창의 환경값이 다 다르다
                with self.subTest(name, how=how[:9], by=first[0]):
                    reset(was)
                    (rc_a, out_a), (rc_b, out_b) = self.overlap(first, second, "하나.db", how=how, also=others if how else {}, KM_BODY_FTS_DB=str(db))
                    self.assertEqual((rc_a, rc_b, whole()), (0, 2, (True, "", [("ok",)])), out_a + out_b)
                    self.assertRegex(out_b, "다른 볼트.*의 색인이라 쓰지 않습니다")
                    self.assertEqual([x.read_bytes() for x in kept()], [old] if was == old else [])
                    self.assertEqual(sorted(x.name for x in db.parent.iterdir()), sorted(["하나.db"] + [x.name for x in kept()]))
            with self.subTest(name, same="같은 볼트 둘"):
                reset(was)
                got = self.overlap(rebuild(self.a), rebuild(self.a), "하나.db", KM_BODY_FTS_DB=str(db))
                self.assertEqual(([rc for rc, _ in got], whole()), ([0, 0], (True, "", [("ok",)])), got)
                self.assertEqual([x.read_bytes() for x in kept()], [old] if was == old else [])
            with self.subTest(name, kill="잠금을 쥔 채 죽음"):
                reset(was)
                (rc_a, _), (rc_b, out) = self.overlap(rebuild(self.b if was != ours else self.a), rebuild(self.a), "하나.db", kill=True, KM_BODY_FTS_DB=str(db))
                self.assertEqual((rc_a, rc_b, whole()), (-9, 0, (True, "", [("ok",)])), out)
        (self.d / "파일").touch()
        for how, says in ((nodir.replace("else seize(fd)", "else None"), "잠금을 걸 수 없어 쓰지 않았습니다"), (nodir.replace("계정의 집", "파일"), "잠금을 둘 자리가 없어 쓰지 않았습니다"), ("import km_where as W\nW.LOCK_WAIT_S = 0.2\nW.seize = lambda fd: False", "다른 창이 이 폴더의")):   # 잠금을 아예 못 걸거나 오래 못 잡으면 — 쓰지 않고 말한다
            for name, args in (rebuild(self.a), by_hand(self.a)):
                reset(old)
                p = self.child(name, args, how, KM_BODY_FTS_DB=str(db))
                out = p.communicate(timeout=60)[0]
                self.assertEqual((p.returncode, db.read_bytes(), [x.name for x in db.parent.iterdir()]), (2, old, ["하나.db"]), out)
                self.assertIn(says, out)
        where = module("km_where")
        (self.d / "이름.db").symlink_to(db)
        with where.locked(str(self.d / "이름.db")):   # 링크로 주어도 진짜 자리의 잠금 · 쥔 채 또 잡지 않는다
            fd = os.open(db.parent, os.O_RDONLY)
            self.assertIs(where.seize(fd), False)
            os.close(fd)
            with self.assertRaises(RuntimeError), where.locked(str(self.d / "아무것")):
                pass
        with where.locked(str(db)):
            pass

    def test_a_list_that_was_emptied_does_not_come_back(self):
        """뺄 폴더 — «그 칸이 없음»과 «사용자가 비운 []»은 다르다. 옛 색인의 목록을 옮겨 적거나 색인을 짓는 사이에 다른 창이 목록을 바꾸면 그쪽을 따른다."""
        fts, idx = module("km_fts5_ws"), module("km_index")
        db, cfg = self.d / "하나.db", self.a / "km-config.json"
        for name in ("가", "나"):
            self.note(self.a, name + "/글.md", "바나나\n")
        inside = lambda: fts.read_exclude_dirs(str(db))

        def set_list(rows):
            self.config(self.a, self.a, {} if rows is None else {"excludeDirs": rows})

        def rebuild(*cmd, change=None, at=""):
            """rebuild 를 하다가 at 의 때에 change 를 한다 → (끝 번호, 글)."""
            done, real = [], getattr(fts, at) if at else None

            def during(*a, **k):
                if not done:
                    done.append(1)
                    change()
                return real(*a, **k)
            with unittest.mock.patch.dict(os.environ, {"KM_BODY_FTS_DB": str(db), "HOME": str(self.home)}), contextlib.redirect_stdout(io.StringIO()) as out, \
                    unittest.mock.patch.object(idx, "load_fts", lambda: fts), unittest.mock.patch.object(fts, at, during) if at else contextlib.nullcontext():
                return idx.main([*(cmd or ("rebuild",)), "--vault", str(self.a)]), out.getvalue()

        def old_index():   # 색인에만 목록이 있는 옛 판
            fts.build_ws_uni_db(str(self.a), db_path=str(db), exclude_dirs=["가"])
            set_list(None)
        said = lambda: json.loads(cfg.read_text(encoding="utf-8")).get("search", {}).get("excludeDirs")
        old_index()
        self.assertEqual((rebuild()[0], said(), inside()), (0, ["가"], ["가"]))   # 칸이 없으면 옮겨 적는다
        for at in ("save_config_exclude_dirs", "parse_markdown"):   # 옮겨 적기 바로 앞 · 짓는 동안
            for now in ([], ["나"]):
                with self.subTest(at=at, now=now):
                    old_index()
                    rc, out = rebuild(change=lambda: set_list(now), at=at)
                    self.assertEqual((rc, said(), inside()), (0, now, now), out)
        with self.subTest("짓는 동안 하나를 뺌"):
            set_list(["가", "나"])
            self.assertEqual((rebuild(change=lambda: set_list(["나"]), at="parse_markdown")[0], said(), inside()), (0, ["나"], ["나"]))
        with self.subTest("비운 것과 없는 것 · exclude add"):   # 칸이 없는 것을 보고 더하는 사이에 다른 창이 비움
            os.unlink(db)
            set_list(None)
            rc, out = rebuild("exclude", "add", "가", change=lambda: set_list([]), at="save_config_exclude_dirs")
            self.assertEqual((rc, said()), (2, []), out)
            self.assertIn("그 사이에 다른 창이 뺄 폴더 목록을 바꿈", out)
        with self.subTest("끝없이 바뀜"):
            set_list(["가"])
            self.assertEqual(rebuild()[0], 0)
            was, n, real = db.read_bytes(), itertools.count(), fts.parse_markdown
            with unittest.mock.patch.object(fts, "parse_markdown", side_effect=lambda *a, **k: (set_list(["%d" % next(n)]), real(*a, **k))[1]):
                rc, out = rebuild()
            self.assertEqual((rc, db.read_bytes()), (2, was), out)
            self.assertIn("그 사이에 뺄 폴더 목록이 바뀜", out)

    def test_two_windows_fix_one_note(self):
        """노트 고치기(/km:reform find)의 쓰기도 같은 잠금 안이다 — 다른 창이 쥐고 있으면 쓰지 않고 말한다."""
        find, where = module("km_note_find"), sys.modules["km_where"]
        p = self.a / "a.md"
        was = p.read_bytes()
        fd = os.open(self.a, os.O_RDONLY)
        self.assertIs(where.seize(fd), True)
        with unittest.mock.patch.object(where, "LOCK_WAIT_S", 0.2), self.assertRaises(where.NoLock):
            find.write_note(str(self.a), "a.md", was, b"new")
        os.close(fd)
        self.assertEqual(p.read_bytes(), was)
        find.write_note(str(self.a), "a.md", was, b"new")
        with self.assertRaises(find.No):
            find.write_note(str(self.a), "a.md", was, b"other")
        self.assertEqual(p.read_bytes(), b"new")

    def test_two_windows_change_the_settings(self):
        """설정과 셋업한 자리의 목록을 두 프로세스가 동시에 고침 — 된다고 말한 것은 둘 다 남는다."""
        cfg, book = self.a / "km-config.json", self.home / ".local/state/tofukyung-km/config-places.json"
        said = lambda *keys: functools.reduce(lambda x, k: (x or {}).get(k), keys, json.loads(cfg.read_text(encoding="utf-8")))
        setup = lambda *more, v=self.a: ("km_config", ("setup", "--config", v / "km-config.json", "--vault", v, *more))
        point = ("km_config", ("endpoint", "--config", cfg, "--vault", self.a, "--api", "http://127.0.0.1:21999"))
        leave = lambda name: ("km_index", ("exclude", "add", name, "--vault", self.a))
        address, left, notion = ("linking", "semantic_adapter", "endpoint"), ("search", "excludeDirs"), ("storage", "notion", "enabled")
        for name in ("가", "나"):
            (self.a / name).mkdir()
        env = {"KM_BODY_FTS_DB": str(self.d / "하나.db")}
        for first, second, want in ((setup("--notion", "on"), point, {notion: True, address: "http://127.0.0.1:21999"}), (point, setup("--notion", "on"), {notion: True, address: "http://127.0.0.1:21999"}),
                                    (setup("--notion", "on"), setup("--obsidian", "on"), {notion: True, ("storage", "obsidian", "enabled"): True}),
                                    (leave("가"), point, {left: ["가"], address: "http://127.0.0.1:21999"}), (point, leave("가"), {left: ["가"], address: "http://127.0.0.1:21999"})):
            with self.subTest(first=first[1][0], second=second[1][0]):
                self.config(self.a, self.a)
                got = self.overlap(first, second, "km-config.json", **env)
                self.assertEqual(([rc for rc, _ in got], {k: said(*k) for k in want}), ([0, 0], want), got)
        with self.subTest("뺄 폴더 둘"):   # 같은 칸을 둘이 고치면 뒤의 것이 멈추고 말한다
            self.config(self.a, self.a)
            (rc_a, _), (rc_b, out) = self.overlap(leave("가"), leave("나"), "km-config.json", **env)
            self.assertEqual((rc_a, rc_b, said(*left)), (0, 2, ["가"]), out)
            self.assertIn("그 사이에 다른 창이 뺄 폴더 목록을 바꿈", out)
        with self.subTest("셋업 둘 · 볼트가 다름"):
            for x in (cfg, self.b / "km-config.json", book):
                x.unlink(missing_ok=True)
            got = self.overlap(setup(), setup(v=self.b), "config-places.json", **env)
            self.assertEqual(([rc for rc, _ in got], sorted(json.loads(book.read_text(encoding="utf-8")))), ([0, 0], [str(cfg), str(self.b / "km-config.json")]), got)

    def test_the_refresh_after_saving_makes_nothing_new(self):
        """저장 뒤의 새로 고침은 뒤에서 짓는 쪽까지 그 규칙이다 — 켠 뒤에 색인이 없어지거나 안 적힌 것으로 바뀌면 만들지도 옮기지도 않는다. 기다리는 부탁에 사람이 시킨 것이 섞이면 사람의 규칙."""
        fts, idx = module("km_fts5_ws"), module("km_index")
        db = self.d / "자리" / "하나.db"
        db.parent.mkdir()
        fts.build_ws_uni_db(str(self.a), db_path=str(db))
        ours = db.read_bytes()
        self.unmark(db)
        old, now = db.read_bytes(), lambda: {x.name: x.read_bytes() for x in db.parent.iterdir() if not x.name.endswith(".log")}
        lock, again, _ = idx.refresh_paths(str(db))
        started = []

        def start(*more, vault=self.a):
            """새로 고침을 켜되 뒤에서 짓는 쪽은 붙들어 둔다 → 그 명령."""
            started.clear()
            with unittest.mock.patch.dict(os.environ, {"KM_BODY_FTS_DB": str(db), "HOME": str(self.home)}), unittest.mock.patch.object(idx.subprocess, "Popen", lambda cmd, **k: started.append(cmd) or unittest.mock.Mock(pid=os.getpid())), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                rc = idx.main(["rebuild", "--background", "--vault", str(vault), *more])
            return rc, out.getvalue()

        def work():
            p = subprocess.run(started[0], capture_output=True, text=True, cwd=self.away, env=self.env(KM_BODY_FTS_DB=str(db)))
            self.assertNotIn("Traceback", p.stderr)
            return p.stdout

        def put(text):
            for x in db.parent.iterdir():
                x.unlink()
            db.write_bytes(text)
        for name, change, left in (("없어짐", db.unlink, {}), ("안 적힌 것으로", lambda: db.write_bytes(old), {"하나.db": old})):
            for queued in ((), ("--if-exists",)):
                with self.subTest(name, queued=queued):
                    put(ours)
                    self.assertIn("started", start("--if-exists")[1])
                    if queued:
                        cmd = list(started)
                        self.assertIn("queued", start(*queued)[1])
                        started[:] = cmd
                    change()
                    out = work()
                    self.assertEqual(now(), left, out)
                    self.assertIn("INDEX_REFRESH=skip", out)
            with self.subTest(name, how="다 짓고 바꾸려는 때"):
                put(ours)
                with unittest.mock.patch.object(fts, "parse_markdown", side_effect=lambda *a, real=fts.parse_markdown, **k: (change() if now() != left and "하나.db" in now() and now()["하나.db"] == ours else None, real(*a, **k))[1]):
                    with contextlib.redirect_stdout(io.StringIO()) as out:
                        idx.run_worker(fts, str(self.a), str(db), True)
                self.assertEqual(now(), left, out.getvalue())
        for name, first, later, hand in (("사람 뒤에 자동", (), ("--if-exists",), True), ("자동 뒤에 사람", ("--if-exists",), (), True), ("자동 둘", ("--if-exists",), ("--if-exists",), False)):
            with self.subTest(name):
                put(ours)
                start(*first)
                cmd = list(started)
                self.assertIn("queued", start(*later)[1])
                self.assertIn("queued", start("--if-exists")[1])   # 자동이 뒤에 와도 사람의 부탁을 지우지 않는다
                started[:] = cmd
                db.write_bytes(old)
                out = work()
                self.assertEqual((fts.other_vault(str(db), str(self.a)) == "", [x.read_bytes() for x in db.parent.iterdir() if ".before-" in x.name]), (hand, [old] if hand else []), out)
                self.assertFalse(os.path.exists(lock) or os.path.exists(again))
        with self.subTest("짓다 끊긴 쪽이 남긴 사람의 부탁"):   # 이 볼트의 것이면 이어받고, 다른 볼트의 것이면 버린다
            for vault, hand in ((self.a, True), (self.b, False)):
                put(ours)
                pathlib.Path(again).write_text("\n%s\n" % vault, encoding="utf-8")
                self.assertIn("started", start("--if-exists")[1])
                db.write_bytes(old)
                out = work()
                self.assertEqual(fts.other_vault(str(db), str(self.a)) == "", hand, out)
        with self.subTest("오래 걸려 다른 쪽이 넘겨받음"):   # 남의 자리는 안 치운다
            put(ours)
            pathlib.Path(lock).write_text("1 1\n%s\n" % self.a, encoding="utf-8")
            with unittest.mock.patch.object(idx, "do_build", lambda *a, **k: pathlib.Path(lock).write_text("2 2\n%s\n" % self.a, encoding="utf-8") and 0):
                idx.run_worker(fts, str(self.a), str(db))
            self.assertEqual(pathlib.Path(lock).read_text(encoding="utf-8").split("\n")[0], "2 2")
        put(ours)   # 다른 볼트의 색인을 짓는 중이면 «끝나면 한 번 더»라고 하지 않는다
        db.unlink()
        self.assertIn("started", start()[1])
        rc, out = start(vault=self.b)
        self.assertEqual((rc, "queued" in out, os.path.exists(again)), (2, False, False), out)
        self.assertIn(str(self.a), out)

    def test_whose_body_index(self):
        """본문 색인에 어느 볼트의 것인지 적는다 — 두 볼트가 한 자리(KM_BODY_FTS_DB)를 쓰면 덮지도 보여 주지도 않는다. 같은 볼트인지는 적힌 폴더로만 보고, 노트로 짐작하지 않는다."""
        fts, stage = module("km_fts5_ws"), module("km_cli_stage")
        db = str(self.d / "하나.db")
        mine = lambda v, at=db: fts.other_vault(at, str(v)) == ""
        fts.build_ws_uni_db(str(self.b), db_path=db)
        self.assertEqual((mine(self.b), mine(self.a)), (True, False))
        self.assertEqual([stage.our_fts_db({"vault_path": str(v), "body_fts_db": db}, fts) for v in (self.b, self.a)], [db, ""])
        (self.b / "남의 글.md").write_text("바나나\n", encoding="utf-8")   # 함께 쓰던 자리에서 A 로 찾으면 B 의 노트가 나왔다
        (self.a / "우리 글.md").write_text("바나나\n", encoding="utf-8")
        fts.build_ws_uni_db(str(self.b), db_path=db)
        (self.d / "질문.txt").write_text("바나나\n", encoding="utf-8")
        for v, own, other in ((self.a, "우리 글", "남의 글"), (self.b, "남의 글", "우리 글")):
            find = lambda *cmd: subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / cmd[0]), *map(str, cmd[1:])], capture_output=True, text=True, cwd=self.away, env=self.env(KM_BODY_FTS_DB=db, GRAPHRAG_API_URL="")).stdout
            out = find("km_cli_stage.py", "--vault-path", v, "--query", "바나나", "--keywords", "바나나", "--vault-mode", "same", "--obsidian-cli", "off")
            self.assertEqual((own in out, other in out), (True, False), out)
            out = find("km_index.py", "search", "--vault", v, "--from", self.d / "질문.txt") + find("km_fts5_ws.py", "query", "--vault", v, "--db", db, "--q", "바나나")
            self.assertEqual((own in out, other in out), (v == self.b, False), out)
        (self.d / "이름.db").symlink_to(db)   # 링크로 가리켜도
        self.assertFalse(mine(self.a, self.d / "이름.db"))
        (self.d / "볼트로").symlink_to(self.b)
        (self.a / "일기로").symlink_to(self.b / "일기")
        (self.b / "일기").mkdir()
        for same in (self.d / "볼트로", "%s/일기로/.." % self.a, self.d / "b"):   # 같은 볼트를 다른 글자로 — 다시 짓기도 된다
            if os.path.exists(same):   # 대소문자를 가리는 디스크에는 b 가 없다
                self.assertTrue(mine(same), same)
                fts.build_ws_uni_db(str(same), db_path=db)
        self.unmark(db)   # 2.0.5 까지는 볼트를 적지 않았다
        self.assertEqual((mine(self.b), mine(self.a)), (False, False))
        with unittest.mock.patch.dict(os.environ, {"KM_BODY_FTS_CACHE_DIR": str(self.d / "곳간")}):   # 볼트마다 다른 자리에 있는 옛 색인은 노트를 다 바꿨어도 그 볼트의 것이다
            own = fts.default_db_path(str(self.a))
            os.makedirs(os.path.dirname(own))
            shutil.move(db, own)
            self.assertTrue(mine(self.a, own))
            fts.build_ws_uni_db(str(self.a))
            self.assertEqual(fts.validate_db(own)[2]["note_count"], "2")
            self.assertEqual(os.listdir(os.path.dirname(own)), [os.path.basename(own)])   # 옆에 남기는 것은 직접 정한 자리에서만
        nfc, nfd = self.d / "가나", self.d / unicodedata.normalize("NFD", "가나")   # 한글 이름의 두 꼴
        nfc.mkdir()
        (nfc / "글.md").write_text("글\n", encoding="utf-8")
        fts.build_ws_uni_db(str(nfc), db_path=str(self.d / "한글.db"))
        self.assertTrue(not nfd.exists() or mine(nfd, self.d / "한글.db"))

    def test_every_tool_goes_up_from_the_link(self):
        """`링크/..` 로 준 볼트와 색인 — 뺀 폴더 · 본문 색인 · 주소 적기 · 지난 대화가 링크가 있는 볼트 A 가 아니라 정말 그 볼트 B 를 본다."""
        fts, index = module("km_fts5_ws"), module("km_index")
        (self.b / "일기").mkdir()
        (self.b / "일기/눈.md").write_text("# 눈\n썰매를 탔다\n", encoding="utf-8")
        (self.b / "숨김").mkdir()
        (self.b / "숨김/비밀.md").write_text("# 비밀\n썰매\n", encoding="utf-8")
        (self.a / "남.md").write_text("# 남\n썰매\n", encoding="utf-8")
        (self.a / "shortcut").symlink_to(self.b / "일기")
        road, db = "%s/shortcut/.." % self.a, "%s/shortcut/../본문.db" % self.a
        self.config(self.a, self.a, {"graphrag": True}, "http://127.0.0.1:8400")
        ours = self.config(self.b, self.b, {"memoryBank": False, "excludeDirs": ["숨김"]})
        self.assertEqual(fts.exclude_state(road), fts.exclude_state(str(self.b)))
        self.assertEqual(fts.exclude_state(road)[0], ["숨김"])
        self.assertEqual((len(fts.folders_on_disk(road, "숨김")), fts.rel_in_vault(str(self.b / "일기/새것.md"), road)), (1, "일기/새것.md"))
        self.assertTrue(os.path.samefile(fts.ShownLines(road, ["숨김"]).vault, self.b))
        fts.build_ws_uni_db(road, db_path=db, exclude_dirs=["숨김"])
        self.assertTrue((self.b / "본문.db").is_file())
        self.assertFalse((self.a / "본문.db").exists())
        for path in (db, str(self.b / "본문.db")):
            self.assertEqual([r[0] for r in fts.search_ws_uni(path, "썰매")], ["일기/눈.md"], path)
            self.assertTrue(fts.validate_db(path)[0], path)
            one = fts.WSUniSearcher(path)
            self.assertTrue(os.path.samefile(one.db_path, self.b / "본문.db"), path)
            one.close()
        with unittest.mock.patch.dict(os.environ, {"KM_BODY_FTS_DB": db, "KM_BODY_FTS_CACHE_DIR": "%s/shortcut/../곳간" % self.a}):
            self.assertTrue(os.path.samefile(index.db_for(fts, road), self.b / "본문.db"))
            self.assertTrue(os.path.samefile(os.path.dirname(fts.default_cache_dir()), self.b))
            self.assertEqual(fts.exclude_state(road)[0], ["숨김"])
        self.assertTrue(os.path.samefile(fts._resolve_cli_db(argparse.Namespace(db=db)), self.b / "본문.db"))
        self.assertTrue(os.path.samefile(index.resolve(argparse.Namespace(vault=road, config=None, action="status"))[0], self.b))
        run = lambda name, *more: subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / name), *more], capture_output=True, text=True, cwd=self.away, env=self.env(GRAPHRAG_API_URL=""))
        self.assertIn("MB_STATE=disabled(config)", run("km_memory_bank.py", "--query", "x", "--vault", road).stdout)
        (self.home / "B").symlink_to(self.b)   # ~ 를 글자 그대로 준 볼트도 — 못 풀면 지금 폴더의 설정(다른 볼트)이 가리키는 볼트로 본다
        for v in ("~/B", "~/B/일기/..", "%s/shortcut/.." % self.a):
            here = self.config(self.away, self.a, {"memoryBank": True})
            self.assertIn("MB_STATE=disabled(config)", run("km_memory_bank.py", "--query", "x", "--config", "./km-config.json", "--config", v + "/km-config.json", "--vault", v).stdout, v)
            with unittest.mock.patch.dict(os.environ, {"HOME": str(self.home)}):
                self.assertEqual(self.srv.km_where.of(v, [str(here)]), [], v)
                self.assertEqual([os.path.realpath(p) for p in self.srv.km_where.for_vault(v)[0]], [os.path.realpath(ours)], v)
            here.unlink()
        for given in (road + "/km-config.json", str(self.away / "없음.json")):   # serve 가 새 주소를 적는 자리
            run("km_config.py", "endpoint", "--api", "http://127.0.0.1:8407", "--vault", road, "--config", given)
            self.assertIn("8407", ours.read_text(encoding="utf-8"), given)
            self.assertNotIn("8407", (self.a / "km-config.json").read_text(encoding="utf-8"), given)
            self.config(self.b, self.b, {"memoryBank": False})
        beside = self.config(self.b / "곁", self.b)
        run("km_config.py", "endpoint", "--api", "http://127.0.0.1:8407", "--vault", road, "--config", "%s/shortcut/../곁/km-config.json" % self.a)
        self.assertIn("8407", beside.read_text(encoding="utf-8"))
        with unittest.mock.patch.dict(os.environ, {"KM_BODY_FTS_DB": db}):   # 뺀 폴더가 색인에만 적힌 옛 볼트
            self.assertEqual(fts.exclude_state(road)[0], ["숨김"])

    def test_one_reading_of_one_file(self):
        """값을 읽는 곳과 «누구의 것인가»를 정하는 곳이 한 파일을 같게 푼다 — 저장 · 색인 · 보기도 같은 볼트를 본다."""
        w = self.srv.km_where
        for name, text in self.TWICE.items():
            p = self.away / "km-config.json"
            p.write_text(text % json.dumps(str(self.b), ensure_ascii=False), encoding="utf-8")
            with self.subTest(name):
                cfg = self.srv.read_config(str(p))
                self.assertEqual((self.srv.at(cfg, "storage", "obsidian", "vaultPath"), self.srv.at(cfg, "search", "graphrag")), (str(self.b), False))
                self.assertEqual((w.named(str(p)), w.vault_of(str(p)), module("km_index").vault_from_config([str(p)])[0]), (str(self.b),) * 3)
                said = subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / "km_config.py"), "show", str(p)], capture_output=True, text=True).stdout
                self.assertEqual((self.srv.at(json.loads(said), "storage", "obsidian", "vaultPath"), self.srv.at(json.loads(said), "search", "graphrag")), (str(self.b), False))
                p.write_text((text % json.dumps(str(self.b), ensure_ascii=False))[:-1], encoding="utf-8")
                self.assertEqual((w.named(str(p)), w.vault_of(str(p))), (str(self.b), ""))

    def test_off_written_twice_in_any_words(self):
        """끔으로 치는 값(빈 글자도)과 켬 · null 을 앞뒤로 적었다 — 어느 차례여도 끔."""
        for no in (False, "false", "off", 0, ""):
            for more in (True, "true", None):
                for two in ((no, more), (more, no)):
                    (self.b / "km-config.json").write_text('{"search": {"graphrag": %s, "graphrag": %s}}' % tuple(map(json.dumps, two)), encoding="utf-8")
                    self.assertEqual(self.ask(self.away)["ask"], "off", two)

    def test_an_old_path_left_as_a_comment(self):
        """주석(JSON 이 깨진다)으로 옛 볼트의 경로를 남겨 둔 사람 — 앞에 있든 뒤에 있든 그 파일은 이 볼트의 것이고, 못 읽었으니 묻지 않는다."""
        now, old = ('"vaultPath": %s' % json.dumps(str(v), ensure_ascii=False) for v in (self.b, self.a))
        for folder in (self.b, self.away):
            for text in ('{"storage": {"obsidian": {%s}},\n // %s\n "search": {"graphrag": false}}' % (now, old), '{\n // %s\n "storage": {"obsidian": {%s}}, "search": {"graphrag": false}}' % (old, now)):
                p = folder / "km-config.json"
                p.write_text(text, encoding="utf-8")
                self.assertEqual(self.ask(self.away)["ask"], "unknown", text)
                p.unlink()

    def test_the_same_file_by_two_names(self):
        """설정 파일 하나를 링크로 두 자리에 두었다 — 먼저 찾은 이름이 누구의 것인지를 정하지 않는다."""
        far = self.d / "공용"
        self.put(far, None, "끔")
        (self.b / "km-config.json").symlink_to(far / "km-config.json")
        self.put(self.away, self.b, "켬")
        for env in ({}, {"KM_CONFIG": str(far / "km-config.json")}, {"CLAUDE_PROJECT_DIR": str(far)}):
            self.assertEqual(self.ask(self.away, env=env)["ask"], "off", env)

    def test_a_folder_inside_the_vault(self):
        """볼트의 하위 폴더를 받았으면 그 볼트의 설정을 본다 · 하위 폴더가 스스로 볼트면 그 볼트의 것만."""
        sub, own = self.b / "일기", self.b / "안의 볼트"
        sub.mkdir()
        (own / ".obsidian").mkdir(parents=True)
        for folder, name in ((self.b, self.b), (self.b, None), (self.home / ".config/km", self.b)):
            p = self.put(folder, name, "끔")
            self.assertEqual((self.ask(self.away, sub)["ask"], self.ask(self.away, own)["ask"]), ("off", "on"), folder)
            p.unlink()
        self.put(self.b, self.b, "켬")
        self.put(self.b / "일기", self.a, "끔")   # 거기 있어도 다른 볼트를 적은 파일은 안 본다
        self.assertEqual(self.ask(self.away, sub)["ask"], "on")

    def test_search_written_twice(self):
        """«search 안에 적으세요»를 보고 search 칸을 하나 더 만들었다 — 앞 칸의 끔이 살아 있다."""
        for first, second in (('{"graphrag": false}', '{"showOtherVaultIndex": true}'), ('{"showOtherVaultIndex": true}', '{"graphrag": false}')):
            (self.b / "km-config.json").write_text('{"search": %s, "storage": {"obsidian": {"vaultPath": "%s"}}, "search": %s}' % (first, self.b, second), encoding="utf-8")
            got = self.ask(self.away)
            self.assertEqual((got["ask"], got["show"]), ("off", True))

    def test_a_list_of_places_that_cannot_be_read(self):
        """셋업한 자리의 목록 · Claude 를 켠 폴더의 목록이 있는데 못 읽으면 끔이 있는지 모르는 것이다 — 묻지 않고 그 파일을 말한다."""
        book = self.home / ".local/state/tofukyung-km/config-places.json"
        book.parent.mkdir(parents=True)
        for p in (book, self.home / ".claude.json"):
            p.write_text("{", encoding="utf-8")
            got = self.ask(self.away)
            self.assertEqual((got["ask"], str(p) in got["why"]), ("unknown", True), got)
            self.put(self.b, self.b, "끔")
            self.assertEqual(self.ask(self.away)["ask"], "off")
            self.put(self.b, self.b, "")
            p.write_text("[]" if p == book else "{}", encoding="utf-8")
            self.assertEqual(self.ask(self.away)["ask"], "on")
            p.unlink()

    def test_the_home_folder_is_a_vault(self):
        (self.home / ".obsidian").mkdir()
        self.put(self.home / ".config/km", None, "끔")
        self.assertEqual(self.ask(self.away)["ask"], "off")

    def test_an_address_without_http(self):
        self.config(self.b, self.b, {"sameVaultServer": "127.0.0.1:28000"}, "127.0.0.1:28000")
        got = self.ask(self.away)
        self.assertEqual((got["address"], got["trusted"]), ("http://127.0.0.1:28000",) * 2)

    def test_values_that_are_neither(self):
        for v, want in ((True, "on"), ("true", "on"), (False, "off"), ("false", "off"), ("off", "off"), (0, "off"), ([], "off"), (None, "on")):
            self.config(self.b, self.b, {"graphrag": v, "x": 1})
            self.assertEqual(self.ask(self.away)["ask"], want, v)

    def test_no_vault_known(self):
        """찾는 볼트를 모르면 찾은 파일을 모두 본다 — 끔이 하나라도 있으면 끔."""
        self.put(self.away, self.a, "끔")
        self.assertEqual(self.ask(self.away, "")["ask"], "off")

    def test_the_folder_is_not_there(self):
        """없는 폴더(잘린 이름 · 끊긴 드라이브 · 윈도우 꼴 · 파일)면 묻지 않고 그 경로를 말한다. 끔은 끔. 있는 폴더는 어떻게 적어도 전과 같다."""
        v = self.vault("home/회사 볼트", {"a.md": "가\n"})
        (self.d / "link").symlink_to(v)
        gone = [str(v)[:-3], "/Volumes/none/v", "C:\\Users\\me\\v", str(v / "a.md")]
        for said, want in ((None, "unknown"), ({"showOtherVaultIndex": True}, "unknown"), ({"graphrag": True}, "unknown"), ({"graphrag": False}, "off")):
            self.config(self.home / ".config/km", v, said)
            for bad in gone:
                got = self.ask(self.away, bad)
                self.assertEqual(got["ask"], want, bad)
                if want == "unknown":
                    self.assertIn(os.path.basename(bad), got["why"])
        (self.home / ".config/km/km-config.json").unlink()
        for ok in (str(v), str(v) + "/", "~/회사 볼트", str(self.d / "link"), "."):
            self.assertEqual(self.ask(v, ok)["ask"], "on", ok)
        apart = unicodedata.normalize("NFD", str(v))   # 맥에서는 같은 폴더, 리눅스에서는 없는 폴더
        self.assertEqual(self.ask(v, apart)["ask"], "on" if os.path.isdir(apart) else "unknown")

    def test_no_path_was_given(self):
        """경로를 못 받으면 다른 볼트의 결과 보이기를 켠 때만 묻는다(그 밖에는 물어도 숨긴다)."""
        for none in ("", "  "):
            self.assertEqual(self.ask(self.away, none)["ask"], "unknown")
            self.config(self.away, self.a, {"showOtherVaultIndex": True})
            self.assertEqual(self.ask(self.away, none)["ask"], "on")
            (self.away / "km-config.json").unlink()


class OffMeansNoRequest(Base):
    """꺼 두었으면 어느 폴더에서 쳐도, 서버에 묻는 어느 줄을 쳐도 요청 0. 켜 두었으면 그 볼트의 주소로만 간다."""

    def lines(self, vault, server):
        """명령 글에서 서버에 묻는 줄 전부 → [(이름, 셸 글)] · 값은 모델이 옮겨 적는 그대로(주소를 받았고, 앞 단계가 되었다고 쳐도)."""
        vals = "VAULT_PATH='%s'; SEARCH_ENDPOINT=%s; QUERY='합성'; TOP_K=5; BOOST_Q='합성'; KEYWORDS_TOP='합성'; " % (vault, server.url)
        out = []
        for doc in DOCS:
            t1 = block(doc, "KM_CFG_LINE=", "gr_fetch()")
            out.append((doc + " Tier 1", vals + t1))
            # 뒤 블록들은 앞 블록이 찍은 값을 받아 친다
            seen = vals + t1 + "\nGRAPHRAG_STATE=\"${GRAPHRAG_STATE%% *}\"\n"
            out.append((doc + " Tier 1-S", seen + block(doc, "FRESH_CLI=")))
            out.append((doc + " Tier 1-T", seen + block(doc, "BOOST_Q")))
            deep = block(doc, "KM_DEEP=")
            out.append((doc + " Tier 2-D", re.sub(r'^QUERY="….*$', vals + 'VAULT_MODE=same; LOCAL_RANK_B64=W10=; API=%s; KM_MODE=QUICK' % server.url, deep, flags=re.M)))
        out.append(("Tier 0-R", vals + "KM_RULES='%s'\n" % (SCRIPTS / "km_rules_route.py") + next(l for l in (ROOT / DOCS[0]).read_text(encoding="utf-8").splitlines() if '"$KM_RULES" --auto' in l)))
        save = next(l.strip() for l in (ROOT / "commands/knowledge-manager.md").read_text(encoding="utf-8").splitlines() if "/api/search" in l and "curl" in l)
        (self.d / "word.txt").write_text("합성\n", encoding="utf-8")
        out.append(("저장 Phase A-G", save.replace("<KM_DIR>", str(SCRIPTS)).replace("<VAULT_PATH>", str(vault)).replace("<KM_SAVE>", str(self.d))))
        return out

    def test_off_is_off_from_an_unrelated_folder(self):
        vault = self.vault("vault", {"a.md": "# 첫 글\n합성 [[b]]\n", "b.md": "둘째\n"})
        server = self.serve(["a.md"], self.build(vault))
        rules = {"ruleCorpus": {"root": str(vault), "globs": ["*.md"]}}
        for name, folder, keep in (("셋업한 폴더", self.d / "setup", True), ("볼트 맨 위", vault, False), ("모든 폴더용", self.home / ".config/km", False), ("위쪽 폴더", self.d, False)):
            for off in (False, True):
                p = self.config(folder, vault, dict(rules, **({"graphrag": False} if off else {})), server.url, keep)
                for where, text in self.lines(vault, server):
                    if where == "Tier 0-R" and folder != vault:   # 규칙 찾기는 명령 글이 넘긴 두 파일에서만 규칙 자리를 읽는다
                        self.config(vault, vault, rules, server.url)
                    server.forget()
                    out = self.sh(text)
                    if where == "Tier 0-R" and folder != vault:
                        (vault / "km-config.json").unlink()
                    with self.subTest(place=name, off=off, line=where):
                        if off:
                            self.assertEqual(server.asked, [], out)
                        else:
                            self.assertIn("/api/search", server.asked, out)
                p.unlink()

    def test_a_vault_road_that_does_not_open(self):
        """A/바로 → B/옛 이름 인데 B 의 폴더 이름을 바꿨다 — A/바로/.. 로 준 볼트는 못 여는 경로라 A 와 B 가 다 켜 있어도 요청 0."""
        a, b = self.vault("A", {"a.md": "합성\n"}), self.vault("B", {"b.md": "합성\n"})
        server = self.serve(["b.md"], self.build(b))
        for v in (a, b):
            self.config(v, v, {"graphrag": True}, server.url)
        (a / "바로").symlink_to(b / "옛 이름")
        for where, text in self.lines("%s/바로/.." % a, server):
            if where != "Tier 0-R":   # 볼트를 받지 않고 넘긴 설정 파일을 본다
                out = self.sh(text)
                self.assertEqual(server.asked, [], (where, out))

    def test_off_leaves_nothing_behind(self):
        """꺼 둔 볼트에서 서버에 묻는 줄을 모두 쳐도 — 볼트 · 작업 폴더 · 홈 · 색인 · 임시 폴더에 생기거나 바뀐 파일이 없다(고친 시각까지)."""
        vault = self.vault("vault", {"a.md": "# 첫 글\n합성 [[b]]\n", "b.md": "둘째\n"})
        self.config(vault, vault, {"graphrag": False})
        server = self.serve(["a.md"], self.build(vault))
        rows = self.lines(vault, server)
        for name, text in rows:
            was = IndexRecord.everything(self)
            self.sh(text, GRAPHRAG_API_URL=server.url)
            now = IndexRecord.everything(self)
            with self.subTest(name):
                self.assertEqual((server.asked, sorted(k for k in {*was, *now} if was.get(k) != now.get(k))), ([], []))

    def test_standing_in_another_vault(self):
        """지금 폴더는 볼트 A, 찾는 볼트는 B — A 가 켬이어도 B 의 끔이, A 가 끔이어도 B 의 켬이 이기고, A 의 서버에는 가지 않는다."""
        a, b = self.vault("A", {"a.md": "가\n"}), self.vault("B", {"b.md": "합성\n"})
        theirs, ours = self.serve(["a.md"], self.build(a, "ia")), self.serve(["b.md"], self.build(b, "ib"))
        rules = {"ruleCorpus": {"root": str(b), "globs": ["*.md"]}}
        for a_on, b_on in itertools.product((True, False), repeat=2):
            self.config(a, a, dict(rules, graphrag=a_on), theirs.url)
            self.config(b, b, dict(rules, graphrag=b_on), ours.url)
            for where, text in self.lines(b, theirs):   # 모델이 A 의 설정에서 읽은 주소를 넘겨도
                for s in (theirs, ours):
                    s.forget()
                out = self.sh(text, cwd=a)
                deep = "Tier 2-D" in where   # 깊은 검색은 앞 단계가 찍은 주소를 받는다
                with self.subTest(a=a_on, b=b_on, line=where):
                    if not b_on:
                        self.assertEqual(ours.asked + theirs.asked, [], out)
                    elif not deep:
                        self.assertEqual((theirs.asked, "/api/search" in ours.asked), ([], True), out)

    def test_state_says_off_by_config(self):
        vault = self.vault("vault", {"a.md": "합성\n"})
        server = self.serve(["a.md"], self.build(vault))
        self.config(self.d / "setup", vault, {"graphrag": False}, keep=True)
        for doc in DOCS:
            for sh in SHELLS:
                got = self.tier1(doc, vault, server, sh)
                self.assertEqual((got["GRAPHRAG_STATE"], got["VAULT_MODE"]), ("disabled(config)", ""), got["out"])
        self.assertEqual(server.asked, [])

    def test_silence_follows_the_file_for_every_folder(self):
        """«모두 끄고 이 볼트만 켬» — 이 볼트의 파일이 말이 없을 때만 모든 폴더용 끔을 따른다."""
        vault = self.vault("vault", {"a.md": "합성\n"})
        server = self.serve(["a.md"], self.build(vault))
        every = self.home / ".config/km/km-config.json"
        every.parent.mkdir(parents=True)
        every.write_text(json.dumps({"search": {"graphrag": False}, "linking": {"semantic_adapter": {"endpoint": server.url}}}), encoding="utf-8")
        self.config(vault, vault, {"excludeDirs": []})
        got = self.mode(vault, server)
        self.assertEqual((got["GRAPHRAG_STATE"], server.asked), ("disabled(config)", []), got["out"])
        self.config(vault, vault, {"graphrag": True})
        self.assertEqual(self.mode(vault, server)["rows"], ["a.md"])

    def test_unreadable_settings_ask_nothing(self):
        vault = self.vault("vault", {"a.md": "합성\n"})
        server = self.serve(["a.md"], self.build(vault))
        p = self.config(self.d / "setup", vault, {"graphrag": False}, keep=True)
        p.write_text(p.read_text(encoding="utf-8")[:-1] + ",", encoding="utf-8")   # 끝이 깨진 파일
        got = self.mode(vault, server)
        self.assertEqual((got["GRAPHRAG_STATE"], server.asked), ("disabled(exclude)", []), got["out"])
        self.assertIn(str(p), got["out"])

    def test_a_path_cut_at_the_space(self):
        """«…/회사 볼트»가 «…/회사»로 잘려 왔고 끔을 적은 파일을 찾을 길이 없어도 — 서버에 묻는 어느 줄에서도 요청 0, 못 찾은 경로를 말한다."""
        vault = self.vault("회사 볼트", {"a.md": "합성\n"})
        server = self.serve(["a.md"], self.build(vault))
        self.config(vault, vault, {"graphrag": False}, server.url)
        for path in (str(vault)[:-3], ""):
            for where, text in self.lines(path, server):
                server.forget()
                out = self.sh(text, GRAPHRAG_API_URL=server.url)
                with self.subTest(path=path, line=where):
                    self.assertEqual(server.asked, [], out)
        got = self.mode(str(vault)[:-3], server)
        self.assertEqual((got["GRAPHRAG_STATE"], got["VAULT_MODE"], server.asked), ("disabled(exclude)", "", []), got["out"])
        self.assertIn("볼트 폴더를 찾지 못함: %s —" % str(vault)[:-3], got["out"])
        for sh in SHELLS:  # zsh 의 echo 는 거꿀빗금을 풀어 버린다
            self.assertIn("\\Users\\new —", self.tier1(DOCS[0], "C:\\Users\\new", server, sh)["out"])
        tail = self.sh("python3 -I -B '%s' --vault-path '%s' --keywords 합성 --query 합성 --graphrag-state 'disabled(exclude)'" % (SCRIPTS / "km_cli_stage.py", str(vault)[:-3]))
        self.assertIn("검색 서버에 묻지 않음(볼트 폴더를 찾지 못함)", tail)
        self.assertNotIn("a.md", tail)

    def test_missing_helper_asks_nothing(self):
        """옛 설치에 대본이 없으면 묻지 않는다."""
        vault = self.vault("vault", {"a.md": "합성\n"})
        server = self.serve(["a.md"], self.build(vault))
        for doc in DOCS:
            got = self.tier1(doc, vault, server, CLAUDE_PLUGIN_ROOT=str(self.d / "none"))
            self.assertEqual((got["GRAPHRAG_STATE"], server.asked), ("disabled(exclude)", []), got["out"])
            self.assertIn("업데이트", got["out"])

    def test_the_command_a_user_types(self):
        """tofugraph.sh search 도 같은 길 — 끄면 요청 0, 켜면 이 볼트의 줄만."""
        ours, theirs = self.vault("ours", OURS), self.vault("theirs", THEIRS)
        tg = "bash '%s' search 합성" % (SCRIPTS / "graphrag-ops/tofugraph.sh")
        mine, foreign = self.serve(["장보기.md"], self.build(ours, "m")), self.serve(["장보기.md", "회사/계획.md"], self.build(theirs, "t"))
        for server, search, want, asked in ((mine, None, True, 1), (mine, {"graphrag": False}, False, 0), (foreign, None, False, 1)):
            self.config(ours, ours, search, server.url)
            server.forget()
            out = self.sh(tg, cwd=ours)
            self.assertEqual((json.dumps("장보기.md")[1:-1] in out, server.asked.count("/api/search")), (want, asked), out)
            self.assertNotIn(json.dumps("계획")[1:-1], out)

    def test_past_conversations(self):
        """지난 대화의 끔 · 켬 · 묻기도 다른 볼트의 파일에서 오지 않는다. 이 볼트에서는 하나라도 끔이면 끔."""
        vault, other = self.vault("vault", {"a.md": "합성\n"}), self.vault("other", {"x.md": "x\n"})
        ask = "python3 -I -B '%s' --query=x --config ./km-config.json --config '%s/km-config.json' --config \"$HOME/.config/km/km-config.json\" --vault '%s'" % (SCRIPTS / "km_memory_bank.py", vault, vault)
        self.assertIn("MB_STATE=absent", self.sh(ask))
        self.config(self.d / "setup", vault, {"memoryBank": False}, keep=True)
        self.assertIn("MB_STATE=disabled(config)", self.sh(ask))
        for doc in DOCS:   # 명령 글의 블록도 그 볼트를 넘긴다
            self.assertIn("MB_STATE=disabled(config)", self.sh(block(doc, "KM_MB=", "MB_OUT="), VAULT_PATH=str(vault), QUERY="x"))
        self.config(self.away, other, {"memoryBank": True})   # 다른 볼트의 켬은 이 볼트의 끔을 못 이긴다
        self.assertIn("MB_STATE=disabled(config)", self.sh(ask))
        (vault / "일기").mkdir()
        (other / "shortcut").symlink_to(vault / "일기")   # 다른 볼트 안의 링크로 받아도 이 볼트의 끔이다(표 1-사)
        self.config(other, other, {"memoryBank": True})
        self.assertIn("MB_STATE=disabled(config)", self.sh(ask.replace("'%s'" % vault, "'%s/shortcut'" % other).replace("'%s/km-config.json'" % vault, "'%s/km-config.json'" % other)))
        self.config(self.d / "setup", other, {"memoryBank": False}, keep=True)
        for said in (False, "off"):   # 다른 볼트의 끔은 이 볼트의 것이 아니다
            self.config(self.away, other, {"memoryBank": said})
            self.assertIn("MB_STATE=absent", self.sh(ask))

    def test_another_vaults_consent_sends_nothing(self):
        """깊은 검색의 동의(노트 발췌를 모델에 보냄)도 찾는 볼트의 것만."""
        a, b = self.vault("A", {"a.md": "가\n"}), self.vault("B", {"b.md": "나\n"})
        deep = module("km_deep")
        self.config(a, a, {"consent": "A"})
        self.config(b, b, {"consent": "B"})
        seen = []

        def record(_q, **k):
            seen.append((k["config"].get("search") or {}).get("consent"))
            return {}
        with unittest.mock.patch.object(deep, "deep", side_effect=record), unittest.mock.patch.object(deep, "format_lines", return_value=[]):
            for files in ([a, b], [b, a], [a]):
                deep.main(["--question", "q", "--vault-path", str(b)] + [x for f in files for x in ("--config", str(f / "km-config.json"))])
            for v in (a, b):
                (v / ".obsidian").mkdir()
            (a / "shortcut").symlink_to(b)   # A 안의 링크로 B 를 받아도 A 의 동의를 쓰지 않는다
            for files in ([a, b], [a]):
                deep.main(["--question", "q", "--vault-path", str(a / "shortcut")] + [x for f in files for x in ("--config", str(f / "km-config.json"))])
        self.assertEqual(seen, ["B", "B", None, "B", None])


# ---------- 표 2 ----------

MARK = "SECRET표지"


class WhatIsShown(Base):
    """화면에 나가는 글자는 이 볼트의 파일에서 확인된 것만."""

    # 서버가 줄 수 있는 칸 모두(엔진 1.6.0 의 답) + 이름을 모르는 칸
    ROW = dict({k: MARK + k for k in ("entity", "description", "matched_alias", "matched_phrase", "type", "confidence", "community", "source", "note_id", "없던칸")},
               source_note="README.md", score=0.5, rerank_score=2.0, aliases=[MARK], more={"x": MARK})

    def surfaces(self, vault, server):
        """서버의 답이 화면에 닿는 자리마다 → (이름, 나온 글)."""
        for name, text in OffMeansNoRequest.lines(self, vault, server):
            yield name, self.sh(text + ("\nprintf 'ROWS=%s\\n' \"${TIER1_JSON:-}\"" if name.endswith("Tier 1") else ""), cwd=vault)
        yield "tofugraph search", self.sh("bash '%s' search 합성" % (SCRIPTS / "graphrag-ops/tofugraph.sh"), cwd=vault)

    def test_every_field_on_every_surface(self):
        v = self.vault("ours", OURS)
        db = self.build(v)
        rows = [self.ROW, dict(self.ROW, source_note=MARK + ".md"), dict(self.ROW, source_note=None), MARK]
        for name, text, code in (("칸마다 표지", json.dumps({"query": MARK, "snapshot_id": MARK, "expanded": MARK, "results": rows}), 200), ("목록이 아님", json.dumps([MARK]), 200),
                                 ("results 가 글", json.dumps({"results": MARK}), 200), ("JSON 이 아님", MARK, 200), ("오류 답", json.dumps({"detail": MARK, "results": rows}), 500)):
            server = self.serve(text, db, code=code)
            self.config(v, v, {"ruleCorpus": {"root": str(v), "globs": ["*.md"]}}, server.url)
            for where, out in self.surfaces(v, server):
                with self.subTest(answer=name, where=where):
                    self.assertNotIn(MARK, out)
                    self.assertNotIn(json.dumps(MARK)[1:-1], out)
                    if name == "칸마다 표지" and where.endswith(("Tier 1", "Tier 1-T", "Phase A-G", "tofugraph search")):
                        self.assertIn("README.md", out)

    def test_the_row_is_made_anew(self):
        v = self.vault("ours", OURS)
        got = module("km_search_server").ours(str(v), [self.ROW, dict(self.ROW, score="0.5", rerank_score=float("nan")), dict(self.ROW, entity="장보기", score=True)])
        self.assertEqual(got, [{"entity": "README", "source_note": "README.md", "score": 0.5, "rerank_score": 2.0}, {"entity": "장보기", "source_note": "README.md", "rerank_score": 2.0}])

    def test_a_name_from_the_other_vault(self):
        """한 색인에 A 다음 B 를 build 해서, 경로가 같은 README.md 에 A 의 이름이 남아 있다."""
        ours, theirs = self.vault("ours", OURS), self.vault("theirs", THEIRS)
        self.build(theirs)
        server = self.serve([dict(row("README.md"), entity="인수 계획"), row("장보기.md")], self.build(ours))
        self.config(ours, ours, None, server.url)
        got = self.tier1(DOCS[0], ours, server)
        self.assertEqual((got["VAULT_MODE"], got["rows"]), ("same", ["README.md", "장보기.md"]), got["out"])
        self.assertNotIn("인수", got["out"])

    def test_names_that_are_kept(self):
        srv = module("km_search_server")
        nfd = unicodedata.normalize("NFD", "된장찌개")
        v = self.vault("ours", {"글.md": "---\ntitle: 큰 제목\naliases: [다른 이름]\n---\n# 첫 줄\n[[링크 이름|보이는 글]] #꼬리표 API Key\n", "%s.md" % nfd: "끓이기\n", "큰 글.md": "가" * (1 << 20) + " 맨 끝 이름\n"})
        for name in ("글", "큰 제목", "다른 이름", "첫 줄", "링크 이름", "꼬리표", "api key", unicodedata.normalize("NFD", "큰 제목")):
            self.assertEqual(srv.known_name(str(v), "글.md", name), name)
        for name in ("남의 이름", "", None, 7, "큰\n제목", "첫 줄\n[[링크 이름"):  # 끝의 것은 노트에 글자 그대로 있어도 두 줄이다
            self.assertEqual(srv.known_name(str(v), "글.md", name), "글")
        self.assertEqual(srv.known_name(str(v), "%s.md" % nfd, "된장찌개"), "된장찌개")
        self.assertEqual(srv.known_name(str(v), "큰 글.md", "맨 끝 이름"), "큰 글")

    def test_paths_that_leave_the_vault(self):
        srv = module("km_search_server")
        v = self.vault("ours", OURS)
        (self.d / "밖.md").write_text("밖\n", encoding="utf-8")
        (v / "고리.md").symlink_to(self.d / "밖.md")
        for rel in ("../밖.md", str(self.d / "밖.md"), "고리.md", "없음.md", "일기", "", " ", None, 3, "a\0b"):
            self.assertEqual(srv.ours(str(v), [dict(row("x"), source_note=rel)]), [], rel)

    def test_reading_the_index_file_directly(self):
        """저장할 때 색인 파일을 바로 읽는 찾기 — 이 볼트의 기록이 있을 때만, 같은 거름."""
        ours, theirs = self.vault("ours", OURS), self.vault("theirs", THEIRS)
        db = self.build(ours)
        conn = sqlite3.connect(db)
        conn.execute("INSERT INTO entities (name, type, description, source_note, community_id) VALUES ('장보기 %s', '%s', '%s', 'README.md', 1)" % (MARK, MARK, MARK))
        conn.execute("INSERT INTO entities (name, source_note, community_id) VALUES ('장보기 %s', '%s.md', 1)" % (MARK, MARK))
        conn.commit()
        conn.close()
        (self.d / "word.txt").write_text("장보기\n", encoding="utf-8")

        def find(index):
            return self.sh("python3 -I -B '%s' graph --vault '%s' --from word.txt --db '%s'" % (SCRIPTS / "km_vault_find.py", ours, index), cwd=self.d)
        out = find(db)
        self.assertIn("장보기.md", out)
        self.assertNotIn(MARK, out)
        for index in (self.build(theirs, "t"), self.build(ours, "bare", record=False)):
            out = find(index)
            self.assertIn("FIND=0", out)
            self.assertNotIn(".md", out)

    def test_rules_search_never_prints_what_the_server_said(self):
        """규칙 찾기는 서버의 답으로 «돌릴지»만 정한다 — 이름이 겹쳐 돌아도 다른 볼트의 제목과 경로는 화면에 없다."""
        ours = self.vault("ours", dict(OURS, **{"AGENTS.md": "# 규칙\n장보기 전에 목록을 쓴다\n"}))
        server = self.serve([dict(row("README.md"), entity="남의 제목"), "회사/계획.md"])
        self.config(ours, ours, {"ruleCorpus": {"root": str(ours), "globs": ["*.md"]}}, server.url)
        out = self.sh("python3 %s --auto --config '%s/km-config.json' --query 장보기" % (SCRIPTS / "km_rules_route.py", ours))
        self.assertEqual(server.asked, ["/api/search"])
        self.assertIn("vault_mode=unknown(names-match)", out)
        self.assertIn("AGENTS.md", out)
        self.assertNotIn("남의 제목", out)
        self.assertNotIn("계획", out)

    def test_show_other_shows_it_as_other(self):
        ours, theirs = self.vault("ours", OURS), self.vault("theirs", THEIRS)
        server = self.serve(["README.md", "회사/계획.md"], self.build(theirs))
        self.config(self.d / "setup", ours, {"showOtherVaultIndex": True}, server.url, keep=True)
        got = self.mode(ours, server)
        self.assertEqual((got["VAULT_MODE"], got["rows"], got["SHOW_OTHER_VAULT"]), ("other", ["README.md", "회사/계획.md"], "1"), got["out"])

    def two(self, _overlap):
        return self.vault("ours", OURS), self.vault("theirs", THEIRS)

    def test_local_search_still_answers_when_the_server_is_hidden(self):
        """숨긴 뒤에도 바로 다음 블록(이 볼트의 로컬 검색)은 이 볼트의 노트를 낸다 — 겹치는 이름이 있어도 same 으로 되돌리지 않는다."""
        ours, theirs = self.two(3)
        server = self.serve(SHARED + ["회사/계획.md"], self.build(theirs))
        self.config(self.d / "setup", ours, None, server.url, keep=True)
        for doc in DOCS:
            got = self.tier1(doc, ours, server)
            for paths in ("", "|".join(SHARED)):   # 모델이 서버의 경로를 그대로 옮겨 적었어도
                out = self.sh(block(doc, "KM_STAGE=", "--tier1-paths"), VAULT_PATH=str(ours), VAULT_MODE=got["VAULT_MODE"], GRAPHRAG_STATE="ok", KEYWORDS_TOP="두부", QUERY="두부", TIER1_PATHS=paths)
                self.assertIn("장보기.md", out)
                self.assertRegex(out, r"검색: 이 볼트 로컬 검색\(.*확인되지 않아 숨김")
                self.assertNotIn("VAULT_MODE=same", out)

    def test_stage_only_lowers(self):
        """같은 볼트라고 올리지 않고 내리기만 한다."""
        ours, _ = self.two(0)
        stage = module("km_cli_stage")
        for model, paths, want in (("other", "README.md", "other"), ("", "README.md", "other"), ("same", "README.md", "same"), ("same", "회사/계획.md", "other"), ("other", "회사/계획.md", "other"), ("same", "", "same"), ("", "", "")):
            self.assertEqual(stage.check_vmode({"vault_mode": model, "vault_path": str(ours), "tier1_paths": paths})[1], want, (model, paths))


# ---------- 표 3 ----------

class WhichIndex(Base):
    """어느 색인인가 — 그 번호에서 듣는 프로세스가 열어 둔 파일. 서버의 말은 근거가 아니다."""

    def setUp(self):
        super().setUp()
        self.ours, self.theirs = self.vault("ours", OURS), self.vault("theirs", THEIRS)
        self.srv = module("km_search_server")

    def seen(self, server, **more):
        return self.srv.whose(str(self.ours), server if isinstance(server, str) else server.url, **more)[0]

    def test_from_the_command_text(self):
        """명령 글의 블록으로 — 맞는 서버의 줄은 나오고, 그 밖은 0줄에 까닭 한 줄."""
        mine, foreign, bare = self.build(self.ours, "m"), self.build(self.theirs, "t"), self.build(self.ours, "b", record=False)
        for name, db, says, want, word in (("이 볼트", mine, None, "same", ""), ("다른 볼트", foreign, None, "other", "tofugraph build"), ("기록이 없음", bare, None, "other", "tofugraph record"),
                                           ("다른 컴퓨터(색인을 안 열어 둠)", "", mine, "other", "sameVaultServer")):
            server = self.serve(SHARED, db, says=says)
            self.config(self.d / "setup", self.ours, None, server.url, keep=True)
            got = self.mode(self.ours, server)
            with self.subTest(name):
                self.assertEqual((got["VAULT_MODE"], got["rows"], got["GRAPHRAG_STATE"]), (want, SHARED if want == "same" else [], "ok"), got["out"])
                self.assertEqual("KM_SERVER_NOTE" in got, want == "other", got["out"])
                self.assertIn(word, got.get("KM_SERVER_NOTE", ""))
                self.assertEqual(set(server.asked), {"/api/search"})   # 가리느라 더 묻지 않는다

    def test_a_forwarded_server(self):
        """ssh 로 넘겨 온 서버는 /ready 가 이 컴퓨터에 있는 이 볼트의 색인을 말해도 모름 → 사용자가 적었을 때만."""
        server = self.serve(["README.md"], says=self.build(self.ours))
        self.assertEqual(self.seen(server), "far")
        self.assertEqual(self.seen(server, trusted=server.url + "/"), "same")
        self.assertEqual(self.seen(server, trusted="http://127.0.0.1:2"), "far")
        self.config(self.ours, self.ours, {"sameVaultServer": server.url}, server.url)
        got = self.mode(self.ours, server)
        self.assertEqual((got["VAULT_MODE"], got["rows"]), ("same", ["README.md"]), got["out"])

    def test_addresses(self):
        server = self.serve(["README.md"], self.build(self.ours))
        for url, want in (("http://127.0.0.1:%d", "same"), ("http://localhost:%d/", "same"), ("http://10.255.255.1:%d", "far"), ("http://nas.example:%d", "far"), ("http://[::1]:%d", "far")):
            self.assertEqual(self.seen(url % server.port), want, url)
        self.assertEqual(self.seen(""), "far")
        server.close()
        self.assertEqual(self.seen(server), "far")

    def test_two_that_listen_on_one_number(self):
        """그 주소에서 듣는 것이 모든 주소에서 듣는 것보다 먼저다(부르면 그쪽이 받는다)."""
        every = self.serve(["README.md"], self.build(self.ours, "m"), host="0.0.0.0")
        self.assertEqual(self.seen(every), "same")
        self.assertEqual(self.seen("http://10.255.255.1:%d" % every.port), "far")   # 번호만 같은 다른 컴퓨터
        try:
            self.serve(["README.md"], self.build(self.theirs, "t"), port=every.port)
        except ValueError:
            self.skipTest("이 컴퓨터에서는 한 번호에 둘이 못 듣는다")
        self.assertEqual(self.seen(every), "other")

    def test_the_index_was_moved_or_replaced(self):
        """build 는 했는데 서버를 다시 켜지 않음 — 서버가 지금 들고 있는 파일로 본다."""
        db = self.build(self.theirs)
        server = self.serve(["README.md"], db)
        module("km_index_record").aside(str(db))
        self.build(self.ours)
        self.assertEqual(self.seen(server), "stale")
        note = self.srv.sort_out({"results": [row("README.md")]}, str(self.ours), server.url)[3]
        self.assertIn("/km:tofugraph serve", note)
        for s in ("", "-wal", "-shm"):   # 앞 색인까지 지움 — 그 자리의 새 파일은 서버가 연 파일이 아니다
            (db.parent / ("vault_graph.db.before" + s)).unlink(missing_ok=True)
        self.assertEqual(self.seen(server), "stale")

    def test_the_server_still_holds_the_index_built_before(self):
        """옆으로 옮긴 것이라도 이 볼트의 기록이 있으면 이 볼트의 색인이다."""
        db = self.build(self.ours)
        server = self.serve(["README.md"], db)
        module("km_index_record").aside(str(db))
        self.assertEqual(self.seen(server), "same")

    def test_deleted_and_built_again_in_place(self):
        db = self.build(self.theirs)
        server = self.serve(["README.md"], db)
        db.unlink()
        self.build(self.ours)
        self.assertEqual(self.srv.km_index_record.judge(str(db), str(self.ours))[0], "same")
        self.assertEqual(self.seen(server), "stale")

    def test_a_server_that_holds_two(self):
        mine, foreign = self.build(self.ours, "m"), self.build(self.theirs, "t")
        for dbs, want in (({str(mine)}, "same"), ({str(mine), str(foreign)}, "other"), (set(), "far")):
            with unittest.mock.patch.object(self.srv, "indexes", return_value=dbs):
                self.assertEqual(self.seen(NOWHERE), want)

    def test_nobody_can_look(self):
        """lsof 나 /proc 가 막힌 컴퓨터 — 모름이고, 안내가 그 길을 말한다."""
        server = self.serve(["README.md"], self.build(self.ours))
        with unittest.mock.patch.object(self.srv, "lsof", return_value=[]), unittest.mock.patch.object(self.srv, "fds", return_value=[]):
            _out, mode, _why, note = self.srv.sort_out({"results": [row("README.md")]}, str(self.ours), server.url)
        self.assertEqual(mode, "other")
        self.assertIn('"sameVaultServer": "%s"' % server.url, note)

    def test_the_vault_folder_must_be_there(self):
        server = self.serve(["README.md"], self.build(self.ours))
        for bad in ("", str(self.d / "none")):
            out, mode, _why, note = self.srv.sort_out({"results": [row("README.md")]}, bad, server.url)
            self.assertEqual((out["results"], mode), ([], "other"))
            self.assertIn("/km:setup", note)

    def test_saving_uses_the_same_judgement(self):
        line = next(l.strip() for l in (ROOT / "commands/knowledge-manager.md").read_text(encoding="utf-8").splitlines() if "/api/search" in l and "curl" in l)
        (self.d / "word.txt").write_text("두부\n", encoding="utf-8")
        line = line.replace("<KM_DIR>", str(SCRIPTS)).replace("<VAULT_PATH>", str(self.ours)).replace("<KM_SAVE>", str(self.d))
        for db, want in ((self.build(self.ours, "m"), True), (self.build(self.theirs, "t"), False)):
            server = self.serve(SHARED, db)
            self.config(self.ours, self.ours, None, server.url)
            out = self.sh(line)
            self.assertEqual("일기/2026-12-24.md" in out, want, out)
            self.assertEqual("KM_SERVER_NOTE" in out, not want, out)


# 엔진인 척하는 것 — 진짜 엔진(1.6.0)의 이름과 부르는 법 그대로. FAIL=1 이면 도중에 멈추고, WAIT 가 있으면 그 파일이 생길 때까지 기다린다.
ENGINE = {"graphrag_core.py": """import sqlite3
def get_connection(db):
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")   # 진짜처럼, 열기만 해도 색인에 쓴다
    c.execute("CREATE TABLE IF NOT EXISTS note_graph_state (note_path TEXT PRIMARY KEY, content_hash TEXT, last_indexed TEXT DEFAULT (datetime('now')))")
    c.execute("CREATE TABLE IF NOT EXISTS engine_schema (v)")
    c.commit()
    return c
""", "incremental.py": """import pathlib
def text(p):   # 진짜처럼, 못 읽는 노트는 말없이 건너뛴다
    try:
        return p.read_text(encoding="utf-8")
    except Exception:
        return None
def detect_changes(conn, vault):
    now = {str(p.relative_to(vault)): text(p) for p in pathlib.Path(vault).rglob("*.md")}
    was = {r["note_path"]: r["content_hash"] for r in conn.execute("SELECT note_path, content_hash FROM note_graph_state")}
    return {"added": [k for k in now if k not in was and now[k] is not None], "modified": [k for k in now if k in was and now[k] not in (None, was[k])], "deleted": [k for k in was if k not in now]}
""", "cli.py": """import os, pathlib, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graphrag_core import get_connection
from incremental import detect_changes, text
db, vault, verb = sys.argv[2], sys.argv[4], sys.argv[5]
if os.environ.get("NOTHING"):   # 아무것도 안 짓고 «다 됨»
    sys.exit(0)
c = get_connection(db)
got = detect_changes(c, vault)
if verb == "update":
    for rel in got["deleted"]:
        c.execute("DELETE FROM note_graph_state WHERE note_path = ?", (rel,))
    todo = got["added"] + got["modified"]
else:
    todo = [str(p.relative_to(vault)) for p in pathlib.Path(vault).rglob("*.md")]
c.commit()
for rel in sorted(todo):
    if text(pathlib.Path(vault) / rel) is None:
        print("errors=1", rel)
        continue
    c.execute("INSERT OR REPLACE INTO note_graph_state (note_path, content_hash) VALUES (?, ?)", (rel, text(pathlib.Path(vault) / rel)))
    c.commit()
    if os.environ.get("FAIL"):
        sys.exit(3)
if os.environ.get("HERE"):   # 엔진까지 왔다고 알린다
    open(os.environ["HERE"], "w").close()
while os.environ.get("WAIT") and not os.path.exists(os.environ["WAIT"]):
    time.sleep(0.05)
if verb == "build":
    (pathlib.Path(db).parent / "embedding_meta.json").write_text(vault)
    vectors = pathlib.Path(db).parent / "embeddings.npy"   # 앞의 것이 있으면 거기에 잇는다
    vectors.write_text((vectors.read_text() if vectors.exists() else "") + pathlib.Path(vault).name + " ")
    if os.environ.get("FAIL_LATE"):
        sys.exit(4)
    if os.environ.get("AWAY"):   # 그사이 드라이브가 끊겨 빈 폴더만 남음
        os.rename(vault, os.environ["AWAY"])
        os.mkdir(vault)
"""}


class IndexRecord(Base):
    """누구의 색인인가 — build 와 record 가 색인에 적는 기록."""

    def setUp(self):
        super().setUp()
        self.engine = self.d / "engine"
        self.engine.mkdir()
        for name, text in ENGINE.items():
            (self.engine / name).write_text(text, encoding="utf-8")
        self.db = self.d / "색인" / "vault_graph.db"
        (self.d / "install.sh").write_text("exit 0\n", encoding="utf-8")
        (self.d / "engine.env").write_text("".join("GRAPHRAG_%s=%s\n" % kv for kv in (
            ("ENGINE_SCRIPTS", self.engine), ("ENGINE_PYTHON", sys.executable), ("INSTALLER", self.d / "install.sh"), ("DB_PATH", self.db), ("INDEX_DIR", self.db.parent))), encoding="utf-8")
        self.ours, self.theirs = self.vault("ours", OURS), self.vault("theirs", THEIRS)
        time.sleep(1.1)   # 노트가 색인보다 먼저 있던 것이 되게(색인의 시각은 초까지다)
        self.rec = module("km_index_record")

    def tg(self, verb, vault, **more):
        return self.sh("bash '%s' %s 2>&1; echo RC=$?" % (SCRIPTS / "graphrag-ops/tofugraph.sh", verb), GRAPHRAG_VAULT_PATH=str(vault), **more)

    def outside(self, verb, vault):
        """KM 이 아닌 것이 엔진을 바로 돌린다."""
        time.sleep(1.1)
        self.db.parent.mkdir(exist_ok=True)
        subprocess.run([sys.executable, str(self.engine / "cli.py"), "--db", str(self.db), "--vault", str(vault), verb], check=True)

    def judge(self, vault=None):
        return self.rec.judge(str(self.db), str(vault or self.ours))[0]

    def read(self, sql):
        return self.rec.read(str(self.db), sql)

    def do(self, sql, db=None):
        conn = sqlite3.connect(db or self.db)
        conn.execute(sql)
        conn.commit()
        conn.close()

    def test_build_then_the_usual_days(self):
        out = self.tg("build", self.ours)
        self.assertIn("RC=0", out)
        self.assertEqual((self.judge(), self.judge(self.theirs), self.judge(self.d / "none")), ("same", "other", "other"), out)
        self.outside("update", self.ours)
        self.assertEqual(self.judge(), "same")
        (self.ours / "장보기.md").write_text("고침\n", encoding="utf-8")
        (self.ours / "새 글.md").write_text("새 글\n", encoding="utf-8")
        (self.ours / "썰매.md").unlink()
        self.outside("update", self.ours)
        self.assertEqual(self.judge(), "same")
        (self.ours / "새 글.md").rename(self.ours / "새 이름.md")
        (self.ours / "된장찌개.md").rename(self.ours / "찌개.md")   # 오래전에 쓴 노트 — 고친 때는 그대로이고 이름만 바뀐다
        self.assertEqual(self.judge(), "unknown")
        self.outside("update", self.ours)
        self.assertEqual(self.judge(), "same")

    def test_changed_by_something_else(self):
        """KM 밖에서 — 다른 볼트를 더 지음 · 이름이 모두 겹치는 다른 볼트 · 같은 볼트를 처음부터."""
        few = self.vault("few", {rel: "남\n" for rel in SHARED})
        for name, verb, vault in (("다른 볼트 build", "build", self.theirs), ("다른 볼트 증분", "update", self.theirs), ("겹치는 이름뿐", "build", few), ("같은 볼트를 처음부터", "build", self.ours)):
            shutil.rmtree(self.db.parent, True)
            self.tg("build", self.ours)
            self.outside(verb, vault)
            with self.subTest(name):
                self.assertEqual(self.judge(), "unknown")
                self.assertEqual(self.judge(vault), "unknown" if vault == self.ours else "other")
        out = self.tg("record", self.ours)   # 마지막 것은 이 볼트의 색인이 맞다
        self.assertIn("RC=0", out)
        self.assertEqual(self.judge(), "same", out)

    def test_the_index_is_copied(self):
        """세대 폴더로 복사해도 기록이 따라간다."""
        self.tg("build", self.ours)
        p = self.d / "세대" / "gen-1.sqlite"
        p.parent.mkdir()
        shutil.copy2(self.db, p)
        self.assertEqual(self.rec.judge(str(p), str(self.ours))[0], "same")

    def test_the_vault_is_moved_linked_or_spelled_otherwise(self):
        nfd, nfc = (self.d / unicodedata.normalize(form, "나의 노트") for form in ("NFD", "NFC"))
        shutil.copytree(self.ours, nfd)
        time.sleep(1.1)
        self.tg("build", nfd)
        (self.d / "link").symlink_to(nfd)
        self.assertEqual(self.judge(self.d / "link"), "same")
        if nfc.exists():
            self.assertEqual(self.judge(nfc), "same")
        nfd.rename(self.d / "옮김")
        self.assertEqual(self.judge(self.d / "옮김"), "other")
        self.assertIn("RC=0", self.tg("build", self.d / "옮김"))
        self.assertEqual(self.judge(self.d / "옮김"), "same")

    def test_the_index_and_the_vault_by_a_road_up_from_a_link(self):
        """`링크/..` 로 준 볼트와 색인 — 짓기 · 적기 · 저장할 때 읽기가 링크가 있는 볼트가 아니라 정말 그 볼트와 그 색인을 본다."""
        (self.ours / "속").mkdir()
        (self.theirs / "바로").symlink_to(self.ours / "속")
        (self.theirs / "색인으로").symlink_to(self.db.parent / "곁")
        (self.db.parent / "곁").mkdir(parents=True)
        road, db = "%s/바로/.." % self.theirs, "%s/색인으로/../%s" % (self.theirs, self.db.name)
        out = self.tg("build", road)
        self.assertEqual((self.judge(), self.judge(self.theirs), self.judge(road)), ("same", "other", "same"), out)
        for cmd in (["km_index_record.py", "record", "--db", db, "--vault", road, "--engine", str(self.engine)],):
            said = subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / cmd[0]), *cmd[1:]], capture_output=True, text=True)
            self.assertIn("이미 적혀", said.stdout, said.stderr)
        words = self.d / "낱말.txt"
        words.write_text("장보기\n", encoding="utf-8")
        said = subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / "km_vault_find.py"), "graph", "--vault", road, "--db", db, "--from", str(words)], capture_output=True, text=True, env=self.env())
        self.assertIn("그래프 개체", said.stdout, said.stderr)   # 이 볼트의 색인이라 열어 봤다(가짜 엔진의 색인이라 노트는 안 나온다)

    def test_an_index_from_before(self):
        """기록이 없는 색인 → 모름. record · serve · build 가 제자리에서 적는다(노트가 모두 이 볼트의 것일 때)."""
        for verb in ("record", "serve", "build"):
            shutil.rmtree(self.db.parent, True)
            self.outside("build", self.ours)
            time.sleep(1.1)
            (self.ours / "장보기.md").write_text("고침 %s\n" % verb, encoding="utf-8")   # 색인 뒤에 고친 노트와 새 노트는 괜찮다
            (self.ours / ("새 %s.md" % verb)).write_text("새\n", encoding="utf-8")
            self.assertEqual(self.judge(), "unknown")
            inode = self.db.stat().st_ino
            time.sleep(1.1)
            out = self.tg(verb, self.ours)
            with self.subTest(verb):
                self.assertIn("RC=0", out)
                self.assertEqual((self.judge(), self.db.stat().st_ino), ("same", inode), out)
                self.outside("update", self.ours)   # 적은 뒤의 증분이 앞서 고친 노트를 넣어도
                self.assertEqual(self.judge(), "same")

    def test_serve_says_it_once(self):
        """serve 는 기록이 없을 때만 한 번 해 보고, 있으면 말이 없다."""
        self.outside("build", self.ours)
        self.assertIn("record:", self.tg("serve", self.ours))
        self.assertNotIn("record:", self.tg("serve", self.ours))
        self.assertIn("RC=0", self.tg("record", self.ours))

    def test_record_refuses(self):
        """지운 노트가 남아 있거나(다른 볼트의 것과 가릴 수 없음), 만진 적 없는데 내용이 다르면 적지 않는다."""
        self.assertIn("RC=1", self.tg("record", self.ours))
        self.outside("build", self.ours)
        self.outside("build", self.theirs)
        for vault in (self.ours, self.theirs):
            out = self.tg("record", vault)
            self.assertRegex(out, r"record: 색인의 노트 \d+개 가운데 \d+개가 이 볼트에 없음")
            self.assertIn("/km:tofugraph build", out)
            self.assertIn("RC=1", out)
            self.assertNotIn(".md", out)
        self.db.unlink()
        few = self.vault("few", {"README.md": "남\n"})
        time.sleep(1.1)
        self.outside("build", few)
        out = self.tg("record", self.ours)
        self.assertIn("만진 적 없는 노트", out)
        self.assertIn("RC=1", out)
        self.assertEqual(self.judge(), "unknown")
        self.assertIn("RC=1", self.tg("record", self.d / "none"))

    def test_what_is_said_fits_the_install(self):
        """프로젝트에만 설치하면 /km:tofugraph 가 없다 — 없는 명령을 하라고 말하지 않고, 주소를 적으라는 말에는 언제나 조건이 붙는다."""
        code = ("import json, sys; sys.path.insert(0, sys.argv[1]); import km_search_server as S\nout = {}\n"
                "for m in ('unknown', 'other', 'stale', 'far'):\n    S.whose = lambda *a, m=m: (m, '까닭 100%')\n"
                "    out[m] = S.sort_out({'results': [{'entity': 'a', 'source_note': 'a.md'}]}, sys.argv[2], 'http://127.0.0.1:8401')[3]\nprint(json.dumps(out))")
        alone = self.d / "프로젝트/.claude/scripts"
        alone.mkdir(parents=True)
        for p in SCRIPTS.glob("*.py"):
            shutil.copy(p, alone)
        cache = "사람/.claude/plugins/cache/tofukyung-plugins/km/2.0.6/scripts/graphrag-ops/tofugraph.sh"

        def said(scripts, home):
            r = subprocess.run([sys.executable, "-B", "-c", code, str(scripts), str(self.ours)], capture_output=True, text=True, env=dict(os.environ, HOME=str(self.d / home)))
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout)
        has, no = said(SCRIPTS, "빈 집"), said(alone, "빈 집")
        for m in has:
            self.assertIn("(까닭 100%)", has[m])
            self.assertIn("(까닭 100%)", no[m])
        for m in ("unknown", "other", "stale"):
            self.assertIn("/km:tofugraph ", has[m])
            self.assertNotIn("sameVaultServer", has[m])
            self.assertNotRegex(no[m], "/km:tofugraph (record|build|serve)")
        self.assertIn("그 서버가 이 볼트를 색인한 것이 맞을 때만", no["unknown"])
        self.assertIn('"sameVaultServer": "http://127.0.0.1:8401"', no["unknown"])
        self.assertIn("모르면 적지 마세요. 볼트 안의 검색은 그대로 됩니다", no["unknown"])
        self.assertNotIn("sameVaultServer", no["other"] + no["stale"])      # 다른 볼트의 것인 줄 알 때는 권하지 않는다
        self.assertEqual(no["far"], has["far"])
        (self.d / cache).parent.mkdir(parents=True)
        (self.d / cache).write_text("")
        self.assertEqual(said(alone, "사람"), has)      # 플러그인도 있으면 그 명령이 된다

    def test_more_than_half_must_read_the_same(self):
        """이름이 모두 있어도 글이 같은 노트가 반을 넘을 때만 이 볼트의 색인이라고 적는다(베끼기만 해도 만진 때가 바뀐다). 아니면 serve 도 적지 않고, build 는 앞 색인을 손본 것째 옆에 남긴다."""
        names = ["날짜/%d.md" % i for i in range(10)]
        for same in (0, 5, 6, 10):
            shutil.rmtree(self.db.parent, True)
            work = self.vault("회사 %d" % same, {n: "회사 %s\n" % n for n in names})
            self.outside("build", work)
            self.write_by_hand("회사")
            time.sleep(1.1)
            home = self.vault("집 %d" % same, {n: "%s %s\n" % ("회사" if i < same else "집", n) for i, n in enumerate(names)})
            with self.subTest(same=same):
                out = self.tg("serve", home) + self.tg("record", home)
                if same > 5:
                    self.assertEqual((self.judge(home), "RC=1" in out), ("same", False), out)
                    continue
                self.assertEqual(self.judge(home), "unknown", out)
                self.assertIn("색인의 노트 10개 가운데 이 볼트와 글이 같은 것이 %d개뿐임" % same, out)
                self.assertIn("앞 색인은 지우지 않고 옆에 남깁니다", out)
                out = self.tg("build", home)
                self.assertEqual((self.judge(home), self.by_hand(), self.set_aside()[".before"][0]), ("same", [], ["회사"]), out)
        shutil.rmtree(self.db.parent)
        self.tg("build", work)      # 적힌 볼트가 잠깐 안 보일 때(외장 드라이브)
        work.rename(self.d / "치움")
        other = self.vault("다른 집", {n: "집 %s\n" % n for n in names})
        self.assertIn("RC=1", self.tg("record", other))
        self.assertEqual(self.judge(other), "other")
        self.outside("build", self.ours)      # 폴더를 옮기거나 링크로 열어도 그 볼트다
        shutil.rmtree(self.db.parent)
        self.outside("build", self.ours)
        self.ours.rename(self.d / "옮긴 볼트")
        (self.d / "링크").symlink_to(self.d / "옮긴 볼트")
        self.assertIn("확인하고 적었습니다", self.tg("record", self.d / "링크"))
        self.assertEqual(self.judge(self.d / "옮긴 볼트"), "same")

    def not_text(self, *names):
        """노트를 글로 못 읽는 것으로 바꾼다 — UTF-16 으로 저장한 것 · 가운데가 깨진 것."""
        for i, p in enumerate([self.ours / n for n in names] or sorted(self.ours.rglob("*.md"))):
            p.write_bytes("다른 꼴\n".encode("utf-16") if i % 2 == 0 else ("앞은 글이다\n" * 999).encode() + b"\xff\xfe" + "뒤\n".encode())

    def test_notes_that_are_not_text(self):
        """열리지만 글(UTF-8)로 못 읽는 노트 — 견주지 못한 것을 «이 볼트의 것»으로 세지 않고, 하나도 못 읽으면 짓지 않는다. 하나쯤이면 짓는다."""
        self.outside("build", self.ours)
        self.not_text("썰매.md")
        out = self.tg("record", self.ours)
        self.assertRegex(out, r"record: 읽을 수 없는 노트가 1개 있어 확인하지 못함")
        self.assertEqual(("RC=1" in out, ".md" in out, self.judge()), (True, False, "unknown"), out)
        self.not_text()
        was = self.bytes_now()
        for verb in ("record", "build"):
            out = self.tg(verb, self.ours)
            self.assertEqual(("RC=1" in out, self.bytes_now() == was), (True, True), out)
        self.assertIn("볼트의 노트를 하나도 읽을 수 없습니다", out)
        shutil.rmtree(self.db.parent)
        for n, body in OURS.items():
            (self.ours / n).write_text(body, encoding="utf-8")
        self.assertIn("RC=0", self.tg("build", self.ours))
        self.not_text("썰매.md")
        out = self.tg("build", self.ours)
        self.assertIn("RC=0", out)
        self.assertEqual((self.judge(), {n for n, in self.read("SELECT note_path FROM note_graph_state")}), ("same", set(OURS)), out)   # 못 읽은 것을 지운 노트로 세지 않는다

    def test_building_another_vault(self):
        """다른 볼트의 색인에 더 쌓지 않는다 — 옆으로 옮기고 새로 짓는다. 옮긴 자리와 디스크 말을 한 줄로 알린다."""
        self.tg("build", self.ours)
        number = self.read("SELECT vault_id FROM km_index_record")
        out = self.tg("build", self.ours)   # 같은 볼트면 제자리 · 볼트 번호는 이어 쓴다
        self.assertNotIn(".before", out)
        self.assertEqual(self.read("SELECT vault_id FROM km_index_record"), number)
        out = self.tg("build", self.theirs)
        for word in (str(self.db) + ".before", "디스크", "처음부터"):
            self.assertIn(word, out)
        self.assertEqual((set(self.read("SELECT note_path FROM note_graph_state")), self.judge(self.theirs), self.judge()), ({(n,) for n in THEIRS}, "same", "other"))
        self.assertEqual(self.rec.judge(str(self.db) + ".before", str(self.ours))[0], "same")
        self.assertNotEqual(self.read("SELECT vault_id FROM km_index_record"), number)

    def set_aside(self):
        """옆에 옮겨 둔 색인들 → {이름의 꼬리: (손본 것, 벡터가 누구의 것)}"""
        got = {}
        for p in sorted(self.db.parent.glob("vault_graph.db.before*")):
            tail = p.name[len("vault_graph.db"):]
            if not tail.endswith(("-wal", "-shm")):
                meta = self.db.parent / ("embedding_meta.json" + tail)
                got[tail] = (self.by_hand(p), pathlib.Path(meta.read_text()).name if meta.exists() else "")
        return got

    def by_hand(self, db=None):
        return sorted(r for r, in self.rec.read(str(db or self.db), "SELECT what FROM by_hand") or [])

    def write_by_hand(self, what):
        self.do("CREATE TABLE IF NOT EXISTS by_hand (what)")
        self.do("INSERT INTO by_hand VALUES ('%s')" % what)

    def test_going_back_and_forth(self):
        """볼트 셋을 번갈아 지어도 KM 은 어느 볼트의 색인도 지우지 않고, 돌아오면 그 볼트의 색인에 이어 짓는다."""
        third = self.vault("third", {"셋째.md": "셋\n"})
        vaults = {"ours": self.ours, "theirs": self.theirs, "third": third}
        for name, vault in vaults.items():
            self.assertIn("RC=0", self.tg("build", vault))
            self.write_by_hand(name)
        self.assertEqual(self.set_aside(), {".before": (["ours"], "ours"), ".before-2": (["theirs"], "theirs")})
        times = dict.fromkeys(vaults, 1)
        for name in ("ours", "theirs", "ours", "third", "theirs", "ours"):
            out = self.tg("build", vaults[name])
            with self.subTest(name):
                self.assertIn("RC=0", out)
                self.assertIn("이어 짓습니다", out)
                self.assertNotIn("처음부터", out)
                self.assertEqual((self.judge(vaults[name]), self.by_hand(), (self.db.parent / "embedding_meta.json").read_text()), ("same", [name], str(vaults[name])))
                self.assertEqual(sorted([hand, meta] for hand, meta in self.set_aside().values()), [[[n], n] for n in sorted(vaults) if n != name])
                times[name] += 1   # 벡터도 볼트마다 하나이고, 자기 것에 이어 만든다
                self.assertEqual(sorted(p.read_text() for p in self.db.parent.glob("embeddings.npy*")), sorted((n + " ") * k for n, k in times.items()))
                self.assertEqual((self.db.parent / "embeddings.npy").read_text(), (name + " ") * times[name])

    def test_the_server_of_the_vault_one_comes_back_to(self):
        """그 볼트의 색인을 쭉 열어 둔 서버는, 돌아와 다시 지으면 다시 켜지 않아도 새 것을 읽는다."""
        self.tg("build", self.ours)
        server, inode = self.serve(["README.md"], self.db), self.db.stat().st_ino
        self.tg("build", self.theirs)
        self.assertNotEqual(self.db.stat().st_ino, inode)
        self.tg("build", self.ours)
        self.assertEqual((self.db.stat().st_ino, module("km_search_server").whose(str(self.ours), server.url)[0]), (inode, "same"))

    def test_a_mixed_index_is_kept_too(self):
        """앞 판의 섞인 색인 → 이 볼트 → 저 볼트 → 다시 — 섞인 것은 누구의 것도 아니니 끝까지 옆에 남는다."""
        self.outside("build", self.ours)
        self.outside("build", self.theirs)
        self.write_by_hand("섞임")
        for vault in (self.ours, self.theirs, self.ours, self.theirs):
            self.assertIn("RC=0", self.tg("build", vault))
            self.assertEqual((self.judge(vault), self.by_hand()), ("same", []))
        self.assertEqual(sorted(hand for hand, _ in self.set_aside().values()), [[], ["섞임"]])

    def test_an_index_from_before_was_set_aside(self):
        """기록이 없는 채로 옮겨진 것도, 노트가 모두 이 볼트의 것이면 돌아왔을 때 이어 짓는다."""
        self.outside("build", self.ours)
        self.write_by_hand("전부터")
        self.tg("build", self.theirs)
        self.assertEqual(self.set_aside(), {".before": (["전부터"], "ours")})
        out = self.tg("build", self.ours)
        self.assertEqual((self.judge(), self.by_hand(), set(self.set_aside())), ("same", ["전부터"], {".before-2"}), out)

    def test_what_was_set_aside_is_broken(self):
        """옮겨 둔 것이 깨졌으면 처음부터 짓고, 그것도 지우지 않는다."""
        self.tg("build", self.ours)
        self.write_by_hand("깨질 줄")
        self.tg("build", self.theirs)
        kept = pathlib.Path(str(self.db) + ".before")
        whole = kept.read_bytes()
        at = whole.index("깨질 줄".encode()) // 4096 * 4096   # 기록은 읽히는데 다른 쪽이 깨짐
        for broken in (b"not a database", whole[:4096] + b"\xff" * (len(whole) - 4096), whole[:at] + b"\xff" * 4096 + whole[at + 4096:]):
            for q in self.db.parent.glob("vault_graph.db.before*"):
                q.unlink()
            kept.write_bytes(broken)
            out = self.tg("build", self.ours)
            self.assertIn("RC=0", out)
            self.assertIn("처음부터", out)
            self.assertEqual((self.judge(), kept.read_bytes(), self.rec.judge(str(self.db) + ".before-2", str(self.theirs))[0]), ("same", broken, "same"))
            self.tg("build", self.theirs)

    def test_cut_off_between_the_two_moves(self):
        """앞 색인을 옮기고 새 것을 놓기 전에 꺼졌으면 — 색인이 없는 자리에서 다시 지어도 둘 다 이어진다."""
        for name in ("ours", "theirs"):
            self.tg("build", getattr(self, name))
            self.write_by_hand(name)
        self.rec.aside(str(self.db))
        self.assertFalse(self.db.exists())
        for name in ("ours", "theirs"):
            self.tg("build", getattr(self, name))
            self.assertEqual((self.judge(getattr(self, name)), self.by_hand()), ("same", [name]))

    def test_a_copy_of_a_vault(self):
        """볼트를 통째로 복사해 새 볼트로 쓴다 — 처음 볼트의 색인은 가져가지 않고, 그 사본에 이어 짓는다. 둘 다 손본 것이 있다."""
        self.tg("build", self.ours)
        self.write_by_hand("ours")
        twin = self.d / "twin"
        shutil.copytree(self.ours, twin)
        (twin / "새 볼트에만.md").write_text("새\n", encoding="utf-8")
        self.assertIn("다른 볼트의 색인", self.tg("record", twin))
        self.tg("build", twin)
        self.assertEqual((self.judge(twin), self.by_hand(), self.set_aside()[".before"]), ("same", ["ours"], (["ours"], "ours")))
        self.write_by_hand("twin")
        out = self.tg("build", self.ours)
        self.assertEqual((self.judge(), self.by_hand(), self.set_aside()), ("same", ["ours"], {".before-2": (["ours", "twin"], "twin")}), out)

    def test_a_copy_was_built_while_the_vault_was_away(self):
        """볼트가 잠깐 안 보일 때(외장 디스크) 그 사본을 지어도, 돌아온 볼트의 색인은 그대로다."""
        self.tg("build", self.ours)
        self.write_by_hand("ours")
        twin, away = self.d / "twin", self.d / "away-disk"
        shutil.copytree(self.ours, twin)
        (twin / "새 볼트에만.md").write_text("새\n", encoding="utf-8")
        self.ours.rename(away)
        self.assertIn("RC=0", self.tg("build", twin))
        away.rename(self.ours)
        self.tg("build", self.ours)
        self.assertEqual((self.judge(), self.by_hand()), ("same", ["ours"]))

    def test_a_new_vault_in_the_place_of_the_old_one(self):
        """쓰던 볼트의 이름을 바꾸고 같은 이름으로 새 볼트를 시작해도, 손본 것은 쓰던 볼트를 따라간다."""
        if self.rec.born(self.d) is None:
            self.skipTest("이 컴퓨터는 폴더가 만들어진 때를 모른다")
        old = self.d / "ours-old"
        for first in ("new", "old"):
            shutil.rmtree(self.db.parent, True)
            self.tg("build", self.ours)
            self.write_by_hand("쓰던 볼트")
            self.ours.rename(old)
            self.ours.mkdir()
            for i in range(3):
                (self.ours / ("새 볼트 %d.md" % i)).write_text("새\n", encoding="utf-8")
            for vault in ((self.ours, old) if first == "new" else (old, self.ours)):
                out = self.tg("build", vault)
                with self.subTest(first, vault=vault.name):
                    self.assertEqual((self.judge(vault), self.by_hand()), ("same", ["쓰던 볼트"] if vault == old else []), out)
            shutil.rmtree(self.ours)
            old.rename(self.ours)

    def test_the_vault_was_restored_from_a_backup(self):
        """같은 자리에 백업에서 되돌린 볼트 — 만들어진 때가 달라도 노트가 있으니 이 볼트다."""
        self.tg("build", self.ours)
        self.write_by_hand("ours")
        shutil.copytree(self.ours, self.d / "backup")
        shutil.rmtree(self.ours)
        shutil.copytree(self.d / "backup", self.ours)
        (self.ours / "썰매.md").unlink()
        out = self.tg("build", self.ours)
        self.assertEqual((self.judge(), self.by_hand(), self.set_aside()), ("same", ["ours"], {}), out)

    def test_changed_while_it_was_being_built(self):
        """짓는 동안 색인을 손보면(사람 · 서버) 그것을 덮지 않는다."""
        self.tg("build", self.ours)
        for vault, says in ((self.ours, "1"), (self.theirs, "0")):   # 이어 짓는 중 · 다른 볼트를 짓는 중(앞 것은 통째로 옮겨진다)
            go = self.d / ("go" + says)
            p = subprocess.Popen(["bash", str(SCRIPTS / "graphrag-ops/tofugraph.sh"), "build"], cwd=self.away, env=self.env(GRAPHRAG_VAULT_PATH=str(vault), WAIT=str(go)),
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            while not (self.db.parent / ".km-building/vault_graph.db").exists():
                time.sleep(0.05)
            time.sleep(0.5)
            self.write_by_hand("짓는 동안 " + says)
            go.write_text("", encoding="utf-8")
            out = p.communicate(timeout=60)[0]
            self.assertEqual(str(p.returncode), says, out)
            if says == "1":
                self.assertIn("고쳐", out)
                self.assertEqual((self.judge(), self.by_hand()), ("same", ["짓는 동안 1"]))
        self.assertEqual(self.set_aside()[".before"][0], ["짓는 동안 0", "짓는 동안 1"])

    def test_saved_while_build_waits(self):
        """색인을 손보고 저장을 안 누른 창이 있으면 build 는 기다리고, 그 창이 저장하면 덮지 않는다. 저장하지 않고 닫으면 그대로 넣는다."""
        for name, last, want in (("저장", "COMMIT", "1"), ("버림", "ROLLBACK", "0")):
            shutil.rmtree(self.db.parent, True)
            self.tg("build", self.ours)
            self.write_by_hand("먼저")
            self.do("PRAGMA journal_mode=WAL")   # 엔진이 여는 꼴
            editor = sqlite3.connect(self.db, isolation_level=None)
            editor.execute("BEGIN IMMEDIATE")
            editor.execute("INSERT INTO by_hand VALUES ('저장 전')")
            p = subprocess.Popen(["bash", str(SCRIPTS / "graphrag-ops/tofugraph.sh"), "build"], cwd=self.away, env=self.env(GRAPHRAG_VAULT_PATH=str(self.ours)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            out = ""
            while "기다립니다" not in out:
                line = p.stdout.readline()
                self.assertTrue(line, out)
                out += line
            editor.execute(last)
            editor.close()
            out += p.communicate(timeout=60)[0]
            with self.subTest(name):
                self.assertEqual(str(p.returncode), want, out)
                self.assertEqual((self.judge(), self.by_hand()), ("same", ["먼저", "저장 전"] if name == "저장" else ["먼저"]))

    def test_an_index_appears_while_the_first_one_is_built(self):
        """색인이 없는 자리(또는 빈 색인)에 처음 짓는 동안 누가 색인을 되돌려 놓으면 덮지 않는다."""
        self.outside("build", self.ours)
        self.write_by_hand("되돌린 것")
        for name in ("없음", "빈 색인", "빈 색인 · 엔진이 아는 표만"):   # 모르는 표(by_hand)가 있으면 옆에 두는 규칙이 먼저 막는다
            backup = self.d / "backup.db"
            if not backup.exists():
                shutil.copy2(self.db, backup)
            shutil.rmtree(self.db.parent, True)
            if name != "없음":
                self.db.parent.mkdir()
                self.do("CREATE TABLE note_graph_state (note_path TEXT PRIMARY KEY, content_hash TEXT, last_indexed TEXT DEFAULT (datetime('now')))")
            go = self.d / ("go " + name)
            p = subprocess.Popen(["bash", str(SCRIPTS / "graphrag-ops/tofugraph.sh"), "build"], cwd=self.away, env=self.env(GRAPHRAG_VAULT_PATH=str(self.ours), WAIT=str(go)),
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            while not (self.db.parent / ".km-building/vault_graph.db").exists():
                time.sleep(0.05)
            time.sleep(0.5)
            if name == "없음":
                shutil.copy2(backup, self.db)
            else:
                if "아는 표만" in name:
                    self.do("DROP TABLE by_hand", backup)
                    self.do("INSERT INTO engine_schema VALUES ('되돌린 것')", backup)
                self.rec.copy(str(backup), str(self.db))
            go.write_text("", encoding="utf-8")
            out = p.communicate(timeout=60)[0]
            if "아는 표만" in name:
                files = [str(self.db)] + [str(self.db) + tail for tail in self.set_aside()]
                kept = sum((self.rec.read(f, "SELECT v FROM engine_schema") or [] for f in files), [])
                with self.subTest(name):
                    self.assertIn(("되돌린 것",), kept, out)
                continue
            with self.subTest(name):
                self.assertIn("되돌린 것", self.by_hand() + sum((hand for hand, _ in self.set_aside().values()), []), out)

    def test_moved_while_something_reads_it(self):
        """누가 옛 읽기를 붙들고 있어 -wal 을 못 비우면, 통째로 옮겨 적은 뒤에만 파일을 옮긴다 — 하나씩 옮기다 꺼져도 남고, 열어 둔 창이 그 뒤에 저장한 것도 옮긴 색인에 있다."""
        self.tg("build", self.ours)
        self.do("PRAGMA journal_mode=WAL")
        self.write_by_hand("먼저")
        reader = sqlite3.connect(self.db, isolation_level=None)
        self.addCleanup(reader.close)
        reader.execute("BEGIN")
        reader.execute("SELECT * FROM by_hand").fetchall()
        self.write_by_hand("나중")
        editor = sqlite3.connect(self.db, isolation_level=None)
        self.addCleanup(editor.close)
        editor.execute("SELECT * FROM by_hand").fetchall()
        seen, real, cut = [], os.replace, self.d / "cut"

        def replace(a, b):   # 파일 하나를 옮길 때마다 — 여기서 꺼졌다면 디스크에 무엇이 남나
            real(a, b)
            shutil.rmtree(cut, True)
            cut.mkdir()
            for side in ("", "-wal"):
                if os.path.exists(str(self.db) + ".before" + side):
                    shutil.copyfile(str(self.db) + ".before" + side, str(cut / "x.db") + side)
            seen.append(self.by_hand(cut / "x.db"))
        with unittest.mock.patch.object(self.rec.os, "replace", replace):
            self.rec.aside(str(self.db))
        self.assertEqual((seen, self.db.exists()), ([["나중", "먼저"]] * len(seen), False))
        self.assertGreater(len(seen), 1)
        editor.execute("INSERT INTO by_hand VALUES ('옮긴 뒤')")
        self.assertEqual(self.by_hand(str(self.db) + ".before"), ["나중", "먼저", "옮긴 뒤"])

    def test_somebody_starts_to_write_while_the_index_is_being_swapped(self):
        """돌아온 볼트 — 바꾸기 시작한 뒤에 누가 지금 색인을 쓰려 하면 그쪽이 기다린다. build 가 끌 수 없는 채로 기다리지 않는다."""
        self.tg("build", self.ours)
        self.tg("build", self.theirs)
        self.write_by_hand("그 볼트의 것")
        late = ("import sqlite3, sys; sys.argv = ['x'] + sys.argv[2:]; sys.path.insert(0, %r)\nimport km_index_record as R\nR.WAIT = 3\ndef copy(a, b, *more, real=R.copy):\n    real(a, b, *more)\n"
                "    if '.km-building' in a:\n        c = sqlite3.connect(%r, timeout=0, isolation_level=None)\n        try: c.execute('BEGIN IMMEDIATE'); print('쓰기 시작함'); R.keep = c\n"
                "        except sqlite3.OperationalError as e: print('못 씀', e)\nR.copy = copy\nsys.exit(R.main())" % (str(SCRIPTS), str(self.db)))
        p = subprocess.run([sys.executable, "-B", "-c", late, "x", "build", "--db", str(self.db), "--vault", str(self.ours), "--engine", str(self.engine), "--",
                            sys.executable, str(self.engine / "cli.py"), "--db", str(self.db), "--vault", str(self.ours), "build"], capture_output=True, text=True, cwd=self.away)
        out = p.stdout + p.stderr
        self.assertEqual((p.returncode, self.judge(), self.by_hand(str(self.db) + ".before-2")), (0, "same", ["그 볼트의 것"]), out)
        self.assertIn("못 씀 database is locked", out)

    def test_something_else_holds_the_index(self):
        """다른 프로그램이 색인을 쓰는 중이면 말하고 기다리고, 끝없이 기다리지는 않는다."""
        self.tg("build", self.ours)
        before = self.db.read_bytes()
        held = sqlite3.connect(self.db, isolation_level=None)
        self.addCleanup(held.close)
        held.execute("BEGIN IMMEDIATE")
        with unittest.mock.patch.object(self.rec, "WAIT", 1), contextlib.redirect_stdout(io.StringIO()) as said:
            with self.assertRaises(sqlite3.OperationalError):
                self.rec.copy(str(self.db.parent / "vault_graph.db"), str(self.db))
        self.assertIn("기다립니다", said.getvalue())
        held.execute("ROLLBACK")
        self.assertEqual(self.db.read_bytes(), before)

    def test_a_note_was_deleted_before_the_first_record(self):
        self.outside("build", self.ours)
        (self.ours / "썰매.md").unlink()
        self.write_by_hand("손본 것")
        out = self.tg("build", self.ours)
        self.assertIn("옮겨 둔 앞 색인에 그대로 있습니다", out)   # 손본 것이 어디에 있는지 말한다
        self.assertEqual(self.set_aside()[".before"][0], ["손본 것"])
        self.assertIn(".before", out)
        self.assertEqual((self.judge(), len(self.read("SELECT 1 FROM note_graph_state"))), ("same", len(OURS) - 1))

    def test_a_build_that_stops(self):
        self.tg("build", self.ours)
        before = self.db.read_bytes()
        for vault in (self.ours, self.theirs):   # 이어 짓다가 · 새로 짓다가
            for how in ("FAIL", "FAIL_LATE"):
                out = self.tg("build", vault, **{how: "1"})
                self.assertRegex(out, "RC=[34]")
                self.assertIn("앞 색인은 그대로", out)
                self.assertIn("--skip-embeddings", out)
                self.assertEqual((self.db.read_bytes(), (self.db.parent / "embedding_meta.json").read_text(), self.judge()), (before, str(self.ours), "same"))
        self.assertEqual(set(self.bytes_now()), {"vault_graph.db", "embedding_meta.json", "embeddings.npy"})
        empty = self.vault("empty", {})   # 잠깐 비어 보이는 볼트
        self.assertIn("RC=1", self.tg("build", empty))
        self.assertEqual((self.db.read_bytes(), self.judge()), (before, "same"))

    def everything(self):
        """이 시험의 자리 전체 — 색인 · 작업 폴더 · 홈 · 볼트 · 임시 폴더(TMPDIR)의 모든 파일과 폴더를, 내용과 고친 시각까지."""
        got = {}
        for p in self.d.rglob("*"):
            try:
                st = p.lstat()
            except PermissionError:   # 시험이 잠근 폴더의 안
                got[str(p.relative_to(self.d))] = "못 봄"
                continue
            got[str(p.relative_to(self.d))] = (st.st_mtime_ns, st.st_mode, os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() and os.access(p, os.R_OK) else None)
        return got

    def bytes_now(self):
        """색인 폴더의 모든 파일을 바이트로 — 잠금과, 읽기만 해도 생기는 -shm · 빈 -wal 은 뺀다."""
        got = {str(p.relative_to(self.db.parent)): p.read_bytes() for p in self.db.parent.rglob("*") if p.is_file()} if self.db.parent.exists() else {}
        return {k: v for k, v in got.items() if not k.endswith((".km-lock", "-shm")) and not (k.endswith("-wal") and not v)}

    ALLOWED = ("색인", "색인/vault_graph.db.km-lock")   # KM 이 일부러 쓰는 것 — build 가 쥐는 빈 잠금 파일(그래서 그 폴더의 시각이 바뀐다). 따로 하나: -wal 에 남은 것이 있는 색인을 읽으면 SQLite 가 -shm(잠금 · 자료 없음)을 새로 쓴다

    def states(self):
        """이미 있는 색인의 꼴들 → 그 꼴을 만드는 함수."""
        def before():   # 2.0.5 까지 만든 것
            self.outside("build", self.ours)
            self.write_by_hand("손본 것")

        def rollback():   # 저장 방식이 다른 것
            before()
            self.do("PRAGMA journal_mode=DELETE")

        def journal():
            self.tg("build", self.ours)
            self.cut_with_a_journal()

        def mixed():
            before()
            self.outside("build", self.theirs)

        def wal(first):   # 꺼지면서 -wal 에만 남은 것이 있다
            first()
            self.cut_short(self.db.parent, "CREATE TABLE only_in_the_wal AS SELECT 1 AS x")

        def aside():   # 이 볼트의 것이 기록 없이 옆에 있고, 제자리에는 다른 볼트의 것
            before()
            self.tg("build", self.theirs)
        return {"기록 없음": before, "기록 없음 · 저장 방식이 다름": rollback, "기록 없음 · -wal": lambda: wal(before), "기록 있음": lambda: self.tg("build", self.ours),
                "기록 있음 · -wal": lambda: wal(lambda: self.tg("build", self.ours)), "다른 볼트": lambda: self.tg("build", self.theirs), "섞임": mixed, "옆에 옮겨 둔 것": aside, "쓰다 끊긴 -journal": journal,
                "깨짐": lambda: (self.db.parent.mkdir(), self.db.write_bytes(b"not a database"))}

    def test_a_build_that_fails_changes_no_byte(self):
        """표 3-라 — 이미 있는 색인의 꼴 × 실패하는 꼴. 다 지어지기 전에는 색인도 곁 파일도 바이트까지 그대로다(기록도 안 적힌다)."""
        empty, wrong, n, done = self.vault("empty", {}), [], 0, []
        stop = 'import sqlite3, sys; sys.argv = ["x"] + sys.argv[2:]; sys.path.insert(0, %r)\nimport km_index_record as R\ndef copy(a, b, *more, real=R.copy):\n    if %s: raise sqlite3.OperationalError("database or disk is full")\n    real(a, b, *more)\nR.copy = copy\n%s\nsys.exit(R.main())'

        strict = set()

        def direct(when, more="pass"):   # 디스크가 참 — 사본을 뜰 때 · 다 지은 것을 넣을 때
            p = subprocess.run([sys.executable, "-B", "-c", stop % (str(SCRIPTS), when, more), "x", "build", "--db", str(self.db), "--vault", str(self.ours), "--engine", str(self.engine), "--",
                                sys.executable, str(self.engine / "cli.py"), "--db", str(self.db), "--vault", str(self.ours), "build"], capture_output=True, text=True, cwd=self.away)
            return p.stdout + p.stderr + "RC=%d" % p.returncode

        def lost():
            away = self.d / "치워 둠"
            try:
                return self.tg("build", self.ours, AWAY=str(away))
            finally:
                if away.exists():
                    self.ours.rmdir()
                    away.rename(self.ours)

        def hidden(what, *mode):   # 노트가 잠깐 안 보인다 — 빈 폴더만 남음 · 폴더의 권한
            def run():
                away = self.d / "치워 둠"
                if mode:
                    (self.ours / what).chmod(mode[0])
                else:
                    self.ours.rename(away)
                    self.ours.mkdir()
                was = self.everything()
                try:
                    out = self.tg("build", self.ours, FAIL="1")   # 엔진이 돌았으면 «짓지 못했습니다»가 된다
                    self.assertRegex(out, "읽을 수 없습니다|색인할 노트가 없습니다|km-config.json 읽지 못함" if state not in ("깨짐", "다른 볼트") or what != "일기" else ".")
                    early(was)
                    return out
                finally:
                    if mode:
                        (self.ours / what).chmod(0o755)
                    else:
                        self.ours.rmdir()
                        away.rename(self.ours)
            return run

        def early(was):   # 볼트를 쓸 수 없으면 아무것도 만들거나 바꾸기 전에 멈춘다 · 색인을 읽어 봐야 아는 하위 폴더는 잠금만
            now = self.everything()
            strict.update((state, way, k) for k in {*was, *now} if was.get(k) != now.get(k))

        def cut():   # 창을 닫음 — 대본도 엔진도 한꺼번에 죽는다
            work, here, end = self.db.parent / ".km-building", self.d / "here", time.time() + 60
            p = subprocess.Popen(["bash", str(SCRIPTS / "graphrag-ops/tofugraph.sh"), "build"], cwd=self.away, env=self.env(GRAPHRAG_VAULT_PATH=str(self.ours), WAIT=str(self.d / "never"), HERE=str(here)),
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            while not here.exists() and p.poll() is None and time.time() < end:
                time.sleep(0.02)
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            here.unlink(missing_ok=True)
            shutil.rmtree(work, True)   # 짓던 자리는 다음 build 가 치운다
            return "RC=9"
        ways = {"엔진이 멈춤": lambda: self.tg("build", self.ours, FAIL="1"), "벡터에서 멈춤": lambda: self.tg("build", self.ours, FAIL_LATE="1"), "지은 것이 없음": lambda: self.tg("build", self.ours, NOTHING="1"),
                "노트가 0장": lambda: self.tg("build", empty), "볼트 폴더가 없음": lambda: self.tg("build", self.d / "none"), "끊김": cut,
                "사본을 뜰 때 디스크가 참": lambda: direct("b.endswith('.km-building/vault_graph.db')"), "넣을 때 디스크가 참": lambda: direct("'.km-building' in a"),
                "바꿀 만큼의 자리가 없음": lambda: direct("False", "def room(*a): raise OSError(28, 'No space left on device')\nR.room = room"), "이 볼트가 빈 폴더로 보임": hidden(""), "짓는 동안 볼트가 사라짐": lost}
        if os.geteuid():   # root 는 무엇이든 읽는다
            ways.update({"볼트를 못 읽음": hidden(".", 0), "하위 폴더를 못 읽음": hidden("일기", 0), "하위 폴더의 이름만 읽음": hidden("일기", 0o600)})

        def closed():   # 이름은 보이는데 하나도 못 읽는다(권한 · 오프라인 클라우드)
            notes = list(self.ours.rglob("*.md"))
            for p in notes:
                p.chmod(0)
            try:
                was = self.everything()
                out = self.tg("build", self.ours, FAIL="1")
                self.assertRegex(out, "읽을 수 없습니다")
                early(was)
                return out
            finally:
                for p in notes:
                    p.chmod(0o644)

        def one():   # 색인에 있는 노트 하나를 못 읽는다
            (self.ours / "썰매.md").chmod(0)
            try:
                return self.tg("build", self.ours)
            finally:
                (self.ours / "썰매.md").chmod(0o644)
        if os.geteuid():
            ways.update({"노트를 하나도 못 읽음": closed, "노트 하나를 못 읽음": one})

        def utf16():   # 열리지만 글로는 하나도 못 읽는다
            keep = {p: p.read_bytes() for p in self.ours.rglob("*.md")}
            self.not_text()
            try:
                was = self.everything()
                out = self.tg("build", self.ours)
                self.assertRegex(out, "하나도 읽을 수 없습니다")
                early(was)
                return out
            finally:
                for p, body in keep.items():
                    p.write_bytes(body)
        ways["노트를 글로 못 읽음"] = utf16

        def nothing(vault):
            def run():
                was = self.everything()
                out = self.tg("build", vault)
                early(was)
                return out
            return run
        ways.update({"노트가 0장": nothing(empty), "볼트 폴더가 없음": nothing(self.d / "none")})
        keep = self.d / "keep"
        for state, make in self.states().items():
            shutil.rmtree(self.db.parent, True)
            make()
            shutil.rmtree(keep, True)
            shutil.copytree(self.db.parent, keep)
            for way, run in ways.items():
                shutil.rmtree(self.db.parent)
                shutil.copytree(keep, self.db.parent)
                was, before = self.bytes_now(), self.everything()
                out = run()
                if "RC=0" in out:
                    done.append((state, way))
                    self.assertEqual(self.judge(), "same", (state, way))
                    continue
                n += 1
                now, after = self.bytes_now(), self.everything()
                if (state, way) == ("쓰다 끊긴 -journal", "넣을 때 디스크가 참"):   # 넣기 바로 앞에 되돌린다(이 색인을 여는 프로그램은 다 그런다) — 파일은 달라져도 내용은 끊기기 전 그대로다
                    self.assertEqual((self.judge(), len(self.read("SELECT 1 FROM note_graph_state")), self.rec.whole(str(self.db))), ("same", len(OURS), True), out)
                    continue
                if now != was:
                    wrong.append((state, way, sorted(k for k in {*was, *now} if was.get(k) != now.get(k))))
                # 자리 전체 — 색인 밖에는 아무것도 없고, 색인 폴더에는 잠금 하나(와 -wal 에 남은 것이 있던 색인의 -shm)뿐
                strict.update((state, way, k) for k in {*before, *after} if before.get(k) != after.get(k) and k not in self.ALLOWED and not (k.startswith("ours") or k == "치워 둠")
                              and not ("-wal" in state and k.endswith("-shm")))
        self.maxDiff = None
        fresh = ("다른 볼트", "섞임", "깨짐")   # 처음부터 짓는 꼴은 사본을 뜨지도 넣지도 않는다 · 이어 지을 때 엔진이 «더 할 것 없음»이면 앞 색인이 그대로 이 볼트의 것이다
        self.assertEqual(sorted(done), sorted([(s, w) for s in fresh for w in ("사본을 뜰 때 디스크가 참", "넣을 때 디스크가 참")] + [(s, "지은 것이 없음") for s in self.states() if s not in fresh]
                                              + [(s, "노트 하나를 못 읽음") for s in ("다른 볼트", "깨짐") if "노트 하나를 못 읽음" in ways]))   # 그 색인들은 이 볼트의 노트에 대해 아무 말도 안 한다
        self.assertEqual((n, wrong), (len(self.states()) * len(ways) - len(done), []))
        self.assertEqual(sorted(x for x in strict if x[1] not in ("하위 폴더를 못 읽음", "하위 폴더의 이름만 읽음") or x[2] not in self.ALLOWED and not ("-wal" in x[0] and x[2].endswith("-shm"))), [])

    def test_a_record_that_is_refused_changes_no_byte(self):
        """record 가 거절할 때도(다른 볼트 · 섞임 · 깨짐) 색인은 바이트까지 그대로다."""
        for state in ("다른 볼트", "섞임", "깨짐"):
            shutil.rmtree(self.db.parent, True)
            self.states()[state]()
            was, bytes_was = self.everything(), self.bytes_now()
            with self.subTest(state):
                self.assertIn("RC=1", self.tg("record", self.ours))
                now = self.everything()
                self.assertEqual((sorted(k for k in {*was, *now} if was.get(k) != now.get(k) and k not in self.ALLOWED), self.bytes_now()), ([], bytes_was))

    def test_stopped_while_the_index_is_being_swapped(self):
        """바꾸기 시작한 뒤에는 Ctrl-C · 창 닫기 · 끄기에도 끝까지 간다 — 색인만 새것이고 벡터는 앞의 것인 채로 남지 않는다. 같은 볼트 · 다른 볼트 · 돌아온 볼트."""
        run = 'import os, signal, sys; sys.argv = ["x"] + sys.argv[2:]; sys.path.insert(0, %r)\nimport km_index_record as R\ndef past(real):\n    def f(*a):\n        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP): os.kill(os.getpid(), s)\n        return real(*a)\n    return f\nR.flush = past(R.flush); R.move = past(R.move); sys.exit(R.main())' % str(SCRIPTS)
        self.tg("build", self.ours)
        for name, vault in (("같은 볼트", self.ours), ("다른 볼트", self.theirs), ("돌아온 볼트", self.ours)):
            p = subprocess.run([sys.executable, "-B", "-c", run, "x", "build", "--db", str(self.db), "--vault", str(vault), "--engine", str(self.engine), "--",
                                sys.executable, str(self.engine / "cli.py"), "--db", str(self.db), "--vault", str(vault), "build"], capture_output=True, text=True, cwd=self.away)
            with self.subTest(name):
                self.assertEqual((p.returncode, self.judge(vault), (self.db.parent / "embedding_meta.json").read_text()), (0, "same", str(vault)), p.stdout + p.stderr)

    def test_blocked_while_the_index_is_being_swapped(self):
        """바꾸는 도중에 디스크가 막히면 «그대로»라고 하지 않고, 말한 대로 build 를 한 번 더 하면 맞춰진다. 손본 것은 어디서 막혀도 남는다."""
        run = 'import sys; at = int(sys.argv[1]); sys.argv = ["x"] + sys.argv[2:]; sys.path.insert(0, %r)\nimport os, km_index_record as R\nn = 0\ndef replace(a, b, real=os.replace):\n    global n; n += 1\n    if n == at: raise OSError(5, "Input/output error")\n    real(a, b)\nos.replace = replace; sys.exit(R.main())' % str(SCRIPTS)
        self.tg("build", self.ours)
        self.write_by_hand("ours")
        self.tg("build", self.theirs)
        self.write_by_hand("theirs")
        keep, seen = self.d / "keep", 0
        shutil.copytree(self.db.parent, keep)
        for vault, name in ((self.theirs, "theirs"), (self.ours, "ours"), (self.vault("third", {"셋째.md": "셋\n"}), "third")):
            for at in range(1, 12):
                shutil.rmtree(self.db.parent)
                shutil.copytree(keep, self.db.parent)
                p = subprocess.run([sys.executable, "-B", "-c", run, str(at), "build", "--db", str(self.db), "--vault", str(vault), "--engine", str(self.engine), "--",
                                    sys.executable, str(self.engine / "cli.py"), "--db", str(self.db), "--vault", str(vault), "build"], capture_output=True, text=True, cwd=self.away)
                if not p.returncode:
                    break
                seen += 1
                with self.subTest(name, at=at):
                    self.assertIn("도중에 막혔습니다", p.stdout, p.stderr)
                    self.assertNotIn("그대로", p.stdout.splitlines()[-1])
                    self.assertIn("RC=0", self.tg("build", vault))
                    self.assertEqual((self.judge(vault), (self.db.parent / "embedding_meta.json").read_text()), ("same", str(vault)))
                    hands = self.by_hand() + sum((h for h, _ in self.set_aside().values()), [])
                    self.assertEqual(set(hands), {"ours", "theirs"})
        self.assertGreater(seen, 8)

    def test_a_left_out_folder_that_cannot_be_read(self):
        """엔진이 안 보는 폴더(뺀 폴더)와, 새 볼트에 우연히 있는 같은 이름의 잠긴 폴더는 build 를 막지 않는다."""
        if not os.geteuid():
            self.skipTest("root 는 무엇이든 읽는다")
        (self.engine / "vault_filter.py").write_text("import os\nOUT = os.environ.get('GRAPHRAG_EXCLUDE_DIRS', '').split(',')\ndef is_excluded_path(parts):\n    return any(p in OUT for p in parts)\ndef walk_vault_md(v):\n    return [p for p in v.rglob('*.md') if not is_excluded_path(p.relative_to(v).parts)]\n", encoding="utf-8")
        self.tg("build", self.ours)
        third = self.vault("third", {"셋째.md": "셋\n", "일기/x.md": "엑스\n"})
        self.addCleanup((third / "일기").chmod, 0o755)
        self.addCleanup((self.ours / "일기").chmod, 0o755)
        (third / "일기").chmod(0)
        self.assertIn("RC=0", self.tg("build", third))
        (self.ours / "일기").chmod(0)
        out = self.tg("build", self.ours)
        self.assertIn("읽을 수 없습니다", out)
        self.assertIn("RC=1", out)
        self.assertIn("RC=0", self.tg("build", self.ours, GRAPHRAG_EXCLUDE_DIRS="일기"))

    def test_reading_while_somebody_starts_to_write(self):
        """아무도 안 쓰는 색인을 읽는 사이에 누가 고치기 시작하면, 읽은 것을 버리고 다시 읽는다."""
        self.tg("build", self.ours)
        calls = []

        def do(conn):
            got = conn.execute("SELECT count(*) FROM note_graph_state").fetchone()[0]
            calls.append(got)
            if len(calls) == 1:
                w = sqlite3.connect(self.db)
                self.addCleanup(w.close)
                w.execute("INSERT INTO note_graph_state (note_path) VALUES ('새.md')")
                w.commit()
            return got
        self.assertEqual((self.rec.look(str(self.db), do), calls), (len(OURS) + 1, [len(OURS), len(OURS) + 1]))

    def test_changed_while_an_index_from_before_was_being_built_on(self):
        """기록이 없는 색인에 이어 짓는 동안 누가 고치면 — 그 사람이 고친 것만 있고 기록은 없다."""
        self.outside("build", self.ours)
        go = self.d / "go"
        p = subprocess.Popen(["bash", str(SCRIPTS / "graphrag-ops/tofugraph.sh"), "build"], cwd=self.away, env=self.env(GRAPHRAG_VAULT_PATH=str(self.ours), WAIT=str(go)),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        while not (self.db.parent / ".km-building/vault_graph.db").exists():
            time.sleep(0.05)
        time.sleep(0.5)
        self.write_by_hand("짓는 동안")
        was = self.bytes_now()
        go.write_text("", encoding="utf-8")
        out = p.communicate(timeout=60)[0]
        now = self.bytes_now()
        self.assertEqual((p.returncode, self.judge(), self.by_hand(), {k: v for k, v in was.items() if not k.startswith(".km-building")}), (1, "unknown", ["짓는 동안"], now), out)

    def test_a_build_that_is_cut_off(self):
        """build 가 끊겨도(창을 닫음) 앞 색인은 그대로이고, 남은 엔진이 도는 동안은 다시 짓지 않는다."""
        self.tg("build", self.ours)
        before, go = self.db.read_bytes(), self.d / "go"
        p = subprocess.Popen(["bash", str(SCRIPTS / "graphrag-ops/tofugraph.sh"), "build"], cwd=self.away, env=self.env(GRAPHRAG_VAULT_PATH=str(self.theirs), WAIT=str(go)),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        work = self.db.parent / ".km-building/vault_graph.db"
        while not work.exists():
            time.sleep(0.05)
        rows = subprocess.run(["ps", "-A", "-o", "pid=,pgid=,args="], capture_output=True, text=True).stdout.splitlines()
        for pid, group, args in (r.split(None, 2) for r in rows):
            if group == str(p.pid) and "km_index_record.py" in args:
                os.kill(int(pid), signal.SIGKILL)   # 이 대본만 죽고 엔진은 남음
        self.assertIn("다른 창에서", self.tg("build", self.ours))
        go.write_text("", encoding="utf-8")
        p.communicate(timeout=60)
        self.assertEqual((self.db.read_bytes(), self.judge()), (before, "same"))
        for _ in range(100):
            out = self.tg("build", self.theirs)
            if "다른 창에서" not in out:
                break
        self.assertEqual((self.judge(self.theirs), self.rec.judge(str(self.db) + ".before", str(self.ours))[0]), ("same", "same"), out)

    def test_built_again_while_a_server_reads_it(self):
        """이어 지은 것은 서버가 열어 둔 그 파일에 들어간다 · 손본 것이 산다 · 벡터도 함께 바뀐다."""
        self.tg("build", self.ours)
        server = self.serve(["README.md"], self.db)
        reader = sqlite3.connect(self.db)
        self.addCleanup(reader.close)
        self.assertEqual(reader.execute("SELECT count(*) FROM note_graph_state").fetchone()[0], len(OURS))
        inode = self.db.stat().st_ino
        self.do("CREATE TABLE by_hand AS SELECT '손본 관계' AS what")
        self.do("PRAGMA journal_mode=WAL")   # 엔진이 여는 꼴
        (self.ours / "썰매.md").unlink()
        (self.ours / "새 글.md").write_text("새\n", encoding="utf-8")
        self.assertIn("RC=0", self.tg("build", self.ours))
        self.assertEqual(self.db.stat().st_ino, inode)
        wal = pathlib.Path(str(self.db) + "-wal")
        self.assertFalse(wal.exists() and wal.stat().st_size)   # 색인 파일 하나만 복사해 두어도 온전하다
        got = {r for r, in reader.execute("SELECT note_path FROM note_graph_state")}
        self.assertEqual(got, set(OURS) | {"새 글.md"})   # KM 이 스스로 빼지는 않는다(여기의 가짜 엔진은 1.6.0처럼 남긴다 · 1.6.1부터는 엔진이 뺀다)
        self.assertEqual(reader.execute("SELECT * FROM by_hand").fetchall(), [("손본 관계",)])
        self.assertEqual(module("km_search_server").whose(str(self.ours), server.url)[0], "same")
        self.assertIn("RC=0", self.tg("build", self.theirs))   # 다른 볼트 — 벡터도 앞 것이 옆에 남는다
        folder = self.db.parent
        self.assertEqual([(folder / ("embedding_meta.json" + s)).read_text() for s in ("", ".before")], [str(self.theirs), str(self.ours)])

    def test_a_server_that_was_started_before_the_first_build(self):
        """노트가 없는 색인을 서버가 열어 두었으면 그 파일에 넣는다 · 지워진 색인의 곁 파일은 새 색인에 붙지 않는다."""
        self.db.parent.mkdir()
        self.do("CREATE TABLE note_graph_state (note_path TEXT PRIMARY KEY, content_hash TEXT, last_indexed TEXT DEFAULT (datetime('now')))")
        server, inode = self.serve(["README.md"], self.db), self.db.stat().st_ino
        out = self.tg("build", self.ours)
        self.assertNotIn(".before", out)
        self.assertEqual((self.db.stat().st_ino, module("km_search_server").whose(str(self.ours), server.url)[0]), (inode, "same"), out)
        server.close()
        self.db.unlink()
        (self.db.parent / "embedding_meta.json").write_text("앞 볼트의 것")
        (self.db.parent / "entity_meta.json").write_text("앞 볼트의 것")
        self.assertIn("RC=0", self.tg("build", self.ours))
        self.assertEqual((self.judge(), len(self.read("SELECT 1 FROM note_graph_state")), (self.db.parent / "entity_meta.json").exists()), ("same", len(OURS), False))

    def cut_short(self, folder, sql="UPDATE note_graph_state SET content_hash = content_hash || 1"):
        """색인을 바꿔 쓰다가 강제로 꺼진 자리 — 아직 합치지 않은 -wal 이 남는다."""
        subprocess.run([sys.executable, "-c", "import os, sqlite3, sys\nc = sqlite3.connect(sys.argv[1]); c.execute('PRAGMA journal_mode=WAL'); c.execute('PRAGMA wal_autocheckpoint=0')\n"
                        "c.execute(sys.argv[2]); c.commit(); os._exit(9)", str(folder / "vault_graph.db"), sql])
        self.assertTrue((folder / "vault_graph.db-wal").stat().st_size)

    def cut_with_a_journal(self, db=None):
        """옛 저장 방식(DELETE)의 색인을 쓰다가 강제로 꺼진 자리 — 파일은 반쯤 고쳐졌고, 되돌릴 것은 -journal 에 있다."""
        self.do("PRAGMA journal_mode=DELETE")
        subprocess.run([sys.executable, "-c", "import os, sqlite3, sys\nc = sqlite3.connect(sys.argv[1], isolation_level=None); c.execute('PRAGMA cache_size=1'); c.execute('BEGIN'); c.execute('DELETE FROM note_graph_state')\n"
                        "c.execute('CREATE TABLE junk (x)'); c.executemany('INSERT INTO junk VALUES (?)', [('x' * 3000,)] * 200); os._exit(9)", str(self.db)])
        self.assertGreater(os.path.getsize((db or str(self.db)) + "-journal"), 512)

    def test_an_index_that_was_cut_with_a_journal(self):
        """-journal 이 남은 색인 — 되돌린 내용으로 읽고(행이 없다고 보지 않는다) 거기에 이어 지으며, 다른 볼트의 것이면 되돌려서 옮긴다. 새 색인에 옛 -journal 이 붙지 않는다."""
        for name, vault in (("이 볼트", self.ours), ("기록 없음", self.ours), ("다른 볼트", self.theirs)):
            shutil.rmtree(self.db.parent, True)
            self.outside("build", self.ours) if name == "기록 없음" else self.tg("build", self.ours)
            self.write_by_hand("ours")
            self.cut_with_a_journal()
            was = self.everything()
            with self.subTest(name):
                self.assertEqual(self.judge(), "unknown" if name == "기록 없음" else "same")
                self.assertEqual(len(self.read("SELECT 1 FROM note_graph_state")), len(OURS))
                now = self.everything()
                self.assertEqual(sorted(k for k in {*was, *now} if was.get(k) != now.get(k)), [])
                out = self.tg("build", vault)
                self.assertIn("RC=0", out)
                self.assertEqual((self.judge(vault), self.rec.whole(str(self.db)), {r for r, in self.read("SELECT note_path FROM note_graph_state")}), ("same", True, set(THEIRS if name == "다른 볼트" else OURS)), out)
                self.assertEqual(self.by_hand() if name != "다른 볼트" else self.by_hand(str(self.db) + ".before"), ["ours"], out)
                self.assertEqual([p.name for p in self.db.parent.glob("*-journal")], [])

    def while_building(self, vault, do):
        """vault 를 짓는 동안 do(놓아주기)를 한다 — 놓아주기()를 부르면 엔진이 다 짓고 바꾸는 단계로 간다 → (끝 번호, 나온 글)."""
        go, work = self.d / "go", self.db.parent / ".km-building/vault_graph.db"
        go.unlink(missing_ok=True)
        p = subprocess.Popen(["bash", str(SCRIPTS / "graphrag-ops/tofugraph.sh"), "build"], cwd=self.away, env=self.env(GRAPHRAG_VAULT_PATH=str(vault), WAIT=str(go)),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            end = time.time() + 60
            while not work.exists() and p.poll() is None and time.time() < end:
                time.sleep(0.02)
            time.sleep(0.3)
            do(lambda: go.write_text(""))
        finally:
            go.write_text("")
        out = p.communicate(timeout=90)[0]
        return p.returncode, out

    def linked(self):
        """색인 파일을 다른 폴더로 옮기고 링크를 건 사람 — SQLite 는 곁 파일을 링크가 아니라 그 파일 곁에 둔다."""
        far = self.d / "다른 디스크"
        shutil.rmtree(far, True)
        far.mkdir()
        os.rename(self.db, far / "vault_graph.db")
        os.symlink(far / "vault_graph.db", self.db)

    def test_the_index_is_a_link(self):
        """색인 파일이 링크여도 — 열어 둔 창이 방금 저장한 것 · 짓는 동안 저장한 것 · 쓰다 끊긴 것이 그대로이고, 다른 볼트를 지으면 링크째 옆으로 간다."""
        for name in ("앞서 저장", "짓는 동안 저장", "끊김", "다른 볼트"):
            shutil.rmtree(self.db.parent, True)
            self.tg("build", self.ours)
            self.do("PRAGMA journal_mode=WAL")
            self.write_by_hand("먼저")
            if name == "끊김":
                self.do("PRAGMA journal_mode=DELETE")
            self.linked()
            holder = sqlite3.connect(self.db)
            rc, out, want = 0, "", ["먼저"]
            if name == "끊김":
                self.cut_with_a_journal(str(self.d / "다른 디스크/vault_graph.db"))
            else:
                holder.execute("SELECT count(*) FROM by_hand").fetchall()
            if name in ("앞서 저장", "다른 볼트"):
                self.write_by_hand("나중")
                want = ["나중", "먼저"]
            with self.subTest(name):
                if name == "짓는 동안 저장":
                    rc, out = self.while_building(self.ours, lambda go: self.write_by_hand("나중"))
                    self.assertEqual((rc, self.by_hand()), (1, ["나중", "먼저"]), out)
                    self.assertIn("다른 프로그램이 이 색인을 고쳐서", out)
                else:
                    out = self.tg("build", self.theirs if name == "다른 볼트" else self.ours)
                    self.assertIn("RC=0", out)
                    self.assertEqual(self.by_hand(str(self.db) + ".before" if name == "다른 볼트" else None), want, out)
                    self.assertEqual(self.judge(self.theirs if name == "다른 볼트" else self.ours), "same")
            holder.close()

    def test_an_editor_that_has_not_saved_while_another_vault_is_built(self):
        """손보고 저장을 안 누른 창이 있는데 다른 볼트를 지으면 — 기다리고, 그 뒤 저장한 것이 옆으로 옮긴 색인에 있다."""
        for mode in ("WAL", "DELETE"):
            shutil.rmtree(self.db.parent, True)
            self.tg("build", self.ours)
            self.write_by_hand("먼저")
            self.do("PRAGMA journal_mode=" + mode)
            editor = sqlite3.connect(self.db, isolation_level=None)
            editor.execute("BEGIN IMMEDIATE")
            editor.execute("INSERT INTO by_hand VALUES ('저장 전')")

            def save(go):
                go()
                time.sleep(10)      # «기다립니다»는 1초쯤 뒤에 나오지만 느린 기계에서는 3초를 넘는다
                editor.execute("COMMIT")
            with self.subTest(mode):
                rc, out = self.while_building(self.theirs, save)
                self.assertEqual((rc, self.by_hand(str(self.db) + ".before"), self.judge(self.theirs)), (0, ["먼저", "저장 전"], "same"), out)
                self.assertIn("기다립니다", out)
                editor.execute("INSERT INTO by_hand VALUES ('그 창에서 더')") if mode == "WAL" else None   # 열어 둔 창이 이어서 고치는 것도 옮긴 색인으로 간다
            editor.close()
            self.assertEqual(self.by_hand(str(self.db) + ".before"), ["그 창에서 더", "먼저", "저장 전"] if mode == "WAL" else ["먼저", "저장 전"])

    def test_saved_at_the_last_moment_in_the_old_modes(self):
        """WAL 이 아닌 색인 — 넣을 때 누가 저장하는 중이었으면 기다렸다가, 저장했으면 덮지 않는다."""
        for mode in ("DELETE", "TRUNCATE", "PERSIST"):
            for wait in (0.5, 6):
                shutil.rmtree(self.db.parent, True)
                self.tg("build", self.ours)
                self.write_by_hand("먼저")
                self.do("PRAGMA journal_mode=DELETE")

                def save(go):
                    w = sqlite3.connect(self.db, isolation_level=None, timeout=20)
                    w.execute("PRAGMA journal_mode=" + mode).fetchall()
                    w.execute("BEGIN EXCLUSIVE")
                    w.execute("INSERT INTO by_hand VALUES ('저장 중')")
                    go()
                    time.sleep(wait)
                    w.execute("COMMIT")
                    w.close()
                with self.subTest(mode=mode, wait=wait):
                    rc, out = self.while_building(self.ours, save)
                    self.assertEqual((rc, self.by_hand()), (1, ["먼저", "저장 중"]), out)

    def test_the_file_is_put_back_from_a_backup_while_building(self):
        """짓는 동안 색인 파일을 백업으로 바꿔 놓으면(서버가 앞 파일을 열어 둔 채여도) 덮지 않는다."""
        for held in (False, True):
            shutil.rmtree(self.db.parent, True)
            self.tg("build", self.ours)
            self.write_by_hand("백업")
            backup = self.d / "backup.db"
            shutil.copy2(self.db, backup)
            self.do("DELETE FROM by_hand")
            self.do("PRAGMA journal_mode=WAL")
            server = sqlite3.connect(self.db)
            server.execute("SELECT count(*) FROM by_hand").fetchall() if held else server.close()

            def put_back(go):
                for side in ("-wal", "-shm"):
                    pathlib.Path(str(self.db) + side).unlink(missing_ok=True)
                os.replace(backup, self.db)
            with self.subTest(held=held):
                rc, out = self.while_building(self.ours, put_back)
                self.assertEqual((rc, self.by_hand()), (1, ["백업"]), out)
            server.close()

    def test_somebody_elses_table_in_an_empty_index(self):
        """노트가 없는 색인이어도 엔진이 모르는 표가 있으면 덮지 않고 옆에 둔다."""
        self.db.parent.mkdir()
        self.do("CREATE TABLE note_graph_state (note_path TEXT PRIMARY KEY, content_hash TEXT, last_indexed TEXT DEFAULT (datetime('now')))")
        self.write_by_hand("미리")
        out = self.tg("build", self.ours)
        self.assertIn("RC=0", out)
        self.assertIn(".before", out)
        self.assertEqual((self.judge(), self.by_hand(str(self.db) + ".before")), ("same", ["미리"]))

    def test_a_journal_without_its_index(self):
        """색인 파일만 지우고 -journal 이 남은 자리에 지어도, 새 색인에 옛 것이 되살아나지 않는다."""
        self.tg("build", self.ours)
        self.cut_with_a_journal()
        self.db.unlink()
        self.assertIn("RC=0", self.tg("build", self.theirs))
        self.assertEqual((self.judge(self.theirs), self.rec.whole(str(self.db)), {r for r, in self.read("SELECT note_path FROM note_graph_state")}), ("same", True, set(THEIRS)))

    def test_only_the_index_file_was_deleted(self):
        """색인 파일만 지우고 -wal 이 남은 자리에 다른 볼트를 지어도, 앞 볼트의 것이 덧씌워지지 않는다."""
        self.tg("build", self.ours)
        self.cut_short(self.db.parent)
        self.db.unlink()
        self.assertIn("RC=0", self.tg("build", self.theirs))
        self.assertEqual((self.judge(self.theirs), dict(self.read("SELECT note_path, content_hash FROM note_graph_state"))), ("same", THEIRS))   # 이름만 읽으면 표가 아니라 이름 색인을 본다

    def test_recording_while_another_window_builds(self):
        self.tg("build", self.ours)
        lock, _ = self.rec.hold(str(self.db))
        self.do("DELETE FROM km_index_record")
        out = self.tg("record", self.ours)
        self.assertIn("다른 창에서", out)
        self.assertIn("RC=1", out)
        lock.close()
        self.assertIn("RC=0", self.tg("record", self.ours))

    def test_no_room_on_the_disk(self):
        """넣는 도중에 막히면 까닭 한 줄로 끝나고 앞 색인은 그대로다."""
        self.tg("build", self.ours)
        before = self.db.read_bytes()
        stop = 'import sqlite3, sys; sys.argv = ["x"] + sys.argv[2:]; sys.path.insert(0, %r)\nimport km_index_record as R\nn = 0\ndef copy(a, b, *more, real=R.copy):\n    global n; n += 1\n    if n == int(%s): raise sqlite3.OperationalError("database or disk is full")\n    real(a, b, *more)\nR.copy = copy; sys.exit(R.main())'
        for nth in (1, 2):   # 사본을 뜰 때 · 다 지은 것을 넣을 때
            p = subprocess.run([sys.executable, "-B", "-c", stop % (str(SCRIPTS), nth), "x", "build", "--db", str(self.db), "--vault", str(self.ours), "--engine", str(self.engine), "--",
                                sys.executable, str(self.engine / "cli.py"), "--db", str(self.db), "--vault", str(self.ours), "build"], capture_output=True, text=True)
            self.assertEqual((p.returncode, p.stderr), (1, ""))
            self.assertIn("disk is full. 앞 색인은 그대로", p.stdout)
            self.assertEqual((self.db.read_bytes(), self.judge(), (self.db.parent / ".km-building").exists()), (before, "same", False))

    def test_a_folder_was_renamed(self):
        """폴더 이름을 바꾼 뒤의 증분 — 안의 노트는 만진 때가 그대로라 모름이 되고, 안내대로 record 를 하면 풀린다."""
        self.tg("build", self.ours)
        (self.ours / "일기").rename(self.ours / "날마다")
        self.outside("update", self.ours)
        self.assertEqual(self.judge(), "unknown")
        self.assertIn("RC=0", self.tg("record", self.ours))
        self.assertEqual(self.judge(), "same")

    def test_an_index_with_notes_missing(self):
        """짓다가 끊긴 옛 색인 — 이 볼트의 것이 맞으니 적되, 빠진 노트가 있다고 알린다."""
        self.outside("build", self.ours)
        self.do("DELETE FROM note_graph_state WHERE note_path = '썰매.md'")
        out = self.tg("record", self.ours)
        self.assertIn("빠진 노트가 1개", out)
        self.assertEqual(self.judge(), "same")

    def test_two_builds_at_once(self):
        go = self.d / "go"
        p = subprocess.Popen(["bash", str(SCRIPTS / "graphrag-ops/tofugraph.sh"), "build"], cwd=self.away, env=self.env(GRAPHRAG_VAULT_PATH=str(self.ours), WAIT=str(go)),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        while not (self.db.parent / ".km-building/vault_graph.db").exists():
            time.sleep(0.05)
        out = self.tg("build", self.theirs)
        self.assertIn("다른 창에서 짓고 있습니다", out)
        self.assertIn("RC=1", out)
        self.assertFalse(self.db.exists())   # 다 되기 전에는 색인이 없다
        go.write_text("", encoding="utf-8")
        p.communicate(timeout=60)
        self.assertEqual((p.returncode, self.judge()), (0, "same"))

    def test_two_builds_at_once_by_a_link(self):
        """색인 파일과 그것을 가리키는 링크로 동시에 짓거나 적어도 한 번에 하나다 — 폴더나 파일에 잠금을 걸 수 없는 디스크에서도."""
        self.tg("build", self.ours)
        link = self.d / "이름.db"
        link.symlink_to(self.db)
        for sick in (False, True):
            with self.subTest(sick=sick), contextlib.ExitStack() as stack:
                if sick:
                    real, where = self.rec.seize, str(self.db) + ".km-lock"
                    stack.enter_context(unittest.mock.patch.object(self.rec, "seize", lambda fd: None if os.path.samestat(os.fstat(fd), os.stat(where)) else real(fd)))
                    stack.enter_context(unittest.mock.patch.object(sys.modules["km_where"], "own_home", lambda: str(self.d / "계정의 집")))
                lock, _ = self.rec.hold(str(self.db))
                self.assertIsNotNone(lock)
                self.assertIsNone(self.rec.hold(str(link))[0])
                lock.close()
                lock, _ = self.rec.hold(str(link))
                self.assertIsNone(self.rec.hold(str(self.db))[0])
                lock.close()

    def test_no_place_for_a_lock(self):
        """어디에도 잠금을 걸 수 없으면 짓지도 적지도 않고 말한다."""
        self.tg("build", self.ours)
        self.do("DELETE FROM km_index_record")
        was = self.db.read_bytes()
        run = "import sys\nsys.path.insert(0, %r)\nimport km_index_record as R\nR.seize = lambda fd: None\nsys.modules['km_where'].own_home = lambda: %r\nsys.exit(R.main(sys.argv[1:]))"
        for home in (self.d / "계정의 집", self.d / "install.sh"):   # 거기에도 못 검 · 거기에 못 둠
            for verb in ("record", "build"):
                p = subprocess.run([sys.executable, "-B", "-c", run % (str(SCRIPTS), str(home)), verb, "--db", str(self.db), "--vault", str(self.ours), "--engine", str(self.engine), "--", sys.executable, str(self.engine / "cli.py"),
                                    "--db", str(self.db), "--vault", str(self.ours), "build"], capture_output=True, text=True)
                self.assertEqual((p.returncode, self.db.read_bytes(), p.stderr), (1, was, ""), p.stdout)
                self.assertRegex(p.stdout, "잠금을 (걸 수 없어|둘 자리가 없어) 쓰지 않았습니다")

    def test_two_indexes_in_one_folder(self):
        """한 폴더에 색인이 둘이면 잠금도 둘이다 — 하나를 지으며 다른 하나가 짓던 것을 치우지 않는다."""
        busy = self.db.parent / ".km-building" / "vault_graph.db"
        busy.parent.mkdir(parents=True)
        busy.write_text("다른 색인을 짓는 중", encoding="utf-8")
        other = self.db.with_name("둘째.db")
        p = subprocess.run([sys.executable, "-B", str(SCRIPTS / "km_index_record.py"), "build", "--db", str(other), "--vault", str(self.ours), "--engine", str(self.engine), "--", sys.executable, str(self.engine / "cli.py"),
                            "--db", str(other), "--vault", str(self.ours), "build"], capture_output=True, text=True)
        self.assertEqual((p.returncode, self.rec.judge(str(other), str(self.ours))[0], busy.read_text(encoding="utf-8")), (0, "same", "다른 색인을 짓는 중"), p.stdout + p.stderr)

    def test_records_that_cannot_be_read(self):
        self.tg("build", self.ours)
        got = self.read("SELECT * FROM km_index_record")[0]
        self.assertEqual((got[0], got[2], got[5]), (1, os.path.realpath(self.ours), "build"))
        self.assertRegex(got[1], r"^[0-9a-f]{32}$")
        for change in ("UPDATE km_index_record SET format = 2", "UPDATE km_index_record SET finished = NULL", "DELETE FROM km_index_record", "DROP TABLE km_index_record", "INSERT INTO km_index_record SELECT * FROM km_index_record"):
            self.do(change)
            self.assertEqual(self.judge(), "unknown", change)
            self.rec.write(str(self.db), str(self.ours), time.time(), "build")
            self.assertEqual(self.judge(), "same")
        self.db.write_bytes(b"not a database")
        self.assertEqual((self.judge(), self.rec.judge(str(self.d / "none.db"), str(self.ours))[0]), ("unknown", "unknown"))
        self.assertIn("RC=0", self.tg("build", self.ours))   # 깨진 색인도 옆으로 옮기고 새로 짓는다
        self.assertEqual(self.judge(), "same")

    def test_many_notes_and_an_old_engine(self):
        """노트가 많고 엔진이 1.6.1 앞일 때만, 짓기 전에 엔진을 먼저 올리라고 한다."""
        root = self.d / "ThisCode"
        engine = root / "vendor/graphrag/scripts"
        engine.mkdir(parents=True)
        (root / ".claude-plugin").mkdir()
        few, many = self.ours, self.vault("many", {})
        for i in range(3000):
            (many / ("%d.md" % i)).touch()
        for version, vault, want in (('"1.6.0"', many, True), ('"1.5.12"', many, True), ('"1.6.1"', many, False), ('"1.10.0"', many, False), ('"1.6.0"', few, False), ('"1.6"', many, False), ("null", many, False)):
            (root / ".claude-plugin/plugin.json").write_text('{"version": %s}' % version, encoding="utf-8")
            with self.subTest(version, vault=vault.name):
                self.assertEqual("1.6.1 로 올리면" in self.rec.slow(str(vault), str(engine)), want)
        (root / ".claude-plugin/plugin.json").unlink()
        self.assertEqual(self.rec.slow(str(many), str(engine)), "")

    def test_the_team_layout(self):
        """프로젝트 안의 .team-os/graphrag 배치도 같은 길."""
        root = self.away / ".team-os/graphrag"
        (root / ".venv/bin").mkdir(parents=True)
        (root / ".venv/bin/python3").symlink_to(sys.executable)
        shutil.copytree(self.engine, root / "scripts")
        self.assertIn("RC=0", self.tg("build", self.ours))
        self.assertEqual(self.rec.judge(str(root / "index/vault_graph.db"), str(self.ours))[0], "same")
        self.assertFalse(self.db.exists())
        # 엔진의 config.yaml 에 자리와 볼트를 적어 두었으면 그것을 따른다
        with open(root / "scripts/cli.py", "r+", encoding="utf-8") as f:
            text = f.read()
            f.seek(0)
            f.write("import json, sys\ndef _load_config(p):\n    return json.load(open(p))\ndef _get_db(c):\n    return c['db']\ndef _get_vault(c):\n    return c['vault']\nif __name__ == '__main__':\n" + "".join("    %s\n" % l for l in text.splitlines()))
        (root / "config.yaml").write_text(json.dumps({"db": str(root / "store/graph.db"), "vault": str(self.theirs)}), encoding="utf-8")
        self.assertIn("RC=0", self.tg("build", self.ours))
        self.assertEqual(self.rec.judge(str(root / "store/graph.db"), str(self.theirs))[0], "same")
        self.assertEqual(self.rec.judge(str(root / "index/vault_graph.db"), str(self.ours))[0], "same")


if __name__ == "__main__":
    unittest.main(verbosity=1)
