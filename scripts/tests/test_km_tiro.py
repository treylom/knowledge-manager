#!/usr/bin/env python3
"""test_km_tiro.py — /km:tiro 의 가져오기 도구(scripts/km_tiro.py)를 가짜 티로 서버로 시험한다.

실제 티로·실제 키·네트워크 없이 돈다. 127.0.0.1 에 지어낸 응답을 내는 작은 서버를 띄우고,
빈 임시 폴더를 집(KM_TIRO_HOME)·볼트로 써서 스크립트를 하위 프로세스로 부른다.
보는 칸: 세팅 · 키 꼴/권한/노출 0 · 가져오기(머리 속성·파일명) · 잠긴 전사 차단 · 녹음 중 대기 ·
요약 권한 없음 · 중복 건너뜀 · since 는 성공 때만 전진 · 백오프 · 다시 가져오기/고친 파일 보존 ·
가리기 켜고 끄기 · 골라 가져오기는 since 를 안 건드림 · 미리 보기 · 쪽 넘기기 · 429 재시도 · 주소 고정.
표준 라이브러리만.
"""
import http.server
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import urllib.parse

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(REPO, "scripts", "km_tiro.py")
FAKE_KEY = "fakeid.FAKE-SECRET-VALUE-0000"
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" — " + detail if detail else ""))
    if not ok:
        fails.append(name)


# ───────── 지어낸 티로 데이터 ─────────
def note(guid, title, start, end, updated, stype="live-voice", people=2):
    return {"guid": guid, "title": title, "createdAt": start, "updatedAt": updated, "sourceType": stype,
            "recordingStartAt": start, "recordingEndAt": end,
            "recordingDurationSeconds": 3600 if end else None, "webUrl": "https://tiro.ooo/n/" + guid,
            "participants": [{"name": "참석자%d" % i, "email": None} for i in range(people)]}


OLD = "2020-01-02T01:00:00Z"
OLD_END = "2020-01-02T02:00:00.123Z"


def fresh_fixture():
    return {
        "workspaces": [{"guid": "ws-one", "name": "지어낸 워크스페이스"}],
        "notes": {
            "note-aaaa1111": note("note-aaaa1111", "주간 회의: 출시 점검/정리", OLD, OLD_END, "2020-01-02T03:00:00Z"),
            "note-bbbb2222": note("note-bbbb2222", "잠긴 회의", OLD, OLD_END, "2020-01-02T03:00:00Z"),
            "note-cccc3333": note("note-cccc3333", "녹음 중 회의", OLD, None, "2020-01-02T03:00:00Z"),
            "note-dddd4444": note("note-dddd4444", "요약 없는 회의", OLD, OLD_END, "2020-01-02T03:00:00Z"),
            "note-eeee5555": note("note-eeee5555", "요약 권한 없는 회의", OLD, OLD_END, "2020-01-02T03:00:00Z"),
        },
        "list_order": ["note-aaaa1111", "note-bbbb2222", "note-cccc3333", "note-dddd4444", "note-eeee5555"],
        "paragraphs": {
            "note-aaaa1111": [
                {"uuid": "p1", "locked": False, "transcript": {"type": "text/plain", "content": "통째 전사"},
                 "diarizedSegments": [
                     {"content": "제 번호는 010-1234-5678 이고 메일은 someone@example.com 입니다.",
                      "speaker": {"label": "SPEAKER_7", "personName": "가상실명갑"}},
                     {"content": "회의는 2026-12-03 에 다시 합니다.", "speaker": {"label": "SPEAKER_3"}},
                     {"content": "네 알겠습니다.", "speaker": {"label": "SPEAKER_7", "personName": "가상실명갑"}}]}],
            "note-bbbb2222": [
                {"uuid": "p1", "locked": False, "transcript": {"type": "text/plain", "content": "앞부분 미리 보기"}},
                {"uuid": "p2", "locked": True, "transcript": {"type": "text/plain", "content": "xxxx xxxx xxxx"}}],
            "note-cccc3333": [],
            "note-dddd4444": [{"uuid": "p1", "locked": False, "transcript": {"type": "text/plain", "content": "요약 없는 전사"}}],
            "note-eeee5555": [{"uuid": "p1", "locked": False, "transcript": {"type": "text/plain", "content": "권한 없는 전사"}}],
        },
        "summaries": {
            "note-aaaa1111": [{"id": 1, "locale": "en_US", "createdAt": "2020-01-02T02:10:00Z", "content": "- english"},
                              {"id": 2, "locale": "ko_KR", "createdAt": "2020-01-02T02:05:00Z", "content": "- 한국어 요약 첫 줄"}],
            "note-dddd4444": [],
            "note-eeee5555": "403",
        },
        "fail_list": 0,       # >0 이면 노트 목록이 500
        "rate_limit_once": False,
        "page_size": 2,       # 쪽 넘기기 시험(한 쪽 2건)
    }


FIX = fresh_fixture()
LOG = []


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, headers=None):
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        LOG.append({"path": u.path, "q": q, "auth": self.headers.get("Authorization", "")})
        if self.headers.get("Authorization") != "Bearer " + FAKE_KEY:
            return self.send(401, {"error": {"code": 401000, "errorType": "UNAUTHORIZED", "message": "bad key"}})
        if u.path == "/leak":
            return self.send(200, {"workspaces": []})
        if FIX.get("redirect"):
            self.send_response(302)
            self.send_header("Location", "http://localhost:%d/leak" % self.server.server_address[1])
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if FIX["rate_limit_once"]:
            FIX["rate_limit_once"] = False
            return self.send(429, {"error": {"code": 429000}}, {"Retry-After": "1"})
        p = u.path
        if p == "/v1/external/workspaces":
            return self.send(200, {"workspaces": FIX["workspaces"]})
        m = re.match(r"^/v1/external/workspaces/([^/]+)/notes$", p)
        if m:
            if FIX["fail_list"] > 0:
                FIX["fail_list"] -= 1
                return self.send(500, {"error": {"code": 500000}})
            order = FIX["list_order"]
            start = int(q.get("cursor", "0"))
            size = FIX["page_size"]
            page = [FIX["notes"][g] for g in order[start:start + size]]
            nxt = str(start + size) if start + size < len(order) else None
            return self.send(200, {"content": page, "nextCursor": nxt})
        m = re.match(r"^/v1/external/notes/([^/]+)$", p)
        if m:
            n = FIX["notes"].get(m.group(1))
            return self.send(200, n) if n else self.send(404, {"error": {"code": 404000}})
        m = re.match(r"^/v1/external/notes/([^/]+)/paragraphs$", p)
        if m and m.group(1) in FIX.get("para_403", ()):
            return self.send(403, {"error": {"code": 403000, "errorType": "insufficient_scope"}})
        if m:
            return self.send(200, {"content": FIX["paragraphs"].get(m.group(1), []), "nextCursor": None})
        m = re.match(r"^/v1/external/notes/([^/]+)/summaries$", p)
        if m:
            s = FIX["summaries"].get(m.group(1), [])
            if s == "403":
                return self.send(403, {"error": {"code": 403000, "errorType": "insufficient_scope"}})
            return self.send(200, {"content": [{k: v for k, v in i.items() if k != "content"} for i in s]})
        m = re.match(r"^/v1/external/notes/([^/]+)/summaries/(\d+)$", p)
        if m:
            for i in FIX["summaries"].get(m.group(1), []):
                if str(i["id"]) == m.group(2):
                    return self.send(200, {"id": i["id"], "content": {"type": "text/markdown", "content": i["content"]}})
            return self.send(404, {"error": {"code": 404000}})
        return self.send(404, {"error": {"code": 404000}})


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:%d" % srv.server_address[1]

