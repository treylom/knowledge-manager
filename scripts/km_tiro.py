#!/usr/bin/env python3
"""km_tiro.py — 티로(Tiro) 회의 기록을 Obsidian 볼트로 가져오는 도구 (/km:tiro 가 부름).

- 표준 라이브러리만 씁니다(설치할 패키지 0). 파이썬 3.9 이상.
- LLM 을 부르지 않습니다. 티로 API 를 읽기만 하고(GET), 볼트에 마크다운 파일을 씁니다.
- 키 값은 화면·로그·파일 어디에도 찍지 않습니다.

하위 명령(자세한 설명 = docs/tiro-import.md):
  setup       설정 쓰기(볼트·폴더·키 자리·가리기)
  set-key     키를 숨김 입력으로 받아 권한 600 파일에 저장(본인 터미널에서)
  check       키 확인(워크스페이스 수만 출력)
  workspaces  워크스페이스 목록
  list        최근 노트 목록(번호 붙여 보여 주기)
  sync        지금 한 번 가져오기(지난번 이후 새 노트 · 예약 실행도 이것)
  pull        기간이나 노트를 골라 가져오기
  status      설정·마지막 실행·대기·잠긴 노트 보기

종료 코드: 0 성공 · 1 일부 건너뜀 · 2 설정/키 없음 · 3 인증 실패 · 4 네트워크/서버/한도
"""
from __future__ import annotations

import argparse
import datetime as dt
import getpass
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VERSION = "1.0.0"
DEFAULT_BASE_URL = "https://api.tiro.ooo"
USER_AGENT = "km-tiro/" + VERSION

EXIT_OK, EXIT_PARTIAL, EXIT_CONFIG, EXIT_AUTH, EXIT_NET = 0, 1, 2, 3, 4

RECORDING_TYPES = {"live-voice", "recording", "offline-mode"}
LOOKBACK_HOURS = 24          # 목록 필터가 «생성 시각» 기준이라 since 보다 넉넉히 되짚음
SUMMARY_WAIT_MINUTES = 60    # 요약이 아직 없을 때 기다리는 최대 시간
BACKOFF_S = [15, 30, 300, 1800, 7200]
REDACT_RULES_ALL = ["key", "password", "rrn", "card", "account", "phone", "email", "longnum"]

DEFAULT_CONFIG = {
    "version": 1,
    "vault_path": "",
    "folder": "Tiro",
    "key_source": "env",          # env | file
    "key_env": "TIRO_API_KEY",
    "workspace": "auto",          # auto | all | <guid>
    "redact": True,
    "redact_rules": list(REDACT_RULES_ALL),
    "participants": "count",      # count | names | off
    "transcript": True,
    "summary_locale": "ko_KR",
    "default_days": 7,
}


# ───────────────────────── 오류 ─────────────────────────
class TiroError(Exception):
    exit_code = EXIT_NET


class ConfigError(TiroError):
    exit_code = EXIT_CONFIG


class AuthError(TiroError):
    exit_code = EXIT_AUTH


class NetError(TiroError):
    exit_code = EXIT_NET


class Forbidden(TiroError):
    exit_code = EXIT_AUTH


class NotFound(TiroError):
    exit_code = EXIT_PARTIAL


# ───────────────────────── 경로·파일 ─────────────────────────
def km_home() -> Path:
    env = os.environ.get("KM_TIRO_HOME", "").strip()
    return Path(env).expanduser() if env else Path.home() / ".km-tiro"


def p_config() -> Path:
    return km_home() / "config.json"


def p_key() -> Path:
    return km_home() / "tiro.key"


def p_state() -> Path:
    return km_home() / "state.json"


def p_ledger() -> Path:
    return km_home() / "ledger.json"


def p_log() -> Path:
    return km_home() / "logs" / "km-tiro.log"


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except (OSError, ValueError):
        return default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(str(tmp), str(path))


def log_line(msg: str) -> None:
    try:
        p = p_log()
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(now_utc().isoformat(timespec="seconds") + " " + msg + "\n")
    except OSError:
        pass


def load_config() -> dict:
    raw = read_json(p_config(), None)
    if raw is None:
        raise ConfigError("설정이 없습니다. 먼저 `/km:tiro setup` 을 실행하세요 (설정 자리: %s)" % p_config())
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(raw)
    if not cfg.get("vault_path"):
        raise ConfigError("설정에 볼트 경로(vault_path)가 없습니다. `/km:tiro setup` 을 다시 실행하세요.")
    return cfg


# ───────────────────────── 시각 ─────────────────────────
def now_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


_ISO = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d+))?)?)?\s*(Z|[+-]\d{2}:?\d{2})?$"
)


