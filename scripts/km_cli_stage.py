#!/usr/bin/env python3
"""km:search Tier 2 단계 대본(6.2판 · 2026-11-11) — 볼트 확인 · 구조 문서 · VS · 추천 태그 · CLI 검색 · 1단 확장.

명령 글(commands/search.md)은 이 대본을 «한 줄»로 부르기만 한다. 5b판에서는 이 단계들이 약 230줄 셸 블록이었고,
실제 모델이 그 블록을 줄여 다시 써서 VS·추천 태그·1단 확장 표지가 0/3 이었다(벤치 첫 점검 3실행 · 11-11).

부르는 꼴(명령 글과 같음):
  python3 -I -B km_cli_stage.py --vault-path P --vault-name N --cli C --vault-mode M --keywords K --query Q
                                [--target-status S] [--tier1-top "a|b"] [--tier1-paths "p1|p2|p3"] [--tag-map F] [--tag-pick "#a #b"] [--ext-notes "a|b"]
  · 인자는 전부 선택이다(빠져도·모르는 인자가 와도 돈다). 표준 라이브러리만 쓴다. 임시 파일을 쓰지 않는다.
  · --tag-pick 가 있으면 «추천 태그 고른 회»만 돈다(볼트 확인 1 + 태그 검색 ≤2).

지키는 것:
  · obsidian-cli 호출 = [cli, "vault=<이름>", 명령, …] — 볼트 인자는 «맨 앞»(뒤에 두면 무시된다 · 11-11 실측) · 이름이 비면 인자를 뺀다.
  · 호출마다 시한 KM_CLI_TIMEOUT(기본 20초) · 전체 마감 KM_CLI_BUDGET(기본 90초) · 시한 초과 2회면 남은 CLI 호출 안 함.
    시한이 되면 프로세스 묶음째 죽인다(start_new_session + killpg).
  · CLI 호출 합계 ≤ 14 = 볼트 확인 1 + 검색 ≤2(재시도 1) + 추천 태그 ≤3 + 확장 ≤8.
  · 6.1판: CLI 글자 검색이 «rc 0 + 빈 출력»이거나 «시한 초과»면 같은 인자로 1회 다시 부른다(검색 칸 2개 안 · 둘 중 하나만 1회).
    시한 초과 재시도는 남은 마감(KM_CLI_BUDGET − 지난 시간)이 호출 시한(KM_CLI_TIMEOUT) 이상일 때만 — 모자라면 안 부르고
    CLI_STATE 줄에 retry=0(재시도 예산 없음). obsidian-cli 가 드물게(≈3/110) 첫 시도에 멈췄다가 다시 부르면 답하는 꼴(벤치 첫 점검 1/3).
  · 앞머리 vault info=path: 경로 = front(이름 줌)/active(이름 없음) · «Vault not found.» = 이번 실행만 이름 빼고 active
    · 그 밖(403·오류·빈 출력·시한) = unknown 으로 찍고 계속 간다(이름 그대로).
  · stdin = 빈 파이프(stdin=PIPE · communicate 가 바로 닫음). 11-11 실측: 상속·/dev/null·빈 파이프 세 꼴 모두 출력 같음
    (vault info·search·backlinks·properties·links) · 단 바깥 stdin 이 «닫힌»(fd 0 없음) 채 상속하면 CLI 가 0 B 를 낸다
    (verifier 재현) → 상속을 버리고 빈 파이프로 고정. 바깥 stdin 이 닫혀도 1403 B 그대로(실측). 11-06 «/dev/null 이면 0 B» 는
    오늘 재현 안 됨(각 1회 관측) — 그날 원인은 닫힌 stdin 이었을 수 있다(잠정).
  · 6.2판 ①: 앞 단계(볼트 확인·추천 태그) 시한 초과 2회로 «남은 호출 중단»이 걸려도 CLI 글자 검색은 전체 마감 안이면 최소 1회
    + 시한 초과면 다시 1회(6.1판 재시도 규칙 그대로 · 남은 마감 ≥ 호출 시한) · 확장 단계는 중단 그대로.
  · 6.2판 ②: 추천 태그 검색은 시한에 안 걸린 호출만 센다 — 전부 시한이면 TAG_REC_STATE=timeout · KM_STAGES tagrec=timeout:0
    (섞이면 used(<시한 아닌 수>)).
  · 6.2판 ③ · 2.0.6: 앞 단계가 same 이라 한 것을 한 번 더 확인 — --tier1-paths(Tier 1 결과 source_note 상위 · «|» 구분)의 앞 N건
    (KM_VMODE_TOP · 기본 3 · 볼트 상대 경로만 셈: 절대경로·«..»는 뺌 · 앞 «./» 뗌)을 VAULT_PATH 아래에서 파일로 확인 →
    하나도 없으면 other 로 내린다 · 있다고 same 으로 올리지는 않는다(README.md 같은 이름은 어느 볼트에나 있다) → VAULT_MODE_CHECK=<값>(k/n) model=<모델값>
    → VAULT_MODE=<값> 1줄. 셀 경로가 없거나 VAULT_PATH 가 없으면 모델 값 그대로(KM_STAGES vmode=model(<모델값>)).
    덧: 1단 확장 노트 가운데 같은 경로 목록에서 «볼트에 없음»으로 확인된 이름은 부르지 않는다(EXT_DROP=<n> 1줄 · 확인 못 한 이름은 그대로).
  · 6.4판(2026-12-13): VAULT_MODE=other = «서버가 색인한 것이 이 볼트가 아니다»일 뿐 — VAULT_PATH 폴더가 있으면 이 볼트를
    로컬로 정상 검색한다(구조 문서·VS·추천 태그·FTS5·CLI·1단 확장 전부 · 서버가 준 --tier1-top 이름은 다른 볼트 것이라 1단 확장에 안 씀).
    VAULT_PATH 가 비었거나 폴더가 없을 때만 예전처럼 STRUCT_STATE=skip(other) 1줄 + KM_STAGES 1줄(로컬 읽기·CLI 0).
    끝 줄 = «이 볼트 로컬 검색(<로컬 티어>) · 연결된 서버는 이 볼트의 색인으로 확인되지 않아 숨김»(--show-other 1 이면 서버 결과도 보인다는 표기)
    · --graphrag-state disabled(config) = «검색 서버 꺼짐(설정)» · disabled(exclude) = «검색 서버에 묻지 않음(뺀 폴더를 알 수 없음 | 볼트 폴더를 찾지 못함)».
  · 출력 ≤ 80줄 · stderr 잡음 0 · 무슨 일이 나도 마지막 줄 = KM_STAGES · 끝 코드 0.

KM_STAGES 칸(순서 고정): vault struct hubs vs tagrec cli ext prop bl ln tag type calls timeouts
  + 6판 덧칸(timeouts 뒤): c_vault c_search c_props c_bl c_ln c_tag mode run
  + 6.1판 덧칸(run 바로 앞): retry = CLI 글자 검색을 다시 부른 수(0|1 · 다시 부른 호출도 calls·c_search·timeouts 에 그대로 셈)
  + 6.2판 덧칸(retry 뒤 · run 앞): cli_try = CLI 글자 검색을 실제로 보낸 수(0|1|2 · 재시도 포함)
        · vmode = same(k/n)|other(k/n)(대본 확인 · k = 볼트에 있는 수 · n = 본 수 · k 가 있어도 앞 단계가 same 이 아니면 other)|model(<모델값>)(확인 못 함 · 빈 값 = empty)
  prop = 속성을 읽은 노트 수 · bl = 역링크 «건수 합»(CLI 가 준 목록 길이) · ln = 정방향 링크 «건수 합»
  tag = [tag:#…] 줄 수 · type = [type:…]/[status:…] 줄 수 · calls = 실제 CLI 호출 수 · timeouts = 시한 초과 수
  c_* = 실제로 보낸 CLI 명령 종류별 수(c_vault = vault info · c_search = tag: 아닌 search · c_tag = query=tag: search
        · c_props = properties · c_bl = backlinks · c_ln = links) — 합 = calls · 중계가 받은 명령 수와 짝지어 맞춰 본다
  mode = main|pick · run = 실행마다 새로 뽑는 16진 10자(지어낼 수 없는 값) — 5판 표지 줄 끝에도 같은 run= 을 붙인다.
"""
from fractions import Fraction
import base64
import importlib.util
import json
import math
import os
import posixpath
import re
import secrets
import signal
import stat
import subprocess
import sys
import time
import unicodedata

sys.dont_write_bytecode = True  # -B 를 빼고 불러도 __pycache__ 를 만들지 않는다

HERE = os.path.dirname(os.path.abspath(__file__))
CLI_DEFAULT = "/Applications/Obsidian.app/Contents/MacOS/obsidian-cli"
TAG_MAP_NAME = "000-START-HERE/TAG-Map.md"
MAX_LINES = 80
CAP = {"vault": 1, "search": 2, "tagrec": 3, "ext": 8}
CALL_CAP = sum(CAP.values())  # 14


def nfc(s):
    return unicodedata.normalize("NFC", s or "")


