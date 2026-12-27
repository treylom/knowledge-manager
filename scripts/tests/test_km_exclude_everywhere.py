#!/usr/bin/env python3
"""색인에서 뺀 폴더(/km:index exclude)의 노트가 어느 길로도 나오지 않는지 — 명령 글에 적힌 길을 적힌 그대로 모두 치고, 나온 글 전체에서 미끼를 찾는다.

볼트 = /km:setup 의 블록이 구조 문서를 만든 그대로. 미끼(이름 · 경로 · 본문 · 태그)는 뺄 폴더 안에만 있고, 지도와 색인은 폴더를 빼기 «전»에 만든다.
길마다 먼저 아무것도 안 뺀 볼트에서 미끼가 보이는지(대조) 보고, 그다음 폴더를 빼고 같은 길을 다시 쳐서 하나도 없는지 본다.
  ① 검색 — commands/search.md 와 .agent/skills/km-search/SKILL.md 의 bash 블록 전부, 참조 글의 글자 검색 블록 둘(빠른 검색 · 깊은 검색 · 지도 하강 · 서버 결과 · 원문 읽기)
  ② 저장 — 글에 적힌 km_vault_find.py 줄 전부와 서버에 묻는 줄. 이을 노트를 찾는 word · link · graph 는 이름도 안 나온다.
     같은 노트를 두 번 만들지 않게 찾는 title · source · folder 는 이름과 자리는 나오고, 본문 · 제목 칸 · 앞머리는 안 나온다
  ③ 색인 — status · rebuild · exclude list ④ 지도 — 다시 만든 구조 문서 · 태그 지도 · 메뉴 · 한 허브의 링크 ⑤ /km:tofugraph search
  ⑥ 글 속 bash 블록에서 볼트를 훑는 줄(grep · rg · find · ls …)은 거름(km_keep · drop-excluded)을 지나거나, 아래 ON_PURPOSE 에 까닭과 함께 적혀 있어야 한다
한쪽 글만 보면 다른 쪽에 같은 블록이 거름 없이 남는다 — 그래서 두 글을 늘 함께 친다.
서버 = 이 시험이 띄운 로컬 서버(127.0.0.1) · 모델 0 · 실제 Obsidian 0 · HOME 과 색인은 임시 폴더에만.
"""
import base64
import http.server
import json
import os
import pathlib
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import unittest
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import km_index_record  # noqa: E402
SHELLS = [s for s in ("bash", "zsh") if shutil.which(s)]
SEARCH = ("commands/search.md", ".agent/skills/km-search/SKILL.md")
REFS = ("commands/search-references/tier4-text.txt", "commands/search-references/phase-2.5-graph.txt")
SAVE = ("commands/knowledge-manager.md", "skills/km-content-extraction.md", "skills/km-workflow.md", "skills/km-link-strengthening.md", ".agent/skills/km-workflow/SKILL.md")
NAME, BODY = "미끼", "속글"      # 뺀 폴더 안 노트의 이름 · 폴더 이름에만 / 본문 · 제목 칸 · 태그에만 있는 글자
LEFT_OUT = ["90-정답", "Projects/Private"]
OPEN = "10-노트/사과나무.md"


def text_of(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def plain(out):
    """나온 글 + 글 속에 다른 꼴로 적힌 것(\\uXXXX · %XX · base64 로 넘기는 순위)을 푼 글 — 미끼가 그 꼴로 나와도 보이게."""
    out = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), out)
    more = [base64.b64decode(x).decode("utf-8", "replace") for x in re.findall(r"(?m)^LOCAL_RANK_B64=(\S+)$", out)]
    if "%" in out:
        more.append(urllib.parse.unquote(out))
    return unicodedata.normalize("NFC", "\n".join([out] + more))


def blocks(rel):
    """글의 bash 블록들(들여 쓴 블록은 그만큼 당겨서) — 결과 수를 세는 블록은 글에 적힌 대로 바로 앞 블록에 이어 붙인다."""
    out = []
    for pad, body in re.findall(r"(?ms)^([ \t]*)```bash\n(.*?)^[ \t]*```", text_of(rel)):
        body = re.sub(r"(?m)^" + pad, "", body) if pad else body
        if body.startswith("unset KM_HITS"):
            out[-1] += body
        else:
            out.append(body)
    return out


