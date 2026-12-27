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
import contextlib
import datetime as dt
import errno
import getpass
import hashlib
import json
import os
import plistlib
import re
import shlex
import shutil
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import km_swap  # noqa: E402 — 노트를 바꾸거나 놓는 함수는 거기 하나 · setup 이 이 대본과 함께 베낀다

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


class Broken(ConfigError):
    """있는데 못 읽는 파일 — «없음»으로 여기면 기본값이나 빈 장부로 덮는다."""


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
    """설정 · 장부 · 상태 · 예약 기록을 읽는다. 없으면 default · 있는데 못 읽거나 꼴이 틀리면 Broken — 부르는 쪽은 아무것도 바꾸기 앞에 부른다."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            return data
        why = "{ } 로 묶은 꼴이 아닙니다"
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as e:
        why = "%d번째 줄이나 그 바로 앞이 JSON 꼴이 아닙니다(쉼표 · 따옴표 · 괄호를 보세요)" % e.lineno
    except (OSError, ValueError) as e:
        why = "파일을 읽지 못했습니다(%s)" % type(e).__name__
    raise Broken("%s — %s. 덮어쓰지 않았습니다. 고친 뒤 다시 하세요. 고칠 수 없으면 이 파일의 이름을 바꿔 두고 다시 하세요." % (path, why))


_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)


def ensure_dir(path: Path) -> None:
    """설정 홈과 그 아래 폴더는 나만 읽게(0700) 만든다."""
    path.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        for d in (km_home(), path):
            try:
                if d == km_home() or km_home() in d.parents:
                    os.chmod(str(d), 0o700)
            except OSError:
                pass


def write_json(path: Path, data) -> None:
    ensure_dir(path.parent)
    _swap_in(path, json.dumps(data, ensure_ascii=False, indent=2))


def _swap_in(path: Path, text: str) -> None:
    """나만 읽는(0600) 임시 파일에 다 쓴 뒤 바꿔치기. 임시 이름은 프로세스마다 달라 두 창이 서로의 것을 지우거나 섞지 않는다."""
    tmp = path.with_name("%s.%d.%s.tmp" % (path.name, os.getpid(), os.urandom(4).hex()))
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | _NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(str(tmp), str(path))
    except BaseException:
        os.unlink(str(tmp))
        raise


TURN_WAIT_S = 30


@contextlib.contextmanager
def turn():
    """설정 · 잠금 · 예약을 «다시 보고 고치는» 토막을 한 번에 한 프로세스만 — 설정 홈 폴더에 거는 잠금(죽으면 저절로 풀림 · 30초까지 기다림).
    이 대본은 혼자 복사되어 돌아 km_where.locked 를 못 부른다. 폴더에 걸 수 없는 디스크면 안에 둔 파일에, 그것도 안 되면 하지 않고 말한다.
    다른 창이 쥐고 있는 것은 «걸 수 없음»이 아니다: 다른 자리로 넘어가지 않고, 30초를 기다려도 안 놓으면 멈춘다."""
    home = km_home()
    ensure_dir(home)
    fd, end = None, time.monotonic() + TURN_WAIT_S
    try:
        for name in (None, ".turn"):
            try:
                fd = os.open(str(home / name), os.O_RDWR | os.O_CREAT | _NOFOLLOW, 0o600) if name else os.open(str(home), os.O_RDONLY)
            except OSError:
                continue
            while fd is not None:
                try:
                    if os.name == "nt":
                        import msvcrt
                        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError as e:
                    if e.errno not in (errno.EWOULDBLOCK, errno.EAGAIN, errno.EACCES):   # 이 자리에는 걸 수 없다
                        os.close(fd)
                        fd = None
                    elif time.monotonic() > end:
                        raise ConfigError("다른 창이 티로 설정이나 예약을 고치고 있어 손대지 않았습니다(%s). 잠시 뒤에 다시 하세요." % home)
                    else:
                        time.sleep(0.05)
            if fd is not None:
                break
        if fd is None:
            raise ConfigError("동시에 고치는 것을 막을 잠금을 걸 수 없어 손대지 않았습니다(%s)." % home)
        yield
    finally:
        if fd is not None:
            os.close(fd)


def write_config(cfg: dict, seen) -> None:
    """설정을 적는다 — seen(고치기 앞에 읽은 것) 뒤에 다른 창이 고쳤으면 덮지 않는다."""
    with turn():
        if read_json(p_config(), None) != seen:
            raise ConfigError("그 사이에 다른 창이 티로 설정을 바꿨습니다. 덮지 않았으니 다시 하세요.")
        write_json(p_config(), cfg)


def log_line(msg: str) -> None:
    """기록은 세팅으로 만든 홈 폴더가 있을 때만 남긴다(세팅 전 status·check·sync 가 빈 폴더를 만들지 않게)."""
    try:
        if not km_home().is_dir():
            return
        p = p_log()
        ensure_dir(p.parent)
        fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_APPEND | _NOFOLLOW, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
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
        detail = self.get("/v1/external/notes/%s/summaries/%s" % (g, urllib.parse.quote(str(pick.get("id")), safe="")))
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
    ("email", "메일", r"(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]{1,64}[@＠][A-Za-z0-9.\-]{1,253}\.[A-Za-z]{2,24}(?![A-Za-z])", None),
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
        self.vault = Path(cfg["vault_path"]).expanduser()
        self.out_dir = self.vault / cfg.get("folder", "Tiro")
        self.res = {"saved": 0, "updated": 0, "skipped": 0, "waiting": 0, "locked": 0, "conflict": 0, "failed": 0}
        self.redacted = {}
        self.messages = []
        self.kept = []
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
        if os.path.islink(str(target)):
            # 링크(끊긴 것 포함)를 따라가면 볼트 밖에 쓸 수 있다 — 쓰지 않고 «손댄 파일»로 센다
            self.res["conflict"] += 1
            self.pending.pop(guid, None)
            self.messages.append("링크 파일이라 쓰지 않음: %s" % target.name)
            return
        if target.exists() or was_saved:
            disk = sha_bytes(target.read_bytes()) if target.exists() else None
            if disk not in (prev.get("sha256"), sha_bytes(data)):      # 뒤의 것 = 앞 실행이 놓고 장부에 적기 앞에 멈춤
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
        kept, why = None, ""
        try:
            if kind == "saved":
                put = km_swap.place(str(target), data, tail=" ")
                if put is None:
                    why = "쓰지 못함(그 자리에 다른 파일·링크): %s" % target.name
                else:
                    target = Path(put)
            else:
                how, kept = km_swap.swap(str(target), data, lambda b: b == data or sha_bytes(b) == prev.get("sha256"), str(self.vault))
                if how == "changed":
                    why = "손댄 파일이라 덮어쓰지 않음: %s" % target.name
                elif how == "no":
                    self._beside(guid, prev, note, target, data, now)
                    return
        except FileNotFoundError:
            why = "옮기거나 지운 파일이라 다시 만들지 않음: %s" % target.name
        except OSError as e:      # 디스크가 참 · 권한 없음 — 다음에 다시 본다
            why = "쓰지 못함: %s (%s)" % (target.name, e.strerror or type(e).__name__)
            self.pending[guid] = {"why": "write", "since": iso(now)}
        if kept:
            self.kept.append(kept)
            if why:
                self.messages.append("바꾸는 사이에 저장된 글을 남겨 둠: %s" % kept)
        if why:
            self.res["conflict"] += 1
            self.messages.append(why)
            return
        self.ledger[guid] = {"status": "saved", "path": target.name, "sha256": sha_bytes(data),
                             "tiro_updated_at": note.get("updatedAt"), "saved_at": iso(now)}
        self._persist()
        self.res[kind] += 1

    def _beside(self, guid: str, prev: dict, note: dict, target: Path, data: bytes, now: dt.datetime) -> None:
        """원래 노트를 안전하게 바꿀 수 없는 디스크 · 컴퓨터 — 노트에 손대지 않고 새 글을 다른 이름으로 곁에 놓는다. 같은 판은 한 번만."""
        when, put = now.astimezone().strftime("%Y-%m-%d %H%M%S"), None
        while put is None:      # 같은 초에 놓은 것이 있으면 다른 이름으로
            put = km_swap.place(str(target.with_name(km_swap.fit(target.stem, " (티로에서 바뀜 %s)" % when) + ".md")), data, tail=" ")
            when += "-" + os.urandom(2).hex()
        self.ledger[guid] = {**prev, "tiro_updated_at": note.get("updatedAt")}
        self._persist()
        self.res["updated"] += 1
        self.messages.append("이 디스크에서는 있는 노트를 안전하게 바꿀 수 없어 그대로 두고, 바뀐 글을 따로 놓음: %s" % os.path.basename(put))

    def earlier(self) -> None:
        """앞 실행이 남긴 원래 파일에 그 뒤로 저장된 글이 있으면 알린다. 지우거나 옮기지 않는다."""
        for text, path in km_swap.changed(str(self.vault), str(self.out_dir)):
            self.messages.append(text)
            if not self.dry:
                self.kept.append(path)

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
    if run.res["updated"] and run.kept:
        print("  - 바꾼 노트의 앞 글은 지우지 않고 남겨 둠: %s" % (run.vault / km_swap.KEEP))
    print("  저장 폴더: %s" % run.out_dir)
    km_swap.told(*run.kept)
    log_line("%s %s redacted=%s calls=%d" % (kind, json.dumps(r, ensure_ascii=False), json.dumps(run.redacted), run.client.calls))


def run_status(run: Run) -> int:
    return EXIT_PARTIAL if (run.res["failed"] or run.res["locked"] or run.res["conflict"]) else EXIT_OK


# ───────────────────────── 겹침 막기 ─────────────────────────
LOCK_STALE_S = 2 * 3600


class Busy(Exception):
    pass


class RunLock:
    """가져오기 두 개가 동시에 장부를 쓰지 않게 한다(예약 실행과 손 실행이 겹칠 때). 2시간 넘은 잠금은 끊긴 것으로 보고 치운다."""

    def __init__(self):
        self.path = km_home() / "sync.lock"
        self.fd = None

    def _stale(self) -> bool:
        try:
            age = time.time() - self.path.stat().st_mtime
            who = self.path.read_text(encoding="utf-8").strip()
            pid = int(who or "0")
        except (OSError, ValueError):
            return True
        if age >= (LOCK_STALE_S if who else 60):      # 빈 것 = 번호를 적기 앞에 끊긴 실행이 남긴 것
            return True
        if pid > 0 and os.name != "nt":
            try:
                os.kill(pid, 0)          # 잠근 프로세스가 아직 있는지만 묻는다(신호 안 보냄)
            except ProcessLookupError:
                return True              # 멈춘 실행이 남긴 잠금
            except OSError:
                return False
        return False

    def __enter__(self):
        with turn():   # 끊긴 잠금을 두 프로세스가 함께 치우다 서로의 새 잠금을 지우지 않게
            return self._take()

    def _take(self):
        for _ in range(2):
            try:
                self.fd = os.open(str(self.path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                if not self._stale():
                    raise Busy(str(self.path))
                try:
                    self.path.unlink()
                except OSError:
                    pass
                continue
            except OSError as e:
                raise ConfigError("잠금 파일을 만들 수 없습니다(%s): %s" % (self.path, e))
            try:
                os.write(self.fd, str(os.getpid()).encode())
            except OSError as e:      # 번호 없는 잠금을 두고 가면 끝난 뒤에도 안 풀린다
                os.close(self.fd)
                self.fd = None
                self.path.unlink()
                raise ConfigError("잠금 파일에 쓸 수 없습니다(%s): %s" % (self.path, e))
            return self
        raise Busy(str(self.path))

    def __exit__(self, *exc):
        if self.fd is not None:
            os.close(self.fd)
            try:
                with turn():
                    if self.path.read_text(encoding="utf-8").strip() == str(os.getpid()):   # 2시간이 넘어 다른 실행이 넘겨받았으면 그쪽 것이다
                        self.path.unlink()
            except (OSError, ValueError, ConfigError):
                pass
        return False


# ───────────────────────── 시간마다 자동(컴퓨터 예약) ─────────────────────────
AUTO_MIN_MINUTES = 5
AUTO_LABEL_MAC = "com.km-tiro.sync"
AUTO_LABEL_OTHER = "km-tiro-sync"
_LABEL_TAIL = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
LABEL_PREFIX = {"mac": "com.km-tiro."}       # 그 밖 운영체제 = "km-tiro-"
PLATFORMS = ["mac", "linux-cron", "linux-systemd", "windows"]


def auto_platform(given: str | None = None) -> str:
    if given:
        return given
    if sys.platform == "darwin":
        return "mac"
    if os.name == "nt":
        return "windows"
    return "linux-systemd" if shutil.which("systemctl") else "linux-cron"


def auto_label(platform: str, given: str | None = None) -> str:
    label = given or (AUTO_LABEL_MAC if platform == "mac" else AUTO_LABEL_OTHER)
    prefix = LABEL_PREFIX.get(platform, "km-tiro-")
    if not label.startswith(prefix) or not _LABEL_TAIL.match(label[len(prefix):]):
        raise ConfigError("예약 이름은 «%s» 로 시작하고 뒤는 영문·숫자·. _ - 1~64자입니다(남의 예약을 건드리지 않게)." % prefix)
    return label


def auto_python(given: str | None = None) -> str:
    """예약이 부를 파이썬. 맥 기본 파이썬(개발자 도구 안 실제 경로)은 판이 바뀌어도 그대로인 /usr/bin/python3 로 적는다."""
    if given:
        if not os.path.isabs(given) or not os.path.isfile(given):
            raise ConfigError("--python 은 있는 파이썬 파일의 전체 경로로 주세요(예: /usr/bin/python3).")
        return given
    exe = sys.executable or "python3"
    real = os.path.realpath(exe)
    if sys.platform == "darwin" and os.path.exists("/usr/bin/python3") and (
            "/Library/Developer/CommandLineTools/" in real or "/Xcode" in real):
        return "/usr/bin/python3"
    if os.name == "nt":
        w = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(w):
            return w          # 예약 실행 때 검은 창이 뜨지 않게
    return exe


def auto_paths(home: Path, label: str) -> dict:
    return {
        "script": str(home / "bin" / "km_tiro.py"),
        "out": str(home / "logs" / "auto.out.log"),
        "err": str(home / "logs" / "auto.err.log"),
        "plist": str(Path.home() / "Library" / "LaunchAgents" / (label + ".plist")),
        "service": str(Path.home() / ".config" / "systemd" / "user" / (label + ".service")),
        "timer": str(Path.home() / ".config" / "systemd" / "user" / (label + ".timer")),
    }


KM_MARK = "# km-tiro: made by km_tiro.py auto"


def plist_is_ours(path: Path) -> bool:
    try:
        d = plistlib.loads(path.read_bytes())
    except Exception:
        return False
    if not isinstance(d, dict):
        return False
    args = d.get("ProgramArguments") or []
    env = d.get("EnvironmentVariables") or {}
    return (isinstance(args, list) and any(isinstance(x, str) and x.endswith("km_tiro.py") for x in args)
            and isinstance(env, dict) and "KM_TIRO_HOME" in env)


def unit_is_ours(path: Path) -> bool:
    try:
        t = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return KM_MARK in t and (path.suffix != ".service" or "km_tiro.py" in t)


def cron_mark(label: str, home: Path) -> str:
    """cron 줄 끝 표시 = 이름 + 설치 자리(KM_TIRO_HOME) 지문 8자. 다른 자리의 같은 이름 줄은 남의 줄로 본다.
    해시 없는 옛 꼴(«# km-tiro:<이름>»)은 이 판 전 배포가 없어 받지 않는다 — 남의 줄처럼 그대로 둔다."""
    h = hashlib.sha256(os.path.abspath(str(home)).encode("utf-8")).hexdigest()[:8]
    return "# km-tiro:%s:%s" % (label, h)


def _guard_ours(platform: str, label: str, home: Path) -> None:
    """지우거나 덮기 전: 그 자리에 있는 것이 우리가 만든 것인지 본다. 아니면 손대지 않고 멈춘다."""
    p = auto_paths(home, label)
    files = {"mac": [p["plist"]], "linux-systemd": [p["service"], p["timer"]]}.get(platform, [])
    for f in files:
        if os.path.islink(f):
            raise ConfigError("예약 파일 자리가 링크라서 손대지 않았습니다: %s" % f)
    if platform == "mac":
        if Path(p["plist"]).exists() and not plist_is_ours(Path(p["plist"])):
            raise ConfigError("같은 이름의 예약 파일이 있지만 km-tiro 가 만든 것이 아니라 손대지 않았습니다: %s" % p["plist"])
        rc, out = _run(["launchctl", "list", label])          # 다른 자리 plist 로 이미 올라가 있는 같은 이름
        if rc == 0 and "km_tiro.py" not in out:
            raise ConfigError("같은 이름(%s)으로 이미 올라가 있는 예약이 km-tiro 가 만든 것이 아니라 손대지 않았습니다." % label)
    if platform == "linux-systemd":
        for f in (p["service"], p["timer"]):
            if Path(f).exists() and not unit_is_ours(Path(f)):
                raise ConfigError("같은 이름의 systemd 파일이 있지만 km-tiro 가 만든 것이 아니라 손대지 않았습니다: %s" % f)
        for unit, mine in ((label + ".timer", p["timer"]), (label + ".service", p["service"])):
            rc, out = _run(["systemctl", "--user", "show", "-p", "FragmentPath", "--value", unit])
            frag = out.strip() if rc == 0 else ""
            if frag and os.path.abspath(frag) != os.path.abspath(mine):
                raise ConfigError("같은 이름의 systemd 단위가 다른 자리(%s)에 있어 손대지 않았습니다." % frag)
    if platform == "windows":
        rc, out = _run(["schtasks", "/Query", "/TN", label, "/XML"])
        if rc == 0 and "km_tiro.py" not in out:
            raise ConfigError("같은 이름의 작업이 있지만 km-tiro 가 만든 것이 아니라 손대지 않았습니다: %s" % label)


def launchd_plist(label: str, py: str, home: Path, minutes: int) -> bytes:
    p = auto_paths(home, label)
    return plistlib.dumps({
        "Label": label,
        "ProgramArguments": [py, "-I", "-B", p["script"], "sync", "--scheduled"],
        "EnvironmentVariables": {"KM_TIRO_HOME": str(home)},
        "StartInterval": int(minutes) * 60,
        "RunAtLoad": True,
        "ProcessType": "Background",
        "StandardOutPath": p["out"],
        "StandardErrorPath": p["err"],
    })


def cron_schedule(minutes: int) -> str:
    m = int(minutes)
    if m < 60 and 60 % m == 0:
        return "*/%d * * * *" % m
    if m % 60 == 0 and 24 % (m // 60) == 0:
        h = m // 60
        return "0 0 * * *" if h == 24 else "0 */%d * * *" % h
    raise ConfigError("cron 은 간격을 60을 나누는 분(5·10·15·20·30분)이나 24를 나누는 시간(1·2·3·4·6·8·12·24시간)으로만 고를 수 있습니다.")


def cron_line(label: str, py: str, home: Path, minutes: int) -> str:
    p = auto_paths(home, label)
    for v in (py, str(home)):
        if "%" in v or "\n" in v:
            raise ConfigError("cron 줄에 쓸 수 없는 글자(%·줄바꿈)가 경로에 있습니다: " + v)
    for v in (p["out"], p["err"]):
        if "%" in v or "\n" in v:
            raise ConfigError("cron 줄에 쓸 수 없는 글자(%·줄바꿈)가 경로에 있습니다: " + v)
    return "%s KM_TIRO_HOME=%s %s -I -B %s sync --scheduled >> %s 2>> %s %s" % (
        cron_schedule(minutes), shlex.quote(str(home)), shlex.quote(py), shlex.quote(p["script"]),
        shlex.quote(p["out"]), shlex.quote(p["err"]), cron_mark(label, home))


def _cron_lines(text: str) -> list:
    lines = text.split("\n")          # splitlines 는 \x0c 같은 글자에서도 끊어 남의 줄을 망가뜨림
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def cron_ours(text: str, label: str, home: Path) -> list:
    """crontab 글에서 이 설치의 이 예약 줄들."""
    mark = cron_mark(label, home)
    return [l for l in _cron_lines(text) if l.rstrip().endswith(mark)]


def cron_left(label: str, home: Path, line: str | None = None) -> bool:
    """crontab 에서 사용자가 직접 할 일을 말한다 → 할 일이 남았나. 읽고 다시 저장하는 사이에 다른 편집을 지울 수 있어 KM 은 crontab 을 쓰지 않는다."""
    have = cron_ours(_crontab_read(), label, home)
    old, new = [l for l in have if l != line], [line] if line and line not in have else []
    if old or new:
        print("KM 은 crontab 을 고치지 않습니다. 터미널에서 `crontab -e` 로 열어 직접 해 주세요.")
        for word, rows in (("지울 줄", old), ("넣을 줄", new)):
            for l in rows:
                print("  %s: %s" % (word, l))
    return bool(old or new)


def _crontab_read() -> str:
    """지금 crontab 글. «crontab 없음»만 빈 글로 보고, 그 밖의 실패는 멈춘다(남의 줄을 지우지 않게)."""
    rc, out = _run(["crontab", "-l"])
    if rc == 0:
        return out
    if rc == 127:
        raise ConfigError("crontab 명령이 없습니다. cron 을 설치하거나 --platform linux-systemd 를 쓰세요.")
    if rc == 1 and "no crontab" in out.lower():
        return ""
    raise ConfigError("지금 crontab 을 읽지 못해 손대지 않았습니다(코드 %d): %s" % (rc, out.strip()[:200]))


def _write_sched_file(path: Path, data: bytes) -> None:
    """예약 파일 쓰기: 링크면 거절 · 임시 파일(O_EXCL|O_NOFOLLOW)에 쓰고 이름 바꾸기 — 링크 너머 파일을 자르지 않는다."""
    if os.path.islink(str(path)):
        raise ConfigError("예약 파일 자리가 링크라서 쓰지 않았습니다: %s" % path)
    tmp = path.with_name(".%s.km-tiro-%d.tmp" % (path.name, os.getpid()))
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | _NOFOLLOW, 0o644)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(str(tmp), str(path))
    except BaseException:
        try:
            os.unlink(str(tmp))
        except OSError:
            pass
        raise


def _sd_quote(v: str, exec_line: bool = False) -> str:
    """systemd 값 따옴표. %(지정자)는 %% 로, 실행 줄의 $(변수)는 $$ 로 막는다."""
    v = v.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
    if exec_line:
        v = v.replace("$", "$$")
    return '"' + v + '"'


def systemd_units(label: str, py: str, home: Path, minutes: int) -> tuple:
    p = auto_paths(home, label)
    for v in (py, str(home)):
        if "\n" in v or "\r" in v:
            raise ConfigError("systemd 값에 줄바꿈이 든 경로는 쓸 수 없습니다: %r" % v)
    service = "\n".join([
        KM_MARK, "[Unit]", "Description=km-tiro: Tiro meeting import (no LLM)", "",
        "[Service]", "Type=oneshot",
        "Environment=%s" % _sd_quote("KM_TIRO_HOME=" + str(home)),
        "ExecStart=%s -I -B %s sync --scheduled" % (_sd_quote(py, True), _sd_quote(p["script"], True)), ""])
    timer = "\n".join([
        KM_MARK, "[Unit]", "Description=km-tiro: run every %d minutes" % minutes, "",
        "[Timer]", "OnActiveSec=1min", "OnBootSec=2min", "OnUnitActiveSec=%dmin" % minutes,
        "Unit=%s.service" % label, "",
        "[Install]", "WantedBy=timers.target", ""])
    return service, timer


def schtasks_create_args(label: str, py: str, home: Path, minutes: int, replace: bool = False) -> list:
    p = auto_paths(home, label)
    if str(home) != str(Path.home() / ".km-tiro"):
        raise ConfigError("윈도 작업 스케줄러는 환경변수를 넘기지 못해 기본 자리(사용자 폴더\\.km-tiro)만 씁니다. KM_TIRO_HOME 을 지우고 다시 세팅하세요.")
    tr = '"%s" -I -B "%s" sync --scheduled' % (py, p["script"])
    if len(tr) > 261:
        raise ConfigError("작업 스케줄러 명령이 261자를 넘습니다(파이썬·사용자 폴더 경로가 김). 직접 등록 방법은 안내 문서를 보세요.")
    sched = ["/SC", "MINUTE", "/MO", str(minutes)] if minutes < 1440 else ["/SC", "DAILY"]
    force = ["/F"] if replace else []          # 덮어쓰기(/F)는 우리 작업이라고 확인했을 때만
    return ["schtasks", "/Create"] + force + ["/TN", label] + sched + ["/TR", tr]


def _run(cmd: list, stdin: str | None = None) -> tuple:
    try:
        p = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=60)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except FileNotFoundError:
        return 127, "명령을 찾지 못함: " + cmd[0]
    except subprocess.TimeoutExpired:
        return 124, "시간 초과: " + " ".join(cmd[:2])


