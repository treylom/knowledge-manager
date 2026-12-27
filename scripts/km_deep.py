#!/usr/bin/env python3
"""km_deep.py — 깊은 검색의 이음(기어 1 · 2): 로컬 순위 + 그래프 서버 순위 → (조건이 다 맞을 때만) S2 순차 최대 2라운드
→ km_fusion 으로 결합 순위 한 줄(보충 검색이 돌았거나 모델이 STOP = DEEP_RULE_MULTI · 작은 볼트 = DEEP_RULE_SMALL · QUICK = 덧붙임 · 그 밖 = search_order 1 대 1 · 2.0.3).

조건이 하나라도 빠지면 덜 하는 쪽으로 내려간다: S2 건너뜀 → 1 대 1 결합만 → 로컬만.

부품(고치지 않고 부르기만): km_s2.run(순차 S2) · km_fusion.search_order(1 대 1) · km_llm_transport.call(보충 질의 만들기 ·
transport 를 주입하지 않았을 때만 km_s2 가 스스로 불러 옴) · km_cli_stage.LocalVault 의 열기(심볼릭 링크 안 따라감).

서버 호출 둘 — 주입 가능한 http 함수 하나로(표준 라이브러리 urllib · 요청 1 = 호출 1 · 다시 보내기 0 · 시한 HTTP_TIMEOUT_S):
  GET  {api}/api/search?q=&top_k=&mode=hybrid → results[].source_note (+ note_id) · snapshot_id
  POST {api}/api/rerank {q, snapshot_id, ids} → {snapshot_id, model, scores}   (그림자 서버 모의 계약 · 지금 운영 API 아님)
  {api} 는 부르는 쪽이 넘긴 값만 쓴다 — 이 대본 안에 기본 주소는 없다(비면 서버 호출 0 · 로컬만).

질문 한 건의 상태는 메모리에만(파일 0): snapshot_id · 경로↔ID 대응 · 호출 수 {search, generate, rerank}.
  경로 = NFC · «/» · .md · 볼트 상대 · 그 볼트에 실제로 있는 것만(없으면 버리고 dropped 에 셈).
  한 경로에 다른 ID · 한 ID 에 다른 경로 = 그 대응을 버림(그 노트는 S2 후보에서 빠지고 1 대 1 에는 경로로 그대로 쓴다).

S2 는 전부 참일 때만: 같은 볼트 · 첫 검색 응답에 snapshot_id 와 모든 행의 note_id · 동의(deep_permission) · 발췌가 글을 돌려줌.
동의는 deep_permission() 한 곳에서만 읽고, 그 함수는 마법사의 km_tofugraph_wizard.consent_state(cfg) 하나만 부른다
(길을 골랐고 · 4단계 «예» 기록이 있고 · 그 기록의 길과 고지문 지문이 지금 것과 같을 때만 참 — 길 이름만으로는 거짓).
이 대본은 설정 키를 직접 읽거나 고지문 지문을 스스로 계산하지 않는다. 거짓이면 S2 0(모델 호출 0) · 1 대 1 결합까지만(작은 볼트는 재순위 1번 뒤 DEEP_RULE_SMALL) ·
KM_DEEP 줄 s2=skip(consent:<마법사 까닭>).

발췌(approved_excerpt · 벤치 발신기 구성과 맞춤):
  노트당 조각 하나 = 머리말 뺀 본문 앞 EXCERPT_CHARS_PER_NOTE 자(NFC 뒤 글자 수 · 제목·경로·라벨 없음) · 조각 사이 줄바꿈 하나.
  첫 차례 = 첫 검색 순위 앞 EXCERPT_NOTES_ROUND1 개. 둘째 차례 = 그 다섯을 그대로 두고, 첫 보충 검색 순위에서 아직 안 고른
  노트를 앞에서부터 EXCERPT_NOTES_ADDED_ROUND2 개 더함(누적 10 · 합친 순위에서 새로 뽑지 않음). km_s2 가 넘기는 합친 순위는
  쓰지 않고 이음이 보존한 두 순위로 고른다. 읽을 수 없거나 본문이 빈 노트는 건너뛰고 그 자리를 다음 순위로 채우지 않는다.
  합이 EXCERPT_MAX_CHARS 를 넘으면 None(구조상 10 × 1,199 + 9 = 11,999 라 안 넘음 · 상수가 바뀔 때의 방어). 다른 볼트 = 늘 None.
  벤치와 다른 점: 벤치는 가린(마스킹) 본문을 보냈고 제품판은 가림 없음 · 모자랄 때 벤치 발신기는 거부했고 제품판은 있는
  만큼 보내고 수를 KM_DEEP 줄 excerpt=<첫 차례>,<둘째 차례> 에 찍는다(0개면 None).

출력(표준출력 · 두 줄): DEEP_RANK_JSON=[…] · KM_DEEP fused=… s2=… calls=search:a,generate:n,rerank:m excerpt=n1,n2 dropped=d vmode=…
  s2 = ran(hops=N) | skip(<까닭>) | stopped(<까닭>) · 까닭 = REASONS 또는 consent:<마법사 까닭>.
  s2=skip(small-vault) = 첫 응답의 snapshot_note_count(그 스냅숏 세대에 서버가 등록한 노트 수) ≤ SMALL_VAULT_NOTES(50)
  (작은 볼트 정책) → 보충 질의 0 · 첫 풀 재순위 1번 뒤 DEEP_RULE_SMALL(2.0.3 = 로컬 먼저). 그 값이 없거나 양의 정수가 아니면 모름 = S2 그대로.
  --mode QUICK(단순 질문 · AUTO 가 QUICK 으로 고른 것 포함) = 서버 검색 한 번 · 로컬 순위 그대로 + 기어 2 에서만 나온 노트를 뒤에
  덧붙임(fused=append · 결합 비율 확정 전 기본) · s2=skip(quick) · 모델 호출 0
  (2.0.2 · 스위치 없는 /km:search 도 기어 1·2 를 같이 쓰게 — 동의는 그대로 따로: 동의 없으면 DEEP 이어도 S2 0).
  S2 를 돈 뒤 경로↔ID 대응이 깨져 후보에서 빠졌던 첫 검색 노트는 S2 순위 뒤에 첫 검색 차례로 붙여 결합에 넣는다(이음에서 정함).
질문 글 · 발췌 · 노트 본문은 찍지 않는다.
"""
import argparse
import base64
import binascii
import importlib.util
import json
import math
import os
import re
import sys
import unicodedata
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)  # km_s2 · km_fusion(→ km_pack) · km_llm_transport 를 같은 폴더에서