def parse_time(value) -> dt.datetime | None:
    """ISO 8601 → 시간대 있는 datetime. 'Z'·소수 자릿수 제각각도 3.9 에서 읽습니다. 날짜만 = 이 컴퓨터 자정."""
    if not value or not isinstance(value, str):
        return None
    m = _ISO.match(value.strip())
    if not m:
        return None
    y, mo, d, h, mi, s, frac, tz = m.groups()
    micro = int((frac or "0")[:6].ljust(6, "0"))
    try:
        base = dt.datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), int(s or 0), micro)
    except ValueError:
        return None
    if tz is None:
        return base.astimezone() if h is not None else base.replace(tzinfo=dt.datetime.now().astimezone().tzinfo)
    if tz == "Z":
        return base.replace(tzinfo=dt.timezone.utc)
    tz = tz.replace(":", "")
    sign = 1 if tz[0] == "+" else -1
    off = dt.timedelta(hours=int(tz[1:3]), minutes=int(tz[3:5]))
    return base.replace(tzinfo=dt.timezone(sign * off))


def iso(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


# ───────────────────────── 키 ─────────────────────────
def key_file_mode_ok(path: Path) -> bool:
    if os.name == "nt":
        return True
    try:
        return stat.S_IMODE(path.stat().st_mode) & 0o077 == 0
    except OSError:
        return False


def load_key(cfg: dict) -> str:
    src = cfg.get("key_source", "env")
    if src == "file":
        path = p_key()
        if not path.exists():
            raise ConfigError("키 파일이 없습니다. 본인 터미널에서 `python3 \"%s\" set-key` 로 넣으세요." % (km_home() / "bin" / "km_tiro.py"))
        if not key_file_mode_ok(path):
            print("경고: 키 파일 권한이 넓습니다. `chmod 600 %s` 로 줄이세요." % path, file=sys.stderr)
        key = path.read_text(encoding="utf-8").strip()
    else:
        name = cfg.get("key_env") or "TIRO_API_KEY"
        key = os.environ.get(name, "").strip()
        if not key:
            raise ConfigError("환경변수 %s 가 비어 있습니다. 셸 설정에 넣거나 키 파일 길(`setup --key-source file`)을 쓰세요." % name)
    if "." not in key:
        raise ConfigError("키 꼴이 맞지 않습니다. 티로 키는 점(.) 앞뒤를 모두 포함한 전체 문자열입니다(점 앞 ID 만 넣는 실수가 흔함).")
    return key


def base_url() -> str:
    env = os.environ.get("KM_TIRO_BASE_URL", "").strip().rstrip("/")
    if not env:
        return DEFAULT_BASE_URL
    if env == DEFAULT_BASE_URL or re.match(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$", env):
        return env
    raise ConfigError("KM_TIRO_BASE_URL 은 시험용(http://127.0.0.1:포트)만 허용합니다 — 키가 다른 곳으로 나가지 않게 막습니다.")


# ───────────────────────── API ─────────────────────────
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """다른 주소로 넘기는 응답(3xx)을 따라가지 않는다 — urllib 은 넘겨진 곳에도 Authorization 머리를 실어 보내기 때문."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise NetError("티로가 다른 주소로 넘기려 해서 멈췄습니다(%d) — 키를 다른 곳에 보내지 않습니다." % code)


_OPENER = urllib.request.build_opener(_NoRedirect)


class Client:
    def __init__(self, key: str, url: str | None = None, timeout: int = 30):
        self._key = key
        self.url = url or base_url()
        self.timeout = timeout
        self.calls = 0

    def get(self, path: str, params: dict | None = None) -> dict:
        q = ("?" + urllib.parse.urlencode({k: v for k, v in (params or {}).items() if v is not None})) if params else ""
        req = urllib.request.Request(self.url + path + q, headers={
            "Authorization": "Bearer " + self._key,
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        })
        for attempt in (1, 2):
            self.calls += 1
            try:
                with _OPENER.open(req, timeout=self.timeout) as r:
                    body = r.read().decode("utf-8")
                    return json.loads(body) if body.strip() else {}
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    raise AuthError("키가 거절됐습니다(401). 키 전체를 다시 확인하거나 새로 발급하세요.")
                if e.code == 403:
                    raise Forbidden("권한이 없습니다(403). 키를 만들 때 고른 권한(scope)을 확인하세요.")
                if e.code == 404:
                    raise NotFound("찾을 수 없습니다(404) — 지워졌거나 키가 볼 수 없는 노트입니다.")
                if e.code == 429:
                    wait = _retry_after(e)
                    if attempt == 1 and wait is not None and wait <= 60:
                        time.sleep(wait)
                        continue
                    raise NetError("티로 요청 한도에 걸렸습니다(429 · 분당 600회). 잠시 뒤 다시 하세요.")
                raise NetError("티로 서버 응답 오류 %d" % e.code)
            except (urllib.error.URLError, OSError, ValueError) as e:
                raise NetError("티로에 연결하지 못했습니다(%s)" % type(e).__name__)
        raise NetError("티로 요청 실패")

    def paged(self, path: str, params: dict | None = None, limit: int | None = None) -> list:
        items, cursor = [], None
        while True:
            p = dict(params or {})
            if cursor:
                p["cursor"] = cursor
            data = self.get(path, p)
            items.extend(data.get("content") or [])
            cursor = data.get("nextCursor")
            if not cursor or (limit and len(items) >= limit):
                return items[:limit] if limit else items

    def workspaces(self) -> list:
        data = self.get("/v1/external/workspaces")
        if isinstance(data, list):
            return data
        return data.get("workspaces") or data.get("content") or []

    def notes(self, ws: str, created_from: dt.datetime | None, created_to: dt.datetime | None = None,
              limit: int | None = None) -> list:
        params = {"size": 200}
        if created_from:
            params["createdAtFrom"] = iso(created_from)
        if created_to:
            params["createdAtTo"] = iso(created_to)
        return self.paged("/v1/external/workspaces/%s/notes" % urllib.parse.quote(ws, safe=""), params, limit)

    def note(self, guid: str) -> dict:
        return self.get("/v1/external/notes/%s" % urllib.parse.quote(guid, safe=""))

    def paragraphs(self, guid: str) -> list:
        return self.paged("/v1/external/notes/%s/paragraphs" % urllib.parse.quote(guid, safe=""), {"size": 1000})

    def summary(self, guid: str, locale: str) -> str | None:
        g = urllib.parse.quote(guid, safe="")
        items = self.get("/v1/external/notes/%s/summaries" % g).get("content") or []
        if not items:
            return None
        same = [i for i in items if i.get("locale") == locale]
        pick = max(same or items, key=lambda i: i.get("createdAt") or "")
        detail = self.get("/v1/external/notes/%s/summaries/%s" % (g, pick.get("id")))
        content = detail.get("content")
        if isinstance(content, dict):
            return content.get("content") or None
        return content or None


def _retry_after(e) -> int | None:
    try:
        v = e.headers.get("Retry-After")
        return int(v) if v is not None else None
    except (ValueError, AttributeError):
        return None


def resolve_workspaces(client: Client, cfg: dict) -> list:
    ws = cfg.get("workspace") or "auto"
    if ws not in ("auto", "all"):
        return [ws]
    found = [w.get("guid") for w in client.workspaces() if w.get("guid")]
    if not found:
        raise ConfigError("이 키로 볼 수 있는 워크스페이스가 없습니다.")
    if ws == "auto" and len(found) > 1:
        raise ConfigError("워크스페이스가 %d 개입니다. `/km:tiro setup` 에서 하나(또는 all)를 고르세요." % len(found))
    return found


# ───────────────────────── 가리기 ─────────────────────────
_SECRET_WORDS = r"(?:비밀번호|비번|패스워드|암호(?!화)|핀번호|(?i:\bpassword\b|\bpasswd\b|\bpw\b|\bpin\b))"
_SEP = r"[-. \u2010-\u2015\u2212]"
# (설정 이름, 바꿔 넣을 이름표, 정규식, 방식) — 넓은 규칙 → 좁은 규칙 순서
_RULES = [
    ("key", "키", r"\b(?:sk-|xox[abpr]-|ghp_|gho_|AKIA|AIza)[A-Za-z0-9_\-]{10,}", None),
    ("key", "키", r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}", None),
    ("key", "키", r"(?i:\bbearer\s+)[A-Za-z0-9._\-]{16,}", None),
    ("password", "비밀번호", _SECRET_WORDS + r"([^\n'\"“‘]{0,20}?)(['\"“‘][^'\"”’\n]{1,60}['\"”’])", "last"),
    ("password", "비밀번호", _SECRET_WORDS + r"([^\n\[]{0,30}?)(?<![\w])([^\s\[]*\d[^\s\[]*)", "last"),
    ("password", "비밀번호", _SECRET_WORDS + r"(\s*(?:는|은|이|가|:|=|is)?\s*)([^\s,.)\[]{2,})", "last"),
    ("rrn", "주민번호", r"(?<!\d)\d{6}\s*-?\s*[1-8]\d{6}(?!\d)", None),    # 5~8 = 외국인등록번호
    ("card", "카드", r"(?<!\d)\d{4}" + _SEP + r"?\d{4}" + _SEP + r"?\d{4}" + _SEP + r"?\d{4}(?!\d)", None),
    ("card", "카드", r"(?<!\d)3[47]\d{2}" + _SEP + r"?\d{6}" + _SEP + r"?\d{5}(?!\d)", None),   # 4-6-5 자리 카드
    ("account", "계좌", r"((?:계좌|통장)(?:번호)?[^\n\d]{0,10})(\d[\d-]{7,}\d)", "keep1"),
    ("phone", "전화", r"(?:\+?82" + _SEP + r"?\(?0?\)?" + _SEP + r"?|(?<!\d)0)1[016789]" + _SEP + r"?\d{3,4}" + _SEP + r"?\d{4}(?!\d)", None),
    ("phone", "전화", r"(?<!\d)0(?:2|[3-6][1-5]|70|50\d|80)" + _SEP + r"?\)?" + _SEP + r"?\d{3,4}" + _SEP + r"?\d{4}(?!\d)", None),
    ("email", "메일", r"[A-Za-z0-9._%+\-]+[@＠][A-Za-z0-9.\-]+\.[A-Za-z]{2,}", None),
    ("longnum", "번호", r"(?<!\d)\d{2,6}-\d{2,6}-\d{2,8}(?:-\d{1,6})?(?!\d)", "long"),
]
_COMPILED = [(n, lab, re.compile(p), mode) for n, lab, p, mode in _RULES]


def redact(text: str, enabled) -> tuple:
    """가릴 값을 [가림:이름표] 로 바꿉니다. 돌려줌 = (바꾼 글, {설정 이름: 횟수})."""
    counts = {}
    if not text:
        return text, counts
    on = set(enabled)
    for name, label, rx, mode in _COMPILED:
        if name not in on:
            continue
        tag = "[가림:%s]" % label

        def repl(m, name=name, tag=tag, mode=mode):
            if mode == "long" and sum(c.isdigit() for c in m.group(0)) < 10:
                return m.group(0)
            counts[name] = counts.get(name, 0) + 1
            if mode == "last":
                last = m.lastindex
                return m.group(0)[: m.start(last) - m.start(0)] + tag
            if mode == "keep1":
                return m.group(1) + tag
            return tag

        text = rx.sub(repl, text)
    return text, counts


# ───────────────────────── 마크다운 ─────────────────────────
_BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f#\[\]^]')


def slugify(title: str) -> str:
    s = _BAD_NAME.sub("-", title or "").strip()
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-. ")
    return (s[:60].rstrip("-. ") or "untitled")


def yq(v) -> str:
    return json.dumps(v, ensure_ascii=False)


def transcript_text(paragraphs: list, names: bool = False) -> str:
    """화자 이름은 참석자 설정이 names 일 때만 쓴다. 그 밖에는 처음 나온 순서대로 «화자 1·2…»로 바꾼다."""
    blocks = []
    seen = {}
    for p in paragraphs:
        segs = p.get("diarizedSegments") or []
        lines = []
        for s in segs:
            text = (s.get("content") or "").strip() if isinstance(s, dict) else ""
            if not text:
                continue
            sp = s.get("speaker") or {}
            raw = sp.get("personName") or sp.get("label") or "?"
            if names:
                label = raw
            else:
                if raw not in seen:
                    seen[raw] = "화자 %d" % (len(seen) + 1)
                label = seen[raw]
            lines.append("**%s**: %s" % (label, text))
        if lines:
            blocks.append("\n".join(lines))
            continue
        t = p.get("transcript")
        content = t.get("content") if isinstance(t, dict) else None
        if content:
            blocks.append(str(content).strip())
    return "\n\n".join(blocks)


def note_time(note: dict) -> dt.datetime | None:
    return parse_time(note.get("recordingStartAt")) or parse_time(note.get("createdAt"))


def build_markdown(note: dict, summary, summary_state: str, transcript: str | None, cfg: dict) -> tuple:
    rules = cfg.get("redact_rules") or [] if cfg.get("redact", True) else []
    total = {}

    def r(text):
        out, c = redact(text or "", rules)
        for k, v in c.items():
            total[k] = total.get(k, 0) + v
        return out

    title = r(note.get("title") or "제목 없음")
    when = note_time(note)
    fm = ["---", "source: tiro", "tiro_guid: %s" % yq(note.get("guid", "")), "title: %s" % yq(title)]
    for key, field in (("created", "createdAt"), ("recording_start", "recordingStartAt"), ("recording_end", "recordingEndAt")):
        if note.get(field):
            fm.append("%s: %s" % (key, yq(note[field])))
    if note.get("recordingDurationSeconds"):
        fm.append("duration_min: %d" % round(note["recordingDurationSeconds"] / 60))
    if note.get("sourceType"):
        fm.append("source_type: %s" % yq(note["sourceType"]))
    people = note.get("participants") or []
    mode = cfg.get("participants", "count")
    if mode == "names":
        names = [r(p.get("name") or "") for p in people if isinstance(p, dict) and p.get("name")]
        fm.append("participants: %s" % yq(names))
    elif mode == "count":
        fm.append("participants_count: %d" % len(people))
    if note.get("webUrl"):
        fm.append("tiro_url: %s" % yq(note["webUrl"]))
    if note.get("updatedAt"):
        fm.append("tiro_updated_at: %s" % yq(note["updatedAt"]))
    fm.append("imported_at: %s" % yq(iso(now_utc())))
    fm.append("summary: %s" % summary_state)
    fm.append("transcript: %s" % ("included" if transcript else ("off" if not cfg.get("transcript", True) else "empty")))
    fm.append("redacted: %s" % ("true" if rules else "false"))
    fm.append("tags: [tiro, meeting]")
    fm.append("---")
    body = ["", "# " + title, "",
            "> 티로에서 가져온 회의 기록입니다%s. 지식 노트로 정리하려면 `/km:knowledge-manager` 에 이 파일을 넘기세요." %
            ((" (" + when.astimezone().strftime("%Y-%m-%d %H:%M") + ")") if when else ""), ""]
    body.append("## 요약")
    body.append("")
    if summary:
        body.append(r(summary).strip())
    else:
        body.append({"no-permission": "_요약을 읽을 권한이 없습니다(키 권한에 note_summary:read 추가)._",
                     "missing": "_티로에 아직 요약이 없습니다._"}.get(summary_state, "_요약 없음._"))
    if transcript:
        body += ["", "## 전사", "", r(transcript).strip()]
    text = "\n".join(fm + body).rstrip() + "\n"
    return text, total


def file_name(note: dict, rules=()) -> str:
    """파일 이름 = 날짜-제목-guid끝8자.md · 제목은 가리기를 거친 뒤 씀(파일 이름에 전화번호 등이 남지 않게)."""
    when = note_time(note)
    day = when.astimezone().strftime("%Y-%m-%d") if when else "0000-00-00"
    guid = re.sub(r"[^A-Za-z0-9]", "", note.get("guid") or "")[-8:] or "noguid"
    title = redact(note.get("title") or "", rules)[0]
    return "%s-%s-%s.md" % (day, slugify(title), guid)


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ───────────────────────── 가져오기 본체 ─────────────────────────
class Run:
    def __init__(self, cfg: dict, client: Client, dry: bool = False):
        self.cfg = cfg
        self.client = client
        self.dry = dry
        self.ledger = read_json(p_ledger(), {})
        self.state = read_json(p_state(), {})
        self.out_dir = Path(cfg["vault_path"]).expanduser() / cfg.get("folder", "Tiro")
        self.res = {"saved": 0, "updated": 0, "skipped": 0, "waiting": 0, "locked": 0, "conflict": 0, "failed": 0}
        self.redacted = {}
        self.messages = []
        self.pending = dict(self.state.get("pending") or {})

    def process(self, note: dict, now: dt.datetime) -> None:
        guid = note.get("guid")
        if not guid:
            self.res["failed"] += 1
            return
        rules = self.cfg.get("redact_rules") or [] if self.cfg.get("redact", True) else []
        title = redact(note.get("title") or "제목 없음", rules)[0]
        prev = self.ledger.get(guid) or {}
        if prev.get("status") == "saved" and prev.get("tiro_updated_at") == note.get("updatedAt"):
            self.res["skipped"] += 1
            self.pending.pop(guid, None)
            return
        if note.get("recordingStartAt") and not note.get("recordingEndAt") and (
                note.get("sourceType") in RECORDING_TYPES or not note.get("sourceType")):
            self.res["waiting"] += 1
            self.pending[guid] = {"why": "recording", "since": iso(now)}
            return
        paras = self.client.paragraphs(guid)
        if any(p.get("locked") for p in paras):
            self.res["locked"] += 1
            self.pending.pop(guid, None)
            self.messages.append("잠긴 노트(무료 사용량 초과로 전사가 가려져 옴) — 저장 안 함: %s" % self._short(title))
            if not self.dry:
                self.ledger[guid] = {"status": "locked", "tiro_updated_at": note.get("updatedAt"), "checked_at": iso(now)}
            return
        summary, state = None, "missing"
        try:
            summary = self.client.summary(guid, self.cfg.get("summary_locale") or "ko_KR")
            state = "included" if summary else "missing"
        except Forbidden:
            state = "no-permission"
        if state == "missing":
            ended = parse_time(note.get("recordingEndAt")) or parse_time(note.get("updatedAt")) or parse_time(note.get("createdAt"))
            if ended and (now - ended) < dt.timedelta(minutes=SUMMARY_WAIT_MINUTES):
                self.res["waiting"] += 1
                self.pending[guid] = {"why": "summary", "since": iso(now)}
                return
        transcript = transcript_text(paras, self.cfg.get("participants") == "names") if self.cfg.get("transcript", True) else None
        text, counts = build_markdown(note, summary, state, transcript, self.cfg)
        for k, v in counts.items():
            self.redacted[k] = self.redacted.get(k, 0) + v
        data = text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
        target = self.out_dir / (prev.get("path") or file_name(note, rules))
        was_saved = prev.get("status") == "saved"
        if target.exists() or was_saved:
            disk = sha_bytes(target.read_bytes()) if target.exists() else None
            if prev.get("sha256") != disk:
                # 사용자가 고쳤거나(해시 다름) 옮기거나 지운(파일 없음) 회의 — 덮어쓰거나 다시 만들지 않음
                self.res["conflict"] += 1
                self.pending.pop(guid, None)
                self.messages.append(("손댄 파일이라 덮어쓰지 않음: %s" if disk else "옮기거나 지운 파일이라 다시 만들지 않음: %s") % target.name)
                if not self.dry:
                    prev = dict(prev)
                    prev["tiro_updated_at"] = note.get("updatedAt")   # 같은 변경을 다음 실행에 또 알리지 않음
                    prev["kept_user_copy"] = True
                    self.ledger[guid] = prev
                    self._persist()
                return
            kind = "updated"
        else:
            kind = "saved"
        self.pending.pop(guid, None)
        if self.dry:
            self.res[kind] += 1
            self.messages.append("(미리 보기) %s: %s" % ("다시 저장" if kind == "updated" else "저장", target.name))
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(str(target), "wb") as f:
            f.write(data)
        self.ledger[guid] = {"status": "saved", "path": target.name, "sha256": sha_bytes(data),
                             "tiro_updated_at": note.get("updatedAt"), "saved_at": iso(now)}
        self._persist()
        self.res[kind] += 1

    def _persist(self) -> None:
        """파일을 쓸 때마다 장부를 바로 남긴다 — 중간에 멈춰도 쓴 파일이 «손댄 파일»로 오판되지 않게."""
        if not self.dry:
            write_json(p_ledger(), self.ledger)

    @staticmethod
    def _short(title: str) -> str:
        return (title[:40] + "…") if len(title) > 40 else title

    def recheck_pending(self, now: dt.datetime, seen: set) -> None:
        for guid in list(self.pending):
            if guid in seen:
                continue
            try:
                self.process(self.client.note(guid), now)
            except NotFound:
                self.pending.pop(guid, None)

    def save(self) -> None:
        if self.dry:
            return
        write_json(p_ledger(), self.ledger)
        self.state["pending"] = self.pending
        write_json(p_state(), self.state)


def print_result(kind: str, run: Run) -> None:
    r = run.res
    print("[km-tiro %s] 저장 %d · 다시 저장 %d · 이미 있음 %d · 기다림 %d · 잠김 %d · 손댄 파일 보존 %d · 실패 %d" % (
        kind, r["saved"], r["updated"], r["skipped"], r["waiting"], r["locked"], r["conflict"], r["failed"]))
    if run.redacted:
        print("  가린 값: " + ", ".join("%s %d" % (k, v) for k, v in sorted(run.redacted.items())))
    for m in run.messages:
        print("  - " + m)
    print("  저장 폴더: %s" % run.out_dir)
    log_line("%s %s redacted=%s calls=%d" % (kind, json.dumps(r, ensure_ascii=False), json.dumps(run.redacted), run.client.calls))


def run_status(run: Run) -> int:
    return EXIT_PARTIAL if (run.res["failed"] or run.res["locked"] or run.res["conflict"]) else EXIT_OK


# ───────────────────────── 하위 명령 ─────────────────────────
def cmd_setup(a) -> int:
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(read_json(p_config(), {}))
    if a.vault:
        cfg["vault_path"] = str(Path(a.vault).expanduser().resolve())
    if not cfg.get("vault_path"):
        raise ConfigError("--vault 로 볼트 경로를 주세요.")
    vault = Path(cfg["vault_path"])
    if not vault.is_dir():
        raise ConfigError("볼트 폴더가 없습니다: %s" % vault)
    for k in ("folder", "key_source", "key_env", "workspace", "participants", "summary_locale"):
        v = getattr(a, k, None)
        if v:
            cfg[k] = v
    if a.default_days:
        cfg["default_days"] = a.default_days
    if a.redact:
        cfg["redact"] = a.redact == "on"
    if a.redact_rules is not None:
        rules = [x.strip() for x in a.redact_rules.split(",") if x.strip()]
        bad = [x for x in rules if x not in REDACT_RULES_ALL]
        if bad:
            raise ConfigError("모르는 가리기 갈래: %s (쓸 수 있는 것: %s)" % (",".join(bad), ",".join(REDACT_RULES_ALL)))
        cfg["redact_rules"] = rules
    if a.transcript:
        cfg["transcript"] = a.transcript == "on"
    if Path(cfg["folder"]).is_absolute() or ".." in Path(cfg["folder"]).parts:
        raise ConfigError("--folder 는 볼트 안 상대 경로로 주세요(예: Tiro 또는 Meetings/Tiro).")
    home = km_home()
    (home / "bin").mkdir(parents=True, exist_ok=True)
    (vault / cfg["folder"]).mkdir(parents=True, exist_ok=True)
    me = Path(__file__).resolve()
    dst = home / "bin" / "km_tiro.py"
    if not (dst.exists() and dst.resolve() == me):
        shutil.copyfile(str(me), str(dst))
    write_json(p_config(), cfg)
    print("설정을 저장했습니다: %s" % p_config())
    print("  볼트: %s" % vault)
    print("  저장 폴더: %s" % (vault / cfg["folder"]))
    print("  키 자리: %s" % ("환경변수 " + cfg["key_env"] if cfg["key_source"] == "env" else "파일 " + str(p_key())))
    print("  가리기: %s (%s)" % ("켜짐" if cfg["redact"] else "꺼짐", ",".join(cfg["redact_rules"]) if cfg["redact"] else "-"))
    print("  참석자: %s · 전사: %s · 처음 가져올 기간: 최근 %d일" % (cfg["participants"], "넣음" if cfg["transcript"] else "뺌", cfg["default_days"]))
    print("  실행 파일 사본: %s" % dst)
    if cfg["key_source"] == "file" and not p_key().exists():
        print("다음: 본인 터미널에서 키를 넣으세요 →  python3 \"%s\" set-key" % dst)
    return EXIT_OK


def cmd_set_key(a) -> int:
    if sys.stdin.isatty():
        key = getpass.getpass("티로 API 키(입력은 화면에 안 보입니다): ").strip()
    else:
        key = sys.stdin.readline().strip()
    if "." not in key:
        raise ConfigError("키 꼴이 맞지 않습니다(점 앞뒤 전체가 필요). 저장하지 않았습니다.")
    path = p_key()
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(key + "\n")
        os.chmod(str(path), 0o600)
    else:
        path.write_text(key + "\n", encoding="utf-8")
    cfg = read_json(p_config(), None)
    if cfg is not None and cfg.get("key_source") != "file":
        cfg["key_source"] = "file"
        write_json(p_config(), cfg)
    print("키를 저장했습니다: %s (권한 600%s)" % (path, " — 윈도는 사용자 폴더 권한을 따릅니다" if os.name == "nt" else ""))
    return EXIT_OK


def _client(cfg: dict) -> Client:
    return Client(load_key(cfg))


def cmd_check(a) -> int:
    cfg = load_config()
    ws = _client(cfg).workspaces()
    print("키 확인 성공 — 볼 수 있는 워크스페이스 %d 개" % len(ws))
    return EXIT_OK


def cmd_workspaces(a) -> int:
    cfg = load_config()
    for i, w in enumerate(_client(cfg).workspaces(), 1):
        print("%d. %s  (guid: %s)" % (i, w.get("name") or "-", w.get("guid")))
    return EXIT_OK


def _window(a, cfg) -> tuple:
    now = now_utc()
    if getattr(a, "to", None) and not getattr(a, "from_", None):
        raise ConfigError("--to 는 --from 과 함께 씁니다(예: --from 2026-11-01 --to 2026-11-30).")
    if getattr(a, "from_", None):
        start = parse_time(a.from_)
        end = parse_time(a.to) if a.to else None
        if not start or (a.to and not end):
            raise ConfigError("날짜 꼴은 YYYY-MM-DD 입니다.")
        if end and len(a.to.strip()) == 10:
            end = end + dt.timedelta(days=1)      # --to 날짜 = 그날 끝까지
        return start, end
    days = getattr(a, "days", None) or cfg.get("default_days", 7)
    return now - dt.timedelta(days=int(days)), None


def cmd_list(a) -> int:
    cfg = load_config()
    client = _client(cfg)
    start, end = _window(a, cfg)
    ledger = read_json(p_ledger(), {})
    notes = []
    for ws in resolve_workspaces(client, cfg):
        notes += client.notes(ws, start, end, limit=a.limit)
    notes.sort(key=lambda n: n.get("recordingStartAt") or n.get("createdAt") or "", reverse=True)
    rules = cfg.get("redact_rules") if cfg.get("redact", True) else []
    if not notes:
        print("이 기간에 노트가 없습니다.")
    for i, n in enumerate(notes[: a.limit], 1):
        when = note_time(n)
        mins = round((n.get("recordingDurationSeconds") or 0) / 60)
        st = (ledger.get(n.get("guid")) or {}).get("status") or "새 노트"
        st = {"saved": "가져옴", "locked": "잠김"}.get(st, st)
        title, _ = redact(n.get("title") or "제목 없음", rules)
        print("%d. %s · %d분 · %s · [%s] · %s" % (
            i, when.astimezone().strftime("%Y-%m-%d %H:%M") if when else "-", mins, title, st, n.get("guid")))
    return EXIT_OK


def cmd_sync(a) -> int:
    cfg = load_config()
    state = read_json(p_state(), {})
    now = now_utc()
    if a.scheduled and state.get("next_retry_at"):
        nxt = parse_time(state["next_retry_at"])
        if nxt and now < nxt:
            log_line("sync skipped (backoff until %s)" % state["next_retry_at"])
            print("이전 실패로 %s 까지 쉬는 중 — 건너뜀" % state["next_retry_at"])
            return EXIT_OK
    client = _client(cfg)
    run = Run(cfg, client)
    since = parse_time(state.get("since"))
    start = (since - dt.timedelta(hours=LOOKBACK_HOURS)) if since else now - dt.timedelta(days=int(cfg.get("default_days", 7)))
    try:
        seen = set()
        for ws in resolve_workspaces(client, cfg):
            for n in client.notes(ws, start):
                seen.add(n.get("guid"))
                try:
                    run.process(n, now)
                except NotFound:
                    run.res["failed"] += 1
        run.recheck_pending(now, seen)
        # 여기까지 오류 없이 왔을 때만 기준 시각을 이번 실행 시작으로 옮긴다
        run.state.update({"since": iso(now), "fail_count": 0, "next_retry_at": None, "last_run": iso(now),
                          "last_result": json.dumps(run.res, ensure_ascii=False)})
    except NetError as e:
        fails = int(state.get("fail_count", 0)) + 1
        run.state["fail_count"] = fails
        run.state["next_retry_at"] = iso(now + dt.timedelta(seconds=BACKOFF_S[min(fails, len(BACKOFF_S)) - 1]))
        run.state["last_run"] = iso(now)
        run.state["last_result"] = "fail: " + str(e)
        log_line("sync fail %s" % e)
        raise
    except TiroError as e:
        run.state["last_run"] = iso(now)
        run.state["last_result"] = "fail: " + str(e)
        raise
    finally:
        run.save()      # 어떤 경우든 장부·대기 목록은 남김(기준 시각은 위 성공 줄에서만 바뀜)
    print_result("sync", run)
    return run_status(run)


def cmd_pull(a) -> int:
    cfg = load_config()
    client = _client(cfg)
    run = Run(cfg, client, dry=a.dry_run)
    now = now_utc()
    if not a.note and not (a.days or a.from_):
        raise ConfigError("기간(--days N 또는 --from YYYY-MM-DD [--to YYYY-MM-DD])이나 --note 를 주세요.")
    try:
        if a.note:
            for g in a.note:
                try:
                    run.process(client.note(g), now)
                except NotFound:
                    run.res["failed"] += 1
                    run.messages.append("노트를 찾지 못함: %s" % g)
        else:
            start, end = _window(a, cfg)
            for ws in resolve_workspaces(client, cfg):
                for n in client.notes(ws, start, end):
                    try:
                        run.process(n, now)
                    except NotFound:
                        run.res["failed"] += 1
    finally:
        run.save()   # 중간에 멈춰도 장부는 남김 · since 는 건드리지 않음(골라 가져오기는 증분 기준과 따로)
    print_result("pull" + (" 미리 보기" if a.dry_run else ""), run)
    return run_status(run)


def cmd_status(a) -> int:
    cfg = read_json(p_config(), None)
    if cfg is None:
        print("설정 없음 — `/km:tiro setup` 부터 하세요. (설정 자리: %s)" % p_config())
        return EXIT_CONFIG
    full = dict(DEFAULT_CONFIG)
    full.update(cfg)
    st = read_json(p_state(), {})
    led = read_json(p_ledger(), {})
    if full["key_source"] == "file":
        has = p_key().exists()
        key_msg = "파일 %s · %s%s" % (p_key(), "있음" if has else "없음",
                                    "" if (not has or key_file_mode_ok(p_key())) else " · 권한 넓음(chmod 600 필요)")
    else:
        key_msg = "환경변수 %s · 이 셸에 %s" % (full["key_env"], "있음" if os.environ.get(full["key_env"]) else "없음")
    counts = {}
    for v in led.values():
        counts[v.get("status")] = counts.get(v.get("status"), 0) + 1
    print("[km-tiro 상태]")
    print("  저장 폴더: %s" % (Path(full["vault_path"]) / full["folder"]))
    print("  키: %s" % key_msg)
    print("  가리기: %s · 참석자: %s · 전사: %s" % ("켜짐" if full["redact"] else "꺼짐", full["participants"], "넣음" if full["transcript"] else "뺌"))
    print("  마지막 실행: %s · 결과: %s" % (st.get("last_run") or "-", st.get("last_result") or "-"))
    print("  지난번 기준 시각: %s · 연속 실패: %s%s" % (st.get("since") or "-", st.get("fail_count", 0),
                                              (" · 다음 재시도 " + st["next_retry_at"]) if st.get("next_retry_at") else ""))
    print("  가져온 노트 %d · 잠긴 노트 %d · 기다리는 노트 %d" % (counts.get("saved", 0), counts.get("locked", 0), len(st.get("pending") or {})))
    return EXIT_OK


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="km_tiro.py", description="티로 회의 기록을 볼트로 가져오기 (LLM 호출 없음)")
    ap.add_argument("--version", action="version", version=VERSION)
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("setup")
    s.add_argument("--vault")
    s.add_argument("--folder")
    s.add_argument("--key-source", dest="key_source", choices=["env", "file"])
    s.add_argument("--key-env", dest="key_env")
    s.add_argument("--workspace")
    s.add_argument("--redact", choices=["on", "off"])
    s.add_argument("--redact-rules", dest="redact_rules")
    s.add_argument("--participants", choices=["count", "names", "off"],
                   help="count=인원 수만 · names=참석자 명단과 화자 이름 · off=안 적음 (count·off 는 전사 화자를 «화자 1·2…»로)")
    s.add_argument("--transcript", choices=["on", "off"])
    s.add_argument("--summary-locale", dest="summary_locale")
    s.add_argument("--default-days", dest="default_days", type=int)
    sub.add_parser("set-key")
    sub.add_parser("check")
    sub.add_parser("workspaces")
    li = sub.add_parser("list")
    li.add_argument("--days", type=int)
    li.add_argument("--from", dest="from_")
    li.add_argument("--to")
    li.add_argument("--limit", type=int, default=50)
    sy = sub.add_parser("sync")
    sy.add_argument("--scheduled", action="store_true")
    pu = sub.add_parser("pull")
    pu.add_argument("--days", type=int)
    pu.add_argument("--from", dest="from_")
    pu.add_argument("--to")
    pu.add_argument("--note", action="append")
    pu.add_argument("--dry-run", dest="dry_run", action="store_true")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    handlers = {"setup": cmd_setup, "set-key": cmd_set_key, "check": cmd_check, "workspaces": cmd_workspaces,
                "list": cmd_list, "sync": cmd_sync, "pull": cmd_pull, "status": cmd_status}
    if not a.cmd:
        return cmd_status(a)
    try:
        return handlers[a.cmd](a)
    except TiroError as e:
        print("오류: %s" % e, file=sys.stderr)
        log_line("error %s %s" % (a.cmd, e))
        return e.exit_code


if __name__ == "__main__":
    sys.exit(main())