def _gui() -> str:
    return "gui/%d" % os.getuid()


def auto_is_on(platform: str, label: str, home: Path) -> tuple:
    """(켜짐 여부, 덧붙일 말) — 컴퓨터에 지금 등록돼 있는지 직접 묻는다."""
    if platform == "mac":
        rc, out = _run(["launchctl", "list", label])
        if rc != 0:
            return False, ""
        m = re.search(r'"LastExitStatus"\s*=\s*(-?\d+)', out)
        return True, ("마지막 종료 코드 %s" % m.group(1)) if m else ""
    if platform == "linux-cron":
        rc, out = _run(["crontab", "-l"])
        return (rc == 0 and bool(cron_ours(out, label, home))), ""
    if platform == "linux-systemd":
        rc, out = _run(["systemctl", "--user", "is-active", label + ".timer"])
        return rc == 0, out.strip()
    rc, out = _run(["schtasks", "/Query", "/TN", label])
    return rc == 0, ""


def auto_install(platform: str, label: str, py: str, home: Path, minutes: int) -> list:
    """등록하다 실패하면 이번에 만든 것을 거둬들이고 오류를 올린다."""
    _guard_ours(platform, label, home)          # 남의 것이면 되돌림도 하지 않고 바로 멈춤
    p = auto_paths(home, label)
    files = {"mac": [p["plist"]], "linux-systemd": [p["service"], p["timer"]]}.get(platform, [])
    before = {f: (Path(f).read_bytes() if Path(f).is_file() else None) for f in files}
    was_on = auto_is_on(platform, label, home)[0] if files else False
    try:
        return _auto_install(platform, label, py, home, minutes)
    except ConfigError:
        _rollback(platform, label, p, before, was_on)
        raise