def load_module(name):
    """-I 는 대본 폴더를 sys.path 에 넣지 않는다 → 같은 폴더의 파일을 경로로 직접 싣는다(없으면 None)."""
    path = os.path.join(HERE, name + ".py")
    if not os.path.isfile(path):
        return None
    try:
        spec = importlib.util.spec_from_file_location("km_stage_" + name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def parse_args(argv):
    """argparse 대신 손으로 받는다 — '-' 로 시작하는 값·모르는 인자·빠진 값에도 죽지 않게."""
    keys = {"--vault-path": "vault_path", "--vault-name": "vault_name", "--cli": "cli", "--vault-mode": "vault_mode",
            "--keywords": "keywords", "--query": "query", "--target-status": "target_status",
            "--tier1-top": "tier1_top", "--tier1-paths": "tier1_paths", "--tag-map": "tag_map",
            "--graphrag-state": "graphrag_state", "--tag-pick": "tag_pick", "--ext-notes": "ext_notes",
            "--body-fts": "body_fts", "--body-fts-db": "body_fts_db", "--body-fts-snippet": "body_fts_snippet",
            "--show-other": "show_other", "--obsidian-cli": "obsidian_cli", "--rank-json": "rank_json",
            "--rank-wikihop": "rank_wikihop"}
    a = {v: "" for v in keys.values()}
    unknown = []
    i = 0
    while i < len(argv):
        k = argv[i]
        if "=" in k and k.split("=", 1)[0] in keys:
            k, v = k.split("=", 1)
            a[keys[k]] = v
            i += 1
        elif k in keys:
            a[keys[k]] = argv[i + 1] if i + 1 < len(argv) else ""
            i += 2
        else:
            unknown.append(k)
            i += 1
    # 줄바꿈·탭 = 빈칸(표지 줄이 물리적으로 쪼개지지 않게)
    return {k: re.sub(r"[\r\n\t\v\f]+", " ", nfc(v)).strip() for k, v in a.items()}, unknown


class Runner:
    """obsidian-cli 호출 — 볼트 인자 맨 앞 · 시한 · 상한 · 기록."""

    def __init__(self, cli, vault_name):
        self.cli = cli
        self.vault = vault_name
        self.calls = 0
        self.timeouts = 0
        self.used = {k: 0 for k in CAP}
        self.kind = {k: 0 for k in ("vault", "search", "props", "bl", "ln", "tag")}
        try:
            self.timeout = max(1.0, float(os.environ.get("KM_CLI_TIMEOUT", "20")))
            if not math.isfinite(self.timeout):
                raise ValueError
            self.timeout = min(self.timeout, 600.0)
        except ValueError:
            self.timeout = 20.0
        try:
            self.budget = max(5.0, float(os.environ.get("KM_CLI_BUDGET", "90")))
            if not math.isfinite(self.budget):
                raise ValueError
            self.budget = min(self.budget, 3600.0)
        except ValueError:
            self.budget = 90.0
        self.t0 = time.monotonic()
        self.stopped = ""  # 비어 있지 않으면 더 부르지 않는다(사유)
        self.retry = 0  # CLI 글자 검색 재시도 수(6.1판)
        self.cli_try = 0  # CLI 글자 검색을 실제로 보낸 수(6.2판)

    def left(self):
        return self.budget - (time.monotonic() - self.t0)

    def can(self, stage, force=False):
        """force = 시한 2회 중단만 넘는다(6.2판 · CLI 글자 검색 전용) — 마감·상한은 그대로 지킨다."""
        if self.stopped and not (force and self.stopped == "timeouts"):
            return False
        if self.used[stage] >= CAP[stage] or self.calls >= CALL_CAP:
            return False
        if time.monotonic() - self.t0 >= self.budget - 1:
            self.stopped = "budget"
            return False
        return True

    def run(self, stage, *args, force=False):
        """(rc, stdout 글) · 못 부르면 (None, "") · 시한이면 (124, "")."""
        if not self.can(stage, force):
            return None, ""
        cmd = [self.cli] + (["vault=" + self.vault] if self.vault else []) + list(args)
        self.calls += 1
        self.used[stage] += 1
        c0 = args[0] if args else ""
        if c0 == "search":
            k = "tag" if any(str(x).startswith("query=tag:") for x in args) else "search"
        else:
            k = {"vault": "vault", "properties": "props", "backlinks": "bl", "links": "ln"}.get(c0, "search")
        self.kind[k] += 1
        left = self.budget - (time.monotonic() - self.t0)
        tmo = max(1.0, min(self.timeout, left))
        try:
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
        except OSError:
            return 127, ""
        try:
            out, _ = p.communicate(input=b"", timeout=tmo)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                p.communicate(timeout=2)
            except Exception:
                pass
            self.timeouts += 1
            if self.timeouts >= 2 and not self.stopped:
                self.stopped = "timeouts"
            return 124, ""
        return p.returncode, nfc(out.decode("utf-8", "replace"))


def js(s):
    try:
        return json.loads(s)
    except Exception:
        return None


_EXCL = ([], None, "")  # (색인에서 뺀 폴더, km_fts5_ws, 볼트) — main 이 넣는다 · Obsidian CLI 가 준 경로 목록에서도 뺀다
_SHOWN = None  # 지도 · 구조 문서의 한 줄을 보여도 되나(km_fts5_ws.ShownLines) — main 이 넣는다 · 뺀 폴더가 없으면 None


def kept(p):
    """뺀 폴더(/km:index exclude) 밖의 경로인가 — 목록이 비었으면 언제나 True."""
    ex, mod, vault = _EXCL
    return not (ex and mod is not None and mod.is_hidden(str(p), vault, ex))


def paths_of(raw):
    """CLI JSON 목록 → 경로 목록(TAG-Map 자체·뺀 폴더 안 노트는 뺌) · 목록이 아니면 None."""
    r = js(raw)
    if not isinstance(r, list):
        return None
    out = []
    for x in r:
        p = x if isinstance(x, str) else (str(x.get("file") or x.get("path") or "") if isinstance(x, dict) else "")
        if p and not p.endswith(TAG_MAP_NAME) and p not in out and kept(p):
            out.append(p)
    return out


def note_name(p):
    return os.path.splitext(os.path.basename(p))[0]


def first_line(s, n=80):
    s = (s or "").strip().splitlines()
    return s[0][:n] if s else ""


def switch_on(arg, env, default="off"):
    """켬/끔 손잡이 — 인자가 비면 환경값, 그것도 비면 기본값. on|1|true|yes = 켬."""
    v = (arg or os.environ.get(env, "") or default).strip().lower()
    return v in ("on", "1", "true", "yes")


def _fm_value(v):
    """머리말 값 한 칸 — [a, b] 는 목록, 따옴표는 벗긴다."""
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        return [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip().strip("'\"")]
    return v.strip("'\"")


def front_matter(text):
    """맨 앞 --- … --- 머리말 → dict(값 = 글자 또는 목록). 표준 라이브러리만 · 들여쓴 «- 항목» 목록만 받는다(YAML 전부 ❌)."""
    if not (text.startswith("---\n") or text.startswith("---\r\n")):
        return {}
    lines = text.splitlines()
    end = next((i for i in range(1, min(len(lines), 200)) if lines[i].strip() in ("---", "...")), None)
    if end is None:
        return {}
    fm, key = {}, None
    for ln in lines[1:end]:
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        if key and s.startswith("- "):
            item = s[2:].strip().strip("'\"")
            if item:
                if not isinstance(fm.get(key), list):
                    fm[key] = []
                fm[key].append(item)
            continue
        if ":" in ln and not ln.startswith((" ", "\t")):
            k, v = ln.split(":", 1)
            key = k.strip()
            fm[key] = _fm_value(v) if v.strip() else []
    return fm


class LocalVault:
    """Obsidian CLI 없이 볼트 마크다운을 직접 읽는다(표준 라이브러리만 · 쓰기 0).

    · 노트 목록 = km_wikilink_resolver.inventory_vault(심볼릭 링크 안 따라감 · .git/.obsidian 뺌) + 점(.)으로 시작하는 폴더 뺌
    · 노트 읽기 = km_search_guard.read_nofollow(≤256KB) · 링크 꼴 = km_search_guard.WIKILINK · 태그 = km_fts5_ws.parse_markdown
    · 이름 → 경로 = km_wikilink_resolver.resolve_wikilink(이름이 여럿이면 얕은 경로 하나 — Obsidian 이 링크를 고르는 순서와 같은 꼴)
    · 역링크·태그·속성 검색·글자 검색은 볼트를 «한 번» 훑은 기록으로 답한다(KM_LOCAL_SCAN_MAX 장 · KM_LOCAL_BUDGET 초 넘으면 partial).
    · 로컬 본문 색인(index_db)에 짓기 때 적은 노트별 값(km_fts5_ws notes_scan)이 있으면, 크기·수정 시각이 그때와 같은 노트는
      그 값을 쓰고 다르거나 새 노트만 디스크에서 읽는다(글자 검색 훑기는 그대로 다 읽음) · 수정 시각은 노트마다 한 번만 잰다(stat).
    """

    def __init__(self, root, resolver, guard, fts):
        self.root = os.path.realpath(root)
        self.resolver, self.guard, self.fts = resolver, guard, fts
        self._paths = None
        self.complete = False
        self._scan = None
        self.partial = ""
        self.index_db = None   # 로컬 본문 색인 자리(검사 통과한 것만 · main 이 넣음)
        self.excludes = []     # 색인에서 뺀 폴더(/km:index exclude · main 이 넣음) — 노트 목록에서 빼서 모든 로컬 단계가 안 봄
        self._idx = None       # 색인에 적힌 노트별 값(한 번만 읽음) · 표 없음 = {}
        self._stat = {}        # 노트 → lstat 기록(한 실행에서 한 번)
        self._names = None     # 파일 이름 → 그 이름의 노트들(resolve 용 · 한 번만 지음 · False = 예전처럼 목록 전체를 넘김)
        try:
            self.max_files = max(1, int(os.environ.get("KM_LOCAL_SCAN_MAX", "50000")))
        except ValueError:
            self.max_files = 50000
        try:
            self.budget = max(1.0, float(os.environ.get("KM_LOCAL_BUDGET", "30")))
            if not math.isfinite(self.budget):
                raise ValueError
        except ValueError:
            self.budget = 30.0

    def paths(self):
        if self._paths is None:
            got = []
            if self.resolver is not None:
                inv = self.resolver.inventory_vault(self.root)
                got, self.complete = inv.get("paths") or [], bool(inv.get("complete"))
            self._paths = [nfc(p) for p in got if not any(s.startswith(".") for s in p.split("/"))]
            if self.excludes and self.fts is not None:
                # 2.0.3: 뺀 폴더는 색인 밖 길(최근 변경 보충 · 디스크 글자 검색 · 역링크·링크·태그·속성 · 이름 풀기)에서도 뺀다
                self._paths = [p for p in self._paths if not self.fts.is_excluded(p, self.excludes)]
        return self._paths

    def read(self, rel):
        """노트 글(NFC) · 못 읽거나 256KB 넘으면 None."""
        if self.guard is None:
            return None
        try:
            raw = self.guard.read_nofollow(self.root, rel)
        except FileNotFoundError:
            # 목록은 NFC 로 바꾼 이름이다 — 이름 꼴을 가리는 파일 시스템(Linux ext4 등)에서 NFD 이름 파일은
            # 그 이름으로 못 연다 → 폴더 목록에서 NFC 가 같은 실제 이름을 찾아 한 번 더 연다(macOS APFS 는 안 탐)
            real = self._on_disk(rel)
            if not real or real == rel:
                return None
            try:
                raw = self.guard.read_nofollow(self.root, real)
            except Exception:
                return None
        except Exception:
            return None
        if len(raw) > getattr(self.guard, "MAX_BYTES", 262144):
            return None
        try:
            return nfc(raw.decode("utf-8-sig"))
        except UnicodeError:
            return None

    def stat(self, rel):
        """노트 lstat(심볼릭 링크 안 따라감 · 이름 꼴이 달라 못 찾으면 디스크 이름으로 한 번 더) · 못 재면 None · 한 실행에서 한 번."""
        if rel not in self._stat:
            try:
                sr = os.lstat(os.path.join(self.root, rel))
            except FileNotFoundError:
                real = self._on_disk(rel)
                try:
                    sr = os.lstat(os.path.join(self.root, real)) if real else None
                except OSError:
                    sr = None
            except OSError:
                sr = None
            self._stat[rel] = sr
        return self._stat[rel]

    def _index_rows(self):
        if self._idx is None:
            self._idx = {}
            if self.index_db and self.fts is not None and hasattr(self.fts, "load_scan_rows"):
                try:
                    self._idx = self.fts.load_scan_rows(self.index_db) or {}
                except Exception:
                    self._idx = {}
        return self._idx

    def _row(self, rel, t):
        """노트 글 → 훑기 기록 한 줄(링크 이름 집합 · 태그 · 머리말)."""
        names = set()
        for target in self.guard.WIKILINK.findall(t) if self.guard is not None else ():
            tg = nfc(target.strip())
            if tg:
                names.add(tg.casefold())
                names.add(os.path.splitext(tg.rsplit("/", 1)[-1])[0].casefold())
        raw_tags = self.tags_of(rel, t)
        return {"links": names, "tags": [x.casefold() for x in raw_tags], "tags_raw": raw_tags, "fm": front_matter(t)}

    def _row_indexed(self, rel, idx):
        """색인에 적힌 값으로 훑기 기록 한 줄 — 크기·수정 시각이 짓기 때와 같을 때만 · 다르면 None(디스크에서 읽음)
        · 짓기 때 «못 읽음»(256KB 넘음·해독 실패)으로 적혔으면 False(read() 가 None 인 것과 같음)."""
        r = idx.get(rel)
        if r is None:
            return None
        sr = self.stat(rel)
        if sr is None or not stat.S_ISREG(sr.st_mode) or sr.st_mtime_ns != r[0] or sr.st_size != r[1]:
            return None
        if not r[2]:
            return False
        names = set()
        if self.guard is not None:
            for target in json.loads(r[4]):
                tg = nfc(target.strip())
                if tg:
                    names.add(tg.casefold())
                    names.add(os.path.splitext(tg.rsplit("/", 1)[-1])[0].casefold())
        raw_tags = [x for x in r[5].split() if x] if self.fts is not None else []
        return {"links": names, "tags": [x.casefold() for x in raw_tags], "tags_raw": raw_tags, "fm": front_matter(r[3])}

    def _on_disk(self, rel):
        """NFC 경로 → 디스크에 실제로 적힌 이름 꼴의 경로(마디마다 폴더 목록에서 NFC 가 같은 이름) · 못 찾으면 ""."""
        cur, parts = self.root, []
        for part in rel.split("/"):
            try:
                names = os.listdir(cur)
            except OSError:
                return ""
            hit = part if part in names else next((n for n in names if nfc(n) == part), "")
            if not hit:
                return ""
            parts.append(hit)
            cur = os.path.join(cur, hit)
        return "/".join(parts)

    def resolve(self, name):
        """노트 이름(확장자 없어도 됨) → 볼트 상대 경로 · 없으면 ""."""
        name = nfc((name or "").strip())
        if not name or self.resolver is None:
            return ""
        ps = self.paths()
        by = self._by_name()
        if by:
            # 풀이 함수는 넘긴 목록 전체를 링크마다 다시 다듬는다 → 후보가 될 수 있는 «같은 파일 이름» 노트만 넘긴다
            # (이름·경로 꼴 후보는 모두 파일 이름이 같다 · 목록 전체가 이미 다듬어진 꼴이고 겹침 없음을 _by_name 이 한 번 확인)
            n = name.split("|", 1)[0].split("#", 1)[0].strip()
            n = n if n.endswith(".md") else n + ".md"
            ps = by.get(posixpath.basename(posixpath.normpath(n)) if "/" in n else n, [])
        try:
            r = self.resolver.resolve_wikilink("same", "x.md", name, ps, True)
        except Exception:
            return ""
        if r.get("status") == "resolved":
            return r["source_note"]
        cands = r.get("candidates_before") or []
        return sorted(cands, key=lambda p: (p.count("/"), p))[0] if cands else ""

    def _by_name(self):
        if self._names is None:
            ps = self.paths()
            self._names = False
            rn = getattr(self.guard, "relative_note", None)  # 확인 못 하면(꼴 함수 없음·예외) 예전 길(목록 전체)
            try:
                same = rn is not None and [rn(p) for p in ps] == ps
            except Exception:
                same = False
            if same and len(set(ps)) == len(ps):
                d = {}
                for p in ps:
                    d.setdefault(posixpath.basename(p), []).append(p)
                self._names = d
        return self._names

    def props(self, rel):
        t = self.read(rel)
        return None if t is None else front_matter(t)

    def tags_of(self, rel, text):
        if self.fts is None:
            return []
        try:
            return [x for x in self.fts.parse_markdown(rel, text)[3].split() if x]
        except Exception:
            return []

    def outlinks(self, rel):
        """그 노트에 적힌 [[링크]] 가운데 볼트에서 풀리는 경로(나온 차례 · 중복 없음)."""
        t = self.read(rel)
        if t is None or self.guard is None:
            return []
        out = []
        for target in self.guard.WIKILINK.findall(t):
            p = self.resolve(target)
            if p and p != rel and p not in out:
                out.append(p)
        return out

    def scan(self, terms=()):
        """볼트를 한 번 훑는다 → 노트마다 (링크 이름 집합 · 태그 · 머리말) + 글자 검색 걸림. 같은 실행에서 다시 부르면 기록을 쓴다."""
        terms = tuple(t.casefold() for t in terms if t)
        if self._scan is not None and self._scan["terms"] == terms:
            return self._scan
        paths = self.paths()  # 노트 목록 짓는 시간은 시한에 안 셈
        idx = self._index_rows() if not terms else {}
        t0 = time.monotonic()
        rows, hits, partial = {}, [], ""
        for i, rel in enumerate(paths):
            if i >= self.max_files:
                partial = "max-files"
                break
            if time.monotonic() - t0 > self.budget:
                partial = "budget"
                break
            got = self._row_indexed(rel, idx) if idx else None
            if got is False:
                continue
            if got is not None:
                rows[rel] = got
                continue
            t = self.read(rel)
            if t is None:
                continue
            rows[rel] = self._row(rel, t)
            if terms:
                hay = (rel + "\n" + t).casefold()
                if all(x in hay for x in terms):
                    in_name = all(x in note_name(rel).casefold() for x in terms)
                    hits.append((0 if in_name else 1, -sum(hay.count(x) for x in terms), rel))
        hits.sort()
        self.partial = partial
        self._scan = {"terms": terms, "rows": rows, "hits": [h[2] for h in hits]}
        return self._scan

    def backlinks(self, rel):
        """rel 로 링크하는 노트(이름 또는 볼트 상대 경로로 적힌 링크 · 자기 자신 뺌)."""
        rows = self.scan(self._scan["terms"] if self._scan else ())["rows"]
        keys = {note_name(rel).casefold(), rel.casefold(), os.path.splitext(rel)[0].casefold()}
        return [p for p, r in rows.items() if p != rel and r["links"] & keys]

    def tag_search(self, tag):
        """#tag 또는 #tag/아래 태그를 단 노트 — Obsidian «tag:» 검색과 같은 범위(머리말 + 본문 태그)."""
        tg = nfc(tag).lstrip("#").casefold()
        if not tg:
            return []
        rows = self.scan(self._scan["terms"] if self._scan else ())["rows"]
        return [p for p, r in rows.items() if any(x == tg or x.startswith(tg + "/") for x in r["tags"])]

    def tag_counts(self):
        """태그 → 그 태그를 단 노트 수(머리말 + 본문 · 노트마다 1번) · 대소문자는 한 태그로 합치고 처음 본 꼴로 적는다.
        km_tag_map.py build 의 «tags counts» 대신 쓴다(아래 태그를 위 태그에 더하지 않는다 — 단 태그 그대로)."""
        rows = self.scan(self._scan["terms"] if self._scan else ())["rows"]
        shown, counts = {}, {}
        for p in sorted(rows):
            for tg in dict.fromkeys(rows[p].get("tags_raw") or ()):
                k = tg.casefold()
                shown.setdefault(k, tg)
                counts[k] = counts.get(k, 0) + 1
        return {shown[k]: n for k, n in counts.items()}

    def prop_search(self, key, value, word=""):
        """머리말 key 가 value 인 노트(목록이면 그 안에 있으면) · word 가 있으면 글·경로에 그 낱말도 있어야 함."""
        rows = self.scan(self._scan["terms"] if self._scan else ())["rows"]
        v = nfc(value).casefold()
        out = []
        for p, r in rows.items():
            fv = r["fm"].get(key)
            vals = fv if isinstance(fv, list) else [fv]
            if not any(isinstance(x, str) and x.casefold() == v for x in vals):
                continue
            if word:
                t = self.read(p) or ""
                if word.casefold() not in (p + "\n" + t).casefold():
                    continue
            out.append(p)
        return out

    def text_search(self, q, limit=50):
        """디스크 글자 검색(색인 없을 때) — 낱말 전부가 경로나 글에 든 노트 · 이름에 든 것 먼저 → 많이 나온 차례."""
        terms = [x.strip('"').strip() for x in nfc(q).split()]
        terms = [x for x in terms if x]
        if not terms:
            return []
        return self.scan(terms)["hits"][:limit]


RUN_ID = secrets.token_hex(5)


class Out:
    def __init__(self):
        self.lines = []

    def __call__(self, s=""):
        for ln in str(s).split("\n"):
            self.lines.append(ln)

    def mark(self, s):
        """5판 표지 줄 — 끝에 이번 실행의 run= 을 붙인다(손으로 찍은 표지와 가르기)."""
        self.lines.append("%s run=%s" % (s, RUN_ID))


def check_vmode(a):
    """③ 같은/다른 볼트 다시 확인 → (vmode 칸, 쓸 모드, 볼트에 없다고 확인된 경로 이름 집합 · 있다고 확인된 이름 집합).

    내리기만 한다(2.0.6): 앞 단계(km_search_server.py whose)가 same 이라 해도 경로가 하나도 없으면 other. 경로가 있다는 것만으로
    same 으로 올리지는 않는다 — README.md · 날짜 노트 같은 이름은 다른 볼트에도 있다."""
    model = a["vault_mode"]
    vp = a["vault_path"]
    try:
        top = int(os.environ.get("KM_VMODE_TOP", "3"))
    except ValueError:
        top = 3
    top = min(max(top, 1), 10)
    seen, cand = set(), []
    for x in a["tier1_paths"].split("|"):
        x = x.strip()
        while x.startswith("./"):
            x = x[2:]
        if not x or os.path.isabs(x) or ".." in x.replace("\\", "/").split("/") or x in seen:
            continue
        seen.add(x)
        cand.append(x)
    absent, present = set(), set()
    if not (vp and os.path.isdir(vp) and cand):
        return "model(%s)" % (model or "empty"), model, absent, present
    root = os.path.realpath(vp)
    for x in cand:  # 확장 노트 걸러내기에는 받은 경로 전부(상한 10)를 쓴다 · 판정은 앞 N건만
        f = os.path.realpath(os.path.join(root, x))
        ok = os.path.isfile(f) and os.path.commonpath([root, f]) == root
        (present if ok else absent).add(x)
        if len(present) + len(absent) >= 10:
            break
    k = sum(1 for x in cand[:top] if x in present)
    n = len(cand[:top])
    mode = "same" if k and model == "same" else "other"
    return "%s(%d/%d)" % (mode, k, n), mode, absent, present


def stage_vault(o, R, vault_path, st, local=False):
    """① 볼트 확인. st['vault'] = front|active|unknown (CLI) · local|unknown (기본 · 폴더와 .obsidian 만 본다 · CLI 0)."""
    if local:
        if vault_path and os.path.isdir(vault_path):
            obs = os.path.isdir(os.path.join(vault_path, ".obsidian"))
            st["vault"] = "local"
            o.mark("CLI_VAULT=%s (local%s)" % (os.path.realpath(vault_path), "" if obs else ":no-.obsidian"))
        else:
            st["vault"] = "unknown"
            o.mark("CLI_VAULT=unknown (no-vault-path)")
        return
    if not R.cli_ok:
        o.mark("CLI_VAULT=unknown (no-cli)")
        st["vault"] = "unknown"
        return
    name = R.vault
    rc, out = R.run("vault", "vault", "info=path")
    out_s = out.strip()
    if out_s == "Vault not found.":
        o.mark("CLI_VAULT=active (not-found:%s)" % name)
        R.vault = ""  # 이번 실행만 이름을 뺀다
        st["vault"] = "active"
    elif rc == 0 and out_s and len(out_s.splitlines()) == 1 and out_s.startswith("/"):
        st["vault"] = "front" if name else "active"
        o.mark("CLI_VAULT=%s (%s)" % (out_s, st["vault"]))
        if vault_path:
            try:
                if os.path.realpath(out_s) != os.path.realpath(vault_path):
                    o("⚠ CLI 볼트 ≠ VAULT_PATH (%s ≠ %s) — 파일 읽기와 CLI 숫자가 다른 볼트에서 온다" % (out_s, vault_path))
            except Exception:
                pass
    else:
        why = "timeout" if rc == 124 else ("rc=%s" % rc if rc else "not-a-path")
        o.mark("CLI_VAULT=unknown (%s)" % why)  # 403·오류 = unknown · 이름 그대로 · CLI 단계는 계속
        st["vault"] = "unknown"


def stage_struct(o, a, st, guard):
    """② 구조 문서 3개 + MOC-Map 경로 점수(Phase 0.4)."""
    sd = os.path.join(a["vault_path"], "000-START-HERE") if a["vault_path"] else ""
    miss = [f for f in ("START-HERE", "VAULT-STRUCTURE", "MOC-Map") if not (sd and os.path.isfile(os.path.join(sd, f + ".md")))]
    st["struct"] = 3 - len(miss)
    o.mark("STRUCT_DOCS=%d/3 missing=[%s]" % (st["struct"], " ".join(miss)))
    kw = a["keywords"] or a["query"]
    res = None
    if guard is not None and sd:
        try:
            res = guard.map_routes(os.path.join(sd, "MOC-Map.md"), kw, shown=_SHOWN)
        except Exception:
            res = None
    amb = 0
    if isinstance(res, dict) and res.get("status") == "ok":
        st["hubs"] = res.get("hub_count") or 0
        st["route"] = "ok"
        o.mark("ROUTE_SCAN=ok ROUTE_HUB_COUNT=%d" % st["hubs"])
        amb = 1 if res.get("ambiguous") else 0
    else:
        st["route"] = "unmeasured"
        o.mark("ROUTE_SCAN=unmeasured ROUTE_HUB_COUNT=unmeasured")
    if a["target_status"] == "ambiguous":
        amb = 1
    o.mark("ROUTE_AMBIGUOUS=%d" % amb)
    if isinstance(res, dict) and res.get("status") == "ok":
        hubs = [h.get("path", "") for h in res.get("hubs") or []]
        o("ROUTE_HUBS=" + " | ".join(h for h in hubs if h))
        o("MAP_RESULT=" + json.dumps(res, ensure_ascii=False))
    if amb:
        o("→ ROUTE_AMBIGUOUS=1 — Phase 0.4-D 지도 하강(menu) 블록을 돈다")


def stage_vs(o, a, st):
    """③ VAULT-STRUCTURE 폴더 역할 줄 ≤8 — 그 파일 1개만 읽는다(뺀 폴더가 적힌 줄은 안 냄)."""
    f = os.path.join(a["vault_path"], "000-START-HERE", "VAULT-STRUCTURE.md") if a["vault_path"] else ""
    if not (f and os.path.isfile(f)):
        st["vs_state"] = "absent"
        o.mark("VS_STATE=absent")
        return
    kw = [w.casefold() for w in (a["keywords"] or a["query"]).split() if len(w) >= 2]
    try:
        lines = nfc(open(f, encoding="utf-8").read()).splitlines()
    except Exception:
        lines = []
    if lines and lines[0].strip() == "---":
        end = next((i for i, l in enumerate(lines[1:], 1) if l.strip() == "---"), 0)
        lines = lines[end + 1:]
    out = []
    for l in lines:
        s = l.strip()
        if not s or s.startswith("```"):
            continue
        if not re.search(r"[\w.가-힣-]/|\b\d{3}-|[├└]──", s):
            continue
        if kw and any(k in s.casefold() for k in kw) and (_SHOWN is None or _SHOWN(l)):
            out.append("[vs] " + s[:200])
        if len(out) >= 8:
            break
    st["vs"] = len(out)
    if out:
        for x in out:
            o(x)
        o("→ [vs] 줄에 나온 폴더를 CLI 결과 경로 추리기·path_hint 에 쓴다")
        st["vs_state"] = "ok(%d줄)" % len(out)
    else:
        st["vs_state"] = "none"
    o.mark("VS_STATE=" + st["vs_state"])


def find_tag_map(a):
    for p in (os.environ.get("KM_TAG_MAP", ""), a["tag_map"],
              os.path.join(a["vault_path"], TAG_MAP_NAME) if a["vault_path"] else ""):
        if p and os.path.isfile(p):
            return p
    return ""


def stage_tagrec(o, a, R, st, pick_run, local=False, L=None):
    """④ 추천 태그 — TAG-Map 에서 ≤3 고르고 tag: 검색(태그마다 ≤3 줄). 애매하면 첫 회 1개 + 메뉴.
    local = 태그 검색을 CLI 대신 볼트 직접 읽기(LocalVault.tag_search)로 · 고르기(km_tag_map.py suggest)는 그대로."""
    tm_py = os.path.join(HERE, "km_tag_map.py")
    tag_map = find_tag_map(a)
    state, n, hits, n_to = "", 0, 0, 0
    if a["vault_mode"] == "other" and not (a["vault_path"] and os.path.isdir(a["vault_path"])):
        state = "skipped(other)"
    elif not (a["keywords"] or a["query"] or a["tag_pick"]):
        state = "skipped(none)"
    elif not tag_map:
        state = "absent"
        o("TAG-Map 없음(KM_TAG_MAP·볼트 000-START-HERE 둘 다 · 짝 색인 TAG-Map.tags.tsv 는 같은 폴더에) — 검색 밖에서 만드는 명령은 km_tag_map.py build(보고서 «TAG-Map 명령»)")
    elif not os.path.isfile(tm_py):
        state = "skipped(no-script)"
    elif local and L is None:
        state = "skipped(no-vault)"
    elif not local and not R.cli_ok:
        state = "skipped(no-cli)"
    plan = None
    def suggest(top):
        try:
            r = subprocess.run([sys.executable, "-I", "-B", tm_py, "suggest", "--map", tag_map, "--keywords", a["keywords"],
                                "--query", a["query"], "--top", top, "--pick", a["tag_pick"], "--unfiltered"],
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
            return js(r.stdout.decode("utf-8", "replace"))
        except Exception:
            return None
    if not state:
        plan = suggest("3")
        if isinstance(plan, dict) and local and _EXCL[0]:  # 뺀 폴더의 노트에만 달린 태그는 이름도 내지 않고, 빈 자리는 다음 태그로 채운다
            live = [x.casefold() for x in L.tag_counts()]
            used = lambda t: any((x + "/").startswith(nfc(str(t)).lstrip("#").casefold() + "/") for x in live)
            if not all(used(t.get("tag")) for t in plan.get("tags") or []):
                plan["tags"] = [t for t in (suggest("50") or {}).get("tags") or [] if used(t.get("tag"))][:3]
            plan["menu"] = {c: [t for t in ts if used(t)] for c, ts in (plan.get("menu") or {}).items()}
        if not isinstance(plan, dict):
            state = "absent"
            o("TAG-Map 을 읽지 못함 — 검색 밖에서 km_tag_map.py build 로 다시 만든다")
    if not state:
        amb = bool(plan.get("ambiguous"))
        why = plan.get("ambiguity") or "none"
        take = 2 if plan.get("picked") else (1 if amb else 3)
        tags = (plan.get("tags") or [])[:take]
        if (plan.get("index") or "?") != "full":
            o("⚠ 짝 색인(TAG-Map.tags.tsv) 없음 — 지도 상위 목록만으로 찾음(낮은 빈도 태그는 못 찾는다 · 두 파일을 같은 폴더에)")
        o("추천 태그(%s · 색인 %s): %s" % (why, plan.get("index") or "?", " ".join(
            "%s(%s · %s · %s)" % (t.get("tag"), t.get("count"), t.get("category"), t.get("why")) for t in tags)))
        for x in plan.get("rejected") or []:
            o("목록 밖이라 버림: " + str(x))
        for t in tags:
            name = str(t.get("tag") or "").lstrip("#")
            if not name:
                continue
            if local:
                ps = L.tag_search(name)[:20]
                n += 1
                for p in ps[:3]:
                    o("[tag-rec:#%s] %s" % (name, p))
                hits += len(ps[:3])
                continue
            rc, raw = R.run("tagrec", "search", "query=tag:" + name, "format=json", "limit=20")
            if rc is None:
                break
            if rc == 124:  # 시한 초과 = 찾은 것으로 안 센다(6.2판)
                n_to += 1
                continue
            n += 1
            ps = paths_of(raw) or []
            for p in ps[:3]:
                o("[tag-rec:#%s] %s" % (name, p))
            hits += len(ps[:3])
        if amb and not plan.get("picked"):
            shown = 0
            for c, ts in (plan.get("menu") or {}).items():
                if ts and shown < 4:
                    o("[tag-menu:%s] %s" % (c, " ".join(ts[:15])))
                    shown += 1
            o("→ 애매함(%s) — 위 메뉴에서 물음에 맞는 태그 ≤2 를 골라(이미 찾은 태그 말고 · 목록 밖 이름 ❌) 맨 앞 값 줄에 TAG_PICK=\"#a #b\" 만 더 적어 같은 블록을 1회 더" % why)
        state = "used(%d)" % n if n else ("timeout" if n_to else ("skipped(ambiguous)" if amb else "skipped(none)"))
    st["tagrec"], st["tagrec_k"] = state, n
    o.mark("TAG_REC_HITS=%d" % hits)
    o.mark("TAG_REC_STATE=" + state)


def cli_query(q, cq):
    if cq is not None:
        try:
            return cq.sanitize(q)
        except Exception:
            pass
    return re.sub(r'([^\s"]):(\s|\)|$)', r"\1\2", q)


def fts_db_path(a, fts_mod):
    """로컬 본문 색인 자리 — --body-fts-db → KM_BODY_FTS_DB → 볼트별 기본 자리(/km:index 와 같은 순서)."""
    db_path = (a.get("body_fts_db") or os.environ.get("KM_BODY_FTS_DB", "")).strip()
    if not db_path and a.get("vault_path") and fts_mod is not None:
        db_path = fts_mod.default_db_path(a["vault_path"])
    return db_path


def our_fts_db(a, fts_mod):
    """fts_db_path 가운데 이 볼트의 색인이라고 적힌 것만 → 자리 · 아니면 "" (까닭은 a["fts_why"])."""
    db_path = fts_db_path(a, fts_mod)
    a["fts_why"] = fts_mod.other_vault(db_path, a["vault_path"]) if db_path and a.get("vault_path") and fts_mod is not None else ""
    return "" if a["fts_why"] else db_path


def stage_fts(o, a, st, fts_mod):
    """④.5 로컬 본문 FTS5 색인(선택) — 사용자가 만든 로컬 DB가 있을 때만 실행, 끄기·부재·손상 시 조용히 폴백."""
    raw_mode = (a.get("body_fts") or os.environ.get("KM_BODY_FTS", "auto")).strip().lower()
    if raw_mode in ("off", "0", "false", "disabled", "no"):
        st["fts"], st["fts_n"], st["fts_paths"] = "off", 0, []
        o.mark("FTS_STATE=off fts_hits=0")
        return
    if raw_mode not in ("auto", "on", "ws_uni", "1", "true", "yes"):
        st["fts"], st["fts_n"], st["fts_paths"] = "off", 0, []
        o.mark("FTS_STATE=off(invalid-mode) fts_hits=0")
        return
    if fts_mod is None:
        st["fts"], st["fts_n"], st["fts_paths"] = "unavailable", 0, []
        o.mark("FTS_STATE=unavailable(no-module) fts_hits=0")
        return
    db_path = our_fts_db(a, fts_mod)
    if not db_path or not os.path.isfile(db_path):
        st["fts"], st["fts_n"], st["fts_paths"] = "absent", 0, []
        o.mark("FTS_STATE=absent fts_hits=0")
        return
    ok, reason, _meta = fts_mod.validate_db(db_path)
    if not ok:
        st["fts"], st["fts_n"], st["fts_paths"] = "error", 0, []
        o.mark("FTS_STATE=error(%s) fts_hits=0" % reason)
        return
    q = (a.get("query") or a.get("keywords") or "").strip()
    if not q:
        st["fts"], st["fts_n"], st["fts_paths"] = "empty", 0, []
        o.mark("FTS_STATE=empty fts_hits=0")
        return
    snip_raw = (a.get("body_fts_snippet") or os.environ.get("KM_BODY_FTS_SNIPPET", "off")).strip().lower()
    show_snip = snip_raw in ("on", "1", "true", "yes")
    hits = fts_mod.search_ws_uni(db_path, q, top_k=10, snippet_max_bytes=160, excludes=_EXCL[0])  # 색인을 지은 «뒤»에 뺀 폴더도 뺌
    paths = [h[0] for h in hits]
    state = "ok" if hits else "empty"
    st["fts"], st["fts_n"], st["fts_paths"] = state, len(hits), paths
    o.mark("FTS_STATE=%s fts_hits=%d" % (state, len(hits)))
    for note_path, _score, heading, snip in hits[:8]:
        h_part = (" § " + heading[:60]) if heading else ""
        o("[fts] %s%s" % (note_path, h_part))
        if show_snip and snip:
            o("[fts-snip] %s | %s" % (note_path, snip))
    if len(hits) > 8:
        o("[fts] … 외 %d건" % (len(hits) - 8))


def stage_cli_local(o, a, st, q, L):
    """⑤ 글자 검색(기본 · CLI 0) — 로컬 본문 색인(FTS5)이 돌았으면 그 결과, 색인이 없거나 못 읽으면 안내 1줄 + 디스크 글자 검색.
    표지 꼴(CLI_STATE= · [cli])은 CLI 판과 같다 · 위 [fts] 로 이미 보인 경로는 [cli] 로 다시 찍지 않는다."""
    fts = st.get("fts")
    shown = set((st.get("fts_paths") or [])[:8])
    if L is None or not q:
        state, paths = "absent", []
    elif fts in ("ok", "empty"):
        paths = list(st.get("fts_paths") or [])
        state = "ok" if paths else "empty"
        st["cli_src"] = "fts"
    else:
        if a.get("fts_why"):
            o("본문 색인: %s · 이번엔 디스크 글자 검색으로 찾음" % a["fts_why"])
        elif fts == "absent":
            o("본문 색인 없음 — /km:index rebuild 로 만들면 더 빠르고 정확합니다 · 이번엔 디스크 글자 검색으로 찾음")
        elif fts in ("error", "unavailable"):
            o("본문 색인을 못 읽음(FTS_STATE=%s) — /km:index rebuild 로 다시 만든다 · 이번엔 디스크 글자 검색으로 찾음" % fts)
        paths = L.text_search(q)
        state = "ok" if paths else "empty"
        st["cli_src"] = "disk"
        if L.partial:
            o("CLI_OUT=(디스크 글자 검색 %s — 앞쪽 노트만 봄)" % L.partial)
    st["cli"], st["cli_n"], st["cli_paths"] = state, len(paths), paths
    o.mark("CLI_STATE=%s cli_hits=%d cli_q=%s" % (state, len(paths), q))
    rest = [p for p in paths if p not in shown]
    for p in rest[:10]:
        o("[cli] " + p)
    if len(rest) > 10:
        o("[cli] … 외 %d건(경로·제목으로 추린다)" % (len(rest) - 10))


FRESH_WINDOW_S = 24 * 3600   # 색인이 없을 때 «최근»의 폭
FRESH_SCAN_MAX = 50000       # 수정 시각을 보는 노트 수 상한
FRESH_READ_MAX = 200         # 새로 고친 노트 가운데 글을 열어 볼 수 상한(새것부터)
FRESH_BUDGET_S = 5.0         # 훑는 시간 상한(초)
FRESH_SHOW = 5               # 덧붙이는 줄 수 상한(1.8.24 [fresh:cli] 와 같음)


def stage_fresh(o, a, st, L, fts_mod):
    """⑤.5 최근 수정 노트 보강(2.0 · Obsidian CLI 0) — 로컬 본문 색인을 지은 «뒤»에 고친 노트(색인이 없으면 최근 24시간)
    가운데 질의 핵심어 앞 2개(비면 원문)가 모두 든 노트를 새것부터 ≤5 줄 `[fresh:local]` 로 덧붙인다.
    앞 결과(Tier 1 경로 · [fts] · [cli])에 이미 있는 경로는 뺀다 · 순위는 바꾸지 않는다(1.8.24 Tier 1-S `[fresh:cli]` 자리).
    서버가 다른 볼트의 것이어도 돈다(2.0.6 — 이 볼트를 로컬로 찾는 단계라 서버와 상관없다) · 노트 목록·열기는 LocalVault 그대로(심볼릭 링크 안 따라감 · 볼트 밖 0)."""
    if L is None:
        o.mark("FRESH_STATE=skip(%s) fresh_hits=0" % ("cli-on" if st.get("src") == "cli" else "no-vault"))
        return
    q = " ".join(a["keywords"].split()[:2]) or a["query"]
    terms = [x.strip('"').strip().casefold() for x in nfc(q).split()]
    terms = [x for x in terms if x]
    if not terms:
        o.mark("FRESH_STATE=skip(no-query) fresh_hits=0")
        return
    since, src = None, "24h"
    db = our_fts_db(a, fts_mod)
    if fts_mod is not None and db and os.path.isfile(db):
        since, how = fts_mod.index_built_at(db)
        if since is not None:
            src = "index" if how == "meta" else "index-mtime"
    if since is None:
        since = time.time() - FRESH_WINDOW_S
    paths = L.paths()  # 노트 목록 짓는 시간은 시한에 안 셈(부하가 높을 때 목록만으로 시한을 다 써 한 장도 못 보던 것)
    t0 = time.monotonic()
    recent, partial = [], ""
    for i, rel in enumerate(paths):
        if i >= FRESH_SCAN_MAX:
            partial = "max-files"
            break
        if time.monotonic() - t0 > FRESH_BUDGET_S:
            partial = "budget"
            break
        sr = L.stat(rel)
        if sr is None or not stat.S_ISREG(sr.st_mode):
            continue
        if sr.st_mtime > since:
            recent.append((-sr.st_mtime, rel))
    recent.sort()
    if len(recent) > FRESH_READ_MAX and not partial:
        partial = "max-read"
    seen = set(x.strip() for x in a.get("tier1_paths", "").split("|") if x.strip())
    seen.update((st.get("fts_paths") or [])[:8])
    seen.update((st.get("cli_paths") or [])[:10])
    hits = []
    for neg_mtime, rel in recent[:FRESH_READ_MAX]:
        if time.monotonic() - t0 > FRESH_BUDGET_S:
            partial = partial or "budget"
            break
        if rel in seen:
            continue
        t = L.read(rel)
        if t is None:
            continue
        hay = (rel + "\n" + t).casefold()
        if all(x in hay for x in terms):
            hits.append((rel, -neg_mtime))
    state = ("partial(%s)" % partial) if partial else ("ok" if hits else "empty")
    st["fresh"], st["fresh_n"], st["fresh_paths"] = state, len(hits), [h[0] for h in hits]
    o.mark("FRESH_STATE=%s fresh_hits=%d since=%s recent=%d fresh_q=%s"
           % (state, len(hits), src, len(recent), " ".join(terms)))
    for rel, mt in hits[:FRESH_SHOW]:
        o("[fresh:local] %s (수정 %s)" % (rel, time.strftime("%Y-%m-%d %H:%M", time.localtime(mt))))
    if len(hits) > FRESH_SHOW:
        o("[fresh:local] … 외 %d건" % (len(hits) - FRESH_SHOW))


def stage_cli(o, a, R, st, cq, local=False, L=None):
    """⑤ CLI 검색 — 질의 = 핵심어 앞 2개(비면 원문) · 0 B(rc 0) 또는 시한 초과(남은 마감 ≥ 호출 시한)면 같은 인자로 1회 재시도."""
    kws = a["keywords"].split()
    q = " ".join(kws[:2]) or a["query"]
    if local:
        return stage_cli_local(o, a, st, q, L)
    state, paths, no_retry = "absent", [], ""
    if R.cli_ok and q:
        args = ("search", "query=" + cli_query(q, cq), "format=json", "limit=50")
        pre_stop = R.stopped  # 앞 단계 시한 2회 중단이어도 글자 검색은 최소 1회(6.2판 · 마감·상한은 지킴)
        rc, raw = R.run("search", *args, force=True)
        if rc is not None:
            R.cli_try += 1
        elif pre_stop:
            no_retry = "마감 중단" if R.stopped == "budget" else "시한 초과 %d회 중단" % R.timeouts
        def again():  # 실제로 보낸 재시도만 센다(마감 문턱에 막혀 못 부르면 retry 그대로 · 첫 결과 유지 · verifier 6.1)
            rc2, raw2 = R.run("search", *args, force=True)
            if rc2 is None:
                return rc, raw
            R.retry += 1
            R.cli_try += 1
            return rc2, raw2
        if rc == 0 and not raw.strip():
            rc, raw = again()
        elif rc == 124:  # 시한 초과 → 남은 마감이 호출 시한 이상일 때만 같은 인자로 1회(6.1판)
            left = R.left()
            if R.stopped == "budget":
                no_retry = "마감 중단"
            elif left < R.timeout:
                no_retry = "재시도 예산 없음"
                o("CLI_OUT=(시한 %ds 초과 · 재시도 예산 없음 — 남은 %.1f초 < 시한 %ds)" % (int(R.timeout), max(0.0, left), int(R.timeout)))
            else:
                rc, raw = again()
                if not R.retry:
                    no_retry = "마감 중단"
        ps = paths_of(raw)
        if rc is None:
            state = "error"
        elif ps is None:
            state = "empty" if "No matches" in raw else "error"
            if raw.strip():
                o("CLI_OUT=" + first_line(raw))
            elif rc == 124 and no_retry != "재시도 예산 없음":
                o("CLI_OUT=(시한 %ds 초과%s)" % (int(R.timeout), " · 재시도 뒤" if R.retry else ""))
        else:
            paths = ps
            state = "ok" if ps else "empty"
    elif R.cli_ok:
        state = "empty"
    st["cli"], st["cli_n"], st["cli_paths"] = state, len(paths), paths
    tail = " retry=%d" % R.retry if R.retry else (" retry=0(%s)" % no_retry if no_retry else "")
    o.mark("CLI_STATE=%s cli_hits=%d cli_q=%s%s" % (state, len(paths), q, tail))
    for p in paths[:10]:
        o("[cli] " + p)
    if len(paths) > 10:
        o("[cli] … 외 %d건(경로·제목으로 추린다)" % (len(paths) - 10))


def ext_local(o, a, notes, c, L):
    """⑥ 1단 확장(기본 · CLI 0) — CLI 판과 같은 줄 꼴([prop]·[bl]·[ln]·[tag:#t]·[type:v]/[status:v])을 볼트 직접 읽기로."""
    if L is None:
        return "skip(no-vault)"
    if not notes:
        return "skip(no-notes)"
    tags, prop_kv = [], ""
    for n in notes:
        rel = L.resolve(n)
        p = L.props(rel) if rel else None
        if isinstance(p, dict):
            c["prop"] += 1
            t = p.get("tags") or []
            tl = [t] if isinstance(t, str) else ([str(x) for x in t] if isinstance(t, list) else [])
            tl = [x.lstrip("#") for x in tl if x]
            al = p.get("aliases") or "-"
            o("[prop] %s — type=%s · tags=%s · aliases=%s" % (n, p.get("type") or p.get("kind") or "-", ",".join(tl[:5]) or "-", al))
            for x in tl[:2]:
                if x not in tags:
                    tags.append(x)
            if not prop_kv:
                pk = "type" if p.get("type") else ("status" if p.get("status") else "")
                if pk:
                    v = p.get(pk)
                    v = v[0] if isinstance(v, list) and v else v
                    if isinstance(v, str) and v.strip() and "]" not in v:
                        prop_kv = (pk, v.strip())
        else:
            o("[prop] %s — 속성 없음/읽기 실패" % n)
        if not rel:
            continue
        bl = L.backlinks(rel)
        c["bl"] += len(bl)
        o("[bl] %s — 역링크 %d건" % (n, len(bl)))
        for x in bl[:3]:
            o("[bl] " + x)
        ln = L.outlinks(rel)
        c["ln"] += len(ln)
        for x in ln[:3]:
            o("[ln] " + x)
    for t in tags[:2]:
        for x in L.tag_search(t)[:3]:
            o("[tag:#%s] %s" % (t, x))
            c["tag"] += 1
    if prop_kv:
        pk, pv = prop_kv
        k1 = ((a["keywords"] or a["query"]).split() or [""])[0]
        for x in L.prop_search(pk, pv, k1)[:3]:
            o("[%s:%s] %s" % (pk, pv, x))
            c["type"] += 1
    return "partial(%s)" % L.partial if L.partial else "done"


def rank_wikihop(rank, L, cap=5, min_seeds=2):
    """위키링크 한 걸음 순위 보강 — 씨앗(로컬 순위 전부)의 [[링크]] 대상 + 역링크 가운데 씨앗 min_seeds 개 이상과 이어진
    노트를 (이어진 씨앗 수 ↓ · 가장 앞 씨앗 순위 · 처음 본 차례)로 ≤cap 장 골라, 로컬 순위와 같은 가중 RRF(k=60 · 같은 점수는
    로컬 먼저)로 합친다. 반환 = (새 순위, 상태 낱말). 볼트 읽기 없음 → 순위 그대로."""
    if L is None or not rank:
        return list(rank), "skip(no-vault)" if L is None else "skip(no-rank)"
    seen = set(rank)
    hits, order, best = {}, [], {}
    for i, seed in enumerate(rank):
        nb = []
        for p in list(L.outlinks(seed)) + list(L.backlinks(seed)):
            p = nfc(str(p)).replace("\\", "/")
            if p.endswith(".md") and p not in seen and p not in nb:
                nb.append(p)
        for p in nb:
            if p not in hits:
                hits[p], best[p] = 0, i
                order.append(p)
            hits[p] += 1
    hop = sorted((p for p in order if hits[p] >= min_seeds), key=lambda p: (-hits[p], best[p], order.index(p)))[:cap]
    if not hop:
        return list(rank), "none(0)"
    scores = {}
    for paths in (rank, hop):
        for r, p in enumerate(paths, 1):
            scores[p] = scores.get(p, 0) + Fraction(1, 60 + r)
    return sorted(scores, key=scores.get, reverse=True), "on(%d)" % len(hop)


def stage_ext(o, a, R, st, cq, local=False, L=None):
    """⑥ 1단 확장 — 노트 ≤2 마다 properties·backlinks·links, 태그 검색, 속성 좁히기(S4) · 호출 ≤8."""
    notes, src = [], "model"
    if a["ext_notes"]:
        notes = [x for x in re.split(r"[|\n]", a["ext_notes"]) if x.strip()][:2]
    if not notes and a["tier1_top"]:
        notes, src = [x for x in a["tier1_top"].split("|") if x.strip()][:2], "tier1"
    if not notes and st.get("cli_paths"):
        ps = [p for p in st["cli_paths"] if p.endswith(".md")]
        kw = [k.casefold() for k in (a["keywords"] or a["query"]).split() if len(k) >= 2]
        hit = [p for p in ps if any(k in note_name(p).casefold() for k in kw)]
        notes, src = [note_name(p) for p in (hit + [p for p in ps if p not in hit])[:2]], "cli"
    notes = [os.path.splitext(n.strip())[0] if n.strip().endswith(".md") else n.strip() for n in notes]
    gone = {note_name(x) for x in st.get("vm_absent", ())} - {note_name(x) for x in st.get("vm_present", ())}
    if src in ("model", "tier1") and gone:
        pool = [x for x in re.split(r"[|\n]", a["ext_notes"] if src == "model" else a["tier1_top"]) if x.strip()]
        pool = [os.path.splitext(x.strip())[0] if x.strip().endswith(".md") else x.strip() for x in pool]
        drop = [x for x in pool if x in gone]
        if drop:
            o("EXT_DROP=%d (볼트에 없음: %s)" % (len(drop), ", ".join(drop)[:120]))
            notes = [x for x in pool if x not in gone][:2]
    if not notes and st.get("cli_paths") and src != "cli":
        ps = [p for p in st["cli_paths"] if p.endswith(".md")]
        kw = [k.casefold() for k in (a["keywords"] or a["query"]).split() if len(k) >= 2]
        hit = [p for p in ps if any(k in note_name(p).casefold() for k in kw)]
        notes, src = [note_name(p) for p in (hit + [p for p in ps if p not in hit])[:2]], "cli"
    if not local and _SHOWN is not None:  # CLI 는 이름으로 노트를 고르고 뺀 폴더를 모른다
        notes = [n for n in notes if not _SHOWN.hides(n)]
    if not notes:
        src = "none"
    c = {"prop": 0, "bl": 0, "ln": 0, "tag": 0, "type": 0}
    tags, prop_kv = [], ""
    if local:
        state = ext_local(o, a, notes, c, L)
    elif not R.cli_ok:
        state = "skip(no-cli)"
    elif not notes:
        state = "skip(no-notes)"
    else:
        state = "done"
        for n in notes:
            rc, praw = R.run("ext", "properties", "file=" + n, "format=json")
            if rc is None:
                break
            p = js(praw)
            if isinstance(p, dict):
                c["prop"] += 1
                t = p.get("tags") or []
                tl = [t] if isinstance(t, str) else ([str(x) for x in t] if isinstance(t, list) else [])
                tl = [x.lstrip("#") for x in tl if x]
                o("[prop] %s — type=%s · tags=%s · aliases=%s" % (n, p.get("type") or p.get("kind") or "-", ",".join(tl[:5]) or "-", p.get("aliases") or "-"))
                for x in tl[:2]:
                    if x not in tags:
                        tags.append(x)
                if not prop_kv:
                    pk = "type" if p.get("type") else ("status" if p.get("status") else "")
                    if pk:
                        v = p.get(pk)
                        v = v[0] if isinstance(v, list) and v else v
                        if isinstance(v, str) and v.strip() and "]" not in v:
                            prop_kv = (pk, v.strip())
            else:
                o("[prop] %s — 속성 없음/읽기 실패" % n)
            rc, braw = R.run("ext", "backlinks", "file=" + n, "format=json")
            if rc is not None:
                b = js(braw)
                bl = [(x.get("file") or "") if isinstance(x, dict) else str(x) for x in b] if isinstance(b, list) else []
                bl = [x for x in bl if kept(x)]
                c["bl"] += len(bl)
                o("[bl] %s — 역링크 %d건%s" % (n, len(bl), "" if isinstance(b, list) else " (CLI 목록 아님)"))
                for x in bl[:3]:
                    o("[bl] " + x)
            rc, lraw = R.run("ext", "links", "file=" + n)
            if rc is not None:
                ln = [l.strip() for l in lraw.splitlines() if l.strip().endswith(".md") and kept(l.strip())]
                c["ln"] += len(ln)
                for x in ln[:3]:
                    o("[ln] " + x)
        # 확장 상한 8 = 노트 2 × 3 + 태그·속성 2 · 속성 좁히기([type:]/[status:] 를 내는 유일한 호출)를 먼저 남기고 태그 검색을 줄인다
        reserve = 1 if prop_kv else 0
        for t in tags[:2]:
            if CAP["ext"] - R.used["ext"] <= reserve:
                break
            rc, traw = R.run("ext", "search", "query=tag:" + t, "format=json", "limit=20")
            if rc is None:
                break
            for x in (paths_of(traw) or [])[:3]:
                o("[tag:#%s] %s" % (t, x))
                c["tag"] += 1
        if prop_kv:
            pk, pv = prop_kv
            pq = '[%s:"%s"]' % (pk, pv) if " " in pv else "[%s:%s]" % (pk, pv)
            k1 = ((a["keywords"] or a["query"]).split() or [""])[0]
            if k1:
                pq += " " + cli_query(k1, cq)
            rc, praw = R.run("ext", "search", "query=" + pq, "format=json", "limit=20")
            if rc is not None:
                for x in (paths_of(praw) or [])[:3]:
                    o("[%s:%s] %s" % (pk, pv, x))
                    c["type"] += 1
        if R.stopped:
            state = "partial(%s)" % R.stopped
    st["ext"], st["ext_calls"] = state, R.used["ext"]
    st.update(c)
    o.mark("EXT_STATE=%s ext_calls=%d EXT_SRC=%s" % (state, R.used["ext"], src))


def stages_line(st, R, run):
    kd = R.kind if R else {}
    return ("KM_STAGES vault=%s struct=%s hubs=%s vs=%s tagrec=%s:%s cli=%s:%s ext=%s:%s prop=%s bl=%s ln=%s tag=%s type=%s calls=%s timeouts=%s"
            " c_vault=%d c_search=%d c_props=%d c_bl=%d c_ln=%d c_tag=%d mode=%s retry=%d cli_try=%d vmode=%s fts=%s:%s src=%s run=%s"
            % (st.get("vault", "unknown"), "%s/3" % st["struct"] if isinstance(st.get("struct"), int) else st.get("struct", "skip"),
               st.get("hubs", "na"), st.get("vs", 0), st.get("tagrec", "skip"), st.get("tagrec_k", 0),
               st.get("cli", "skip"), st.get("cli_n", 0), st.get("ext", "skip"), st.get("ext_calls", 0),
               st.get("prop", 0), st.get("bl", 0), st.get("ln", 0), st.get("tag", 0), st.get("type", 0),
               R.calls if R else 0, R.timeouts if R else 0,
               kd.get("vault", 0), kd.get("search", 0), kd.get("props", 0), kd.get("bl", 0), kd.get("ln", 0), kd.get("tag", 0), run, R.retry if R else 0, R.cli_try if R else 0, st.get("vmode", "model(empty)"), st.get("fts", "skip"), st.get("fts_n", 0), st.get("src", "local"), RUN_ID))


def main(argv):
    o = Out()
    st = {}
    R = None
    run = "main"
    try:
        a, unknown = parse_args(argv)
        # 7판(2.0): Obsidian CLI 는 명시로 켰을 때만(--obsidian-cli on · KM_OBSIDIAN_CLI=on) — 기본은 볼트 직접 읽기(CLI 0)
        use_cli = switch_on(a["obsidian_cli"], "KM_OBSIDIAN_CLI")
        st["src"] = "cli" if use_cli else "local"
        run = "pick" if a["tag_pick"] else "main"
        vm, mode_used, st["vm_absent"], st["vm_present"] = check_vmode(a)
        st["vmode"] = vm
        if not vm.startswith("model("):
            o.mark("VAULT_MODE_CHECK=%s model=%s → VAULT_MODE=%s" % (vm, a["vault_mode"] or "empty", mode_used))
        a["vault_mode"] = mode_used
        if a["vault_mode"] == "other" and not (a["vault_path"] and os.path.isdir(a["vault_path"])):
            # 6.4판: 찾을 로컬 볼트가 없을 때만 로컬 0회(예전 other 갈래 그대로)
            st.update(vault="skip", struct="skip", tagrec="skipped(other)")
            o.mark("STRUCT_STATE=skip(other)")
            return o, st, R, run
        if a["vault_mode"] == "other":
            # 6.4판: 서버 결과는 다른 볼트 것 — 그 이름으로 1단 확장하지 않고 이 볼트를 로컬로 찾는다
            if a["tier1_top"]:
                o("EXT_DROP=%d (다른 볼트 색인 결과 — 1단 확장에 안 씀)" % len([x for x in a["tier1_top"].split("|") if x.strip()]))
            a["tier1_top"] = a["tier1_paths"] = ""
        if unknown:
            o("KM_STAGE_ARGS=모르는 인자 %d개 무시(%s)" % (len(unknown), " ".join(unknown)[:60]))
        if not a["vault_name"] and a["vault_path"]:
            a["vault_name"] = os.path.basename(a["vault_path"].rstrip("/"))
        cli = a["cli"] or os.environ.get("OBSIDIAN_CLI", "") or CLI_DEFAULT
        R = Runner(cli, a["vault_name"])
        R.cli_ok = os.path.isfile(cli) and os.access(cli, os.X_OK)
        local = not use_cli
        L = None
        if local and a["vault_path"] and os.path.isdir(a["vault_path"]):
            L = LocalVault(a["vault_path"], load_module("km_wikilink_resolver"), load_module("km_search_guard"),
                           load_module("km_fts5_ws"))
        fts_m = load_module("km_fts5_ws")
        excl, why = [], ""
        if fts_m is not None and a["vault_path"]:
            excl, why = fts_m.exclude_state(a["vault_path"], fts_db_path(a, fts_m))
            excl = [fts_m.EVERYTHING] if why else excl
        global _EXCL, _SHOWN
        _EXCL = (excl, fts_m, a["vault_path"])
        _SHOWN = fts_m.ShownLines(a["vault_path"], excl) if excl else None
        if L is not None:
            L.excludes = excl
        if excl:
            if why:
                o("EXCLUDE_DIRS=알 수 없음 — 어느 폴더를 빼야 하는지 몰라 이번에는 이 볼트의 노트를 보여 주지 않습니다. 고치면 다시 됩니다: %s" % why)
                L, a["ext_notes"] = None, ""
            else:
                o("EXCLUDE_DIRS=%s (색인에서 뺀 폴더 — 최근 변경 보충·글자 검색·1단 확장에서도 뺌)" % " · ".join(d + "/" for d in excl))
            t1 = [x.strip() for x in a["tier1_paths"].split("|") if x.strip()]
            gone = {note_name(x) for x in t1 if not kept(x)} - {note_name(x) for x in t1 if kept(x)}  # tier1_top 은 이름뿐이라 경로로 짝지어 뺀다
            for key in ("tier1_top", "tier1_paths"):
                if a.get(key):
                    a[key] = "|".join(x for x in a[key].split("|") if kept(x.strip()) and x.strip() not in gone)
        cq = load_module("km_cli_query")
        def guard(name, fn, *fa):
            """한 단계가 예외로 죽어도 다음 단계·표지는 이어진다(그 단계 표지는 error 로)."""
            try:
                fn(*fa)
            except Exception as e:
                o("KM_STAGE_ERROR=%s:%s: %s" % (name, type(e).__name__, str(e)[:60]))
                dflt = {"vault": ("vault", "unknown", "CLI_VAULT=unknown (error)"),
                        "vs": ("vs_state", "error", "VS_STATE=error"),
                        "tagrec": ("tagrec", "error", "TAG_REC_STATE=error"),
                        "fts": ("fts", "error", "FTS_STATE=error fts_hits=0"),
                        "cli": ("cli", "error", "CLI_STATE=error cli_hits=0 cli_q="),
                        "fresh": ("fresh", "error", "FRESH_STATE=error fresh_hits=0"),
                        "ext": ("ext", "error", "EXT_STATE=error ext_calls=%d EXT_SRC=none" % R.used["ext"])}.get(name)
                if name == "struct":
                    st.setdefault("struct", 0)
                    st.setdefault("route", "unmeasured")
                elif dflt:
                    st[dflt[0]] = dflt[1]
                    o.mark(dflt[2])
                st.setdefault("cli", "error")
                st.setdefault("cli_n", 0)
                st.setdefault("tagrec", "error")
                st.setdefault("fts", "error")
                st.setdefault("fts_n", 0)
                if name == "ext":
                    st["ext_calls"] = R.used["ext"]

        guard("vault", stage_vault, o, R, a["vault_path"], st, local)
        if run == "pick":
            st["struct"] = "pick"
            guard("tagrec", stage_tagrec, o, a, R, st, True, local, L)
            return o, st, R, run
        guard("struct", stage_struct, o, a, st, load_module("km_search_guard"))
        guard("vs", stage_vs, o, a, st)
        guard("tagrec", stage_tagrec, o, a, R, st, False, local, L)
        o.mark("STRUCT_STATE=ran STRUCT_DOCS=%d/3 ROUTE_SCAN=%s VS_STATE=%s TAG_REC_STATE=%s"
          % (st["struct"], st.get("route", "unmeasured"), st.get("vs_state", "absent"), st.get("tagrec")))
        guard("fts", stage_fts, o, a, st, load_module("km_fts5_ws"))
        if L is not None and st.get("fts") in ("ok", "empty"):
            L.index_db = fts_db_path(a, load_module("km_fts5_ws"))  # 검사 통과한 색인만 — 1단 확장 훑기가 짓기 때 값을 씀
        guard("cli", stage_cli, o, a, R, st, cq, local, L)
        guard("fresh", stage_fresh, o, a, st, L, load_module("km_fts5_ws"))
        guard("ext", stage_ext, o, a, R, st, cq, local, L)
        if switch_on(a["rank_json"], "KM_LOCAL_RANK_JSON"):
            # 기계용 순위(선택): 로컬 단계가 찾은 노트를 1위부터 — 볼트 뿌리 기준 상대 경로 · NFC · «/» · .md 포함 · 대소문자 그대로
            rank = []
            for p in list(st.get("fts_paths") or []) + list(st.get("cli_paths") or []):
                p = nfc(str(p)).replace("\\", "/")
                while p.startswith("./"):
                    p = p[2:]
                if p.endswith(".md") and not p.startswith("/") and ".." not in p.split("/") and p not in rank:
                    rank.append(p)
            if switch_on(a["rank_wikihop"], "KM_RANK_WIKIHOP"):
                # 위키링크 한 걸음을 순위에(선택 · 기본 꺼짐) — 찾은 노트 둘 이상이 함께 잇는 노트 ≤5 를 같은 가중 RRF 로
                try:
                    rank, st["wikihop"] = rank_wikihop(rank, L)
                except Exception as e:
                    st["wikihop"] = "error(%s)" % type(e).__name__
                o("RANK_WIKIHOP=%s" % st["wikihop"])
            rank_js = json.dumps(rank, ensure_ascii=False, separators=(",", ":"))
            # 사람이 읽는 줄 + 셸로 넘길 줄(표준 base64 · 글자 집합 A-Z a-z 0-9 + / = 뿐) — 노트 이름의 따옴표·$(…)·백틱이
            # 셸 블록 안으로 들어가지 않게 Tier 2-D 블록은 B64 줄만 넘긴다
            st["rank_lines"] = ["LOCAL_RANK_JSON=" + rank_js,
                                "LOCAL_RANK_B64=" + base64.b64encode(rank_js.encode("utf-8")).decode("ascii")]
        hubs = st.get("hubs", "na")
        if st.get("fts") == "ok":
            local_tier = "로컬 본문 색인(FTS5)"
        elif st["cli"] in ("ok", "empty"):
            local_tier = "Obsidian CLI" if use_cli else "로컬 글자 검색"
        else:
            local_tier = "텍스트 검색"
        if a["vault_mode"] == "other":
            # 6.4판: 서버 색인 = 다른 볼트 → 이 볼트 로컬 검색이 본 검색 · 서버 결과는 기본 숨김
            if a["show_other"] in ("1", "true", "yes", "on"):
                tier = "이 볼트 로컬 검색(%s) + GraphRAG 서버 (다른 vault 인덱스 — 서버 본문 기반)" % local_tier
            else:
                tier = "이 볼트 로컬 검색(%s) · 연결된 서버는 이 볼트의 색인으로 확인되지 않아 숨김" % local_tier
        elif a["graphrag_state"] == "ok":
            tier = "GraphRAG 서버"
        elif a["graphrag_state"] == "disabled(config)":
            tier = "%s · 검색 서버 꺼짐(설정)" % local_tier
        elif a["graphrag_state"] == "disabled(exclude)":
            lost = not (a["vault_path"] and os.path.isdir(os.path.expanduser(a["vault_path"])))
            tier = "%s · 검색 서버에 묻지 않음(%s)" % (local_tier, "볼트 폴더를 찾지 못함" if lost else "뺀 폴더를 알 수 없음")
        else:
            tier = local_tier
        fts_part = " + 본문 색인(%d건)" % st.get("fts_n", 0) if st.get("fts") == "ok" else ""
        graph = " + 그래프 확장(backlinks %d)" % st.get("bl", 0) if st.get("ext", "").startswith(("done", "partial")) else ""
        # 글자 검색 칸 이름 = 실제로 Obsidian CLI 를 불렀을 때만 «CLI» · 기본(로컬 읽기)은 «로컬» — 상태 낱말·건수·칸 차례는 같다
        # (표지 변수 CLI_STATE · cli_hits · KM_STAGES 칸 이름은 그대로)
        lane = "CLI" if use_cli else "로컬"
        o("끝 줄(그대로 베껴 쓰기): 검색: %s · %s %s(%d건) + 구조 문서(%d/3 참조 · 허브 %s · VS %d줄) + 태그 추천(%s)%s%s"
          % (tier, lane, st["cli"], st["cli_n"], st["struct"], hubs if hubs != "na" else 0, st.get("vs", 0), st.get("tagrec"), fts_part, graph))
        if R.stopped:
            o("⚠ CLI 호출 중단(%s) — 시한 %ds · 마감 %ds · 남은 단계는 건너뜀" % (R.stopped, int(R.timeout), int(R.budget)))
    except Exception as e:  # 표지 없이 죽지 않는다
        o("KM_STAGE_ERROR=%s: %s" % (type(e).__name__, str(e)[:80]))
    return o, st, R, run


if __name__ == "__main__":
    o, st, R, run = main(sys.argv[1:])
    last = stages_line(st, R, run)
    lines = o.lines
    if len(lines) > MAX_LINES - 1:
        keep = MAX_LINES - 2
        lines = lines[:keep] + ["… 줄 상한 %d — %d줄 생략" % (MAX_LINES, len(o.lines) - keep)]
    try:
        extra = list(st.get("rank_lines") or [])  # 선택 순위 줄 둘은 줄 상한에 안 잘리게 끝 바로 앞
        sys.stdout.buffer.write(("\n".join(lines + extra + [last]) + "\n").encode("utf-8", "replace"))
        sys.stdout.flush()
    except Exception:
        pass
    sys.exit(0)
