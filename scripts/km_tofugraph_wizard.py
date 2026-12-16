#!/usr/bin/env python3
"""km_tofugraph_wizard.py - /km:tofugraph 2.0 첫 실행 마법사의 손발 (KM 2.0.0).

마법사 다섯 단계 가운데 «재서 알려 주는 일»과 «설정 한 칸 적는 일»을 맡는다.
대화(묻고 답 받기)는 명령 문서(commands/tofugraph.md)가 하고, 구축·상태·검색은 tofugraph.sh 가 한다.

  diagnose   1단계 — 환경·볼트 진단(파이썬 · 디스크 · Claude Code 판 · 로컬 색인 · 연습 볼트 · 검색 서버 · 고른 길)
  backend    3단계 — 심층 검색 보충 질의를 맡길 길을 km-config.json 에 «이름만» 적거나 보여 준다
  notice     4단계 — 시작 전에 사용자에게 읽어 줄 고지문(고른 길에 맞춘 글)과 그 고지문 지문
  consent    4단계 — 고지에 대한 «예 / 아니오»를 km-config.json 에 적거나 보여 준다

지키는 것
  - 이 대본은 모델을 부르지 않는다. 그래프 구축도 모델을 부르지 않는다(규칙 관계 + 색인).
  - km-config.json 에는 길 이름과 동의 기록(예/아니오 · 길 이름 · 고지문 지문)만 적는다. 열쇠·토큰은 적지 않고, 읽지도 않는다.
  - 동의는 «그때 읽은 고지문 · 그때 고른 길»에만 통한다. 고지문이 바뀌거나 길을 바꾸면 다시 물어야 한다.
  - 아무것도 지우지 않고, 서버를 켜거나 끄지 않는다.

실행:
  python3 -I -B scripts/km_tofugraph_wizard.py diagnose --vault <볼트 경로>
  python3 -I -B scripts/km_tofugraph_wizard.py backend --config km-config.json --set subscription-cli
  python3 -I -B scripts/km_tofugraph_wizard.py notice --mode subscription-cli
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

VERSION = "2.0.0"
MODES = ("subscription-cli", "api-sdk")
MIN_PYTHON = (3, 9)
MIN_CLAUDE = (2, 1, 293)
MIN_FREE_MB = 2048
DEFAULT_API = "http://127.0.0.1:8400"
RERANKER = "KURE-Reranker-nano"
DEEP_MODEL = "claude-haiku-5-5"
DEEP_MAX_CALLS = 2            # 심층 검색 한 번에 보충 질의를 만드는 Claude 호출 상한(순차 · 라운드마다 1번 · 재순위 채점은 따로)
# 아래 다섯은 깊은 검색 대본(km_deep.py · km_s2.py)이 지키는 값을 고지문에 옮겨 적은 것 — 시험이 두 파일의 값이 같은지 본다
EXCERPT_NOTES_FIRST = 5       # 첫 번째 호출에 발췌가 실리는 노트 수 상한
EXCERPT_NOTES_SECOND = 10     # 두 번째 호출에 발췌가 실리는 노트 수 상한(첫 5 + 새 5)
EXCERPT_CHARS_PER_NOTE = 1199  # 노트 하나에서 보내는 본문 앞부분 글자 수 상한
DEEP_QUERIES_PER_ROUND = 2    # 한 라운드가 쓰는 보충 검색어 상한(기본 1 · 서로 다른 두 대상을 나란히 찾을 때만 2 · km_s2.QUERIES_PER_ROUND)
SERVER_SEARCH_MAX = 1 + DEEP_MAX_CALLS * DEEP_QUERIES_PER_ROUND   # 검색 서버로 가는 검색 요청 상한(첫 검색 1 + 라운드마다 최대 2) = 5
SERVER_RERANK_MAX = 8         # 검색 서버로 가는 재순위 요청 상한(라운드 끝마다 누적 질의 수: 3 + 5)
CONFIG_SECTION, CONFIG_KEY = "graphrag", "deepQueryBackend"
CONSENT_KEY = "deepQueryConsent"   # {"agreed": 참/거짓, "mode": 길 이름, "notice": 고지문 지문}
SAMPLE_VAULTS = ("~/inflearn-wiki", "/mnt/c/inflearn-wiki")
HERE = os.path.dirname(os.path.abspath(__file__))


def item(level, name, text, fix=""):
    return {"level": level, "name": name, "text": text, "fix": fix}


def parse_version(s):
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", s or "")
    return tuple(int(x) for x in m.groups()) if m else None


def check_python(version_info=None):
    v = tuple((version_info or sys.version_info)[:3])
    if v[:2] >= MIN_PYTHON:
        return item("OK", "python", "파이썬 %d.%d.%d" % v)
    return item("FAIL", "python", "파이썬 %d.%d.%d — %d.%d 이상이 필요합니다" % (v + MIN_PYTHON),
                "파이썬을 새 판으로 올린 뒤 다시 실행하세요")


def check_disk(path, free_mb=None):
    if free_mb is None:
        try:
            free_mb = shutil.disk_usage(path).free // (1024 * 1024)
        except OSError:
            return item("WARN", "disk", "디스크 여유를 재지 못했습니다(%s)" % path)
    if free_mb >= MIN_FREE_MB:
        return item("OK", "disk", "디스크 여유 %d MB" % free_mb)
    return item("WARN", "disk", "디스크 여유 %d MB — 색인을 지으려면 %d MB 이상을 권합니다" % (free_mb, MIN_FREE_MB),
                "이 도구는 파일을 지우지 않습니다. 여유를 직접 확보한 뒤 구축하세요")


def claude_version(environ=None, timeout=15):
    env = os.environ if environ is None else environ
    exe = shutil.which("claude", path=env.get("PATH"))
    if not exe:
        return None, None
    try:
        p = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=timeout, env=dict(env))
    except (OSError, subprocess.TimeoutExpired):
        return exe, None
    return exe, parse_version(p.stdout)


def check_claude(environ=None, probe=claude_version):
    exe, v = probe(environ)
    if not exe:
        return item("INFO", "claude", "Claude Code 를 찾지 못했습니다 — 구독 길(subscription-cli)은 쓸 수 없고 api-sdk 길은 쓸 수 있습니다")
    if v is None:
        return item("WARN", "claude", "Claude Code 판을 읽지 못했습니다", "터미널에서 claude --version 이 숫자를 내는지 확인하세요")
    if v >= MIN_CLAUDE:
        return item("OK", "claude", "Claude Code %d.%d.%d" % v)
    return item("WARN", "claude", "Claude Code %d.%d.%d — 구독 길은 %d.%d.%d 이상에서 확인했습니다" % (v + MIN_CLAUDE),
                "Claude Code 를 새 판으로 올리세요")


def check_vault(vault):
    if not vault:
        return item("FAIL", "vault", "볼트 경로가 없습니다", "/km:setup 을 먼저 실행하거나 --vault 로 경로를 주세요")
    p = os.path.expanduser(vault)
    if not os.path.isdir(p):
        return item("FAIL", "vault", "볼트 폴더가 없습니다: %s" % vault, "경로를 확인하세요")
    n = 0
    for root, dirs, files in os.walk(p):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        n += sum(1 for f in files if f.endswith(".md"))
        if n >= 5000:
            break
    if n == 0:
        return item("WARN", "vault", "볼트에 마크다운 노트가 없습니다: %s" % vault, "노트를 한 장 저장한 뒤 다시 실행하세요")
    return item("OK", "vault", "볼트 확인 — 노트 %s장" % ("5,000+" if n >= 5000 else n))


def local_index_status(vault, timeout=60):
    """→ (돌았나, json 또는 None). 곁 대본 km_fts5_ws.py status 를 부른다(읽기만)."""
    script = os.path.join(HERE, "km_fts5_ws.py")
    if not os.path.isfile(script):
        return False, None
    try:
        p = subprocess.run([sys.executable, "-I", "-B", script, "status", "--vault", vault, "--format", "json"],
                           capture_output=True, text=True, timeout=timeout)
        return True, json.loads(p.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return True, None


def check_local_index(vault, probe=local_index_status):
    ran, st = probe(vault)
    if not ran:
        return item("INFO", "local-index", "로컬 색인 대본을 찾지 못했습니다 — 이 단계는 건너뜁니다")
    if not isinstance(st, dict):
        return item("WARN", "local-index", "로컬 색인 상태를 읽지 못했습니다", "/km:index status 로 다시 확인하세요")
    exists = st.get("db_exists", st.get("exists"))
    if exists:
        return item("OK", "local-index", "로컬 색인(SQLite) 있음 — 검색 서버가 꺼져 있어도 /km:search 가 동작합니다")
    return item("INFO", "local-index", "로컬 색인(SQLite)이 아직 없습니다", "/km:index rebuild 로 지을 수 있습니다(모델 호출 없음)")


def check_sample(candidates=SAMPLE_VAULTS):
    for c in candidates:
        p = os.path.expanduser(c)
        if os.path.isdir(p):
            return item("OK", "sample", "연습 볼트 있음: %s — 첫 체험은 여기서 합니다" % c), p
    return item("INFO", "sample", "연습 볼트(inflearn-wiki)가 없습니다 — 첫 체험 없이 내 볼트로 바로 갈 수 있습니다"), None


def server_alive(api, timeout=3):
    try:
        with urllib.request.urlopen(api.rstrip("/") + "/health", timeout=timeout) as r:
            return 200 <= r.status < 300
    except (urllib.error.URLError, OSError, ValueError):
        return False


def check_server(api, probe=server_alive):
    if probe(api):
        return item("OK", "server", "검색 서버 응답 있음(%s)" % api)
    return item("INFO", "server", "검색 서버 응답 없음(%s) — /km:search 는 로컬 색인과 구조 문서로 계속 동작합니다" % api,
                "그래프 검색을 쓰려면 구축 뒤 서버를 켜세요(/km:tofugraph status)")


def read_config(path):
    if not path or not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("설정 파일의 맨 위가 객체가 아닙니다")
    return data


def get_backend(cfg):
    sec = cfg.get(CONFIG_SECTION)
    v = sec.get(CONFIG_KEY) if isinstance(sec, dict) else None
    return v if v in MODES else None


def set_backend(path, mode):
    """km-config.json 에 길 이름만 적는다. 다른 칸은 그대로 둔다. → 적은 뒤의 설정."""
    if mode not in MODES:
        raise ValueError("모르는 길 %r — %s 중 하나" % (mode, " · ".join(MODES)))
    cfg = read_config(path)
    sec = cfg.get(CONFIG_SECTION)
    if not isinstance(sec, dict):
        sec = {}
        cfg[CONFIG_SECTION] = sec
    sec[CONFIG_KEY] = mode
    write_config(path, cfg)
    return cfg


def write_config(path, cfg):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def check_backend(cfg):
    b = get_backend(cfg)
    if b:
        ok, reason = consent_state(cfg)
        if ok:
            return item("OK", "backend", "심층 검색 보충 질의의 길: %s (고지에 동의함)" % b)
        return item("INFO", "backend", "심층 검색 보충 질의의 길: %s — %s. 심층 검색의 모델 호출은 꺼져 있습니다" % (b, CONSENT_TEXT[reason]),
                    "쓰려면 마법사 4단계에서 고지를 읽고 동의합니다(동의하지 않아도 기본 검색은 동작)")
    return item("INFO", "backend", "심층 검색 보충 질의의 길을 아직 고르지 않았습니다",
                "마법사 3단계에서 subscription-cli 또는 api-sdk 를 고릅니다(안 골라도 기본 검색은 동작)")


def diagnose(vault, config_path=None, api=None, environ=None):
    env = os.environ if environ is None else environ
    api = api or env.get("GRAPHRAG_API_URL") or DEFAULT_API
    try:
        cfg = read_config(config_path)
        cfg_item = None
    except (OSError, ValueError):
        cfg, cfg_item = {}, item("WARN", "config", "km-config.json 을 읽지 못했습니다", "/km:setup 으로 다시 만드세요")
    items = [check_python(), check_vault(vault)]
    vault_ok = items[-1]["level"] == "OK"
    items.append(check_disk(os.path.expanduser(vault) if vault_ok else os.path.expanduser("~")))
    items.append(check_claude(env))
    if vault_ok:
        items.append(check_local_index(os.path.expanduser(vault)))
    sample_item, sample_path = check_sample()
    items += [sample_item, check_server(api)]
    items.append(cfg_item or check_backend(cfg))
    return {"version": VERSION, "items": items, "sample_vault": sample_path,
            "fails": sum(1 for i in items if i["level"] == "FAIL")}


NOTICE_COMMON = (
    "그래프 색인 구축은 모델을 부르지 않습니다 — 추가 모델 요금 0.",
    "심층 검색(여러 단계로 찾기)을 쓸 때만, 1차 검색에서 찾은 노트의 발췌 조각과 질문이 보충 질의를 만들기 위해 "
    "아래에서 고른 길로 Claude(%s)에 전송됩니다." % DEEP_MODEL,
    "심층 검색 한 번에 Claude 호출(보충 질의 만들기)은 최대 %d번입니다 — 첫 보충 검색 결과를 보고 한 번 더 물을 수 있어, 발췌 조각도 최대 %d번 전송됩니다. "
    "호출이 실패하면 다시 부르지 않고 그때까지 찾은 결과로 답합니다." % (DEEP_MAX_CALLS, DEEP_MAX_CALLS),
    "발췌 조각은 노트 본문의 앞부분(노트 하나에 최대 %s자)이고, 가림 처리 없이 그대로 갑니다. 첫 번째 호출에 노트 최대 %d개, "
    "두 번째 호출에 최대 %d개의 앞부분이 실립니다." % (format(EXCERPT_CHARS_PER_NOTE, ","), EXCERPT_NOTES_FIRST, EXCERPT_NOTES_SECOND),
    "기본 검색(/km:search 의 로컬 색인 · 구조 문서)은 아무것도 밖으로 보내지 않습니다.",
    "단계별 재순위는 Claude 가 아니라 그래프 검색 서버(설정한 주소)의 %s 가 합니다. 이 채점은 위 횟수에 들어가지 않습니다." % RERANKER,
    "그 검색 서버로는 질문, Claude 가 만든 보충 질의, 노트 번호가 갑니다(검색 요청 최대 %d번 · 재순위 요청 최대 %d번). "
    "보충 질의는 발췌를 보고 쓴 글이라 노트 속 낱말이 들어갈 수 있습니다. 노트 경로와 본문은 그 서버로 보내지 않습니다."
    % (SERVER_SEARCH_MAX, SERVER_RERANK_MAX),
)
NOTICE_MODE = {
    "subscription-cli": (
        "고른 길: subscription-cli — 이 컴퓨터에 로그인된 Claude Code 를 그대로 씁니다. API 열쇠를 쓰지 않습니다.",
        "구독의 5시간 · 주간 사용 한도를 Claude 채팅과 함께 씁니다. 사용량 크레딧을 켜 둔 계정은 한도를 넘으면 요금이 나갈 수 있습니다.",
        "구독 길이 실패해도 유료 API 로 자동으로 넘어가지 않습니다.",
    ),
    "api-sdk": (
        "고른 길: api-sdk — Anthropic API 열쇠로 부르는 유료 길입니다. 부를 때마다 요금이 나갑니다.",
        "열쇠는 환경 변수 ANTHROPIC_API_KEY 에서 SDK 가 직접 읽습니다. km-config.json 에는 열쇠를 적지 않습니다.",
    ),
}


def notice(mode):
    if mode not in MODES:
        raise ValueError("모르는 길 %r — %s 중 하나" % (mode, " · ".join(MODES)))
    return list(NOTICE_COMMON) + list(NOTICE_MODE[mode])


def notice_digest(mode):
    """고지문 글의 지문(앞 16자). 글이 한 글자라도 바뀌면 달라진다."""
    return hashlib.sha256("\n".join(notice(mode)).encode("utf-8")).hexdigest()[:16]


CONSENT_TEXT = {
    "ok": "고지에 동의함",
    "no_backend": "길을 아직 고르지 않음",
    "no_record": "고지에 동의한 기록이 없음",
    "declined": "고지에 동의하지 않음",
    "mode_changed": "동의한 뒤 길이 바뀜",
    "notice_changed": "동의한 뒤 고지문이 바뀜",
}


class ConsentRefused(ValueError):
    """«예»를 적을 수 없는 까닭(글이 사용자에게 그대로 보여도 되는 것만)."""


def consent_state(cfg):
    """심층 검색의 모델 호출을 켜도 되는가 → (참/거짓, 까닭). 부르는 쪽은 이 함수 하나만 읽는다.

    참은 넷이 다 맞을 때뿐이다: 길을 골랐고 · 동의 기록이 «예»이고 · 그 기록의 길이 지금 길과 같고 ·
    그 기록의 고지문 지문이 지금 고지문과 같다. 길 이름만 적혀 있는 것은 동의가 아니다.
    """
    mode = get_backend(cfg)
    if not mode:
        return False, "no_backend"
    sec = cfg.get(CONFIG_SECTION)
    rec = sec.get(CONSENT_KEY) if isinstance(sec, dict) else None
    if not isinstance(rec, dict):
        return False, "no_record"
    if rec.get("agreed") is not True:
        return False, "declined"
    if rec.get("mode") != mode:
        return False, "mode_changed"
    if rec.get("notice") != notice_digest(mode):
        return False, "notice_changed"
    return True, "ok"


def set_consent(path, agreed, notice_id=None):
    """4단계의 답을 적는다. «예»는 지금 고른 길의 지금 고지문 지문을 같이 넘겨야만 적힌다. → 적은 뒤의 설정."""
    cfg = read_config(path)
    sec = cfg.get(CONFIG_SECTION)
    if not isinstance(sec, dict):
        sec = {}
        cfg[CONFIG_SECTION] = sec
    if agreed:
        mode = get_backend(cfg)
        if not mode:
            raise ConsentRefused("길을 먼저 골라야 합니다(3단계)")
        if notice_id != notice_digest(mode):
            raise ConsentRefused("고지문 지문이 지금 고지문과 다릅니다 — 고지문을 다시 보여 주고 물으세요")
        sec[CONSENT_KEY] = {"agreed": True, "mode": mode, "notice": notice_id}
    else:
        sec[CONSENT_KEY] = {"agreed": False}
    write_config(path, cfg)
    return cfg


def print_items(rep):
    print("KM %s — /km:tofugraph 진단" % rep["version"])
    for i in rep["items"]:
        print("[%s] %s" % (i["level"], i["text"]))
        if i["fix"]:
            print("       → %s" % i["fix"])


def main(argv=None):
    ap = argparse.ArgumentParser(description="/km:tofugraph 2.0 마법사 도우미")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pd = sub.add_parser("diagnose", help="환경·볼트 진단")
    pd.add_argument("--vault", default="")
    pd.add_argument("--config", default=None)
    pd.add_argument("--api", default=None, help="검색 서버 주소(기본: GRAPHRAG_API_URL 또는 %s)" % DEFAULT_API)
    pd.add_argument("--format", choices=("lines", "json"), default="lines")
    pb = sub.add_parser("backend", help="보충 질의의 길 적기·보기(이름만)")
    pb.add_argument("--config", required=True)
    pb.add_argument("--set", dest="mode", choices=MODES, default=None)
    pn = sub.add_parser("notice", help="시작 전 고지문")
    pn.add_argument("--mode", required=True, choices=MODES)
    pc = sub.add_parser("consent", help="고지에 대한 예/아니오 적기·보기")
    pc.add_argument("--config", required=True)
    g = pc.add_mutually_exclusive_group()
    g.add_argument("--agree", metavar="고지문_지문", default=None, help="notice 가 끝줄에 찍은 지문")
    g.add_argument("--decline", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "diagnose":
        rep = diagnose(a.vault, a.config, a.api)
        if a.format == "json":
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            print_items(rep)
        return 1 if rep["fails"] else 0
    if a.cmd == "backend":
        try:
            cfg = set_backend(a.config, a.mode) if a.mode else read_config(a.config)
        except (OSError, ValueError) as e:
            print("설정을 다루지 못했습니다: %s" % type(e).__name__)
            return 2
        print("%s.%s = %s" % (CONFIG_SECTION, CONFIG_KEY, get_backend(cfg) or "(아직 안 고름)"))
        return 0
    if a.cmd == "consent":
        try:
            if a.agree is not None:
                cfg = set_consent(a.config, True, a.agree)
            elif a.decline:
                cfg = set_consent(a.config, False)
            else:
                cfg = read_config(a.config)
        except OSError as e:
            print("설정을 다루지 못했습니다: %s" % type(e).__name__)
            return 2
        except ValueError as e:
            print("적지 않았습니다: %s" % (e if isinstance(e, ConsentRefused) else type(e).__name__))
            return 2
        ok, reason = consent_state(cfg)
        print("%s.%s = %s (%s)" % (CONFIG_SECTION, CONSENT_KEY, "on" if ok else "off", CONSENT_TEXT[reason]))
        return 0
    for line in notice(a.mode):
        print("- " + line)
    print("고지문 지문: %s" % notice_digest(a.mode))
    return 0


if __name__ == "__main__":
    sys.exit(main())