def _rollback(platform: str, label: str, p: dict, before: dict, was_on: bool) -> None:
    """설치 실패 뒤: 이번에 새로 만든 파일만 지우고, 원래 있던 (우리) 파일은 원래 바이트로 되돌린다.
    윈도는 마지막 쓰기 한 번이 실패한 것이라 바뀐 것이 없고, cron 은 아무것도 쓰지 않는다."""
    if platform == "mac":
        _run(["launchctl", "bootout", "%s/%s" % (_gui(), label)])
    elif platform == "linux-systemd" and not was_on:
        _run(["systemctl", "--user", "disable", "--now", label + ".timer"])
    for f, old in before.items():
        try:
            if old is None:
                if Path(f).exists() and not os.path.islink(f):
                    Path(f).unlink()
            else:
                _write_sched_file(Path(f), old)
        except (OSError, ConfigError):
            pass
    if platform == "linux-systemd":
        _run(["systemctl", "--user", "daemon-reload"])
        if was_on:
            _run(["systemctl", "--user", "restart", label + ".timer"])
    elif platform == "mac" and was_on and before.get(p["plist"]) is not None:
        _run(["launchctl", "bootstrap", _gui(), p["plist"]])


def _auto_install(platform: str, label: str, py: str, home: Path, minutes: int) -> list:
    p = auto_paths(home, label)
    _guard_ours(platform, label, home)
    if platform == "linux-cron":
        cron_line(label, py, home, minutes)          # 간격·경로 검사를 먼저(아무것도 만들기 전)
    elif platform == "windows":
        schtasks_create_args(label, py, home, minutes)
    (home / "logs").mkdir(parents=True, exist_ok=True)
    made = []
    if platform == "mac":
        dst = Path(p["plist"])
        dst.parent.mkdir(parents=True, exist_ok=True)
        _run(["launchctl", "bootout", "%s/%s" % (_gui(), label)])
        _write_sched_file(dst, launchd_plist(label, py, home, minutes))
        made.append(str(dst))
        rc, out = _run(["launchctl", "bootstrap", _gui(), str(dst)])
        if rc != 0:
            rc, out = _run(["launchctl", "load", "-w", str(dst)])
        if rc != 0:
            raise ConfigError("launchd 등록 실패: " + out.strip()[:300])
    elif platform == "linux-cron":
        _crontab_read()      # crontab 은 KM 이 고치지 않는다. 읽을 수 있는지만 보고, 넣을 줄은 cron_left 가 말한다
    elif platform == "linux-systemd":
        service, timer = systemd_units(label, py, home, minutes)
        Path(p["service"]).parent.mkdir(parents=True, exist_ok=True)
        _write_sched_file(Path(p["service"]), service.encode("utf-8"))
        _write_sched_file(Path(p["timer"]), timer.encode("utf-8"))
        made += [p["service"], p["timer"]]
        for cmd in (["systemctl", "--user", "daemon-reload"], ["systemctl", "--user", "enable", "--now", label + ".timer"],
                    ["systemctl", "--user", "restart", label + ".timer"]):       # 이미 돌던 타이머도 새 간격으로
            rc, out = _run(cmd)
            if rc != 0:
                raise ConfigError("systemd 등록 실패(%s): %s" % (" ".join(cmd[2:]), out.strip()[:300]))
    else:
        rq, oq = _run(["schtasks", "/Query", "/TN", label, "/XML"])
        rc, out = _run(schtasks_create_args(label, py, home, minutes, replace=(rq == 0 and "km_tiro.py" in oq)))
        if rc != 0:
            raise ConfigError("작업 스케줄러 등록 실패: " + out.strip()[:300])
        made.append("작업 스케줄러 «%s»" % label)
    return made