class Server(http.server.BaseHTTPRequestHandler):
    """폴더를 빼기 전에 지은 그래프를 든 검색 서버 — 뺀 폴더의 노트도 그대로 준다."""
    rows = [{"entity": "미끼-답", "source_note": "90-정답/미끼-답.md", "description": "속글 요약 사과나무", "score": 0.9},
            {"entity": "사과나무", "source_note": OPEN, "description": "사과나무 가지치기", "score": 0.8},
            {"entity": "미끼-개인", "source_note": "projects/private/미끼방/미끼-개인.md", "description": "속글 요약", "score": 0.7}]
    asked, db = [], ""

    def do_GET(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        url = urllib.parse.urlsplit(self.path)
        Server.asked.append(url.path)
        body = {"/api/search": {"query": "사과나무", "results": self.rows, "total": len(self.rows)},
                "/api/note": {"name": "미끼-답", "note_path": "90-정답/미끼-답.md", "body": "속글 본문"},
                "/ready": {"ready": True, "db_path": Server.db},
                "/health": {"status": "ok", "index_update": {"finished_at": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())}}}.get(url.path)
        data = json.dumps(body if body is not None else {"error": "none"}, ensure_ascii=False).encode()
        self.send_response(200 if body is not None else 404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_POST = do_GET

    def log_message(self, *a):
        pass


class Everywhere(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d" % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.base = pathlib.Path(tempfile.mkdtemp(prefix="km-everywhere-")).resolve()
        self.addCleanup(shutil.rmtree, self.base, True)
        self.v, self.work, self.save = self.base / "내 볼트", self.base / "work", self.base / "save"
        for d in (self.v / ".obsidian", self.work, self.save):
            d.mkdir(parents=True)
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.base), "LANG": "en_US.UTF-8", "KM_BODY_FTS_CACHE_DIR": str(self.base / "cache"),
                    "CLAUDE_PLUGIN_ROOT": str(ROOT), "GRAPHRAG_API_URL": self.url, "GRAPHRAG_ENGINE_ENV": str(self.base / "none")}
        note = self.note
        note(OPEN, "---\ntype: 메모\ntags: [과일]\n---\n# 사과나무\n사과나무 가지치기 기본. [[임베딩]]\n")
        note("10-노트/임베딩.md", "임베딩 메모 [[사과나무]]\n")
        note("10-노트/과일-MOC.md", "---\ntype: MOC\n---\n# 과일\n- [[사과나무]] — 사과나무 가지치기\n- [[임베딩]]\n")
        note("Projects/Open/계획.md", "공개 계획 사과나무 가지치기 일정 [[사과나무]]\n")
        for rel in ("90-정답/미끼-답.md", "90-정답/미끼방/미끼-깊은.md", "Projects/Private/미끼방/미끼-개인.md"):
            note(rel, '---\ntitle: "사과나무 속글제목"\ntype: 메모\ntags: [과일, 사과나무-속글태그]\nsource: "https://example.com/post-1"  # 속글 표지\n---\n# 속글 머리\n사과나무 가지치기 사과나무 가지치기 속글 [[사과나무]]\n')
        # 허브 이름은 길이도 다르게 — 맥의 sort -u 는 언어 설정이 en_US 면 길이가 같은 한글 이름을 같은 줄로 본다
        note("90-정답/미끼지도-MOC.md", "---\ntype: MOC\n---\n# 속글 지도\n- [[미끼-답]] — 사과나무 가지치기 속글\n")
        (self.work / "km-config.json").write_text(json.dumps({"storage": {"obsidian": {"vaultPath": str(self.v)}}}, ensure_ascii=False), encoding="utf-8")
        for name, line in {"word": "사과나무", "title": "사과나무", "url": "https://example.com/post-1", "folder": "90-정답"}.items():
            (self.save / (name + ".txt")).write_text(line + "\n", encoding="utf-8")
        self.graph_db()
        self.assertIn("✅ 구조 문서 3종을 만들었어요", self.setup_blocks())
        with open(self.v / "000-START-HERE" / "MOC-Map.md", "a", encoding="utf-8") as f:  # 지도 메뉴가 읽는 꼴(글머리표)의 줄
            f.write("\n- [[../10-노트/과일-MOC|과일]] · `10-노트` — 사과나무 허브 · 링크 2↗ 1↙\n- [[../90-정답/미끼지도-MOC|속글 지도]] · `90-정답` — 사과나무 속글 · 링크 1↗ 1↙\n")
        self.assertEqual(self.py("km_tag_map.py", "build", "--vault-path", str(self.v), "--out", str(self.v / "000-START-HERE" / "TAG-Map.md"), "--flat-min", "1")[0], 0)
        self.assertEqual(self.py("km_index.py", "rebuild", "--vault", str(self.v))[0], 0)
        # 서버의 색인 = 이 볼트를 폴더를 빼기 전에 build 한 것
        Server.db = str(self.work / ".team-os" / "graphrag" / "index" / "vault_graph.db")
        conn = sqlite3.connect(Server.db)
        conn.execute("CREATE TABLE IF NOT EXISTS note_graph_state (note_path TEXT PRIMARY KEY, last_indexed TEXT DEFAULT (datetime('now')))")
        conn.executemany("INSERT INTO note_graph_state (note_path) VALUES (?)", {(str(p.relative_to(self.v)),) for p in self.v.rglob("*.md")} | {(r["source_note"],) for r in Server.rows})
        conn.executemany("INSERT INTO entities (id, name, type, source_note) VALUES (?, ?, '메모', ?)", [(11 + i, r["entity"], r["source_note"]) for i, r in enumerate(Server.rows)])
        conn.commit()
        conn.close()
        km_index_record.write(Server.db, str(self.v), time.time(), "build")
        held = sqlite3.connect(Server.db)   # 서버는 색인을 열어 둔 채 듣는다
        held.execute("SELECT count(*) FROM entities").fetchall()
        self.addCleanup(held.close)

    def note(self, rel, text):
        p = self.v / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def graph_db(self):
        db = self.work / ".team-os" / "graphrag" / "index" / "vault_graph.db"
        db.parent.mkdir(parents=True)
        con = sqlite3.connect(str(db))
        con.execute("CREATE TABLE entities (id INTEGER PRIMARY KEY, name TEXT, name_ko TEXT, type TEXT, description TEXT, source_note TEXT, community_id INTEGER)")
        con.execute("CREATE TABLE relationships (source_id INTEGER, target_id INTEGER, type TEXT)")
        con.executemany("INSERT INTO entities VALUES (?,?,?,?,?,?,1)", [(1, "사과나무", "", "concept", "가지치기", OPEN), (2, "사과나무 미끼", "", "concept", "속글 요약", "90-정답/미끼-답.md"),
                                                                       (3, "임베딩", "", "concept", "", "10-노트/임베딩.md"), (4, "미끼 이웃", "", "concept", "속글", "Projects/Private/미끼방/미끼-개인.md")])
        con.executemany("INSERT INTO relationships VALUES (?,?,'related_to')", [(1, 3), (1, 2), (1, 4)])
        con.commit()
        con.close()

    def sh(self, script, shell="bash", **extra):
        r = subprocess.run([shell, "-c", script], cwd=self.work, env=dict(self.env, **extra), capture_output=True, text=True, timeout=180)
        return plain(r.stdout + r.stderr)

    def py(self, name, *args, **extra):
        r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / name), *args], cwd=self.work, env=dict(self.env, **extra), capture_output=True, text=True, timeout=180)
        return r.returncode, plain(r.stdout + r.stderr)

    def setup_blocks(self):
        got = [b for b in blocks("commands/knowledge-manager-setup.md") if any(w in b for w in ('TREE="$(', 'MOC_LIST="$(', "export VAULT_NAME DATE"))]
        self.assertEqual(len(got), 3)
        return self.sh("\n".join(got), VAULT_PATH=str(self.v), PLUGIN_ROOT=str(ROOT), KM_STRUCT_OVERWRITE="1")

    def leave_out(self):
        code, out = self.py("km_index.py", "exclude", "add", *LEFT_OUT, "--vault", str(self.v))
        self.assertEqual(code, 0, out)

    # ── ① 검색: 두 글의 블록을 차례로 — 앞 블록이 찍은 값을 다음 블록에 다시 넣는 것까지 글에 적힌 대로 ──
    def search(self, rel, shell):
        """→ [(블록, 나온 글)] — 허브를 고르는 낱말은 하나만: 여러 낱말을 나누는 법이 셸마다 달라 zsh 에서 대조가 안 설 수 있다"""
        seen = {"QUERY": "사과나무 가지치기", "KEYWORDS_TOP": "사과나무 가지치기", "QUERY_KEYWORDS": "MOC", "KEYWORD": "사과나무", "BOOST_Q": "사과나무 가지치기", "TARGETS": "사과나무",
                "TARGET_STATUS": "resolved", "VAULT_PATH": str(self.v), "OBSIDIAN_VAULT": self.v.name, "VAULT_MODE": "same", "KM_MODE": "DEEP", "TOP_K": "10", "SEARCH_ENDPOINT": self.url,
                "NOTE_PATH": OPEN, "LINK_TARGET_NAME": "사과나무", "KM_LOCAL_RANK_JSON": "on", "KM_BODY_FTS_SNIPPET": "on", "STRUCT_DIR": str(self.v / "000-START-HERE"), "ROUTE_AMBIGUOUS": "1"}
        out = []
        for body in blocks(rel):
            if body.startswith('QUERY="…"'):  # 값 줄 = 앞에서 본 값을 다시 적는 자리
                body = body.split("\n", 1)[1]
                seen["API"] = self.url
            body = body.replace("<상위 1건 source_note 경로 또는 no-hit>", "no-hit").replace("<Tier 1~4 히트 수 정수>", "1")
            if "gr_fetch()" in body:  # 서버가 준 답 — 답을 쓰는 모델이 보는 글
                body += "\nprintf '%s\\n' \"$TIER1_JSON\"\n"
            got = self.sh(body, shell, **seen)
            out.append((body, got))
            for key, value in re.findall(r"(?m)^(TIER1_TOP|TIER1_PATHS|LOCAL_RANK_B64|GRAPHRAG_STATE|SHOW_OTHER_VAULT)=(\S.*)$", got):
                seen[key] = value.split(" endpoint=")[0]
            first = seen.get("TIER1_PATHS", "").split("|")[0]
            if first:  # 원문은 서버가 준 첫 결과를 연다
                seen.update(SOURCE_NOTE=first, ENTITY=first.rsplit("/", 1)[-1][:-3])
        return out

    BOTH = {"서버 검색": "gr_fetch()", "대상 보강": "BOOST_Q", "로컬 검색": "km_cli_stage.py", "깊은 검색": "km_deep.py", "역링크": 'STEM="${NOTE_PATH##*/}"'}
    WAYS = {SEARCH[0]: dict(BOTH, **{"원문 읽기": "km_note_caller.sh", "지도 메뉴": "km_search_guard.py"}),
            SEARCH[1]: dict(BOTH, **{"지도": "MAP_ROWS=", "글자 검색": 'grep -rn "${QUERY}"', "부재 확인": 'grep -rln --include="*.md" -F "[[${KEYWORD}"'})}

    OPEN_SEEN = re.compile(r"사과나무\.md|임베딩\.md|계획\.md|과일-MOC|10-노트/")   # 안 뺀 폴더의 노트가 나온 표시

    def search_document(self, rel, shell):
        if shell not in SHELLS:
            self.skipTest(shell + " 이 없음")
        before = self.search(rel, shell)
        shown = [body for body, out in before if NAME in out or BODY in out]
        for way, mark in self.WAYS[rel].items():
            with self.subTest(way=way):
                self.assertTrue([b for b in blocks(rel) if mark in b], "글에서 길을 못 찾음")
                self.assertTrue([b for b in shown if mark in b], "대조 실패: 안 뺀 볼트인데 미끼가 안 보임")
        self.leave_out()
        after = self.search(rel, shell)
        self.assertEqual([b for b, _ in after], [b for b, _ in before])
        for (body, was), (_, out) in zip(before, after):
            with self.subTest(block=body.strip()[:80]):
                self.assertEqual([l for l in out.splitlines() if NAME in l or BODY in l], [])
                if self.OPEN_SEEN.search(was):  # 뺀 폴더만 빠졌다 — 그 블록이 통째로 비지 않았다
                    self.assertRegex(out, self.OPEN_SEEN)
        self.assertIn("/api/search", Server.asked)

    def test_search_claude_bash(self):
        self.search_document(SEARCH[0], "bash")

    def test_search_claude_zsh(self):
        self.search_document(SEARCH[0], "zsh")

    def test_search_codex_bash(self):
        self.search_document(SEARCH[1], "bash")

    def test_search_codex_zsh(self):
        self.search_document(SEARCH[1], "zsh")

    def text_search(self, rel, shell):
        """그 글의 글자 검색 블록들(볼트를 직접 훑는 블록) → 나온 글"""
        got = [b for b in blocks(rel) if re.search(r"(?m)^grep -r", b)]
        self.assertTrue(got, rel)
        return "\n".join(self.sh(b, shell, VAULT_PATH=str(self.v), QUERY="가지치기", KEYWORD="사과나무", STRUCT_DIR=str(self.v / "000-START-HERE")) for b in got)

    def test_text_search_blocks(self):
        docs = REFS + (".agent/skills/km-search/SKILL.md",)  # Codex 용 글에는 참조 글의 두 블록이 함께 들어 있다
        lines = lambda rels: sorted(line.strip() for rel in rels for line in text_of(rel).splitlines() if line.strip().startswith("grep -r"))
        with self.subTest("두 글의 줄이 같음"):
            self.assertEqual(lines(docs[-1:]), lines(REFS))
        for rel in docs:
            self.assertIn(NAME, self.text_search(rel, "bash"), "대조 실패: " + rel)
        self.leave_out()
        for rel in docs:
            for shell in SHELLS:
                out = self.text_search(rel, shell)
                self.assertNotIn(NAME, out, (rel, shell))
                self.assertRegex(out, r"10-노트/\S+\.md", (rel, shell))

    def test_note_body_scripts(self):
        """원문을 내는 두 대본 — 뺀 노트의 경로를 그대로 주거나 지도 · 노트의 링크를 따라가도 본문이 안 나온다"""
        def read(rel):
            return self.sh('bash "%s" same "$VAULT_PATH" "$REL" x http://127.0.0.1:9' % (SCRIPTS / "km_note_caller.sh"), VAULT_PATH=str(self.v), REL=rel)

        def follow(source, name):
            return self.py("km_wikilink_resolver.py", "--mode", "same", "--root", str(self.v), "--map-source", source, "--target-name", name)[1]
        private = "Projects/Private/미끼방/미끼-개인.md"
        self.note("10-노트/링크.md", "[[미끼-답]] · [[%s]] · [[사과나무]]\n" % private[:-3])
        asks = [(read, ("90-정답/미끼-답.md",)), (read, (private,)), (follow, ("10-노트/링크.md", "미끼-답")), (follow, ("10-노트/링크.md", "미끼-개인"))]
        for ask, args in asks:
            self.assertIn("속글 머리", ask(*args), "대조 실패: %s" % (args,))
        (self.v / "선반").symlink_to(self.v / "Projects" / "Private")
        code, out = self.py("km_index.py", "exclude", "add", "90-정답", "선반", "--vault", str(self.v))   # 링크를 빼면 그 링크가 가리키는 폴더도 빠진다
        self.assertEqual(code, 0, out)
        for ask, args in asks + [(read, ("projects/private/미끼방/미끼-개인.md",)), (read, ("선반/미끼방/미끼-개인.md",))]:
            out = ask(*args)
            self.assertNotIn(BODY, out, args)
            self.assertIn('"body_available": false', out, args)
        self.assertIn("가지치기 기본", read(OPEN))
        self.assertIn("가지치기 기본", follow("10-노트/링크.md", "사과나무"))
        (self.v / "km-config.json").write_text("{ 깨짐", encoding="utf-8")   # 어느 폴더를 빼야 하는지 모름 → 어느 노트의 본문도 안 낸다
        for args in ((OPEN,), ("90-정답/미끼-답.md",)):
            out = read(*args)
            self.assertEqual((BODY in out, "가지치기 기본" in out, "KM_EXCLUDE_WARN=" in out), (False, False, True), (args, out))

    # ── ② 저장 ──
    def save_lines(self):
        """저장 글에 적힌 찾기 줄(같은 줄은 하나로)과 서버에 묻는 줄 → 자리표시를 채운 명령"""
        out = {}
        for rel in SAVE:
            for line in text_of(rel).splitlines():
                m = re.search(r'python3 -I -B "<KM_DIR>/km_vault_find\.py" (\w+) .*?--from "<KM_SAVE>/\w+\.txt"(?: --limit \d+)?(?: --db "[^"]+")?', line)
                if m:
                    out[m.group(0)] = m.group(1)
                elif "/api/search" in line and "curl" in line:
                    out[line.strip()] = "server"
        fill = lambda s: s.replace("<KM_DIR>", str(SCRIPTS)).replace("<VAULT_PATH>", str(self.v)).replace("<target_root>", str(self.v)).replace("<KM_SAVE>", str(self.save))
        got = [(how, fill(cmd)) for cmd, how in out.items()]
        got.append(("folder", "python3 -I -B %s folder --vault %s --from %s" % tuple(shlex.quote(str(x)) for x in (SCRIPTS / "km_vault_find.py", self.v, self.save / "folder.txt"))))
        self.assertEqual({how for how, _ in got}, {"word", "title", "link", "source", "folder", "graph", "server"})
        return got

    def test_save_documents(self):
        lines, seen = self.save_lines(), {}
        for how, cmd in lines:
            seen[how] = seen.get(how, "") + self.sh(cmd)
        for how, out in seen.items():
            self.assertIn(NAME, out, "대조 실패: " + how)
        for how in ("word", "title", "source"):
            self.assertIn(BODY, seen[how], "대조 실패(본문): " + how)
        for how in ("graph", "server"):   # 색인의 설명 글은 폴더를 빼지 않아도 안 나온다(2.0.6)
            self.assertNotIn(BODY, seen[how], how)
        self.leave_out()
        for shell in SHELLS:
            for how, cmd in lines:
                with self.subTest(how, shell=shell, cmd=cmd[-80:]):
                    out = self.sh(cmd, shell)
                    self.assertNotIn(BODY, out)
                    if how in ("title", "source") or cmd.endswith("folder.txt") or "folder.txt'" in cmd[-13:]:  # 이름은 됨 · 본문은 안 됨
                        self.assertIn("90-정답/미끼-답.md", out)
                        for line in out.splitlines():
                            if NAME in line:
                                self.assertIn("이름과 자리만", line)
                    else:
                        self.assertNotIn(NAME, out)
                    if how in ("word", "link", "graph", "server"):
                        self.assertIn("10-노트/", out)

    # ── ③ 색인 ──
    def test_index_commands(self):
        self.leave_out()
        for args in (("status",), ("rebuild",), ("status",), ("exclude", "list"), ("exclude", "list", "--format", "json"), ("status", "--format", "json")):
            code, out = self.py("km_index.py", *args, "--vault", str(self.v))
            self.assertEqual((code, NAME in out, BODY in out), (0, False, False), (args, out))
        for args in (("status",), ("query", "--q", "사과나무 가지치기 속글", "--top-k", "50"), ("query", "--q", "사과나무 속글제목", "--format", "lines")):
            code, out = self.py("km_fts5_ws.py", *args, "--vault", str(self.v))
            self.assertEqual((code, NAME in out, BODY in out.replace("사과나무 가지치기 속글", "").replace("사과나무 속글제목", "")), (0, False, False), (args, out))

    # ── ④ 지도 ──
    def test_maps(self):
        docs = lambda: {p.name: p.read_text(encoding="utf-8") for p in sorted((self.v / "000-START-HERE").glob("*.md"))}
        moc, tag = str(self.v / "000-START-HERE" / "MOC-Map.md"), str(self.v / "000-START-HERE" / "TAG-Map.md")
        for name in ("MOC-Map.md", "VAULT-STRUCTURE.md"):
            self.assertIn(NAME, docs()[name], "대조 실패: " + name)
        self.assertIn(BODY, docs()["TAG-Map.md"], "대조 실패: 태그 지도")
        self.note("10-노트/섞인-MOC.md", "---\ntype: MOC\n---\n- [[사과나무]] — 기본\n- [[미끼-답]] — 속글 요약\n- [[90-정답/미끼방/미끼-깊은|깊은 것]] · [[임베딩]]\n")
        ask = {"메뉴": ("menu", "--map", moc, "--keywords", "사과나무 MOC"), "폴더 메뉴": ("menu", "--map", moc, "--folder", "90-정답"), "고르기": ("route", "--map", moc, "--keywords", "MOC"),
               "허브의 링크": ("outlinks", "--root", str(self.v), "--hub", "10-노트/섞인-MOC.md"), "뺀 허브의 링크": ("outlinks", "--root", str(self.v), "--hub", "90-정답/미끼지도-MOC.md")}
        for name, args in ask.items():
            self.assertIn(NAME, self.py("km_search_guard.py", *args)[1].replace("90-정답/미끼지도-MOC.md", ""), "대조 실패: " + name)
        self.leave_out()
        for name, args in ask.items():  # 지도는 아직 폴더를 빼기 전에 만든 것
            out = self.py("km_search_guard.py", *args)[1].replace("90-정답/미끼지도-MOC.md", "")  # 물은 경로를 되읽는 것은 뺀다
            self.assertEqual((NAME in out, BODY in out), (False, False), (name, out))
        self.assertIn("사과나무", self.py("km_search_guard.py", *ask["허브의 링크"])[1])
        for name in ("메뉴", "고르기"):
            self.assertIn("과일-MOC", self.py("km_search_guard.py", *ask[name])[1], name)
        self.setup_blocks()  # 다시 만든 지도에는 아예 없다
        self.assertEqual(self.py("km_tag_map.py", "build", "--vault-path", str(self.v), "--out", tag, "--flat-min", "1")[0], 0)
        for name, text in docs().items():
            self.assertEqual((NAME in text, BODY in text), (False, False), name)
        self.assertIn("과일-MOC", docs()["MOC-Map.md"])

    # ── ⑤ /km:tofugraph search ──
    def test_tofugraph_search(self):
        cmd = 'bash "%s" search 사과나무' % (SCRIPTS / "graphrag-ops" / "tofugraph.sh")
        cfg = {"KM_CONFIG": str(self.work / "km-config.json")}
        self.assertIn(NAME, self.sh(cmd, **cfg), "대조 실패")
        self.leave_out()
        out = self.sh(cmd, **cfg)
        self.assertEqual((NAME in out, BODY in out, OPEN in out), (False, False, True), out)

    # ── ⑥ 볼트를 훑는 줄 ──
    SCAN = re.compile(r"(?<![\w./-])(?:grep|egrep|fgrep|rg|ag|fd|find|ls|tree|cat|awk|sed|head|tail|xargs)\b")
    PLACE = re.compile(r"VAULT_PATH|VAULT_REAL|VAULT_DIR|STRUCT_DIR|SH_DIR|<볼트|<vault|<target_root>|\$V\b", re.I)
    KEPT = re.compile(r"km_keep|drop-excluded|km_shown")
    ON_PURPOSE = {  # (글, 그 줄에 든 글자): 까닭 — 여기 적힌 것 말고는 거름을 지나야 한다
        ("commands/interview.md", "-maxdepth 2 -type d"): "폴더 구조를 상담하는 명령 — 폴더 이름만 본다(노트 이름 · 본문 0)",
        ("agents/bulk-worker.md", "grep -rlF --include='*.md' -e \"source:"): "같은 원본으로 만든 노트가 있는지 — 이름과 자리만(두 번 만들지 않게)",
        ("commands/reform.md", "TARGET_COUNT="): "개수만",
        ("commands/reform.md", "LINK_COUNT="): "개수만",
        ("commands/search.md", 'if [ "$BL_SRC" = grep ]'): "같은 블록의 다음 줄들이 km_keep 으로 거른 뒤에 찍는다",
        (".agent/skills/km-search/SKILL.md", 'if [ "$BL_SRC" = grep ]'): "같은 블록의 다음 줄들이 km_keep 으로 거른 뒤에 찍는다",
        ("commands/search.md", "VL_HITS="): "개수만",
        ("commands/interview.md", 'grep -qF "$SECG" "$NEW"'): "방금 쓴 임시 파일 하나",
        ("commands/search-references/tier2-struct-prelude.txt", "STRUCT_HITS="): "개수만",
        ("commands/interview.md", "OBSIDIAN_JSON"): "Obsidian 의 볼트 목록 파일 — 볼트 안을 보지 않는다",
        ("commands/knowledge-manager-setup.md", 'find "$SH_DIR"'): "방금 만든 구조 문서 세 개",
    }

    def scans(self, text):
        """셸 블록(이름표가 없는 블록도)에서 볼트를 훑는데 거름을 안 지나는 줄 → [(줄 번호, 줄)] · 역슬래시로 이은 줄은 한 줄로 본다"""
        out, state, whole, at = [], None, "", 0       # state: None = 블록 밖 · True = 셸 블록 · False = 다른 블록(json · python …)
        for n, line in enumerate(text.splitlines(), 1):
            fence = re.match(r"[ \t>]*`{3,}[ \t]*(\w*)", line)
            if fence:
                state, whole = (fence.group(1).lower() in ("", "bash", "sh", "shell", "zsh")) if state is None else None, ""
                continue
            if not state:
                continue
            at, whole = at if whole else n, whole + re.sub(r"(?:^|\s)#.*$", "", line)
            if whole.endswith("\\"):
                whole = whole[:-1] + " "
                continue
            if self.SCAN.search(whole) and self.PLACE.search(whole) and not self.KEPT.search(whole):
                out.append((at, whole.strip()))
            whole = ""
        return out

    def test_guides_that_search_through_the_mcp(self):
        """Obsidian MCP 는 뺀 폴더를 모른다 — MCP 로 찾는 줄이 있는 글은 그 줄보다 앞에서 «그런 볼트면 대본으로만 찾는다»고 말한다"""
        rule = re.compile(r"(뺀 폴더.{0,60}(MCP|대본).{0,160}(찾지 않|치지 않|대본으로만)|Obsidian MCP.{0,60}치지 않고 이 대본으로만)")
        known = {"skills/km-archive-reorganization.md": "볼트를 정리하는 글 — 뺀 폴더도 함께 본다(README 의 한계)",
                 "skills/km-environment-detection.md": "어떤 도구가 깔려 있는지 보는 글 — 찾기는 km-workflow · km-link-strengthening 이 한다"}
        docs = [p for d in ("commands", "skills", "agents", ".agent") for p in sorted((ROOT / d).rglob("*")) if p.suffix in (".md", ".txt") and p.is_file()]
        found, spared = 0, set()
        for p in docs:
            rel, lines = p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8").splitlines()
            uses = [n for n, line in enumerate(lines) if "search_vault" in line and not rule.search(line)]
            if uses and rel in known:
                spared.add(rel)
            if not uses or rel in known:
                continue
            found += 1
            with self.subTest(rel):
                self.assertTrue([n for n, line in enumerate(lines) if rule.search(line) and n < uses[0]], "%d줄보다 앞에 뺀 폴더 줄이 없음" % (uses[0] + 1))
        self.assertGreater(found, 5)
        self.assertEqual(spared, set(known), "글에서 없어진 것은 여기서도 뺀다")

    def test_every_line_that_walks_the_vault(self):
        loud = "```bash\ngrep -rl 사과 \"${VAULT_PATH}\"\nrg 사과 -- \"$VAULT_PATH\"\nfind \"$VAULT_REAL\" -name '*.md' \\\n  | head -3\nls \"$STRUCT_DIR\"\n  cat \"<볼트>/a.md\"\n```\n"
        quiet = "```bash\ngrep -rl 사과 \"${VAULT_PATH}\" | km_keep\ngrep -c x \"$HOME/a\"\n# grep -r x \"$VAULT_PATH\"\n```\ngrep -r x \"$VAULT_PATH\"\n"
        self.assertEqual([n for n, _ in self.scans(loud)], [2, 3, 4, 6, 7])   # 이 찾기가 살아 있다
        self.assertEqual(self.scans(quiet), [])
        docs = [p for d in ("commands", "skills", "agents", ".agent") for p in sorted((ROOT / d).rglob("*")) if p.suffix in (".md", ".txt") and p.is_file()]
        self.assertGreater(len(docs), 30)
        new, used = [], set()
        for p in docs:
            rel = p.relative_to(ROOT).as_posix()
            for n, line in self.scans(p.read_text(encoding="utf-8")):
                why = [key for key in self.ON_PURPOSE if key[0] == rel and key[1] in line]
                used.update(why)
                if not why:
                    new.append("%s:%d %s" % (rel, n, line[:160]))
        self.assertEqual(new, [], "볼트를 훑는데 뺀 폴더를 거르지 않는 줄 — km_keep(또는 drop-excluded)을 지나게 하거나, 일부러 보는 자리면 ON_PURPOSE 에 까닭과 함께 적는다")
        self.assertEqual(set(self.ON_PURPOSE) - used, set(), "글에서 없어진 줄은 ON_PURPOSE 에서도 뺀다")


if __name__ == "__main__":
    unittest.main(verbosity=2)