# km_s2.run 1회의 재순위 함수 호출 상한 — 넘으려 하면 안 보냄. km_s2._rank 는 라운드가 끝날 때마다 «누적 질의 수»만큼 부른다:
# 라운드는 최대 2개(km_s2.QUERIES_PER_ROUND) 질의 → 1라운드 끝 1+2 = 3 · 2라운드 끝 3+2 = 5 ⇒ 3 + 5 = 8.
# 같은 셈으로 검색 요청 최대 = 첫 검색 1 + 2라운드 × 2 = 5(마법사 SERVER_SEARCH_MAX).
RERANK_MAX_REQUESTS = 8
EXCERPT_NOTES_ROUND1 = 5         # 발췌 첫 차례 = 첫 검색 순위 앞 5개
EXCERPT_NOTES_ADDED_ROUND2 = 5   # 발췌 둘째 차례 = 그 5개 + 첫 보충 검색의 새 노트 5개(누적 10)
EXCERPT_CHARS_PER_NOTE = 1199    # 노트당 조각 = 머리말 뺀 본문 앞 1,199자
EXCERPT_MAX_CHARS = 12000        # km_s2.run 이 받는 발췌 글자 상한(넘으면 None)
# 검색 서버에 «요청»하는 수와 받은 뒤 «자르는» 수를 따로 둔다 — 벤치 기록(12-15 본 120)과 같게: 검색 요청 깊이 100
# (sealed120 in/01~03-search RUN.json rerank_depth=100) · 받은 순위에서 첫 검색은 앞 50 · 보충 검색은 질의마다 앞 25
# (벤치 재생 코드 vault_replay.py:52 hits(question, 50) · :86 hits(q, 25)). 서버가 덜 돌려주면 받은 만큼만 쓴다.
FIRST_SEARCH_TOP_K = 100     # 첫 검색 요청 top_k
FIRST_SEARCH_KEEP = 50       # 첫 검색 응답에서 쓰는 앞 행 수
FOLLOWUP_SEARCH_TOP_K = 100  # 보충 검색 요청 top_k
FOLLOWUP_SEARCH_KEEP = 25    # 보충 검색 응답에서 쓰는 앞 행 수
HTTP_TIMEOUT_S = 60  # 요청 하나의 시한 = search.md 첫 검색 curl --max-time 60 과 같게(75쌍 KURE 재순위가 10.09초로 10초를 넘은 적이 있음)
RERANK_MODEL = "KURE-Reranker-nano"
# 검색 서버 재순위 계약: 한 요청에 ids 최대 RERANK_SERVER_MAX_IDS 개를 받아야 한다. 제품이 보낼 수 있는 최대 =
# FIRST_SEARCH_KEEP(50) + km_s2.FOLLOWUP_LAYER_MAX(25) × km_s2.MAX_ROUNDS(2) = 100 이라 서버 상한 100 이 필요하다
# (시험이 이 식을 못 박음 · 제품은 잘라 보내지 않는다 — 벤치 조건과 같게). 알려진 점: 상한이 60 인 옛 그림자 서버
# (8411)에서는 누적 후보가 60 을 넘는 순간 그 라운드가 rerank-invalid 로 멈추고 직전에 성공한 라운드 결과로 돌아간다.
RERANK_SERVER_MAX_IDS = 100
# 2.0.2 작은 볼트 정책 — 서버가 등록한 노트가 첫 풀 크기(50) 이하면 보충 질의(모델 호출) 0 · 첫 풀 재순위 1번만.
# 까닭: 보충 라운드는 «풀에 없는» 노트만 더하므로(km_s2.run) 이런 볼트에서는 새 후보가 거의 없고 모델 호출만 쓴다. 첫 풀이 색인
# 전체를 담는다는 보장은 아니다(등록 16 · 유효 첫 풀 2 도 가능) — 정책이지 전량 포함 확인이 아니다.
# 노트 수 = 첫 응답의 snapshot_note_count(서버가 같은 스냅숏 세대에 등록한 노트 수 · 응답 행 수 아님).
# 응답 행 수로 재면 큰 볼트의 좁은 질문도 작은 볼트로 오판하고, 로컬 기어 1 색인 수는 서버 세대와
# 다를 수 있다(빼는 폴더·묵은 색인). 그 값이 없으면 모름 = 건너뛰지 않음.
SMALL_VAULT_NOTES = FIRST_SEARCH_KEEP
REASONS = ("quick", "small-vault", "no-api", "other-vault", "exclude-unknown", "no-snapshot", "no-excerpt",
           "search-error", "rerank-invalid", "rerank-timeout", "rerank-tokenizer-mismatch", "rerank-tokenizer-unverified", "snapshot-changed",
           "generate-error")   # + consent:<마법사 consent_state 까닭>


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Stop(Exception):
    """S2 를 멈출 까닭(REASONS 가운데 하나)."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def deep_permission(config):
    """→ (allow, consent, s2, 까닭). 동의를 읽는 곳은 여기 하나 — 마법사 consent_state(cfg) 만 부른다.

    참일 때만 셋 다 True. 까닭 = 마법사 값 그대로(ok · no_backend · no_record · declined · mode_changed · notice_changed).
    """
    try:
        ok, why = _load("km_tofugraph_wizard").consent_state(config if isinstance(config, dict) else {})
    except Exception:
        return False, False, False, "unreadable"
    if ok is True:
        return True, True, True, why
    return False, False, False, why


def default_http(method, url, body=None, timeout=HTTP_TIMEOUT_S):
    """요청 1번(다시 보내기 0) → 응답 바이트. 200 이 아니거나 실패하면 예외."""
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"Content-Type": "application/json"} if body is not None else {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if r.status != 200:
            raise ValueError("http %s" % r.status)
        return r.read()


def _strict_json(raw):
    def obj(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError("duplicate key")
            out[k] = v
        return out

    def bad_const(_):
        raise ValueError("non-standard number")

    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    return json.loads(raw, object_pairs_hook=obj, parse_constant=bad_const)


def norm_rel(p):
    """볼트 상대 경로 꼴로 → 맞지 않으면 None(절대 경로 · .. · 드라이브 · .md 아님)."""
    if not isinstance(p, str):
        return None
    p = unicodedata.normalize("NFC", p.strip().replace("\\", "/"))
    while p.startswith("./"):
        p = p[2:]
    parts = p.split("/")
    if (not p or p.startswith("/") or re.match(r"^[A-Za-z]:", p) or not p.endswith(".md")
            or any(x in ("", ".", "..") for x in parts)):
        return None
    return p


class Vault:
    """같은 볼트 확인·읽기 — km_cli_stage.LocalVault 의 열기 그대로(심볼릭 링크 안 따라감 · NFD 이름 대비)."""

    def __init__(self, root):
        stage = _load("km_cli_stage")
        self.L = stage.LocalVault(root, None, _load("km_search_guard"), None) if root and os.path.isdir(root) else None
        # 뺀 폴더(/km:index exclude · 볼트 km-config.json search.excludeDirs ∪ 색인 목록) 안 노트는 로컬·서버 순위·발췌 어디에도 안 씀
        self.fts, self.ex = None, []
        try:
            if self.L is not None:
                self.fts = _load("km_fts5_ws")
                self.ex = self.fts.exclude_dirs_for_vault(root)
        except Exception:
            self.ex = []

    def excluded(self, rel):
        return bool(self.ex) and self.fts.is_excluded(rel, self.ex)

    def exists(self, rel):
        if self.L is None or self.L.guard is None or self.excluded(rel):
            return False
        for cand in (rel, None):
            if cand is None:
                cand = self.L._on_disk(rel)
                if not cand or cand == rel:
                    return False
            try:
                self.L.guard.read_nofollow(self.L.root, cand)
                return True
            except FileNotFoundError:
                continue
            except Exception:
                return False
        return False

    def read(self, rel):
        return self.L.read(rel) if self.L is not None and not self.excluded(rel) else None


def note_body(text):
    """머리말 뺀 본문 앞 EXCERPT_CHARS_PER_NOTE 자(NFC) · 비면 None."""
    if not text:
        return None
    lines = text.split("\n")
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                lines = lines[i + 1:]
                break
    body = unicodedata.normalize("NFC", "\n".join(lines)).strip()
    return body[:EXCERPT_CHARS_PER_NOTE] if body else None


def make_excerpt(vault, saved, same=True):
    """km_s2.run 에 줄 approved_excerpt. saved = {"first": 첫 검색 순위, "sup1": 첫 보충 라운드의 합친 순위(질의가 둘이면 번갈아 합침)} (이음이 보존)."""
    turn = {"n": 0, "sent": []}

    def approved_excerpt(_ranked_from_s2):
        turn["n"] += 1
        if not same or vault is None or turn["n"] > 2:
            turn["sent"].append(0)
            return None
        picks = list(saved.get("first") or [])[:EXCERPT_NOTES_ROUND1]
        if turn["n"] == 2:
            seen = set(picks)
            picks += [p for p in (saved.get("sup1") or []) if p not in seen][:EXCERPT_NOTES_ADDED_ROUND2]
        parts = []
        for p in picks:
            rel = norm_rel(p)
            body = note_body(vault.read(rel)) if rel else None
            if body:
                parts.append(body)  # 빈 노트는 건너뜀 · 다음 순위로 채우지 않음
        text = "\n".join(parts)
        if not parts or len(text) > EXCERPT_MAX_CHARS:
            turn["sent"].append(0)
            return None
        turn["sent"].append(len(parts))
        return text

    approved_excerpt.turn = turn
    return approved_excerpt


def deep(question, *, local, vault_path, vault_mode, api, config=None, http=None, transport=None,
         permission=deep_permission, mode=""):
    """→ {"rank": [...], "fused": "yes"|"local-only", "s2": "...", "calls": {...}, "dropped": n, "vmode": ...}."""
    s2mod = _load("km_s2")
    fusion = _load("km_fusion")
    http = http or default_http
    calls = {"search": 0, "generate": 0, "rerank": 0}
    vault = Vault(vault_path)
    st = {"dropped": 0, "snapshot": None, "p2i": {}, "i2p": {}, "bad_p": set(), "bad_i": set(), "first": None}
    # 발췌가 고를 두 순위(첫 검색 · 첫 보충 라운드의 합친 순위: 그 라운드 질의별 순위를 번갈아 합침) — 질문 한 건의 메모리에만
    saved = {"first": None, "sup1": None}
    sup1_rows = []
    ex = {"sent": []}

    def keep(paths):
        out = []
        for p in paths:
            rel = norm_rel(p)
            if rel is None or not vault.exists(rel):
                st["dropped"] += 1
                continue
            if rel not in out:
                out.append(rel)
        return out

    local_rank = keep(local)

    def result(graph, s2_state, append=False, rule=None):
        if append and vault_mode == "same" and local_rank and graph:
            # QUICK: 로컬 순위는 그대로 두고 기어 2 에서만 나온 노트를 뒤에 덧붙임(결합 비율 확정 전 기본)
            rank = list(local_rank) + [p for p in graph if p not in local_rank]
            return {"rank": rank, "fused": "append", "s2": s2_state, "calls": dict(calls), "dropped": st["dropped"],
                    "vmode": vault_mode or "empty", "excerpt": list(ex["sent"]), "graph": list(graph)}
        both = vault_mode == "same" and local_rank and graph
        graph_only = vault_mode == "same" and not local_rank and bool(graph)   # 2.0.3 E1: 로컬 0 + 서버 N = 서버 순위
        if rule is None or rule == "rrf_1_1":
            rank = fusion.search_order(local_rank, graph, vault_mode=vault_mode)
            fused = "yes" if both else "graph-only" if graph_only else "local-only"
        else:
            # 보충 검색이 돌았거나 모델이 STOP 했거나 작은 볼트인 경우 · 규칙 이름이 그대로 KM_DEEP 줄의 fused= 에 남음
            rank = fusion.rule_order(rule, local_rank, graph, vault_mode=vault_mode)
            fused = rule if both else "graph-only" if graph_only else "local-only"
        return {"rank": rank, "fused": fused, "s2": s2_state, "calls": dict(calls), "dropped": st["dropped"],
                "vmode": vault_mode or "empty", "excerpt": list(ex["sent"]), "graph": list(graph)}

    if vault_mode != "same":
        return result([], "skip(other-vault)")
    if vault.ex and vault.fts.EVERYTHING in vault.ex:  # 어느 폴더를 빼야 하는지 모름 — 서버도 부르지 않는다
        return result([], "skip(exclude-unknown)")
    if not api:
        return result([], "skip(no-api)")
    api = api.rstrip("/")

    def get(q, top_k, keep_n):
        url = "%s/api/search?%s" % (api, urllib.parse.urlencode({"q": q, "top_k": top_k, "mode": "hybrid"}))
        calls["search"] += 1
        data = _strict_json(http("GET", url, None, HTTP_TIMEOUT_S))
        rows = data.get("results") if isinstance(data, dict) else None
        if not isinstance(rows, list):
            raise ValueError("no results list")
        return data, rows[:keep_n]

    def learn(rows):
        """행 → (검증된 경로 순위, 모든 행에 note_id 가 있었나). 대응 충돌은 버린다."""
        paths, all_ids = [], True
        for row in rows:
            if not isinstance(row, dict):
                st["dropped"] += 1
                continue
            got = keep([row.get("source_note")])
            nid = row.get("note_id")
            if not isinstance(nid, str) or not nid:
                all_ids = False
                nid = None
            if not got:
                continue
            p = got[0]
            if p not in paths:
                paths.append(p)
            if nid is None:
                continue
            if st["p2i"].get(p, nid) != nid:
                st["bad_p"].add(p)
            if st["i2p"].get(nid, p) != p:
                st["bad_i"].add(nid)
                st["bad_p"].add(st["i2p"][nid])
                st["bad_p"].add(p)
            st["p2i"].setdefault(p, nid)
            st["i2p"].setdefault(nid, p)
        return paths, all_ids

    def mapped(paths):
        return [p for p in paths if p in st["p2i"] and p not in st["bad_p"] and st["p2i"][p] not in st["bad_i"]]

    try:
        data, rows = get(question, FIRST_SEARCH_TOP_K, FIRST_SEARCH_KEEP)
    except Exception:
        return result([], "skip(search-error)")
    graph, all_ids = learn(rows)
    if str(mode or "").upper() == "QUICK":
        # 단순 질문(QUICK · AUTO 가 고른 것 포함) = 서버 검색 한 번 · 로컬 순위 뒤에 서버에서만 나온 노트를 덧붙임 · 보충 질의(모델 호출) 0
        return result(graph, "skip(quick)", append=True)
    snap = data.get("snapshot_id")
    kd = data.get("kure_disabled")
    if (not isinstance(snap, str) or not snap) and kd in ("tokenizer-mismatch", "tokenizer-unverified"):
        # 엔진이 KURE 토크나이저 지문이 기준과 다르거나(mismatch) 확인하지 못해(unverified) KURE 재순위만 껐다
        # (벤치마크 재순위기와 같은 지문 · 엔진 /health kure_tokenizer)
        return result(graph, "skip(rerank-%s)" % kd)
    if not isinstance(snap, str) or not snap or not all_ids or not rows:
        return result(graph, "skip(no-snapshot)")
    st["snapshot"] = snap
    saved["first"] = mapped(graph)

    def search(q):
        if q == question and st["first"] is None:
            st["first"] = True
            return list(saved["first"])  # 첫 검색은 위에서 이미 보냈다 — 다시 보내지 않는다
        d, r = get(q, FOLLOWUP_SEARCH_TOP_K, FOLLOWUP_SEARCH_KEEP)
        if d.get("snapshot_id") != snap:
            raise Stop("snapshot-changed")
        ps, _ = learn(r)
        got = mapped(ps)
        if excerpt.turn["n"] == 1:  # 첫 보충 라운드(발췌 첫 차례 뒤 · 둘째 차례 앞)의 검색어들
            sup1_rows.append(list(got))
            saved["sup1"] = s2mod.interleave(*sup1_rows)
        return got

    def rerank(q, paths):
        if calls["rerank"] >= RERANK_MAX_REQUESTS:
            raise Stop("rerank-invalid")
        ids = []
        for p in paths:
            if p not in st["p2i"] or p in st["bad_p"]:
                raise Stop("rerank-invalid")
            ids.append(st["p2i"][p])
        body = json.dumps({"q": q, "snapshot_id": snap, "ids": ids}, ensure_ascii=False).encode("utf-8")
        calls["rerank"] += 1
        try:
            reply = _strict_json(http("POST", api + "/api/rerank", body, HTTP_TIMEOUT_S))
        except Exception as e:  # 시한 초과는 따로(서버는 늦게라도 200 을 낼 수 있음)
            timed_out = isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError)
            raise Stop("rerank-timeout" if timed_out else "rerank-invalid")
        scores = reply.get("scores") if isinstance(reply, dict) else None
        if (not isinstance(scores, dict) or reply.get("snapshot_id") != snap or reply.get("model") != RERANK_MODEL
                or set(scores) != set(ids) or len(ids) != len(set(ids))
                or any(type(v) not in (int, float) or not math.isfinite(v) for v in scores.values())):
            raise Stop("rerank-invalid")
        return {st["i2p"][i]: scores[i] for i in ids}

    n_notes = data.get("snapshot_note_count")
    if type(n_notes) is int and 0 < n_notes <= SMALL_VAULT_NOTES:
        # 2.0.3: 작은 볼트는 동의 검사 «앞» — 발췌를 만들지 않고 모델 호출 0 · 검색 서버로 재순위 요청 1번만
        # (2.0.2 는 동의가 없으면 여기까지 오지 못해 1 대 1 에 머물렀다)
        first = list(saved["first"])
        if not first:
            return result(graph, "skip(small-vault)")
        try:
            sc = rerank(question, first)
        except Stop as e:
            return result(graph, "stopped(%s)" % e.reason)
        ranked = sorted(first, key=lambda p: -sc[p])
        return result(ranked + [p for p in graph if p not in ranked], "skip(small-vault)", rule=fusion.DEEP_RULE_SMALL)

    allow, consent, s2flag, why = permission(config)
    if not (allow is True and consent is True and s2flag is True):
        why = why if isinstance(why, str) and re.fullmatch(r"[a-z_]{1,24}", why or "") else "unknown"
        return result(graph, "skip(consent:%s)" % why)
    excerpt = make_excerpt(vault, saved, same=True)
    ex["sent"] = excerpt.turn["sent"]

    gen = {"failed": None}

    def counted_transport(mode, prompt):
        calls["generate"] += 1
        try:
            got = transport(mode, prompt) if transport is not None else _load("km_llm_transport").call(mode, prompt)
        except Exception as e:
            # 보내다 예외가 나도 «생성 실패»로 남긴다(전에는 km_s2 가 예외를 삼켜 ran(hops=0) 으로 보였음)
            gen["failed"] = "exception:" + type(e).__name__
            raise
        # 생성이 안 됐는데(한도·시간 초과·거절 …) «ran(hops=0)» 으로 적으면 «모델이 STOP» 과 같아 보인다
        if not isinstance(got, dict) or got.get("state") != "ok":
            gen["failed"] = str(got.get("detail") or got.get("state")) if isinstance(got, dict) else "invalid"
        return got

    try:
        out = s2mod.run(question, search=search, rerank=rerank, config=config, allow=allow, consent=consent,
                        s2=s2flag, transport=counted_transport, approved_excerpt=excerpt)
    except Exception as e:
        state = "stopped(%s)" % (e.reason if isinstance(e, Stop) else "search-error")
        good = getattr(e, "s2_last_good", None)
        if isinstance(good, dict) and good.get("actual_hops", 0) > 0:
            # 앞 라운드는 끝까지 성공했다 — 그 순위를 지킨다(첫 검색으로 돌아가지 않음 · 재현 사례 ②)
            kept = list(good.get("ranked_ids") or [])
            return result(kept + [p for p in graph if p not in kept], state, rule=fusion.DEEP_RULE_MULTI)
        return result(graph, state)
    hops = out.get("actual_hops", 0)
    if hops == 0:
        if calls["generate"] == 0 and excerpt.turn["n"] >= 1:
            return result(graph, "skip(no-excerpt)")
        if gen["failed"] is not None:
            res = result(graph, "stopped(generate-error)")
            res["generate_detail"] = gen["failed"][:40]
            return res
        why = out.get("stop_reason")
        if why == "model_stop" and calls["generate"] >= 1 and gen["failed"] is None:
            # 2.0.3: 모델이 한 줄 STOP 으로 «보충 검색 그만»이라고 분명히 답한 경우만 — 서버 순위는 km 이 재순위를 따로
            # 요청하지 않은 첫 검색 순서 그대로이고, 합치기만 보충 검색이 돈 경우와 같은 규칙(서버 앞 5 + 로컬 위 2)
            res = result(graph, "ran(hops=0)", rule=fusion.DEEP_RULE_MULTI)
        else:
            # 꼴 틀림 · 이전 질의 반복 · 새 후보 0 등 = 모델이 멈추라고 한 것이 아님 → 2.0.2 와 같은 1 대 1
            res = result(graph, "ran(hops=0)")
        res["stop_reason"] = why if isinstance(why, str) else "unknown"
        return res
    ranked = list(out["ranked_ids"])
    # 경로↔ID 대응이 깨져 S2 후보에서 빠졌던 첫 검색 노트는 재순위 점수가 없으니 S2 순위 «뒤»에 첫 검색 차례로 붙인다
    # (결합에는 경로로 그대로 쓴다 — 이음에서 정한 자리)
    return result(ranked + [p for p in graph if p not in ranked], "ran(hops=%d)" % hops, rule=fusion.DEEP_RULE_MULTI)


def rank_from_json(text):
    try:
        got = _strict_json(text)
    except (ValueError, UnicodeError, RecursionError):
        return []
    return [p for p in got if isinstance(p, str)] if isinstance(got, list) else []


def rank_from_b64(text):
    """LOCAL_RANK_B64 값 → 경로 목록. 표준 base64 글자(A-Z a-z 0-9 + / =)만 받고, 아니거나 풀기·JSON 실패면 빈 목록."""
    if not isinstance(text, str) or not re.fullmatch(r"[A-Za-z0-9+/=]*", text):
        return []
    try:
        raw = base64.b64decode(text, validate=True)
        return rank_from_json(raw.decode("utf-8"))
    except (binascii.Error, ValueError, UnicodeError):
        return []


def format_lines(res):
    calls = res["calls"]
    sent = list(res.get("excerpt") or []) + ["-", "-"]
    return ["DEEP_RANK_JSON=" + json.dumps(res["rank"], ensure_ascii=False, separators=(",", ":")),
            "KM_DEEP fused=%s s2=%s calls=search:%d,generate:%d,rerank:%d excerpt=%s,%s dropped=%d vmode=%s"
            % (res["fused"], res["s2"], calls["search"], calls["generate"], calls["rerank"], sent[0], sent[1],
               res["dropped"], res["vmode"])]


def main(argv=None):
    ap = argparse.ArgumentParser(description="깊은 검색 이음 — 로컬 + 그래프 순위 → (S2) → 결합(보충 검색이 돌았거나 모델이 STOP = 서버 앞 5장 + 로컬 위 2장 먼저 · 작은 볼트 = 로컬 먼저 · 빠른 검색(QUICK) = 로컬 뒤에 서버에서만 나온 노트를 덧붙임 · 그 밖 = 1 대 1)")
    ap.add_argument("--question", default="")
    ap.add_argument("--vault-path", default="")
    ap.add_argument("--vault-mode", default="")
    ap.add_argument("--local-rank-json", default="[]", help="km_cli_stage --rank-json on 이 찍은 LOCAL_RANK_JSON 값(사람·시험용)")
    ap.add_argument("--local-rank-b64", default=None,
                    help="같은 순위의 LOCAL_RANK_B64 값(search.md 블록은 이것만 넘긴다 · 노트 이름이 셸 글자로 안 들어감)")
    ap.add_argument("--api", default="", help="그래프 검색 서버 주소(비면 서버 호출 0 · 로컬만)")
    ap.add_argument("--config", action="append", default=None, help="km-config.json(여러 번 · 앞에서부터 처음 읽힌 것)")
    ap.add_argument("--mode", default="", help="search.md KM_MODE(QUICK|DEEP|WIDE) · QUICK = 로컬 순위 뒤에 서버에서만 나온 노트를 덧붙임(S2 0)")
    a = ap.parse_args(argv)
    local = rank_from_b64(a.local_rank_b64) if a.local_rank_b64 is not None else rank_from_json(a.local_rank_json)
    cfg = {}
    srv = _load("km_search_server")
    for p in srv.km_where.of(a.vault_path, a.config or []):   # 다른 볼트의 설정(동의 · 끔)은 쓰지 않는다
        try:
            if srv.km_where.present(p, True):
                cfg = srv.read_config(p)
                break
        except (OSError, ValueError, RecursionError):
            continue
    api = a.api
    if api:  # 끄라고 적어 두었거나 설정을 읽지 못함 — 주소를 받았어도 묻지 않는다
        if srv.choices(a.vault_path)["ask"] != "on" or srv.at(cfg, "search", "graphrag") is False:
            api = ""
    res = deep(a.question, local=local, vault_path=a.vault_path, vault_mode=a.vault_mode, api=api,
               config=cfg, mode=a.mode)
    for ln in format_lines(res):
        print(ln)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