def auto_remove(platform: str, label: str, home: Path) -> list:
    p = auto_paths(home, label)
    _guard_ours(platform, label, home)
    gone = []
    if platform == "mac":
        _run(["launchctl", "bootout", "%s/%s" % (_gui(), label)])
        if Path(p["plist"]).exists():
            Path(p["plist"]).unlink()
            gone.append(p["plist"])
    elif platform == "linux-systemd":
        _run(["systemctl", "--user", "disable", "--now", label + ".timer"])
        for f in (p["timer"], p["service"]):
            if Path(f).exists():
                Path(f).unlink()
                gone.append(f)
        _run(["systemctl", "--user", "daemon-reload"])
    else:
        rc, _ = _run(["schtasks", "/Delete", "/F", "/TN", label])
        if rc == 0:
            gone.append("작업 스케줄러 «%s»" % label)
    return gone


def auto_template(platform: str, label: str, py: str, home: Path, minutes: int) -> str:
    p = auto_paths(home, label)
    if platform == "mac":
        return "# 파일: %s\n%s\n# 켜기: launchctl bootstrap gui/$(id -u) \"%s\"\n# 끄기: launchctl bootout gui/$(id -u)/%s && rm \"%s\"\n" % (
            p["plist"], launchd_plist(label, py, home, minutes).decode(), p["plist"], label, p["plist"])
    if platform == "linux-cron":
        return "# crontab -e 로 열어 아래 한 줄을 붙여 넣기(끄기 = 그 줄 지우기)\n%s\n" % cron_line(label, py, home, minutes)
    if platform == "linux-systemd":
        service, timer = systemd_units(label, py, home, minutes)
        return ("# 파일: %s\n%s\n# 파일: %s\n%s\n# 켜기: systemctl --user daemon-reload && systemctl --user enable --now %s.timer\n"
                "# 끄기: systemctl --user disable --now %s.timer\n") % (p["service"], service, p["timer"], timer, label, label)
    args = schtasks_create_args(label, py, home, minutes)
    return "# 명령 프롬프트(cmd)에서 한 줄 실행\n%s\n# 끄기: schtasks /Delete /F /TN %s\n" % (
        subprocess.list2cmdline(args), label)