TMP = tempfile.mkdtemp(prefix="km-tiro-test-")
HOME = os.path.join(TMP, "km-home")
VAULT = os.path.join(TMP, "vault")
os.makedirs(VAULT)
OUT = os.path.join(VAULT, "Meetings", "Tiro")


def run(*args, env_extra=None, key=FAKE_KEY, stdin=None):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": TMP, "KM_TIRO_HOME": HOME,
           "KM_TIRO_BASE_URL": URL, "LANG": "C.UTF-8", "PYTHONIOENCODING": "utf-8"}
    if os.name == "nt":
        env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
    if key is not None:
        env["TIRO_API_KEY"] = key
    env.update(env_extra or {})
    p = subprocess.run([sys.executable, "-I", "-B", SCRIPT] + list(args), env=env, input=stdin,
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    out = p.stdout + p.stderr
    if "FAKE-SECRET-VALUE" in out:
        fails.append("key-leak:" + " ".join(args))
        print("FAIL key-leak in output of " + " ".join(args))
    return p.returncode, out


def files():
    return sorted(os.listdir(OUT)) if os.path.isdir(OUT) else []


def state():
    with open(os.path.join(HOME, "state.json"), encoding="utf-8") as f:
        return json.load(f)


try:
    # ── 단위: 시각 읽기 · 가리기 미끼 쌍 ──
    spec = importlib.util.spec_from_file_location("km_tiro", SCRIPT)
    km = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(km)
    t = km.parse_time("2026-12-03T01:02:03.123456789Z")
    check("parse-z-nanos", t is not None and t.utcoffset().total_seconds() == 0 and t.microsecond == 123456)
    check("parse-offset", km.parse_time("2026-12-03T10:00:00+09:00").utcoffset().total_seconds() == 9 * 3600)
    check("parse-bad", km.parse_time("not a date") is None and km.parse_time(None) is None)
    ALL = km.REDACT_RULES_ALL
    pos = {"phone": "연락 010-1234-5678 주세요", "email": "메일 a.b@example.co.kr", "card": "카드 1234-5678-9012-3456",
           "rrn": "주민 900101-1234567", "key": "키 sk-abcdefghijklmnop", "account": "계좌번호 110-123-456789",
           "password": "비밀번호는 hunter22 입니다", "longnum": "번호 123-4567-89012"}
    for name, s in pos.items():
        out, c = km.redact(s, ALL)
        check("redact-positive-" + name, c.get(name, 0) >= 1 and "[가림:" in out, out)
    for label, s, name in (("foreign-rrn", "외국인 900101-5234567", "rrn"), ("amex", "카드 3782 822463 10005", "card"),
                           ("bearer", "Authorization: Bearer abcdefghijklmnop1234", "key"),
                           ("jwt", "토큰 eyJhbGciOiJI.eyJzdWIiOiIx.SflKxwRJSMeK", "key")):
        out, c = km.redact(s, ALL)
        check("redact-positive-" + label, c.get(name, 0) >= 1, out)
    neg = ["회의는 2026-12-03 10:00 에", "버전 1.8.19", "참석 12명", "암호화 방식 논의"]
    for s in neg:
        out, c = km.redact(s, ALL)
        check("redact-negative " + s, out == s and not c, out)
    out, c = km.redact("연락 010-1234-5678 메일 a@b.com", ["email"])
    check("redact-only-selected", "010-1234-5678" in out and "[가림:메일]" in out)

    # ── 세팅 전 ──
    rc, out = run("status")
    check("status-before-setup-exit2", rc == 2, out.strip()[:80])
    rc, out = run("sync")
    check("sync-before-setup-exit2", rc == 2)

    # ── 세팅 ──
    rc, out = run("setup", "--vault", VAULT, "--folder", "Meetings/Tiro")
    check("setup-ok", rc == 0, out.strip().splitlines()[0] if out.strip() else "")
    check("setup-folder-made", os.path.isdir(OUT))
    check("setup-bin-copy", os.path.isfile(os.path.join(HOME, "bin", "km_tiro.py")))
    cfg = json.load(open(os.path.join(HOME, "config.json"), encoding="utf-8"))
    check("setup-config-no-key", "FAKE" not in json.dumps(cfg) and cfg["key_source"] == "env" and cfg["redact"] is True)
    rc, out = run("setup", "--vault", VAULT, "--folder", "../outside")
    check("setup-rejects-escape-folder", rc == 2)
    rc, out = run("setup", "--vault", VAULT, "--redact-rules", "phone,nope")
    check("setup-rejects-unknown-rule", rc == 2)

    # ── 키 ──
    rc, out = run("check")
    check("check-ok", rc == 0 and "1 개" in out, out.strip())
    check("bearer-header-sent", LOG and LOG[-1]["auth"] == "Bearer " + FAKE_KEY)
    rc, out = run("check", key="no-dot-key")
    check("key-format-exit2", rc == 2)
    rc, out = run("check", key="other.key")
    check("key-401-exit3", rc == 3)
    rc, out = run("check", key=None)
    check("key-missing-exit2", rc == 2)
    rc, out = run("check", env_extra={"KM_TIRO_BASE_URL": "https://evil.example"})
    check("base-url-locked-exit2", rc == 2)

    # ── 첫 sync ──
    n_before = len(LOG)
    rc, out = run("sync")
    first_list = [x for x in LOG[n_before:] if x["path"].endswith("/notes")]
    check("sync1-exit1-because-locked", rc == 1, out.strip().splitlines()[0])
    check("sync1-paged-3-pages", len(first_list) == 3, str(len(first_list)))
    check("sync1-default-7d-window", first_list and "createdAtFrom" in first_list[0]["q"])
    names = files()
    check("sync1-3-files", len(names) == 3, ", ".join(names))
    a_files = [n for n in names if n.endswith("aaaa1111.md")]
    check("filename-guid8-slug", len(a_files) == 1 and re.match(r"^\d{4}-\d{2}-\d{2}-주간-회의-출시-점검-정리-aaaa1111\.md$", a_files[0]), str(a_files))
    check("locked-not-saved", not any("bbbb2222" in n for n in names))
    check("recording-not-saved", not any("cccc3333" in n for n in names))
    body = open(os.path.join(OUT, a_files[0]), encoding="utf-8").read() if a_files else ""
    for key_ in ("source: tiro", 'tiro_guid: "note-aaaa1111"', "recording_start:", "duration_min: 60",
                 "participants_count: 2", "tiro_url:", "tiro_updated_at:", "imported_at:", "summary: included",
                 "transcript: included", "redacted: true"):
        check("frontmatter " + key_, key_ in body)
    check("summary-ko-picked", "한국어 요약 첫 줄" in body and "english" not in body)
    check("diarized-used", "**화자 1**:" in body and "**화자 2**:" in body and "통째 전사" not in body)
    check("speaker-name-hidden-count-mode", "가상실명갑" not in body and "SPEAKER_" not in body)
    check("speaker-order-stable", body.count("**화자 1**:") == 2 and body.count("**화자 2**:") == 1)
    check("redact-phone-email-in-file", "[가림:전화]" in body and "[가림:메일]" in body and "010-1234-5678" not in body and "someone@example.com" not in body)
    check("date-kept", "2026-12-03" in body)
    check("participant-names-not-in-file", "참석자0" not in body)
    d_body = open(os.path.join(OUT, [n for n in names if "dddd4444" in n][0]), encoding="utf-8").read()
    check("summary-missing-old-note-saved", "summary: missing" in d_body)
    e_body = open(os.path.join(OUT, [n for n in names if "eeee5555" in n][0]), encoding="utf-8").read()
    check("summary-403-saved-without", "summary: no-permission" in e_body and "권한 없는 전사" in e_body)
    st = state()
    check("since-set", bool(st.get("since")))
    check("pending-recording", "note-cccc3333" in (st.get("pending") or {}))
    since1 = st["since"]

    # ── 두 번째 sync: 중복 건너뜀 · 되짚기 창 ──
    n_before = len(LOG)
    rc, out = run("sync")
    lst = [x for x in LOG[n_before:] if x["path"].endswith("/notes")]
    check("sync2-no-new-files", len(files()) == 3)
    check("sync2-skipped-reported", "이미 있음 3" in out, out.strip().splitlines()[0])
    want = km.iso(km.parse_time(since1) - km.dt.timedelta(hours=24))
    check("sync2-lookback-24h", lst and lst[0]["q"].get("createdAtFrom") == want, lst[0]["q"].get("createdAtFrom") if lst else "-")

    # ── 녹음 끝남 + 목록에서 빠져도 대기 노트를 직접 다시 봄 ──
    FIX["notes"]["note-cccc3333"]["recordingEndAt"] = OLD_END
    FIX["paragraphs"]["note-cccc3333"] = [{"uuid": "p1", "locked": False, "transcript": {"type": "text/plain", "content": "끝난 녹음"}}]
    FIX["list_order"] = ["note-aaaa1111"]
    rc, out = run("sync")
    check("pending-rechecked-saved", any("cccc3333" in n for n in files()), out.strip().splitlines()[0])
    check("pending-cleared", "note-cccc3333" not in (state().get("pending") or {}))

    # ── 다시 가져오기(updatedAt 바뀜) · 고친 파일 보존 ──
    FIX["notes"]["note-aaaa1111"]["updatedAt"] = "2020-01-03T00:00:00Z"
    FIX["summaries"]["note-aaaa1111"][1]["content"] = "- 고쳐진 요약"
    rc, out = run("sync")
    body = open(os.path.join(OUT, a_files[0]), encoding="utf-8").read()
    check("reimport-overwrites-untouched", "고쳐진 요약" in body and "다시 저장 1" in out, out.strip().splitlines()[0])
    with open(os.path.join(OUT, a_files[0]), "a", encoding="utf-8") as f:
        f.write("\n내가 덧붙인 메모\n")
    FIX["notes"]["note-aaaa1111"]["updatedAt"] = "2020-01-04T00:00:00Z"
    rc, out = run("sync")
    body = open(os.path.join(OUT, a_files[0]), encoding="utf-8").read()
    check("user-edit-preserved", "내가 덧붙인 메모" in body and "손댄 파일 보존 1" in out, out.strip().splitlines()[0])

    # ── 실패 때 since 그대로 · 백오프 ──
    st = state()
    st["since"] = "2020-06-01T00:00:00Z"      # 같은 초 안에 돌아 우연히 같아지지 않게 옛 값으로 박아 둠
    with open(os.path.join(HOME, "state.json"), "w", encoding="utf-8") as f:
        json.dump(st, f)
    since_before = st["since"]
    FIX["fail_list"] = 1
    rc, out = run("sync")
    st = state()
    check("server-500-exit4", rc == 4)
    check("since-unchanged-on-fail", st["since"] == since_before)
    check("fail-count-1", st.get("fail_count") == 1 and st.get("next_retry_at"))
    n_before = len(LOG)
    rc, out = run("sync", "--scheduled")
    check("scheduled-respects-backoff", rc == 0 and len(LOG) == n_before, out.strip())
    rc, out = run("sync")
    check("manual-ignores-backoff-and-resets", rc in (0, 1) and state().get("fail_count") == 0)

    # ── 429 한 번 → 기다렸다 재시도 ──
    FIX["rate_limit_once"] = True
    rc, out = run("check")
    check("rate-limit-retry", rc == 0, out.strip())

    # ── 다른 주소로 넘김(3xx) → 따라가지 않음(키가 넘겨진 곳으로 안 감) ──
    FIX["redirect"] = True
    rc, out = run("check")
    FIX["redirect"] = False
    check("redirect-not-followed", rc == 4 and not any(x["path"] == "/leak" for x in LOG), out.strip())

    # ── 골라 가져오기: since 안 건드림 · 미리 보기 · 가리기 끄기 ──
    FIX["notes"]["note-ffff6666"] = note("note-ffff6666", "고른 회의", OLD, OLD_END, "2020-01-02T03:00:00Z")
    FIX["paragraphs"]["note-ffff6666"] = [{"uuid": "p1", "locked": False, "transcript": {"type": "text/plain", "content": "연락은 other@example.com"},
                                           "diarizedSegments": [{"content": "연락은 other@example.com", "speaker": {"label": "SPEAKER_1", "personName": "가상실명을"}}]}]
    FIX["summaries"]["note-ffff6666"] = [{"id": 9, "locale": "ko_KR", "createdAt": OLD, "content": "- 고른 요약"}]
    since_before = state()["since"]
    rc, out = run("pull", "--note", "note-ffff6666", "--dry-run")
    check("dry-run-writes-nothing", not any("ffff6666" in n for n in files()) and "미리 보기" in out)
    rc, out = run("setup", "--redact", "off", "--participants", "names")
    rc, out = run("pull", "--note", "note-ffff6666")
    f_files = [n for n in files() if "ffff6666" in n]
    fb = open(os.path.join(OUT, f_files[0]), encoding="utf-8").read() if f_files else ""
    check("pull-note-saved", len(f_files) == 1)
    check("redact-off-raw-kept", "other@example.com" in fb and "redacted: false" in fb)
    check("participants-names-mode", '"참석자0"' in fb)
    check("speaker-name-shown-names-mode", "**가상실명을**:" in fb)
    check("pull-keeps-since", state()["since"] == since_before)
    rc, out = run("pull")
    check("pull-needs-range-exit2", rc == 2)
    rc, out = run("pull", "--from", "2020-01-01", "--to", "2020-01-31", "--dry-run")
    check("pull-range-ok", rc in (0, 1))
    rc, out = run("list", "--days", "3")
    check("list-numbered", rc == 0 and out.lstrip().startswith("1. "), out.strip().splitlines()[0] if out.strip() else "")

    # ── 워크스페이스 여럿 ──
    FIX["workspaces"].append({"guid": "ws-two", "name": "둘째"})
    rc, out = run("sync")
    check("multi-ws-auto-exit2", rc == 2)
    rc, out = run("setup", "--workspace", "all")
    rc, out = run("sync")
    check("multi-ws-all-ok", rc in (0, 1))
    FIX["workspaces"].pop()

    # ── 독립 검증이 짚은 빈 칸: 중간 멈춤 · 파일 이름 가리기 · CR 줄바꿈 · 옮긴 파일 · 날짜 오류 · --to 단독 ──
    rc, out = run("setup", "--redact", "on", "--redact-rules", ",".join(ALL), "--participants", "count")
    for g, t in (("note-gggg7777", "중간 멈춤 첫째"), ("note-hhhh8888", "중간 멈춤 둘째"),
                 ("note-iiii9999", "연락 010-1234-5678 회의"), ("note-jjjj0000", "줄바꿈 회의")):
        FIX["notes"][g] = note(g, t, OLD, OLD_END, "2020-01-02T03:00:00Z")
        FIX["paragraphs"][g] = [{"uuid": "p1", "locked": False, "transcript": {"type": "text/plain", "content": "전사 " + g}}]
        FIX["summaries"][g] = [{"id": 30, "locale": "ko_KR", "createdAt": OLD, "content": "- 요약"}]
    FIX["summaries"]["note-jjjj0000"][0]["content"] = "- a\r\n- b\r\n"
    FIX["para_403"] = {"note-hhhh8888"}
    rc, out = run("pull", "--note", "note-gggg7777", "--note", "note-hhhh8888")
    check("mid-failure-exit3", rc == 3, out.strip()[:80])
    FIX["para_403"] = set()
    FIX["notes"]["note-gggg7777"]["updatedAt"] = "2020-01-05T00:00:00Z"
    rc, out = run("pull", "--note", "note-gggg7777")
    check("mid-failure-ledger-kept", "다시 저장 1" in out and "손댄 파일 보존 0" in out, out.strip().splitlines()[0])
    rc, out = run("pull", "--note", "note-iiii9999")
    i_files = [n for n in files() if "iiii9999" in n]
    check("filename-redacted", len(i_files) == 1 and "010-1234-5678" not in i_files[0] and "가림" in i_files[0], str(i_files))
    rc, out = run("pull", "--note", "note-jjjj0000")
    FIX["notes"]["note-jjjj0000"]["updatedAt"] = "2020-01-05T00:00:00Z"
    rc, out = run("pull", "--note", "note-jjjj0000")
    check("crlf-reimport-not-conflict", "다시 저장 1" in out, out.strip().splitlines()[0])
    j_file = [n for n in files() if "jjjj0000" in n][0]
    os.makedirs(os.path.join(VAULT, "Archive"), exist_ok=True)
    shutil.move(os.path.join(OUT, j_file), os.path.join(VAULT, "Archive", j_file))
    FIX["notes"]["note-jjjj0000"]["updatedAt"] = "2020-01-06T00:00:00Z"
    rc, out = run("pull", "--note", "note-jjjj0000")
    check("moved-file-not-recreated", not any("jjjj0000" in n for n in files()) and "옮기거나 지운" in out, out.strip().splitlines()[0])
    rc, out = run("pull", "--note", "note-jjjj0000")
    check("moved-file-reported-once", "이미 있음 1" in out, out.strip().splitlines()[0])
    rc, out = run("pull", "--from", "2026-13-45")
    check("bad-date-exit2", rc == 2, out.strip()[:80])
    rc, out = run("pull", "--days", "3", "--to", "2026-01-01")
    check("to-without-from-exit2", rc == 2, out.strip()[:80])

    # ── 키 파일 길 ──
    rc, out = run("set-key", stdin=FAKE_KEY + "\n", key=None)
    kp = os.path.join(HOME, "tiro.key")
    check("set-key-saved", rc == 0 and os.path.isfile(kp))
    if os.name != "nt":
        check("set-key-mode-600", stat.S_IMODE(os.stat(kp).st_mode) == 0o600, oct(stat.S_IMODE(os.stat(kp).st_mode)))
    rc, out = run("check", key=None)
    check("file-key-works-without-env", rc == 0)
    rc, out = run("status", key=None)
    check("status-shows-file-key", "있음" in out and "FAKE" not in out)
    rc, out = run("set-key", stdin="nodot\n", key=None)
    check("set-key-rejects-bad", rc == 2)
    logtxt = open(os.path.join(HOME, "logs", "km-tiro.log"), encoding="utf-8").read()
    check("log-has-no-key", "FAKE-SECRET" not in logtxt and len(logtxt) > 0)

    # ── 세팅 전 읽기 명령은 아무것도 만들지 않음 ──
    NONE_HOME = os.path.join(TMP, "never-made")
    for args in (["status"], ["check"], ["sync"], ["list"], ["pull", "--days", "1"]):
        rc, out = run(*args, env_extra={"KM_TIRO_HOME": NONE_HOME})
        check("no-config-exit2 " + args[0], rc == 2, out.strip()[:60])
    check("no-config-creates-nothing", not os.path.exists(NONE_HOME))

    # ── 시간마다 자동: 순수 함수(설치 0) ──
    from pathlib import Path as _P
    check("cron-schedule", km.cron_schedule(5) == "*/5 * * * *" and km.cron_schedule(60) == "0 */1 * * *"
          and km.cron_schedule(180) == "0 */3 * * *" and km.cron_schedule(1440) == "0 0 * * *")
    for bad in (45, 300, 7):
        try:
            km.cron_schedule(bad)
            check("cron-schedule-rejects %d" % bad, False)
        except km.ConfigError:
            check("cron-schedule-rejects %d" % bad, True)
    H1, H2 = _P("/opt/h1"), _P("/opt/h2")
    m1 = km.cron_mark("t1", H1)
    cur = "0 1 * * * echo other\n*/5 * * * * old " + m1 + "\n"
    new = km.cron_edit(cur, "t1", H1, "*/30 * * * * new " + m1)
    check("cron-edit-replace-keeps-others", "echo other" in new and ("new " + m1) in new and "old" not in new)
    check("cron-edit-remove", km.cron_edit(new, "t1", H1, None) == "0 1 * * * echo other\n")
    check("cron-edit-other-label-untouched", ("old " + m1) in km.cron_edit(cur, "t2", H1, None))
    # 보안 판정 3: 다른 설치 자리의 같은 이름 줄 · 해시 없는 옛 꼴 줄은 손대지 않음
    check("cron-mark-per-home", km.cron_mark("t1", H1) != km.cron_mark("t1", H2) and km.cron_mark("t1", H1).startswith("# km-tiro:t1:"))
    check("cron-edit-other-home-untouched", ("old " + m1) in km.cron_edit(cur, "t1", H2, None) and not km.cron_has(cur, "t1", H2))
    oldform = "*/5 * * * * /x/km_tiro.py sync # km-tiro:t1\n"
    check("cron-old-form-not-ours", not km.cron_has(oldform, "t1", H1) and km.cron_edit(oldform, "t1", H1, None) == oldform)
    sp = _P(TMP) / "with space" / ".km-tiro"
    check("cron-line-quotes", ("'%s'" % sp) in km.cron_line("t1", "/usr/bin/python3", sp, 30))
    import plistlib as _pl
    pl = _pl.loads(km.launchd_plist("com.km-tiro.t", "/usr/bin/python3", sp, 30))
    check("launchd-plist", pl["Label"] == "com.km-tiro.t" and pl["StartInterval"] == 1800 and pl["RunAtLoad"] is True
          and pl["EnvironmentVariables"]["KM_TIRO_HOME"] == str(sp) and pl["ProgramArguments"][-2:] == ["sync", "--scheduled"])
    svc, tmr = km.systemd_units("km-tiro-t", "/usr/bin/python3", sp, 30)
    check("systemd-units", "OnUnitActiveSec=30min" in tmr and ('"%s"' % (sp / "bin" / "km_tiro.py")) in svc and "Type=oneshot" in svc)
    dh = _P.home() / ".km-tiro"
    a30 = km.schtasks_create_args("km-tiro-t", "pythonw.exe", dh, 30)
    a1440 = km.schtasks_create_args("km-tiro-t", "pythonw.exe", dh, 1440)
    check("schtasks-args", a30[a30.index("/SC") + 1] == "MINUTE" and a30[a30.index("/MO") + 1] == "30"
          and a1440[a1440.index("/SC") + 1] == "DAILY" and "sync --scheduled" in a30[-1])
    try:
        km.schtasks_create_args("km-tiro-t", "py", sp, 30)
        check("schtasks-rejects-custom-home", False)
    except km.ConfigError:
        check("schtasks-rejects-custom-home", True)
    svc2, _ = km.systemd_units("km-tiro-t", "/usr/bin/python3", _P("/opt/a%u b/$HOME/.km-tiro"), 30)
    check("systemd-escapes-percent-dollar", "a%%u b/$$HOME" in svc2.split("ExecStart=")[1] and "KM_TIRO_HOME=/opt/a%%u b/$HOME" in svc2)
    check("cron-edit-keeps-formfeed-line", km.cron_edit("0 1 * * * echo a\x0cb\n", "t1", H1, None) == "0 1 * * * echo a\x0cb\n")
    check("cron-has-exact-label", not km.cron_has("*/5 * * * * x %s\n" % km.cron_mark("km-tiro-sync2", H1), "km-tiro-sync", H1)
          and km.cron_has("*/5 * * * * x %s\n" % km.cron_mark("km-tiro-sync", H1), "km-tiro-sync", H1))
    # 보안 판정 1-①: 윈도 덮어쓰기(/F)는 우리 작업이라고 확인했을 때만
    check("schtasks-no-force-by-default", "/F" not in a30 and "/F" in km.schtasks_create_args("km-tiro-t", "pythonw.exe", dh, 30, replace=True))
    for plat, bad in (("mac", "com.apple.evil"), ("linux-systemd", "foo-sync"), ("windows", "Microsoft-x"), ("linux-cron", "km-tiro-")):
        try:
            km.auto_label(plat, bad)
            check("label-prefix-only %s %s" % (plat, bad), False)
        except km.ConfigError:
            check("label-prefix-only %s %s" % (plat, bad), True)
    check("label-ours-ok", km.auto_label("linux-cron", "km-tiro-x1") == "km-tiro-x1" and km.auto_label("mac") == "com.km-tiro.sync")
    try:
        km.systemd_units("km-tiro-t", "/usr/bin/python3", _P("/opt/a\nb"), 30)
        check("systemd-rejects-newline", False)
    except km.ConfigError:
        check("systemd-rejects-newline", True)
    import time as _t
    _t0 = _t.time()
    km.redact("a" * 16000 + " " + "b." * 8000, ["email"])
    _dt = _t.time() - _t0
    check("email-regex-fast-16k", _dt < 0.5, "%.4fs" % _dt)
    check("email-still-masked", km.redact("메일 a.b-c+d@sub.example.co.kr 끝", ["email"])[0] == "메일 [가림:메일] 끝")
    _paths = []
    _c = km.Client("a.b")

    def _fake_get(path, params=None):
        _paths.append(path)
        if path.endswith("/summaries"):
            return {"content": [{"id": "x/../y", "locale": "ko_KR", "createdAt": "1"}]}
        return {"content": "ok"}
    _c.get = _fake_get
    _c.summary("g1", "ko_KR")
    check("summary-id-quoted", _paths[-1].endswith("/summaries/x%2F..%2Fy"), _paths[-1])
    try:
        km.auto_label("mac", "bad label!")
        check("label-validated", False)
    except km.ConfigError:
        check("label-validated", True)

    # ── 시간마다 자동: 가짜 예약 명령으로 켜기·상태·끄기(진짜 컴퓨터 예약 0) ──
    if os.name != "nt":
        FB = os.path.join(TMP, "fakebin")
        FD = os.path.join(TMP, "fakestate")
        os.makedirs(FB)
        os.makedirs(FD)
        stubs = {
            "launchctl": 'case "$1" in\n bootstrap) [ -f "$KM_FAKE_DIR/boot-fail" ] && { echo "Bootstrap failed: 5" >&2; exit 5; }; cp "$3" "$KM_FAKE_DIR/mac-$(basename "$3" .plist)";;\n'
                         ' load) [ -f "$KM_FAKE_DIR/boot-fail" ] && exit 5; cp "$3" "$KM_FAKE_DIR/mac-$(basename "$3" .plist)";;\n'
                         ' bootout) rm -f "$KM_FAKE_DIR/mac-${2##*/}";;\n'
                         ' list) [ -f "$KM_FAKE_DIR/mac-$2" ] && { echo \'{ "LastExitStatus" = 0; }\'; cat "$KM_FAKE_DIR/mac-$2"; exit 0; }; exit 113;;\n'
                         'esac\n',
            "crontab": '[ "$1" = "-l" ] && [ -f "$KM_FAKE_DIR/cron-fail" ] && { echo "crontab: Permission denied" >&2; exit 2; }\n'
                       'if [ "$1" = "-l" ] && [ -f "$KM_FAKE_DIR/cron-race" ]; then rm -f "$KM_FAKE_DIR/cron-race"; cat "$KM_FAKE_DIR/cron"; echo "0 2 * * * added-by-other" >> "$KM_FAKE_DIR/cron"; exit 0; fi\n'
                       'if [ "$1" = "-l" ]; then [ -f "$KM_FAKE_DIR/cron" ] && { cat "$KM_FAKE_DIR/cron"; exit 0; }; echo "no crontab" >&2; exit 1; fi\n'
                       'if [ "$1" = "-" ]; then cat > "$KM_FAKE_DIR/cron"; fi\n',
            "systemctl": 'u="$3"; case "$2" in\n is-active) [ -f "$KM_FAKE_DIR/sd-$u" ] && { echo active; exit 0; }; echo inactive; exit 3;;\n'
                         ' enable) touch "$KM_FAKE_DIR/sd-$4";;\n disable) rm -f "$KM_FAKE_DIR/sd-$4";;\n'
                         ' show) [ -f "$KM_FAKE_DIR/sd-frag-$6" ] && cat "$KM_FAKE_DIR/sd-frag-$6"; exit 0;;\nesac\n',
        }
        for name, body in stubs.items():
            pth = os.path.join(FB, name)
            with open(pth, "w") as f:
                f.write('#!/bin/sh\necho "%s $*" >> "$KM_FAKE_DIR/calls"\n%s' % (name, body))
            os.chmod(pth, 0o755)
        with open(os.path.join(FD, "cron"), "w") as f:
            f.write("0 1 * * * echo other\n")
        FENV = {"PATH": FB + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin"), "KM_FAKE_DIR": FD}

        def calls():
            p = os.path.join(FD, "calls")
            return open(p).read() if os.path.exists(p) else ""

        rc, out = run("setup", "--key-source", "env", env_extra=FENV)
        rc, out = run("auto", "on", "--platform", "linux-cron", env_extra=FENV)
        check("auto-on-env-key-refused", rc == 2 and "키 파일" in out and not os.path.exists(os.path.join(HOME, "auto.json"))
              and "crontab -" not in calls(), out.strip()[:80])
        rc, out = run("setup", "--key-source", "file", env_extra=FENV)
        rc, out = run("auto", "on", "--every", "3", "--platform", "linux-cron", env_extra=FENV)
        check("auto-on-every-too-short", rc == 2 and "crontab -" not in calls())

        plist = os.path.join(TMP, "Library", "LaunchAgents", "com.km-tiro.sync.plist")
        rc, out = run("auto", "on", "--platform", "mac", "--every", "30", env_extra=FENV, key=None)
        check("auto-on-mac", rc == 0 and os.path.isfile(plist) and "bootstrap" in calls()
              and _pl.load(open(plist, "rb"))["StartInterval"] == 1800, out.strip()[:120])
        rc, out = run("auto", "status", env_extra=FENV, key=None)
        check("auto-status-mac-on", "켜짐" in out and "30분" in out, out.strip()[:120])
        rc, out = run("auto", "off", env_extra=FENV, key=None)
        check("auto-off-mac", rc == 0 and not os.path.exists(plist) and not os.path.exists(os.path.join(HOME, "auto.json")), out.strip()[:120])
        rc, out = run("auto", "status", "--platform", "mac", env_extra=FENV, key=None)
        check("auto-status-mac-off", "꺼짐" in out)

        rc, out = run("auto", "on", "--platform", "linux-cron", "--every", "60", env_extra=FENV, key=None)
        cron = open(os.path.join(FD, "cron")).read()
        check("auto-on-cron", rc == 0 and "echo other" in cron and "# km-tiro:km-tiro-sync" in cron and cron.count("km-tiro:") == 1, out.strip()[:120])
        rc, out = run("auto", "on", "--platform", "linux-cron", "--every", "30", env_extra=FENV, key=None)
        cron = open(os.path.join(FD, "cron")).read()
        check("auto-on-cron-again-replaces", cron.count("km-tiro:") == 1 and "*/30 " in cron)
        rc, out = run("auto", "off", env_extra=FENV, key=None)
        cron = open(os.path.join(FD, "cron")).read()
        check("auto-off-cron-keeps-others", rc == 0 and cron == "0 1 * * * echo other\n", repr(cron))

        unit_dir = os.path.join(TMP, ".config", "systemd", "user")
        rc, out = run("auto", "on", "--platform", "linux-systemd", "--every", "120", env_extra=FENV, key=None)
        check("auto-on-systemd", rc == 0 and os.path.isfile(os.path.join(unit_dir, "km-tiro-sync.timer"))
              and "enable --now km-tiro-sync.timer" in calls(), out.strip()[:120])
        rc, out = run("auto", "off", env_extra=FENV, key=None)
        check("auto-off-systemd", rc == 0 and not os.listdir(unit_dir) and "disable --now km-tiro-sync.timer" in calls())
        rc, out = run("auto", "on", "--platform", "windows", env_extra=FENV, key=None)
        check("auto-windows-custom-home-refused", rc == 2)
        check("auto-systemd-restart-for-new-interval", "restart km-tiro-sync.timer" in calls())

        # 검증 일꾼 지적 칸: crontab 읽기 실패 · 등록 실패 되돌림 · 예약 바꾸기 · 다른 이름 끄기 · --python
        open(os.path.join(FD, "cron-fail"), "w").close()
        rc, out = run("auto", "on", "--platform", "linux-cron", env_extra=FENV, key=None)
        cron = open(os.path.join(FD, "cron")).read()
        check("auto-on-cron-read-fail-aborts", rc == 2 and cron == "0 1 * * * echo other\n"
              and not os.path.exists(os.path.join(HOME, "auto.json")), out.strip()[:100])
        os.remove(os.path.join(FD, "cron-fail"))
        open(os.path.join(FD, "boot-fail"), "w").close()
        rc, out = run("auto", "on", "--platform", "mac", env_extra=FENV, key=None)
        check("auto-on-mac-fail-rolls-back", rc == 2 and not os.path.exists(plist)
              and not os.path.exists(os.path.join(HOME, "auto.json")), out.strip()[:100])
        os.remove(os.path.join(FD, "boot-fail"))
        pa = os.path.join(TMP, "Library", "LaunchAgents", "com.km-tiro.aaa.plist")
        pb = os.path.join(TMP, "Library", "LaunchAgents", "com.km-tiro.bbb.plist")
        rc, out = run("auto", "on", "--platform", "mac", "--label", "com.km-tiro.aaa", env_extra=FENV, key=None)
        rc, out = run("auto", "on", "--platform", "mac", "--label", "com.km-tiro.bbb", env_extra=FENV, key=None)
        check("auto-on-switch-removes-old", rc == 0 and not os.path.exists(pa) and os.path.exists(pb)
              and not os.path.exists(os.path.join(FD, "mac-com.km-tiro.aaa")) and "앞 예약 지움" in out, out.strip()[:100])
        rc, out = run("auto", "off", "--platform", "mac", "--label", "com.km-tiro.zzz", env_extra=FENV, key=None)
        check("auto-off-other-label-keeps-record", rc == 0 and os.path.exists(os.path.join(HOME, "auto.json"))
              and os.path.exists(pb) and "그대로" in out, out.strip()[:100])
        rc, out = run("auto", "off", env_extra=FENV, key=None)
        check("auto-off-recorded-one", rc == 0 and not os.path.exists(pb) and not os.path.exists(os.path.join(HOME, "auto.json")))
        rc, out = run("auto", "on", "--platform", "mac", "--python", "python3", env_extra=FENV, key=None)
        check("auto-python-must-be-absolute", rc == 2 and not os.path.exists(os.path.join(HOME, "auto.json")))

        # 보안 검토 L1: 남의 예약은 끄지도 덮지도 않음
        rc, out = run("auto", "on", "--platform", "mac", "--label", "com.apple.evil", env_extra=FENV, key=None)
        check("auto-on-foreign-label-refused", rc == 2 and not os.path.exists(os.path.join(TMP, "Library", "LaunchAgents", "com.apple.evil.plist")))
        fp = os.path.join(TMP, "Library", "LaunchAgents", "com.km-tiro.foreign.plist")
        fbytes = _pl.dumps({"Label": "com.km-tiro.foreign", "ProgramArguments": ["/bin/echo", "hi"]})
        open(fp, "wb").write(fbytes)
        rc, out = run("auto", "off", "--platform", "mac", "--label", "com.km-tiro.foreign", env_extra=FENV, key=None)
        rc2, out2 = run("auto", "on", "--platform", "mac", "--label", "com.km-tiro.foreign", env_extra=FENV, key=None)
        check("foreign-plist-untouched", rc == 2 and rc2 == 2 and open(fp, "rb").read() == fbytes, (out + out2).strip()[:100])
        # 최상위가 dict 가 아닌 plist · EnvironmentVariables 가 문자열인 plist 도 «남의 것»으로 거절(예외 0)
        for fb in (b'<?xml version="1.0" encoding="UTF-8"?>\n<plist version="1.0"><string>someone else</string></plist>\n',
                   _pl.dumps({"Label": "com.km-tiro.foreign", "ProgramArguments": ["/x/km_tiro.py"], "EnvironmentVariables": "KM_TIRO_HOME"})):
            open(fp, "wb").write(fb)
            rc, out = run("auto", "off", "--platform", "mac", "--label", "com.km-tiro.foreign", env_extra=FENV, key=None)
            check("foreign-odd-plist-refused %d" % len(fb), rc == 2 and "km-tiro 가 만든 것이 아니라" in out
                  and "Traceback" not in out and open(fp, "rb").read() == fb, out.strip()[:100])
        os.remove(fp)
        cron_path = os.path.join(FD, "cron")
        foreign_cron = "0 1 * * * echo other\n*/5 * * * * evil %s\n" % km.cron_mark("km-tiro-sync", _P(HOME))
        open(cron_path, "w").write(foreign_cron)
        rc, out = run("auto", "on", "--platform", "linux-cron", env_extra=FENV, key=None)
        rc2, out2 = run("auto", "off", "--platform", "linux-cron", env_extra=FENV, key=None)
        check("foreign-cron-line-untouched", rc == 2 and rc2 == 2 and open(cron_path).read() == foreign_cron, (out + out2).strip()[:100])
        open(cron_path, "w").write("0 1 * * * echo other\n")
        ftimer = os.path.join(unit_dir, "km-tiro-sync.timer")
        open(ftimer, "w").write("[Timer]\nOnCalendar=daily\n")
        rc, out = run("auto", "on", "--platform", "linux-systemd", env_extra=FENV, key=None)
        check("foreign-systemd-unit-untouched", rc == 2 and open(ftimer).read() == "[Timer]\nOnCalendar=daily\n", out.strip()[:100])
        os.remove(ftimer)

        # ── 보안 판정 1-①: 다른 자리에서 이미 올라가 있는 같은 이름 · 다른 자리 unit · 링크 ──
        ghost = os.path.join(FD, "mac-com.km-tiro.ghost")
        open(ghost, "w").write('"ProgramArguments" = ( "/bin/echo"; "hi"; );\n')
        rc, out = run("auto", "on", "--platform", "mac", "--label", "com.km-tiro.ghost", env_extra=FENV, key=None)
        rc2, out2 = run("auto", "off", "--platform", "mac", "--label", "com.km-tiro.ghost", env_extra=FENV, key=None)
        check("foreign-loaded-launchd-untouched", rc == 2 and rc2 == 2 and os.path.exists(ghost)
              and not os.path.exists(os.path.join(TMP, "Library", "LaunchAgents", "com.km-tiro.ghost.plist")), (out + out2).strip()[:100])
        os.remove(ghost)
        frag = os.path.join(FD, "sd-frag-km-tiro-sync.timer")
        open(frag, "w").write("/etc/systemd/user/km-tiro-sync.timer\n")
        n_dis = calls().count("disable --now km-tiro-sync.timer")
        rc, out = run("auto", "on", "--platform", "linux-systemd", env_extra=FENV, key=None)
        rc2, out2 = run("auto", "off", "--platform", "linux-systemd", env_extra=FENV, key=None)
        check("foreign-systemd-elsewhere-untouched", rc == 2 and rc2 == 2 and not os.path.exists(os.path.join(unit_dir, "km-tiro-sync.timer"))
              and calls().count("disable --now km-tiro-sync.timer") == n_dis, (out + out2).strip()[:100])
        os.remove(frag)
        lnk = os.path.join(TMP, "Library", "LaunchAgents", "com.km-tiro.lnk.plist")
        lnk_target = os.path.join(TMP, "lnk-target.plist")
        os.symlink(lnk_target, lnk)
        rc, out = run("auto", "on", "--platform", "mac", "--label", "com.km-tiro.lnk", env_extra=FENV, key=None)
        check("sched-file-link-refused", rc == 2 and os.path.islink(lnk) and not os.path.exists(lnk_target), out.strip()[:100])
        os.remove(lnk)
        # 두 겹 따로: (가) 쓰기 함수 자체가 링크를 따라 쓰지 않음 (나) 우리 것처럼 보이는 파일로 가는 링크도 손대지 않음
        wl = os.path.join(TMP, "wlink.plist")
        wt = os.path.join(TMP, "wlink-target.plist")
        os.symlink(wt, wl)
        try:
            km._write_sched_file(_P(wl), b"x")
            check("write-sched-file-no-follow", False)
        except km.ConfigError:
            check("write-sched-file-no-follow", os.path.islink(wl) and not os.path.exists(wt))
        os.remove(wl)
        ours_t = os.path.join(TMP, "ours-target.plist")
        open(ours_t, "wb").write(km.launchd_plist("com.km-tiro.lnk", "/usr/bin/python3", _P(HOME), 60))
        ours_b = open(ours_t, "rb").read()
        os.symlink(ours_t, lnk)
        rc, out = run("auto", "on", "--platform", "mac", "--label", "com.km-tiro.lnk", env_extra=FENV, key=None)
        check("sched-link-to-ours-refused", rc == 2 and os.path.islink(lnk) and open(ours_t, "rb").read() == ours_b
              and not any("bootout" in l and "com.km-tiro.lnk" in l for l in calls().splitlines()), out.strip()[:100])
        os.remove(lnk)

        # ── 보안 판정 1-②: 다시 켜다 실패하면 원래 있던 우리 파일은 원래대로 ──
        rc, out = run("auto", "on", "--platform", "mac", "--every", "30", env_extra=FENV, key=None)
        keep = open(plist, "rb").read()
        open(os.path.join(FD, "boot-fail"), "w").close()
        rc, out = run("auto", "on", "--platform", "mac", "--every", "60", env_extra=FENV, key=None)
        os.remove(os.path.join(FD, "boot-fail"))
        check("auto-on-fail-keeps-old-plist", rc == 2 and os.path.exists(plist) and open(plist, "rb").read() == keep
              and os.path.exists(os.path.join(HOME, "auto.json")), out.strip()[:100])
        rc, out = run("auto", "off", "--platform", "mac", env_extra=FENV, key=None)
        check("auto-off-after-kept", rc == 0 and not os.path.exists(plist), out.strip()[:100])
        svc_p = os.path.join(unit_dir, "km-tiro-sync.service")
        rc, out = run("auto", "on", "--platform", "linux-systemd", "--every", "120", env_extra=FENV, key=None)
        keep_t, keep_s = open(ftimer, "rb").read(), open(svc_p, "rb").read()
        sd_fail = os.path.join(FB, "systemctl")
        sd_body = open(sd_fail).read()
        open(sd_fail, "w").write(sd_body.replace(' restart)', ' restart) exit 9;;\n xrestart)') if ' restart)' in sd_body
                                 else sd_body.replace("esac", " restart) exit 9;;\nesac"))
        rc, out = run("auto", "on", "--platform", "linux-systemd", "--every", "60", env_extra=FENV, key=None)
        open(sd_fail, "w").write(sd_body)
        check("systemd-fail-keeps-old-units", rc == 2 and open(ftimer, "rb").read() == keep_t and open(svc_p, "rb").read() == keep_s, out.strip()[:100])
        rc, out = run("auto", "off", "--platform", "linux-systemd", env_extra=FENV, key=None)

        # ── 보안 판정 2: 읽은 뒤 crontab 이 바뀌면 쓰지 않음(켜기·끄기) ──
        open(cron_path, "w").write("0 1 * * * echo other\n")
        open(os.path.join(FD, "cron-race"), "w").close()
        rc, out = run("auto", "on", "--platform", "linux-cron", env_extra=FENV, key=None)
        cron = open(cron_path).read()
        check("cron-race-on-refused", rc == 2 and "다른 곳에서 crontab" in out and cron == "0 1 * * * echo other\n0 2 * * * added-by-other\n", repr(cron)[:120])
        rc, out = run("auto", "on", "--platform", "linux-cron", env_extra=FENV, key=None)
        open(os.path.join(FD, "cron-race"), "w").close()
        rc2, out2 = run("auto", "off", "--platform", "linux-cron", env_extra=FENV, key=None)
        cron = open(cron_path).read()
        check("cron-race-off-refused", rc == 0 and rc2 == 2 and "km_tiro.py" in cron and cron.count("added-by-other") == 2, out2.strip()[:80] + " | " + repr(cron)[-80:])
        rc, out = run("auto", "off", "--platform", "linux-cron", env_extra=FENV, key=None)
        check("cron-off-after-race", rc == 0 and "km_tiro.py" not in open(cron_path).read())

        # ── 보안 판정 3: 다른 설치 자리의 같은 이름 줄 · 옛 꼴 줄은 켜고 꺼도 그대로 ──
        other = "*/5 * * * * KM_TIRO_HOME=/opt/other /usr/bin/python3 /opt/other/bin/km_tiro.py sync %s\n" % km.cron_mark("km-tiro-sync", _P("/opt/other"))
        oldf = "*/7 * * * * /usr/bin/python3 /opt/old/km_tiro.py sync # km-tiro:km-tiro-sync\n"
        open(cron_path, "w").write("0 1 * * * echo other\n" + other + oldf)
        rc, out = run("auto", "on", "--platform", "linux-cron", env_extra=FENV, key=None)
        mid = open(cron_path).read()
        rc2, out2 = run("auto", "off", "--platform", "linux-cron", env_extra=FENV, key=None)
        after = open(cron_path).read()
        check("cron-other-home-line-untouched", rc == 0 and rc2 == 0 and other in mid and oldf in mid and mid.count("km_tiro.py") == 3
              and after == "0 1 * * * echo other\n" + other + oldf, repr(after)[:160])
        open(cron_path, "w").write("0 1 * * * echo other\n")

    # ── 겹침 막기 ──
    lockp = os.path.join(HOME, "sync.lock")
    open(lockp, "w").close()
    rc, out = run("sync", key=None)
    check("lock-busy-skips", rc == 0 and "건너뜁니다" in out and os.path.exists(lockp), out.strip()[:80])
    old = os.path.getmtime(lockp) - 3 * 3600
    os.utime(lockp, (old, old))
    rc, out = run("sync", key=None)
    check("lock-stale-taken", "[km-tiro sync]" in out and not os.path.exists(lockp), out.strip()[:80])
    rc, out = run("sync", key=None)
    check("lock-released-after-run", not os.path.exists(lockp) and "[km-tiro sync]" in out)
    if os.name != "nt":
        with open(lockp, "w") as f:
            f.write("999999")          # 없는 프로세스가 남긴 잠금(방금 만든 것)
        rc, out = run("sync", key=None)
        check("lock-dead-pid-taken", "[km-tiro sync]" in out and not os.path.exists(lockp), out.strip()[:80])

    # ── 보안 검토 L2: 링크(끊긴 것)를 따라 볼트 밖에 쓰지 않음 ──
    g = "note-llll0000"
    FIX["notes"][g] = note(g, "링크 회의", OLD, OLD_END, "2020-01-02T03:00:00Z")
    FIX["paragraphs"][g] = [{"uuid": "p1", "locked": False, "transcript": {"type": "text/plain", "content": "링크 전사"}}]
    FIX["summaries"][g] = [{"id": 21, "locale": "ko_KR", "createdAt": OLD, "content": "- 링크 요약"}]
    outside = os.path.join(TMP, "outside-target.md")
    lname = km.file_name(FIX["notes"][g], [])
    if hasattr(os, "symlink") and os.name != "nt":
        os.symlink(outside, os.path.join(OUT, lname))
        rc, out = run("pull", "--note", g, key=None)
        check("broken-link-not-followed", not os.path.exists(outside) and "링크 파일이라 쓰지 않음" in out and rc == 1, out.strip()[:120])

    # ── 보안 검토 L3: guid 꼴 · 목록 제목 한 줄 ──
    for bad in ("../etc", "a b", "x;rm"):
        rc, out = run("pull", "--note", bad, key=None)
        check("pull-guid-shape %r" % bad, rc == 2, out.strip()[:60])
    g2 = "note-mmmm0000"
    FIX["notes"][g2] = note(g2, "첫 줄\n2. 가짜 줄\x1b[31m", OLD, OLD_END, "2020-01-02T03:00:00Z")
    FIX["list_order"].append(g2)
    rc, out = run("list", "--days", "3", key=None)
    check("list-title-one-line", rc == 0 and not any(l.startswith("2. 가짜") for l in out.splitlines()) and "\x1b" not in out, out.strip()[-120:])

    # ── 관찰: 권한 0700/0600 ──
    if os.name != "nt":
        modes = {n: stat.S_IMODE(os.stat(os.path.join(HOME, n)).st_mode) for n in ("ledger.json", "state.json", "config.json")}
        modes["logs/km-tiro.log"] = stat.S_IMODE(os.stat(os.path.join(HOME, "logs", "km-tiro.log")).st_mode)
        check("files-0600", all(m == 0o600 for m in modes.values()), str({k: oct(v) for k, v in modes.items()}))
        check("home-0700", stat.S_IMODE(os.stat(HOME).st_mode) == 0o700, oct(stat.S_IMODE(os.stat(HOME).st_mode)))

    # ── 관찰: 가리기 켜짐 + 갈래 0 = 거절 ──
    before = open(os.path.join(HOME, "config.json"), encoding="utf-8").read()
    rc, out = run("setup", "--redact", "on", "--redact-rules", "", key=None)
    check("redact-on-zero-rules-refused", rc == 2 and open(os.path.join(HOME, "config.json"), encoding="utf-8").read() == before, out.strip()[:80])

    # ── 관찰: set-key 는 링크를 따라 쓰지 않음 ──
    if os.name != "nt":
        kp = os.path.join(HOME, "tiro.key")
        keep = open(kp).read()
        os.remove(kp)
        kt = os.path.join(TMP, "key-target.txt")
        os.symlink(kt, kp)
        rc, out = run("set-key", stdin=FAKE_KEY + "\n", key=None)
        check("set-key-no-follow-link", rc == 2 and not os.path.exists(kt), out.strip()[:80])
        os.remove(kp)
        rc, out = run("set-key", stdin=FAKE_KEY + "\n", key=None)
        check("set-key-restored-0600", rc == 0 and stat.S_IMODE(os.stat(kp).st_mode) == 0o600 and open(kp).read() == keep)
finally:
    srv.shutdown()
    shutil.rmtree(TMP, ignore_errors=True)

print("\n%d failed" % len(fails) if fails else "\nall passed")
sys.exit(1 if fails else 0)