# ───────────────────────── 하위 명령 ─────────────────────────
def cmd_setup(a) -> int:
    cfg, seen = dict(DEFAULT_CONFIG), read_json(p_config(), None)
    cfg.update(seen or {})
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
    if cfg.get("redact", True) and not cfg.get("redact_rules"):
        raise ConfigError("가리기를 켰는데 가릴 갈래가 0개입니다(실제로 아무것도 안 가림). 갈래를 고르거나 `--redact off` 로 끄세요.")
    if Path(cfg["folder"]).is_absolute() or ".." in Path(cfg["folder"]).parts:
        raise ConfigError("--folder 는 볼트 안 상대 경로로 주세요(예: Tiro 또는 Meetings/Tiro).")
    home = km_home()
    (home / "bin").mkdir(parents=True, exist_ok=True)
    (vault / cfg["folder"]).mkdir(parents=True, exist_ok=True)
    me = Path(__file__).resolve()
    dst = home / "bin" / "km_tiro.py"
    if not (dst.exists() and dst.resolve() == me):
        shutil.copyfile(km_swap.__file__, str(dst.with_name("km_swap.py")))
        shutil.copyfile(str(me), str(dst))
    write_config(cfg, seen)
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
    cfg = read_json(p_config(), None)
    if sys.stdin.isatty():
        key = getpass.getpass("티로 API 키(입력은 화면에 안 보입니다): ").strip()
    else:
        key = sys.stdin.readline().strip()
    if "." not in key:
        raise ConfigError("키 꼴이 맞지 않습니다(점 앞뒤 전체가 필요). 저장하지 않았습니다.")
    path = p_key()
    ensure_dir(path.parent)
    if os.name != "nt":
        if os.path.islink(str(path)):
            raise ConfigError("키 자리가 링크라서 쓰지 않았습니다: %s (링크를 지우고 다시 하세요)" % path)
    with turn():      # 설정까지 적을 수 있을 때만 키를 바꾼다 — 설정을 못 적으면 앞 키를 되돌린다
        if read_json(p_config(), None) != cfg:
            raise ConfigError("그 사이에 다른 창이 티로 설정을 바꿨습니다. 키를 바꾸지 않았으니 다시 하세요.")
        was, begun = None, False
        try:
            was, begun = km_swap.read(path), True
            _swap_in(path, key + "\n")
            if cfg is not None and cfg.get("key_source") != "file":
                write_json(p_config(), {**cfg, "key_source": "file"})
        except OSError as e:
            try:
                if begun and was is None:
                    path.unlink()
                elif begun and km_swap.read(path) != was:
                    _swap_in(path, was.decode("utf-8", "replace"))
            except OSError:
                pass
            raise ConfigError("키를 저장하지 못했습니다(앞 키 그대로): %s" % e)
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
        title, _ = redact(one_line(n.get("title") or "제목 없음"), rules)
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
        run.earlier()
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


GUID_RX = re.compile(r"^[A-Za-z0-9-]{1,100}$")


def one_line(text: str) -> str:
    return re.sub(r"[\x00-\x1f\x7f\u2028\u2029]+", " ", text or "").strip()


def cmd_pull(a) -> int:
    cfg = load_config()
    client = _client(cfg)
    run = Run(cfg, client, dry=a.dry_run)
    now = now_utc()
    if not a.note and not (a.days or a.from_):
        raise ConfigError("기간(--days N 또는 --from YYYY-MM-DD [--to YYYY-MM-DD])이나 --note 를 주세요.")
    for g in a.note or []:
        if not GUID_RX.match(g):
            raise ConfigError("노트 guid 꼴이 아닙니다(영문·숫자·- 만): %r" % g[:40])
    try:
        run.earlier()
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


def p_auto() -> Path:
    return km_home() / "auto.json"


def _minutes(a) -> int:
    m = a.every or 60
    if m < AUTO_MIN_MINUTES or m > 1440:
        raise ConfigError("간격은 %d분 이상 1440분(하루) 이하로 고르세요." % AUTO_MIN_MINUTES)
    return m


def cmd_auto(a) -> int:
    if a.action in ("on", "off") and km_home().is_dir():
        with turn():   # 한 창이 실패해 되돌리며 다른 창이 방금 켠 예약을 지우지 않게
            return _auto(a)
    return _auto(a)


def _auto(a) -> int:
    info = read_json(p_auto(), {})
    if a.action == "on":
        platform = auto_platform(a.platform)
        label = auto_label(platform, a.label)
    else:
        platform = auto_platform(a.platform or info.get("platform"))
        label = auto_label(platform, a.label or info.get("label"))
    home = km_home()
    script = home / "bin" / "km_tiro.py"
    if a.action == "print":
        print(auto_template(platform, label, auto_python(a.python), home, _minutes(a)), end="")
        return EXIT_OK
    if a.action == "status":
        read_json(p_config(), None)   # 예약이 켜져 있어도 설정이 깨졌으면 가져오기가 안 된다 — 그것부터 말한다
        on, extra = auto_is_on(platform, label, home)
        st = read_json(p_state(), {})
        print("[km-tiro 시간마다 자동]")
        print("  컴퓨터 예약: %s (%s · 이름 %s%s)" % ("켜짐" if on else "꺼짐", platform, label, (" · " + extra) if extra else ""))
        if info and (on or platform != "linux-cron"):
            print("  간격: %s분 · 켠 시각: %s" % (info.get("every_min"), info.get("installed_at")))
        print("  마지막 가져오기: %s · 결과: %s" % (st.get("last_run") or "-", st.get("last_result") or "-"))
        if platform == "linux-systemd":
            print("  예약 실행 기록: journalctl --user -u %s.service" % label)
        elif platform == "windows":
            print("  예약 실행 기록: %s (작업 스케줄러 «기록» 탭도)" % p_log())
        err = Path(auto_paths(home, label)["err"])
        if err.is_file() and err.stat().st_size:
            tail = err.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-3:]
            print("  예약 실행 오류 기록(끝 3줄, %s):" % err)
            for line in tail:
                print("    " + line[:200])
        return EXIT_OK
    if a.action == "on":
        minutes = _minutes(a)
        cfg = load_config()
        if cfg.get("key_source") != "file" or not p_key().exists():
            raise ConfigError("시간마다 자동은 키 파일 길에서만 됩니다(컴퓨터 예약은 셸 환경변수를 읽지 못함). "
                              "본인 터미널에서 `python3 \"%s\" set-key` 로 키 파일을 만든 뒤 다시 켜세요." % script)
        if not script.is_file():
            raise ConfigError("실행 파일 사본이 없습니다(%s). `/km:tiro setup` 을 다시 실행하세요." % script)
        py = auto_python(a.python)
        old_p, old_l = info.get("platform"), info.get("label")
        if old_p and old_l and (old_p, old_l) != (platform, label):
            for g in auto_remove(old_p, old_l, home):
                print("  앞 예약 지움: " + g)
            if old_p == "linux-cron":
                with contextlib.suppress(ConfigError):
                    cron_left(old_l, home)
        try:
            made = auto_install(platform, label, py, home, minutes)
        except ConfigError:
            if p_auto().exists() and (old_p, old_l) != (platform, label):   # 다른 앞 예약은 이미 지움 — 기록 지움
                p_auto().unlink()                                           # 같은 예약이면 원래 것으로 되돌렸으니 기록 둠
            raise
        write_json(p_auto(), {"platform": platform, "label": label, "every_min": minutes, "python": py,
                              "installed_at": iso(now_utc())})
        if platform == "linux-cron" and cron_left(label, home, cron_line(label, py, home, minutes)):
            print("이렇게 고치면 %d분마다 돕니다. 아직 켜진 것이 아닙니다 — 고친 뒤 /km:tiro auto status 로 확인하세요." % minutes)
            return EXIT_PARTIAL
        print("시간마다 자동을 켰습니다 — %d분마다 (%s · 이름 %s · LLM 호출 없음)" % (minutes, platform, label))
        for m in made:
            print("  만든 것: " + m)
        if platform == "mac":
            print("  켠 즉시 한 번 돌고, 그 뒤 %d분마다 돕니다(잠자기 중 놓친 차례는 깨어날 때 한 번)." % minutes)
        print("  예약 실행 기록: %s" % auto_paths(home, label)["out"])
        print("  끄기: /km:tiro auto off  (터미널: python3 \"%s\" auto off)" % script)
        return EXIT_OK
    # off
    if platform == "linux-cron" and cron_left(label, home):
        print("아직 켜져 있습니다. 그 줄을 지우면 꺼집니다 — 지운 뒤 한 번 더 /km:tiro auto off 하세요.")
        return EXIT_PARTIAL
    gone = auto_remove(platform, label, home)
    on, _ = auto_is_on(platform, label, home)
    if on:
        print("예약을 지우려 했지만 아직 등록돼 있습니다(%s · 이름 %s). 안내 문서의 손으로 끄기를 보세요." % (platform, label))
        return EXIT_PARTIAL
    if p_auto().exists() and (info.get("platform"), info.get("label")) == (platform, label):
        p_auto().unlink()
    elif info.get("label"):
        print("  참고: 기록된 다른 예약(%s · 이름 %s)은 그대로입니다." % (info.get("platform"), info.get("label")))
    print("시간마다 자동을 껐습니다." if gone else "켜져 있는 예약이 없었습니다(%s · 이름 %s)." % (platform, label))
    for g in gone:
        print("  지운 것: " + g)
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
    au = sub.add_parser("auto", help="시간마다 자동 가져오기 켜기·끄기·상태·틀 보기")
    au.add_argument("action", choices=["on", "off", "status", "print"])
    au.add_argument("--every", type=int, help="간격(분) · 기본 60 · %d~1440" % AUTO_MIN_MINUTES)
    au.add_argument("--platform", choices=PLATFORMS, help="기본 = 이 컴퓨터에 맞게 자동")
    au.add_argument("--label", help="예약 이름(기본 맥 %s · 그 밖 %s)" % (AUTO_LABEL_MAC, AUTO_LABEL_OTHER))
    au.add_argument("--python", help="예약이 부를 파이썬 경로(기본 = 지금 이 파이썬)")
    a = ap.parse_args(argv)
    handlers = {"setup": cmd_setup, "set-key": cmd_set_key, "check": cmd_check, "workspaces": cmd_workspaces,
                "list": cmd_list, "sync": cmd_sync, "pull": cmd_pull, "status": cmd_status, "auto": cmd_auto}
    a.cmd = a.cmd or "status"
    try:
        if a.cmd in ("sync", "pull") and not getattr(a, "dry_run", False) and km_home().is_dir():
            try:
                with RunLock():
                    return handlers[a.cmd](a)
            except Busy as b:
                print("다른 가져오기가 아직 돌고 있어 이번에는 건너뜁니다(잠금 파일 %s · 2시간 넘으면 저절로 풀림)." % b)
                log_line("%s skipped (another run holds the lock)" % a.cmd)
                return EXIT_OK
        return handlers[a.cmd](a)
    except TiroError as e:
        print("오류: %s" % e, file=sys.stderr)
        log_line("error %s %s" % (a.cmd, e))
        return e.exit_code


if __name__ == "__main__":
    sys.exit(main())
