#!/usr/bin/env python3
"""Standalone zero-dependency Whole+Section unicode61 FTS5 DB builder & retriever.

Pure Python standard library + sqlite3 module (zero PyTorch, zero external deps,
no POSIX-only fcntl). Builds a local per-user SQLite FTS5 index from a Markdown
vault and retrieves ranked notes with heading anchors and char-safe UTF-8
single-line snippets:
  - Whole-note `notes_fts_uni` (`unicode61 remove_diacritics 2`, contentless)
  - H2/H3 section-row `sections_fts_uni` (`unicode61 remove_diacritics 2`, MaxP)
  - Self-contained `notes_docs` with zlib-compressed bodies + `sections_meta`
  - 1:1 RRF (k=60) fusion over whole-note and section-level rankings
  - Char-safe UTF-8 160-byte single-line snippet cap anchored to matched terms

Privacy:
  - The SQLite DB contains the user's own vault note text and MUST stay local
    (outside git repositories). Use `default_db_path(vault_dir)` to store it in
    the user's local cache directory.

Public API:
  - `check_fts5_available() -> (ok: bool, info: str)`
  - `default_db_path(vault_dir: str) -> str`
  - `validate_db(db_path: str) -> (ok: bool, reason: str, meta: dict)`
  - `build_ws_uni_db(vault_dir, db_path=None, cfg_path=None, compress_level=6) -> dict`
  - `WSUniSearcher(db_path, cfg=None)` (reusable read-only connection handle)
  - `search_ws_uni(db_path, question, top_k=30, snippet_max_bytes=160)`
      -> list of `(note_path, score, matched_heading, snippet_160b)`
"""
import collections
import functools
import hashlib
import json
import os
import re
import shutil
import sqlite3
import statistics
import sys
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
import zlib

sys.dont_write_bytecode = True

SKIP_DIRS = frozenset({".trash", ".git", ".obsidian", ".venv", "node_modules", "__pycache__"})
REQUIRED_TABLES = frozenset({"db_meta", "notes_docs", "notes_fts_uni", "sections_meta", "sections_fts_uni"})
# 검색 대본(km_cli_stage LocalVault.scan)이 노트마다 쓰는 값(링크 · 머리말 · 태그)을 짓기 때 한 번 적어 두는 표 — 있으면 검색은
# 파일 크기·수정 시각이 같은 노트만 이 값을 쓰고, 다르거나 표에 없는 노트만 디스크에서 읽는다(없는 옛 색인 = 예전처럼 모두 읽음)
SCAN_TABLE = "notes_scan"
SCAN_MAX_BYTES = 262144  # km_search_guard.MAX_BYTES 와 같아야 한다(시험이 맞댐)
SCAN_WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")  # km_search_guard.WIKILINK 와 같아야 한다(시험이 맞댐)
SCAN_FM_LINES = 200  # km_cli_stage.front_matter 가 머리말 끝 줄을 찾는 폭

RE_HEADING = re.compile(r"(?m)^#{1,6}\s+(.+?)\s*$")
RE_INLINE_TAG = re.compile(r"(?:^|[\s,(])#([A-Za-z0-9가-힣_/\-]{2,40})(?=$|[\s,.)])")
RE_PATH_SEP = re.compile(r"[/\\_\-.]+")

RE_FENCE_OPEN = re.compile(r"^\s*(`{3,}|~{3,})")
RE_H1 = re.compile(r"^#\s+(.+?)\s*$")
RE_H2 = re.compile(r"^##\s+(.+?)\s*$")
RE_H3 = re.compile(r"^###\s+(.+?)\s*$")

RE_QUOTED = re.compile(r'["\'«「`]([^"\'»」`\n]{2,60})["\'»」`]')
RE_RAW_TOKEN = re.compile(r"[A-Za-z0-9가-힣]+(?:[-_./][A-Za-z0-9가-힣]+)*")
RE_MIXED_ASCII_KO = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_\-./]*)([가-힣]+)$")
RE_MIXED_KO_ASCII = re.compile(r"^([가-힣]+)([A-Za-z0-9][A-Za-z0-9_\-./]*)$")
RE_PURE_KO = re.compile(r"^[가-힣]+$")

# 부정이 든 질문 — «환불이 안 되는 경우»와 «환불이 되는 경우»는 찾을 낱말이 똑같이 [환불]로 남는다(«안» · «못»은 한 글자라, «없는»은 흔한 말이라 빠진다).
# 그래서 부정이 가리키는 낱말을 골라(negated_terms), 그 낱말 바로 곁에 부정이 적힌 노트를 순위에 조금 보탠다. 부정이 없는 질문은 아무것도 달라지지 않는다.
# 여기(코드)에 두는 까닭: 낱말 목록은 색인 파일 안의 설정에서 읽으므로 거기 넣으면 색인을 다시 지은 사람만 이득을 본다.
_NOT = r"없(?!애|앤|앨|앰|앱|앴)|불가(?!피|리|사|결|분|침|항|역|지|마|촉)|안(?:되|돼|된|될|됨|됩|됐)"
_CANNOT = (   # «못» 뒤에도 이런 움직임말이 올 때만 부정이다 — 못난이 · 못자리 · 못을 박는 · 못 하나의 못은 부정이 아니다
    r"하(?!나(?!요)|루|얀|늘)|받(?!침)|찾|읽|쓰|[쓴쓸써썼씁]|먹|보[는고면지게여내낸낼냈]|본(?!드)|볼(?!트)|[봐봤봅]|가[는고면지게서져요]|간(?!격)|[갈갔갑](?!고리)|오[는고면지게]|[온올와왔옵]|나[가간갈갔오온올와왔]|"
    r"들[어은을었리린릴려렸]|듣|잡|넣|여[는니]|열[고어었리린릴려렸]|켜|[켠켤켰끄꺼껐]|바[꾸꾼꿀꿔꿨뀌뀐]|지[우운울워웠키킨킬켜켰]|고[치친칠쳐쳤]|만[들든드]|믿|알[아고려린릴렸]|아는|얻|옮|보낸|내[는고면지게서]|[낸낼냈]|"
    r"타[는고면지]|[탄탈탔]|자[는고면지]|잤|이[기긴길겨겼]|돌[아리린려]|참[는고아았지]|견[디딘딜뎌]|버[티틴텨리린려]|넘[는어기긴겨]|막[는아았은을]|끝[내낸낼냈]|마[치친칠쳤]|풀[고어었리린려]|입[는고어었]|씻|"
    r"외[우운워웠]|맞[추춘춰췄]|배[우운워웠]|구[하한할해했]|정[하한할해했]|말[하한할해했리린려]|움직|따[라르]|벗|피[하한할해했]|이[루룬룰뤄뤘]|떠[나난날났]|다[니닌닐녀녔]")
RE_NOT = re.compile(rf"^(?:못(?:[하한할함해했합]|{_CANNOT})|않|{_NOT})")                                # 낱말이 부정으로 시작한다: 않는 · 못하는 · 없이 · 불가 · 안되는
RE_AFTER_CANNOT = re.compile(rf"^(?:한(?:다|$)|할(?:까|$)|함$|해(?:요|서|도|야|$)|했|합니|{_CANNOT})")        # «못»을 띄어 썼을 때의 다음 낱말: 못 하는 · 못 받은
RE_NOT_JOINED = re.compile(   # 앞 낱말에 붙여 썼다: 환불되지않는 · 로그인안됨 · 반입불가 — «못지않은» · «머지않아» · «빠짐없이»는 부정이 아니다
    rf"^(?!.*못지않|머지않|(?:끊임|틀림|어김|빠짐|변함|아낌|거침|빈틈|남김|막힘|영락|난데|느닷|뜬금|터무니|어처구니|스스럼|하염|여지)없)(.{{2,}}?)(?:하|되)?(?:지?않|지못|못[하함해한할합]|{_NOT})")
RE_AFTER_AN = re.compile(   # «안» 뒤에 이런 움직임말이 올 때만 부정이다 — «볼트 안 노트»의 안은 안쪽이다
    r"^(?:되|돼|된|될|됨|됩|됐|했|합니|하(?:는|고|면|나|던|지|게|기)|한(?:다|$)|할(?:까|$)|함$|해(?:요|서|도|야|$|주|줘|준)|보이(?!스)|보[여인일임입면]|나오|나[와온올옴왔]|나(?:요|는|서|고|지)|난다|났|"
    r"뜨|[떠뜬뜰뜸떴]|[열들깔풀걸밀눌]리|[열들깔풀걸밀눌][려린릴림립렸]|들어|[켜꺼써]지|[켜꺼써][져진질짐집졌]|먹[히혀힌힘는어]|맞[는아지습음을]|좋|바뀌|바[뀐뀔뀜뀝꼈]|지워|지키|움직|붙[는어지습]|통하|통해|"
    r"잡[히혀힌힘]|오[는지]|와[요서]|왔|가(?:요|는|져|서)|갔|쓰(?:는|고|면|지)|쓸$|썼|읽|넘어|끝나|사라[지져]|멈[추춰]|돌아|주(?:는|었|면)|줘|받[는아으])")
NOT_FILLERS = frozenset("하지 되지 있지 이지 하나 되나 되면 하면 되는지 하는지 해도 되도 돼도 적이 적도 것이 것도 것으 것은 거의 일이 있어 그렇지 내지 별로 전혀 아직".split())   # 부정과 낱말 사이에 끼는 말
RE_NOT_TAIL = re.compile(r"(?<=..)(?:하|되|할|될|한|된|함|됨|해|돼)$")                                 # 사용할 수 없는 → 사용
NOT_IN_NOTES = ('"안"', '"못"*', '"않"*', '"없"*', '"불가"*', '"안되"*', '"안돼"*', '"안된"*', '"안됩"*', '"안됨"*', '"금지"*', '"제외"*')
NOT_NEAR, NOT_WEIGHT, NOT_LIMIT = 2, 0.5, 60   # 사이에 두 낱말까지 · 질문 낱말 하나일 때의 무게(낱말이 많을수록 나눠 줄인다) · 노트 수

# Default retrieval configuration (zero external config file dependency at runtime)
DEFAULT_FROZEN_CONFIG = {
    "config_version": "fts_config_v1_frozen",
    "bm25_weights": {
        "note_path": 0.0,
        "path_tokens": 4.0,
        "title": 10.0,
        "headings": 6.0,
        "tags": 3.0,
        "body": 1.0,
    },
    "query_extraction": {
        "max_terms": 24,
        "max_phrases": 6,
        "min_ko_stem_len": 2,
        "min_ascii_term_len": 2,
        "ko_prefix_min_len": 2,
        "ascii_alpha_prefix_min_len": 4,
    },
    "tracks": {
        "uni_and_all": {"weight": 1.25, "limit": 60, "max_uni_terms": 6},
        "uni_and_3": {"weight": 1.1, "limit": 60, "n_anchors": 3},
        "uni_and_2": {"weight": 0.95, "limit": 60, "n_anchors": 2, "fallback_if_and3_lt": 15},
        "uni_or": {"weight": 1.5, "limit": 140},
        "phrase_uni": {"weight": 1.0, "limit": 50},
    },
    "fusion": {
        "method": "weighted_rrf_plus_norm_bm25_tiebreak",
        "rrf_k": 60.0,
        "bm25_tiebreak_alpha": 0.002,
    },
    "snippet": {
        "max_utf8_bytes": 160,
        "top15_budget_bytes": 2400,
        "top30_budget_bytes": 4800,
        "body_tokens": 28,
        "headings_tokens": 16,
        "title_tokens": 12,
    },
    "ko_particles": [
        "에서는", "으로는", "에게는", "한테는", "까지는", "부터는",
        "에서도", "으로도", "에게도", "까지도", "부터도",
        "에서의", "으로의", "까지의", "부터의", "에게서", "한테서",
        "이라는", "이라고", "이라면", "이라서", "이었던", "이었고",
        "이나마", "이라도",
        "에는", "에도", "에만", "에서", "에게", "한테", "으로",
        "로써", "로서", "까지", "부터", "처럼", "만큼", "보다",
        "이나", "이라", "이란", "라는", "라고", "라면", "이며",
        "이고", "이든", "마저", "조차", "밖에", "끼리", "하고",
        "이랑", "뿐만", "대로",
        "은", "는", "이", "가", "을", "를", "의", "에", "로",
        "와", "과", "도", "만", "나", "라", "랑", "며", "고",
        "께", "야", "요",
    ],
    "ko_pred_endings": [
        "무엇인가요", "무엇입니까", "되었습니다",
        "되었나요", "했습니다", "있습니까", "없습니까",
        "했나요", "하나요", "되나요", "됐나요",
        "있나요", "없나요", "인가요", "할까요", "될까요",
        "했는지", "하는지", "되는지", "있는지", "없는지",
        "했는가", "하는가", "되는가", "있는가",
        "하였다", "되었다", "합니다", "됩니다", "입니다",
        "했는데", "하는데", "되는데", "있는데",
        "했지만", "하지만", "되지만", "있지만",
        "했다", "됐다", "한다", "된다", "있다", "없다",
        "하는", "되는", "있는", "없는", "했던", "됐던",
        "하던", "되던", "하여", "되어", "해서", "돼서",
        "하면", "되면", "해야", "돼야", "하게", "되게",
        "하지", "되지", "일까", "인가", "인지",
    ],
    "stopwords": [
        "무엇", "무엇인가", "무엇인가요", "무엇입니까", "뭐", "뭔가", "뭔가요",
        "어떻게", "어디", "어디서", "어디에", "언제", "누구", "누가", "왜",
        "얼마", "얼마나", "몇", "어떤", "어느", "무슨",
        "알려줘", "알려주세요", "설명해줘", "설명해주세요", "찾아줘", "정리해줘",
        "말해줘", "보여줘", "알고", "싶어", "싶다",
        "대해", "대한", "대해서", "통해", "통한", "위해", "위한", "따라", "따른",
        "관련", "관련된", "관한", "관해", "경우", "경우에", "때문", "때문에",
        "것", "수", "등", "및", "또는", "그리고", "하지만", "그러나", "그래서",
        "있다", "없다", "하다", "되다", "이다", "아니다",
        "있는", "없는", "하는", "되는", "했던", "됐던", "있나요", "없나요",
        "인가요", "하나요", "했나요", "되나요", "됐나요", "입니까", "있습니까",
        "그", "이", "저", "각", "각각", "모든", "모두", "여러", "다른", "같은",
        "해당", "특정", "기준으로", "구체적으로", "정확히", "어떠한", "얼마만큼",
        "the", "and", "for", "with", "that", "this", "from", "what", "when",
        "where", "which", "how", "who", "why", "are", "was", "were", "have",
        "has", "had", "does", "did", "can", "could", "would", "should",
    ],
}


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s) if s else ""


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(4 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_fts5_available():
    """Verify the Python sqlite3 build supports FTS5 with unicode61."""
    conn = None
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute(
            "CREATE VIRTUAL TABLE _km_fts5_probe USING fts5("
            "x, content='', tokenize='unicode61 remove_diacritics 2')"
        )
        return True, sqlite3.sqlite_version
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


@functools.lru_cache(maxsize=None)
def _where():
    """km_where.py — 경로와 설정 파일을 푸는 한 곳(같은 폴더에 함께 깔린다)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import km_where
        return km_where
    finally:
        sys.path.pop(0)


def full(path: str) -> str:
    """온전한 경로 — `..` 앞의 링크를 풀고 올라간다(km_where.full)."""
    return _where().full(path)


def real_path(path: str) -> str:
    """링크를 다 푼 진짜 자리 · 못 여는 경로는 그대로(km_where.real_path)."""
    return _where().real_path(path)


def default_cache_dir() -> str:
    """Return a per-user local cache folder outside any vault/git repo."""
    override = os.environ.get("KM_BODY_FTS_CACHE_DIR", "").strip()
    if override:
        return full(override)
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        return os.path.join(base, "km-body-fts")
    xdg = os.environ.get("XDG_CACHE_HOME", "").strip()
    base = os.path.expanduser(xdg) if xdg else os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(base, "km-body-fts")


def default_db_path(vault_dir: str) -> str:
    """Derive a stable per-vault DB filename inside the user's local cache dir."""
    real = real_path(vault_dir)
    base_name = os.path.basename(real.rstrip("/\\")) or "vault"
    safe = re.sub(r"[^A-Za-z0-9가-힣._-]+", "_", base_name).strip("._-") or "vault"
    safe = safe[:40]
    digest = hashlib.sha256(real.encode("utf-8", errors="replace")).hexdigest()[:12]
    return os.path.join(default_cache_dir(), f"{safe}-{digest}.db")


def _sqlite_ro_uri(db_path: str) -> str:
    abs_p = full(db_path)
    if _where().lost(abs_p):   # SQLite 도 `..` 를 글자로 지워 딴 파일을 연다
        raise FileNotFoundError("색인의 자리를 열 수 없음: %s" % abs_p)
    url_p = urllib.request.pathname2url(abs_p)
    if not url_p.startswith("/"):
        url_p = "/" + url_p
    return f"file:{url_p}?mode=ro"


def validate_db(db_path: str):
    """Validate that `db_path` exists, SQLite FTS5 is available, and schema is intact.

    Returns `(ok: bool, reason: str, meta: dict)`.
    """
    if not db_path or not os.path.isfile(db_path):
        return False, "missing", {}
    fts_ok, _info = check_fts5_available()
    if not fts_ok:
        return False, "fts5_unavailable", {}
    conn = None
    try:
        conn = sqlite3.connect(_sqlite_ro_uri(db_path), uri=True)
        conn.execute("PRAGMA query_only = ON")
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        missing = sorted(REQUIRED_TABLES - tables)
        if missing:
            return False, f"bad_schema({','.join(missing)})", {}
        doc_count = conn.execute("SELECT count(*) FROM notes_docs").fetchone()[0]
        sec_count = conn.execute("SELECT count(*) FROM sections_meta").fetchone()[0]
        meta = dict(conn.execute("SELECT key, value FROM db_meta").fetchall())
        meta.setdefault("note_count", str(doc_count))
        meta.setdefault("section_count", str(sec_count))
        return True, "ok", meta
    except sqlite3.DatabaseError:
        return False, "corrupt_db", {}
    except Exception as exc:
        return False, f"open_failed({type(exc).__name__})", {}
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def index_built_at(db_path: str, meta: dict = None):
    """색인이 볼트를 본 시각 → (epoch 초, 출처) · 못 읽으면 (None, "none").

    이 시각을 읽는 곳은 여기 하나다(/km:index status · 검색 대본의 «최근 수정 노트 보강»).
    출처 "meta" = db_meta.built_at(짓기가 노트를 읽기 시작한 시각) · "mtime" = 그 값이 없는 옛 색인의 파일 수정 시각.
    """
    if meta is None:
        ok, _reason, meta = validate_db(db_path)
        if not ok:
            return None, "none"
    try:
        v = float((meta or {}).get("built_at", ""))
        if v > 0:
            return v, "meta"
    except (TypeError, ValueError):
        pass
    try:
        return os.path.getmtime(db_path), "mtime"
    except OSError:
        return None, "none"


def is_km_fts_db(db_path: str) -> bool:
    """Return True only if `db_path` is an existing regular KM WS-FTS5 index file."""
    if not db_path or os.path.islink(db_path) or not os.path.isfile(db_path):
        return False
    conn = None
    try:
        conn = sqlite3.connect(_sqlite_ro_uri(db_path), uri=True)
        conn.execute("PRAGMA query_only = ON")
        row = conn.execute(
            "SELECT value FROM db_meta WHERE key = 'schema_version'"
        ).fetchone()
        return bool(row and isinstance(row[0], str) and row[0].startswith("km_ws_uni_v1"))
    except Exception:
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def whose_index(db_path: str, vault_dir: str):
    """이 본문 색인은 누구의 것인가 → ("ours"|"unmarked"|"other", 적힌 볼트). 색인에 적힌 볼트(db_meta.vault)가 이 볼트와 같은 폴더일 때만 "ours" — 노트를 보고 짐작하지 않는다.

    unmarked = 적혀 있지 않음(2.0.5 까지 지음). 기본 자리면 "ours" 다(파일 이름이 볼트의 경로에서 나온다). KM 본문 색인이 아니거나 못 읽는 파일도 "ours" 로 두고, 없거나 깨졌다는 말은 부르는 쪽이 한다."""
    db, vault = real_path(db_path), full(vault_dir)
    if not is_km_fts_db(db):
        return "ours", ""
    conn = sqlite3.connect(_sqlite_ro_uri(db), uri=True)
    try:
        of = str((conn.execute("SELECT value FROM db_meta WHERE key = 'vault'").fetchone() or ("",))[0] or "")
    finally:
        conn.close()
    if not of:
        return "ours" if db == real_path(default_cache_dir()) + os.sep + os.path.basename(default_db_path(vault)) else "unmarked", ""
    return "ours" if _where().same_folder(of, vault) else "other", of


def other_vault(db_path: str, vault_dir: str) -> str:
    """이 볼트의 색인이라고 적혀 있지 않은 색인이면 → 까닭과 할 일 한 줄 · 이 볼트의 것이면 ""."""
    whose, of = whose_index(db_path, vault_dir)
    if whose == "unmarked":
        return "어느 볼트의 것인지 적혀 있지 않은 색인이라 쓰지 않습니다: %s — /km:index rebuild 를 한 번 하면 이 파일은 옆에 남겨 두고 이 볼트의 것으로 새로 짓습니다" % full(db_path)
    if whose == "other":
        return "%s 볼트(%s)의 색인이라 쓰지 않습니다: %s — 이 파일은 그대로 두고 다른 자리에 지으세요. KM_BODY_FTS_DB 를 비우거나(볼트마다 따로 둡니다) 새 파일의 경로로 바꾸면 됩니다" % ("다른" if os.path.isdir(of) else "지금 없는", of, full(db_path))
    return ""


BESIDE = ("-wal", "-journal")   # 색인에 아직 안 들어간 내용이 있을 수 있는 SQLite 의 곁 파일


def _put_aside(db: str):
    """앞 색인을 곁 파일까지 옆에 남긴다 → (남긴 자리, 되돌리는 함수). 하드 링크로 남기고, 못 하는 디스크면 베낀다 — 제자리가 비는 때가 없다 · 있는 파일은 덮지 않는다. km_where.locked 안에서 부른다."""
    name = db + time.strftime(".before-%Y-%m-%d-%H%M%S")
    kept, n = name, 1
    while any(os.path.lexists(kept + side) for side in ("", *BESIDE, "-shm")):
        n += 1
        kept = "%s-%d" % (name, n)
    sides = [side for side in BESIDE if os.path.exists(db + side)]
    made = []
    try:
        for side in (*sides, ""):
            try:
                os.link(db + side, kept + side)
                made.append(side)
            except FileExistsError:   # 그 사이에 같은 이름이 생김
                raise
            except OSError:
                with open(kept + side, "xb") as f, open(db + side, "rb") as old:   # x = 있는 파일은 안 덮는다
                    made.append(side)
                    shutil.copyfileobj(old, f, 1 << 20)
                shutil.copystat(db + side, kept + side)
    except BaseException:
        for side in made:   # 여기서 만든 것만 치운다 — 앞 색인은 아직 제자리에 있다
            os.unlink(kept + side)
        raise
    for side in (*sides, "-shm"):   # 새 색인에 앞 색인의 곁 파일이 붙지 않게
        if os.path.lexists(db + side):
            os.unlink(db + side)

    def back():
        for side in sides:
            os.replace(kept + side, db + side)
        os.unlink(kept)
    return kept, back


def _check_db_overwrite_safe(db_abs: str, vault_dir: str, put_aside: bool = False) -> bool:
    """Refuse to overwrite symlinks, directories, ordinary files, non-KM databases, or an index not marked as this vault's.

    put_aside = 어느 볼트의 것인지 안 적힌 색인은 거절하지 않고 옆에 남길 것이다 → 그래야 하면 True."""
    if not os.path.lexists(db_abs):
        return False
    if os.path.islink(db_abs):
        raise FileExistsError(f"Refusing to overwrite symlink at --db target: {db_abs}")
    if os.path.isdir(db_abs):
        raise IsADirectoryError(f"--db target is a directory: {db_abs}")
    if not is_km_fts_db(db_abs):
        raise FileExistsError(
            f"Refusing to overwrite existing non-KM file at --db target: {db_abs} "
            "(choose a new .db path or remove the existing file manually)"
        )
    whose = whose_index(db_abs, vault_dir)[0]
    if whose == "ours" or whose == "unmarked" and put_aside:
        return whose != "ours"
    raise FileExistsError(other_vault(db_abs, vault_dir))


def _read_regular_file_bytes(abs_p: str):
    """Read a regular file without following symlinks when O_NOFOLLOW is supported → (bytes, fstat before reading)."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(abs_p, flags)
    try:
        st = os.fstat(fd)
        with os.fdopen(fd, "rb") as f:
            raw_bytes = f.read()
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        raise
    return raw_bytes, st


def _read_regular_file_utf8(abs_p: str) -> str:
    """Read a regular file without following symlinks when O_NOFOLLOW is supported."""
    return _read_regular_file_bytes(abs_p)[0].decode("utf-8", errors="replace")


def scan_row(rel_path: str, raw_bytes: bytes, tags: str = None):
    """검색 대본 LocalVault.scan 이 한 노트에서 쓰는 값 → (ok, head, links_json, tags).

    읽기는 LocalVault.read 와 같다: 256KB 넘으면 · utf-8(BOM 허용) 엄격 해독이 안 되면 ok=0(그 노트는 훑기에서 빠짐).
    head = 맨 앞 머리말 줄들(km_cli_stage.front_matter 와 같은 끝 줄 찾기 · 없으면 "") · links = [[링크]] 대상 글자 그대로(나온 차례)
    tags = parse_markdown 태그 칸 — 넘겨받은 값은 같은 글로 이미 구한 것일 때만 쓴다(부르는 쪽이 BOM 없음을 확인)."""
    if len(raw_bytes) > SCAN_MAX_BYTES:
        return 0, "", "[]", ""
    try:
        text = nfc(raw_bytes.decode("utf-8-sig"))
    except UnicodeError:
        return 0, "", "[]", ""
    head = ""
    if text.startswith("---\n") or text.startswith("---\r\n"):
        lines = text.splitlines()
        end = next((i for i in range(1, min(len(lines), SCAN_FM_LINES)) if lines[i].strip() in ("---", "...")), None)
        if end is not None:
            head = "\n".join(lines[: end + 1]) + "\n"
    links = json.dumps(SCAN_WIKILINK.findall(text), ensure_ascii=False)
    if tags is None:
        tags = parse_markdown(rel_path, text)[3]
    return 1, head, links, tags


def load_scan_rows(db_path: str):
    """짓기 때 적은 노트별 값 → {note_path: (mtime_ns, size, ok, head, links_json, tags)} · 표가 없는 옛 색인이면 None."""
    conn = sqlite3.connect(_sqlite_ro_uri(db_path), uri=True)
    try:
        conn.execute("PRAGMA query_only = ON")
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (SCAN_TABLE,)).fetchone():
            return None
        return {r[0]: r[1:] for r in conn.execute(
            "SELECT note_path, mtime_ns, size, ok, head, links, tags FROM %s" % SCAN_TABLE)}
    finally:
        conn.close()


def prepare_config(cfg: dict = None) -> dict:
    base = json.loads(json.dumps(cfg if cfg is not None else DEFAULT_FROZEN_CONFIG))
    base["_ko_particles_sorted"] = sorted(base["ko_particles"], key=lambda x: (-len(x), x))
    base["_ko_pred_endings_sorted"] = sorted(base["ko_pred_endings"], key=lambda x: (-len(x), x))
    base["_stopwords_set"] = set(base["stopwords"])
    w = base["bm25_weights"]
    base["_bm25_weights_sql"] = (
        f"{w['note_path']}, {w['path_tokens']}, {w['title']}, "
        f"{w['headings']}, {w['tags']}, {w['body']}"
    )
    return base


def load_config_from_file(cfg_path: str):
    with open(cfg_path, "rb") as f:
        raw_bytes = f.read()
    cfg_sha = hashlib.sha256(raw_bytes).hexdigest()
    cfg = prepare_config(json.loads(raw_bytes.decode("utf-8")))
    return cfg, cfg_sha


def parse_markdown(rel_path: str, raw_text: str):
    """Extract (title, path_tokens, headings, tags, body) from a markdown note."""
    text = nfc(raw_text)
    fm_title = []
    fm_aliases = []
    fm_tags = []
    body = text

    if text.startswith("---\n") or text.startswith("---\r\n"):
        lines = text.splitlines()
        end_idx = None
        for i in range(1, min(len(lines), 120)):
            if lines[i].strip() in ("---", "..."):
                end_idx = i
                break
        if end_idx is not None:
            fm_lines = lines[1:end_idx]
            body = "\n".join(lines[end_idx + 1 :])
            cur_list_key = None
            for ln in fm_lines:
                s = ln.strip()
                if not s or s.startswith("#"):
                    continue
                if cur_list_key and s.startswith("- "):
                    val = s[2:].strip().strip("'\"")
                    if val:
                        if cur_list_key == "tags":
                            fm_tags.append(val.lstrip("#"))
                        elif cur_list_key == "aliases":
                            fm_aliases.append(val)
                    continue
                if ":" in ln and not ln.startswith((" ", "\t")):
                    cur_list_key = None
                    k, v = ln.split(":", 1)
                    k = k.strip().lower()
                    v = v.strip()
                    if k == "title" and v:
                        fm_title.append(v.strip("'\""))
                    elif k in ("alias", "aliases"):
                        if v.startswith("[") and v.endswith("]"):
                            for item in v[1:-1].split(","):
                                item = item.strip().strip("'\"")
                                if item:
                                    fm_aliases.append(item)
                        elif v:
                            fm_aliases.append(v.strip("'\""))
                        else:
                            cur_list_key = "aliases"
                    elif k in ("tag", "tags"):
                        if v.startswith("[") and v.endswith("]"):
                            for item in v[1:-1].split(","):
                                item = item.strip().strip("'\"").lstrip("#")
                                if item:
                                    fm_tags.append(item)
                        elif v:
                            for item in re.split(r"[,\s]+", v):
                                item = item.strip("'\"").lstrip("#")
                                if item:
                                    fm_tags.append(item)
                        else:
                            cur_list_key = "tags"

    stem = os.path.splitext(os.path.basename(rel_path))[0]
    title_parts = []
    seen_t = set()
    for t in [stem] + fm_title + fm_aliases:
        t_clean = t.strip()
        if t_clean and t_clean.lower() not in seen_t:
            seen_t.add(t_clean.lower())
            title_parts.append(t_clean)
    title = " | ".join(title_parts)

    no_ext = rel_path[:-3] if rel_path.endswith(".md") else rel_path
    path_tokens = RE_PATH_SEP.sub(" ", no_ext).strip()

    headings = "\n".join(m.group(1).strip() for m in RE_HEADING.finditer(body))

    tag_set = []
    seen_tag = set()
    for tg in fm_tags:
        tl = tg.lower()
        if tl not in seen_tag:
            seen_tag.add(tl)
            tag_set.append(tg)
    for m in RE_INLINE_TAG.finditer(body):
        tg = m.group(1)
        if re.fullmatch(r"[0-9a-fA-F]{3}|[0-9a-fA-F]{6}", tg):
            continue
        tl = tg.lower()
        if tl not in seen_tag:
            seen_tag.add(tl)
            tag_set.append(tg)
    tags = " ".join(tag_set)

    return title, path_tokens, headings, tags, body


def split_note_into_h2_h3_sections(title: str, body: str):
    """Split markdown body by H2/H3 headings while skipping `#` inside fenced code blocks.
    Returns list of `(breadcrumb_str, section_text_with_prepended_header)`.
    Guarantees at least 1 section row per note.
    """
    lines = body.split("\n")
    in_fence = False
    fence_char = ""
    fence_len = 0

    cur_h1 = ""
    cur_h2 = ""
    cur_h3 = ""
    cur_bc = []
    buf = []
    sections = []

    def make_bc(h1, h2, h3):
        return [h for h in (h1, h2, h3) if h]

    def flush():
        nonlocal buf
        text = "\n".join(buf).strip()
        buf = []
        if text:
            sections.append((list(cur_bc), text))

    for ln in lines:
        if in_fence:
            buf.append(ln)
            stripped = ln.strip()
            if stripped and all(ch == fence_char for ch in stripped) and len(stripped) >= fence_len:
                in_fence = False
            continue

        m_f = RE_FENCE_OPEN.match(ln)
        if m_f:
            tok = m_f.group(1)
            in_fence = True
            fence_char = tok[0]
            fence_len = len(tok)
            buf.append(ln)
            continue

        m1 = RE_H1.match(ln)
        if m1:
            if cur_h2 or cur_h3:
                flush()
                cur_h2 = ""
                cur_h3 = ""
            cur_h1 = m1.group(1).strip()
            cur_bc = make_bc(cur_h1, cur_h2, cur_h3)
            buf.append(ln)
            continue

        m2 = RE_H2.match(ln)
        if m2:
            flush()
            cur_h2 = m2.group(1).strip()
            cur_h3 = ""
            cur_bc = make_bc(cur_h1, cur_h2, cur_h3)
            buf.append(ln)
            continue

        m3 = RE_H3.match(ln)
        if m3:
            flush()
            cur_h3 = m3.group(1).strip()
            cur_bc = make_bc(cur_h1, cur_h2, cur_h3)
            buf.append(ln)
            continue

        buf.append(ln)

    flush()

    if not sections:
        bc_str = " > ".join(cur_bc)
        prefix = f"{title} | {bc_str}" if bc_str else title
        return [(bc_str, prefix)]

    out = []
    for bc, sec_text in sections:
        bc_str = " > ".join(bc)
        prefix = f"{title} | {bc_str}" if bc_str else title
        out.append((bc_str, f"{prefix}\n{sec_text}"))
    return out


def strip_ko_suffix(word: str, cfg: dict) -> str:
    w = word
    particles = cfg["_ko_particles_sorted"]
    endings = cfg["_ko_pred_endings_sorted"]
    for _ in range(2):
        changed = False
        for suf in particles:
            if w.endswith(suf) and len(w) - len(suf) >= 2:
                w = w[: -len(suf)]
                changed = True
                break
        if not changed:
            break
    if len(w) >= 4:
        for suf in endings:
            if w.endswith(suf) and len(w) - len(suf) >= 2:
                w = w[: -len(suf)]
                break
    return w


def extract_query_terms(question: str, cfg: dict):
    """Extract clean, deduplicated content terms + quoted phrases."""
    q = nfc(question)
    stopwords = cfg["_stopwords_set"]
    particles = cfg["_ko_particles_sorted"]
    endings = cfg["_ko_pred_endings_sorted"]
    qe = cfg["query_extraction"]

    phrases = []
    for m in RE_QUOTED.finditer(q):
        p = m.group(1).strip()
        if len(p) >= 2 and p.lower() not in stopwords:
            phrases.append(p)

    terms = []
    seen = set()

    def add_term(t: str):
        t = t.strip("._-/")
        if not t:
            return
        tl = t.lower()
        if tl in stopwords:
            return
        if RE_PURE_KO.match(t) and len(t) < qe["min_ko_stem_len"]:
            return
        if not RE_PURE_KO.match(t) and len(t) < qe["min_ascii_term_len"]:
            return
        if tl not in seen:
            seen.add(tl)
            terms.append(t)

    for m in RE_RAW_TOKEN.finditer(q):
        tok = m.group(0)
        if tok.lower() in stopwords:
            continue

        m_ak = RE_MIXED_ASCII_KO.match(tok)
        if m_ak:
            asc, ko = m_ak.group(1), m_ak.group(2)
            add_term(asc)
            if any(c in asc for c in "-_./"):
                for part in re.split(r"[-_./]+", asc):
                    if len(part) >= qe["min_ascii_term_len"]:
                        add_term(part)
            if ko not in particles and ko not in endings:
                ko_stem = strip_ko_suffix(ko, cfg)
                if len(ko_stem) >= qe["min_ko_stem_len"] and ko_stem not in particles:
                    add_term(ko_stem)
            continue

        m_ka = RE_MIXED_KO_ASCII.match(tok)
        if m_ka:
            ko, asc = m_ka.group(1), m_ka.group(2)
            add_term(tok)
            ko_stem = strip_ko_suffix(ko, cfg)
            if len(ko_stem) >= qe["min_ko_stem_len"]:
                add_term(ko_stem)
            if len(asc) >= qe["min_ascii_term_len"]:
                add_term(asc)
            continue

        if RE_PURE_KO.match(tok):
            stem = strip_ko_suffix(tok, cfg)
            if stem not in stopwords and len(stem) >= qe["min_ko_stem_len"]:
                add_term(stem)
            continue

        add_term(tok)
        if any(c in tok for c in "-_./"):
            for part in re.split(r"[-_./]+", tok):
                if len(part) >= qe["min_ascii_term_len"]:
                    add_term(part)

    return terms[: qe["max_terms"]], phrases[: qe["max_phrases"]]


def negated_terms(question: str, cfg: dict) -> list:
    """질문의 부정이 가리키는 낱말들(부정이 없으면 빈 목록) — 바로 앞의 낱말, 앞에 없으면 뒤의 둘.
    «환불이 안 되는» · «환불되지 않는» · «환불불가» → 환불 · «메일을 받지 못했어» → 메일 · «안 깔린 플러그인» → 깔린 · 플러그인"""
    toks = [m.group(0) for m in RE_RAW_TOKEN.finditer(nfc(question))]
    words = [[RE_NOT_TAIL.sub("", t) for t in extract_query_terms(tok, cfg)[0]
              if t not in NOT_FILLERS and not RE_NOT.match(t) and not RE_NOT_JOINED.match(t)] for tok in toks]
    out = []
    for i, tok in enumerate(toks):
        joined = None if tok == "안" or RE_NOT.match(tok) else RE_NOT_JOINED.match(tok)
        if joined:
            found = [RE_NOT_TAIL.sub("", joined.group(1))]
        elif {"안": RE_AFTER_AN, "못": RE_AFTER_CANNOT}[tok].match("".join(toks[i + 1:i + 2])) if tok in ("안", "못") else RE_NOT.match(tok):
            before = [w for w in reversed(words[:i]) if w]
            if re.match(r"않|못[하함해한할합했]", tok):   # «받지 못했어»의 받지는 건너뛰고 그 앞의 이름씨를 — «이미지 없는»의 이미지는 이름씨다
                before = [n for n in ([t for t in w if not t.endswith("지")] for w in before) if n] or before
            found = before[0] if before else [t for w in words[i + 1:] for t in w][:2]
        else:
            continue
        out += [t for t in found if t not in out]
    return out


def fts_escape(s: str) -> str:
    return s.replace('"', '""')


def uni_token_expr(t: str, cfg: dict) -> str:
    esc = fts_escape(t)
    qe = cfg["query_extraction"]
    if any(c in t for c in "-_./ "):
        return f'"{esc}"'
    if RE_PURE_KO.match(t) and len(t) >= qe["ko_prefix_min_len"]:
        return f'"{esc}"*'
    if len(t) >= qe["ascii_alpha_prefix_min_len"] and t.isalpha():
        return f'"{esc}"*'
    return f'"{esc}"'


def cap_utf8_bytes(text: str, max_bytes: int = 160) -> str:
    """Char-safe UTF-8 byte cap, normalized to a single line."""
    if not text or max_bytes <= 0:
        return ""
    one_line = re.sub(r"[\r\n\t]+", " ", text).strip()
    one_line = re.sub(r" {2,}", " ", one_line)
    raw = one_line.encode("utf-8")
    if len(raw) <= max_bytes:
        return one_line
    suffix = "..." if max_bytes >= 6 else ""
    budget = max_bytes - len(suffix.encode("utf-8"))
    out_chars = []
    used = 0
    for ch in one_line:
        clen = len(ch.encode("utf-8"))
        if used + clen > budget:
            break
        out_chars.append(ch)
        used += clen
    capped = "".join(out_chars).rstrip() + suffix
    assert len(capped.encode("utf-8")) <= max_bytes
    return capped


def _highlight_matches(rx, text: str, limit: int = 4) -> str:
    """일치 낱말을 **낱말** 로 강조한다. 원문의 굵은 표시(**)는 먼저 지우고(글자는 남김),
    [[ ]] 안 일치에는 강조를 넣지 않는다. 한도는 실제로 강조한 수 기준."""
    text = text.replace("**", "")
    spans = []
    i = 0
    while True:
        a = text.find("[[", i)
        if a < 0:
            break
        b = text.find("]]", a + 2)
        if b < 0:
            spans.append((a, len(text)))
            break
        spans.append((a, b + 2))
        i = b + 2
    out = []
    last = 0
    n = 0
    for mm in rx.finditer(text):
        if n >= limit:
            break
        if any(a <= mm.start() < b for a, b in spans):
            continue
        out.append(text[last:mm.start()])
        out.append(f"**{mm.group(0)}**")
        last = mm.end()
        n += 1
    out.append(text[last:])
    return "".join(out)


def _extract_highlighted_snippet(
    body: str,
    title: str,
    headings: str,
    matched_heading: str,
    terms: list,
    phrases: list,
    max_bytes: int = 160,
) -> str:
    """Extract a keyword-highlighted snippet anchored to `matched_heading` (if present) or
    highest-density matching window in `body`, then cap char-safely to `max_bytes` UTF-8 bytes.
    """
    needles = []
    seen = set()
    for s in list(phrases) + list(terms):
        sl = s.lower()
        if sl and sl not in seen:
            seen.add(sl)
            needles.append(s)

    if not needles:
        return cap_utf8_bytes((body or "").strip()[:300] or title or headings, max_bytes)

    rx = re.compile("|".join(re.escape(n) for n in sorted(needles, key=len, reverse=True)), re.IGNORECASE)

    search_text = body or ""
    if matched_heading and search_text:
        leaf_h = matched_heading.split(" > ")[-1].strip()
        if leaf_h:
            pos_h = search_text.find(leaf_h)
            if pos_h >= 0:
                sec_slice = search_text[pos_h : pos_h + 2400]
                if rx.search(sec_slice):
                    search_text = sec_slice

    m = rx.search(search_text)
    if m:
        start = max(0, m.start() - 40)
        end = min(len(search_text), m.end() + 140)
        win = search_text[start:end]
        win_hl = _highlight_matches(rx, win)
        if start > 0:
            win_hl = "..." + win_hl.lstrip()
        return cap_utf8_bytes(win_hl, max_bytes)

    for fallback in (headings, title):
        if fallback and rx.search(fallback):
            fb_hl = _highlight_matches(rx, fallback)
            return cap_utf8_bytes(fb_hl, max_bytes)

    return cap_utf8_bytes((body or "").strip()[:300] or title or headings, max_bytes)


EVERYTHING = "."  # 목록에 이 값이 있으면 볼트 전체를 뺀다 — 어느 폴더를 빼야 하는지 모를 때만(exclude_dirs_for_vault). 사람이 적는 목록에는 들어올 수 없고, 검색 서버에는 넘기지 않는다


def fold_path(path: str) -> str:
    """경로를 견주는 꼴 = NFC 로 고른 뒤 대소문자를 없앤 글 — 적은 폴더 이름이 디스크의 이름과 대소문자·한글 꼴만 다르면 같은 폴더다(검색 서버 엔진도 같은 규칙)."""
    return nfc(path).casefold()


def merge_exclude_dirs(*lists) -> list:
    """뺀 폴더 목록들을 적힌 차례로 합친다 — 같은 폴더(fold_path)는 먼저 적힌 이름 하나만 남긴다."""
    out = {}
    for d in (x for items in lists for x in items):
        out.setdefault(fold_path(d), d)
    return list(out.values())


def _parts(path: str) -> list:
    return [p for p in path.replace("\\", "/").split("/") if p not in ("", ".")]


def _is_full(path: str) -> bool:
    return path.startswith("/") or bool(re.match(r"[A-Za-z]:/", path))  # «C:/…» 만 드라이브 — «3:4 회의» 는 폴더 이름이다


def rel_in_vault(path: str, vault_dir: str):
    """전체 경로 → 볼트 기준 경로(볼트 자신 = "") · 볼트 밖이면 None.

    적힌 글로 먼저 보고(지금 없는 파일도 됨), 안 맞으면 디스크에서 같은 폴더인지로 본다 — 링크 · 대소문자 · 한글 꼴이 달라도 같은 볼트다.
    """
    if not vault_dir:
        return None
    if os.name == "nt":  # Git Bash 의 pwd 는 C:/Users 를 /c/Users 로 찍는다
        path = re.sub(r"^/([A-Za-z])(?=/|$)", r"\1:", path)
    vault, parts = full(vault_dir), _parts(nfc(path))
    for root in dict.fromkeys((vault, real_path(vault))):
        top = [fold_path(p) for p in _parts(root)]
        if top and [fold_path(p) for p in parts[:len(top)]] == top:
            return "/".join(parts[len(top):])
    if not os.path.isabs(path):  # 이 컴퓨터의 전체 경로 꼴이 아님(맥 · 리눅스에서 본 드라이브 이름) — 현재 폴더 기준으로 읽지 않는다
        return None
    here, tail = real_path(path), []
    if _where().lost(here):
        return None
    while True:
        try:
            if os.path.samefile(here, vault):
                return nfc("/".join(reversed(tail)))
        except OSError:
            pass
        up, name = os.path.split(here)
        if up == here:
            return None
        tail.append(name)
        here = up


def folders_on_disk(vault_dir: str, rel: str) -> list:
    """볼트에서 그 이름(fold_path)의 폴더 → 디스크에 적힌 전체 경로들 · 없으면 []."""
    here = [full(vault_dir)] if vault_dir else []
    for part in rel.split("/"):
        found = []
        for folder in here:
            try:
                found += [os.path.join(folder, n) for n in os.listdir(folder) if fold_path(n) == fold_path(part)]
            except OSError:
                continue
        here = found
    return [d for d in here if os.path.isdir(d)]


def exclude_dir_of(raw, vault_dir: str = "") -> str:
    """뺄 폴더로 적힌 글 하나 → 볼트 기준 폴더(슬래시 · NFC) · 빈 글 = "" · 뜻을 알 수 없으면 ValueError(까닭 · 적힌 글자는 안 담음).

    적힌 글마다 무엇을 빼는지의 표 = scripts/tests/fixtures/exclude-lines.json — 검색 서버 엔진도 같은 표로 시험한다.
    """
    if not isinstance(raw, str):
        raise ValueError("글자가 아님")
    item = nfc(raw.strip().replace("\\", "/"))
    if not item:
        return ""
    away = item == "~" or item.startswith(("~/", "//"))  # 볼트 맨 위에서 적은 이름일 수 없는 꼴
    if item.startswith("~"):
        item = nfc(os.path.expanduser(item).replace("\\", "/")) if away else item
    full, bare = _is_full(item), item.rstrip("/")  # 전체 경로인지는 끝의 / 를 떼기 전에 본다(«C:/» 는 드라이브)
    if bare.endswith(("/*", "/**")):  # «폴더/*» · «폴더/*/» · «폴더/**» = 그 폴더 전체
        item = bare[:bare.rindex("/")] or "/"
    parts = _parts(item)
    if full:
        inside = rel_in_vault(item, vault_dir)
        there = lambda some: bool(folders_on_disk(vault_dir, "/".join(some)))
        if inside is not None:
            parts = _parts(inside)
        elif not item.startswith("/") or not there(parts) and (
                away or os.path.exists(item)
                or len(parts) > 1 and not there(parts[:1])                      # 첫 폴더부터 이 볼트에 없음
                or any(there(parts[i:]) for i in range(1, len(parts)))):        # 뒤쪽이 이 볼트의 폴더 = 볼트를 옮기기 전이나 다른 컴퓨터에서 적은 경로
            raise ValueError("볼트 밖의 경로(볼트를 옮겼다면 볼트 안의 경로로)")
        # 그 밖의 «/이름» = 볼트 맨 위에서 적은 폴더(지금 없는 이름이어도)
    if ".." in parts:
        raise ValueError("«..» 이 든 경로")
    if not parts or parts == ["*"] or parts == ["**"]:
        raise ValueError("볼트 전체를 가리킴")
    if any("*" in p for p in parts):
        raise ValueError("«*» 는 맨 끝의 «/*» 로만 쓸 수 있음")
    return "/".join(parts)


def normalize_exclude_dirs(items, vault_dir: str = "") -> list:
    """`--exclude` 값들 → 볼트 기준 폴더 목록 · 빈 값이나 뜻을 알 수 없는 값은 ValueError."""
    out = []
    for raw in items or []:
        try:
            got = exclude_dir_of(raw, vault_dir)
            if not got:
                raise ValueError("빈 값")
        except ValueError as exc:
            raise ValueError(f"뺄 폴더로 쓸 수 없는 값({exc}): {raw!r} — 볼트 안 폴더 이름을 적으세요(예: Projects/Private)") from None
        out.append(got)
    return merge_exclude_dirs(out)


def _usable_dirs(items) -> list:
    """색인에 적힌 목록(이 대본이 다듬어 적은 것)에서 쓸 수 있는 것만."""
    out = []
    for d in items if isinstance(items, list) else []:
        try:
            out += normalize_exclude_dirs([d])
        except ValueError:
            continue
    return merge_exclude_dirs(out)


def read_exclude_dirs(db_path: str) -> list:
    """색인에 적힌 뺀 폴더 목록(db_meta.exclude_dirs · 옛 판이 적던 자리) — 검색 길은 이것 대신 exclude_dirs_for_vault(설정 ∪ 색인)로 읽는다."""
    return _index_exclude_dirs(db_path) or []


def _index_exclude_dirs(db_path: str):
    """색인에 적힌 목록 · 색인이 없거나 못 읽으면 None(«아무것도 안 뺐다»가 아니라 «모른다») · FTS5 가 없는 SQLite 에서도 읽는다(보통 표 하나만 본다)."""
    if not db_path or not is_km_fts_db(db_path):
        return None
    conn = None
    try:
        conn = sqlite3.connect(_sqlite_ro_uri(db_path), uri=True)
        conn.execute("PRAGMA query_only = ON")
        row = conn.execute("SELECT value FROM db_meta WHERE key = 'exclude_dirs'").fetchone()
        got = json.loads(row[0]) if row and row[0] else []
    except Exception:
        return None
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    return _usable_dirs(got)


@functools.lru_cache(maxsize=64)
def _fold_dirs(dirs: tuple) -> tuple:
    return tuple("" if d == EVERYTHING else fold_path(d) + "/" for d in dirs)


def is_excluded(rel: str, excludes) -> bool:
    """볼트 상대 경로(`\\` 도 됨)가 뺀 폴더(또는 그 아래)에 있나 — 색인 짓기도 이 함수로 폴더를 뺀다.

    견주기 = fold_path · 단위 = `/` 로 나눈 조각(Private 을 빼도 Private2 는 안 빠짐).
    """
    if not excludes or not rel:
        return False
    r = fold_path(rel.replace("\\", "/"))
    while r.startswith("./"):
        r = r[2:]
    return (r.strip("/") + "/").startswith(_fold_dirs(tuple(excludes)))


# 뺀 폴더 목록의 정본 = 볼트 안 km-config.json 의 search.excludeDirs (볼트와 함께 다님 · 캐시를 지우거나 새 기기·새 HOME 이어도 남음).
# 색인 안 db_meta.exclude_dirs 는 옛 판이 적던 자리라 함께 읽는다(둘 중 어디든 있으면 뺌).
VAULT_CONFIG_NAME = "km-config.json"
_WARNED = set()


def vault_config_path(vault_dir: str) -> str:
    return os.path.join(full(vault_dir), VAULT_CONFIG_NAME) if vault_dir else ""


def _read_vault_config(path: str):
    """→ (dict 또는 None, 경고 글). 파일 없음 = ({}, "") · 못 읽음·깨진 JSON·객체 아님·끊어진 링크·바꾸다 꺼져 빈 자리 = (None, 까닭)."""
    if not path:
        return {}, ""
    where = _where()
    try:
        text = where.raw(path)
    except where.CutOff as exc:
        return None, "바꾸다 꺼져 비어 있음(앞 설정은 %s 에 있으니 제자리로 옮기세요)" % exc.kept
    except FileNotFoundError:
        return None, "가리키는 파일이 없는 링크임"
    except OSError as exc:
        return None, "파일이 아님" if os.path.isdir(path) else "읽지 못함(%s)" % type(exc).__name__
    if text is None:
        return {}, ""
    try:
        data = json.loads(text.decode("utf-8-sig"), object_pairs_hook=where.both)  # 한 칸을 두 번 적었으면 합친다 — JSON 은 뒤의 것만 남겨, 앞 칸의 뺀 폴더가 사라진다
    except Exception as exc:
        return None, "읽지 못함(%s)" % type(exc).__name__
    if not isinstance(data, dict):
        return None, "JSON 객체가 아님"
    return data, ""


def _surely_no_list(path: str) -> bool:
    """못 읽은 설정 파일에 뺄 폴더 칸이 없는 것이 확실한가 — 글이 끝까지 있고(빈 파일 · 중간에 잘린 파일이 아님) 그 칸 이름이 없을 때만 «예»."""
    try:
        with open(path, "rb") as f:
            text = f.read().decode("utf-8-sig").strip()
    except (OSError, UnicodeError):
        return False
    return text.startswith("{") and text.endswith("}") and text.count("{") == text.count("}") and "excludedirs" not in text.lower()


def _config_list(path: str):
    """그 설정 파일 → (search.excludeDirs 에 적힌 그대로의 목록, 못 읽은 까닭 · 읽었으면 ""). 파일이나 그 칸이 없으면(null 포함) ([], "")."""
    data, warn = _read_vault_config(path)
    if data is None:
        return [], "" if _surely_no_list(path) else "%s %s — 거기 적힌 뺄 폴더를 알 수 없음. 그 파일을 고치세요" % (path, warn)
    search = data.get("search")
    got = search.get("excludeDirs") if isinstance(search, dict) else None
    if got is not None and not isinstance(got, list):
        return [], "%s 의 search.excludeDirs 가 목록이 아님 — [\"폴더 이름\"] 꼴로 고치세요" % path
    return got or [], ""


class ExcludesChanged(RuntimeError):
    """짓는 사이에 뺄 폴더 목록이 바뀌었다 — 그 목록으로 지은 색인을 놓지 않았다."""


def written_exclude_dirs(vault_dir: str):
    """볼트 설정에 지금 적혀 있는 뺄 폴더 목록 그대로 — 그 칸이 없으면 None(비워 둔 [] 과 다르다). 못 읽으면 그 까닭(글)."""
    data, warn = _read_vault_config(vault_config_path(vault_dir))
    if data is None:
        return warn
    search = data.get("search")
    return search.get("excludeDirs") if isinstance(search, dict) else None


def _where_written(path: str, items: list) -> list:
    """목록의 항목마다 «km-config.json 파일의 N번째 줄» · 못 찾으면 «목록의 N번째»(검색 서버 엔진은 늘 목록의 차례로 말하므로 어느 쪽 번호인지 글로 가른다)."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
    except (OSError, UnicodeError):
        text = ""
    for m in re.finditer(r'"excludeDirs"\s*:\s*\[', text):
        at, rows, seen = m.end(), [], []
        try:
            while True:
                at = re.compile(r"[\s,]*").match(text, at).end()
                if text[at] == "]":
                    break
                value, end = json.JSONDecoder().raw_decode(text, at)
                rows.append(text.count("\n", 0, at) + 1)
                seen.append(value)
                at = end
        except (ValueError, IndexError):
            continue
        if seen == items:
            return ["%s 파일의 %d번째 줄%s" % (VAULT_CONFIG_NAME, n, "(목록의 %d번째)" % k if rows.count(n) > 1 else "") for k, n in enumerate(rows, 1)]
    return ["목록의 %d번째" % k for k in range(1, len(items) + 1)]


def config_exclude_dirs(vault_dir: str):
    """볼트 km-config.json 의 search.excludeDirs → (목록, 까닭).

    까닭이 비지 않으면 어느 폴더를 빼야 하는지 «모르는» 것이다 — 부르는 쪽은 노트를 보여 주지 않고, 검색 서버를 켜지도 부르지도 않는다.
    적힌 글을 못 알아보면 그 글자는 옮기지 않고 몇 번째 줄인지와 고치는 법만 말한다.
    """
    items, why = _config_list(vault_config_path(vault_dir))
    out, bad = [], []
    for k, raw in enumerate(items):
        try:
            out.append(exclude_dir_of(raw, vault_dir))
        except ValueError as exc:
            bad.append((k, str(exc)))
    if bad:
        path = vault_config_path(vault_dir)
        at = _where_written(path, items)
        why = "%s 의 뺄 폴더 목록(search.excludeDirs)에 뜻을 알 수 없는 줄이 있음: %s — 볼트 안 폴더 이름으로 고치거나(예: \"Projects/Private\") 그 줄을 지우세요" % (
            path, " · ".join("%s — %s" % (at[k], reason) for k, reason in bad))
    return ([], why) if why else (merge_exclude_dirs([d for d in out if d]), "")


def absent_exclude_lines(vault_dir: str) -> list:
    """설정에 적힌 뺄 폴더 가운데 지금 볼트에 없는 것 → 몇 번째 줄인지(빼는 데는 문제없음 · 이름을 잘못 적었을 수 있어 알리기만)."""
    items, why = _config_list(vault_config_path(vault_dir))
    if why:
        return []
    out, at = [], _where_written(vault_config_path(vault_dir), items) if items else []
    for k, raw in enumerate(items):
        try:
            rel = exclude_dir_of(raw, vault_dir)
        except ValueError:
            continue
        if rel and not folders_on_disk(vault_dir, rel):
            out.append(at[k])
    return out


def save_config_exclude_dirs(vault_dir: str, dirs, was=...) -> str:
    """볼트 km-config.json 의 search.excludeDirs 를 dirs 로 바꿔 쓴다(다른 키·차례 그대로 · 쓰는 일은 km_config.write_config).

    → "" = 됨 · 글 = 못 씀 까닭(파일은 손대지 않음). 깨진 파일은 덮어쓰지 않는다 · was = dirs 를 정할 때 적혀 있던 것(written_exclude_dirs · 칸이 없었으면 None): 그 사이에 다른 창이 목록을 바꿨거나 비웠으면 안 고친다 · 링크면 링크는 두고 가리키는 파일을 고친다(볼트 밖 파일이면 안 고침).
    """
    path = vault_config_path(vault_dir)
    if not path or not os.path.isdir(os.path.dirname(path)):
        return "볼트 폴더가 없음"
    real = os.path.realpath(path)
    if os.path.isfile(real) and not real.startswith(os.path.join(os.path.realpath(os.path.dirname(path)), "")):
        return "%s 는 볼트 밖의 파일을 가리키는 링크라 고치지 않음 — %s 의 search.excludeDirs 에 직접 적은 뒤 /km:index rebuild 를 하세요" % (path, real)
    data, warn = _read_vault_config(path)
    if data is None:
        return "%s %s — 고친 뒤 다시 하세요(덮어쓰지 않음)" % (path, warn)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from km_config import Changed, again, read_config, reason, write_config  # 설정 파일을 읽고 쓰는 한 곳(링크 · 권한 · 바꿔치기 · 그 사이에 바뀐 것)

    def save():
        try:
            data = read_config(path)
        except Exception as exc:
            return "%s 를 읽지 못함(%s)" % (path, reason(exc))
        search = data.get("search")
        if search is None:
            search = data["search"] = {}
        if not isinstance(search, dict):
            return "%s 의 search 가 JSON 객체가 아님 — 고친 뒤 다시 하세요(덮어쓰지 않음)" % path
        if not isinstance(search.get("excludeDirs") or [], list):
            return "%s 의 search.excludeDirs 가 목록이 아님 — 고친 뒤 다시 하세요(덮어쓰지 않음)" % path
        if was is not ... and search.get("excludeDirs") != was:
            return "그 사이에 다른 창이 뺄 폴더 목록을 바꿈 — 지금 목록을 보고 다시 하세요"
        search["excludeDirs"] = list(dirs)
        try:
            write_config(path, data)
        except Changed:
            raise
        except Exception as exc:
            return "%s 를 쓰지 못함(%s)" % (path, reason(exc))
        return ""
    try:
        return again(save)
    except Changed as exc:
        return "%s 를 쓰지 못함(%s)" % (path, reason(exc))


def _warn_once(msg: str) -> None:
    if msg and msg not in _WARNED:
        _WARNED.add(msg)
        try:
            sys.stderr.write("KM_EXCLUDE_WARN=%s\n" % msg.replace("\n", " "))
        except Exception:
            pass


def _why_without_vault() -> str:
    """어느 볼트인지 모를 때(경로가 비었거나 지금 없는 폴더) 뺀 폴더도 모르는 것인가 → 까닭 · 뺀 것이 있다는 흔적이 없으면 ""."""
    here = full(os.environ.get("KM_CONFIG") or VAULT_CONFIG_NAME)  # 이 폴더의 설정 파일(볼트 경로도 여기 적는다)
    items, why = _config_list(here)
    if why:
        return why
    if any(not isinstance(x, str) or x.strip() for x in items):
        return "%s 에 뺄 폴더는 적혀 있는데 쓸 볼트를 모름(storage.obsidian.vaultPath 가 비었거나 지금 없는 폴더) — 볼트 폴더의 경로로 고치거나 /km:setup 을 다시 하세요" % here
    try:
        some = any(_index_exclude_dirs(os.path.join(default_cache_dir(), n)) for n in sorted(os.listdir(default_cache_dir())) if n.endswith(".db"))
    except OSError:
        some = False
    return "어느 볼트인지 알 수 없는데, 이 컴퓨터에는 폴더를 빼 둔 볼트가 있음 — 볼트의 km-config.json 이 있는 폴더에서 다시 하거나, /km:setup 으로 이 폴더에서 쓸 볼트를 정하세요" if some else ""


def with_link_targets(dirs: list, vault_dir: str) -> list:
    """뺄 폴더(나 그 위 폴더)가 볼트 안 다른 폴더를 가리키는 링크면 실제 폴더도 더한다 — 볼트 밖을 가리키면 링크 쪽만."""
    real = [rel_in_vault(os.path.realpath(full), vault_dir) for d in dirs for full in folders_on_disk(vault_dir, d)]
    return merge_exclude_dirs(dirs, [r for r in real if r])


def exclude_state(vault_dir: str, db_path: str = "", links: bool = True):
    """그 볼트의 뺀 폴더 → (목록, 모르는 까닭). 까닭이 비지 않으면 목록은 비어 있고, 부르는 쪽은 이 볼트의 노트를 하나도 내지 않는다.

    목록 = 볼트 km-config.json 의 search.excludeDirs ∪ 색인 db_meta.exclude_dirs(옛 자리) · 색인 자리 = db_path → 환경값 KM_BODY_FTS_DB →
    볼트별 기본 자리(/km:index · 검색 대본과 같은 순서). 색인이 없어도(새 기기 · 캐시 지움 · 다른 HOME) 설정 목록으로 거른다.
    모르는 때 = 설정 파일이 있는데 못 읽음(색인이 있어도 같다 — 그 뒤에 정한 폴더가 거기 없을 수 있다) · 목록에 뜻을 알 수 없는 줄이 있음 ·
    어느 볼트인지 모르는데 이 폴더의 설정에 목록이 적혀 있거나 이 컴퓨터에 폴더를 뺀 볼트가 있음(_why_without_vault).
    links = 링크인 폴더의 실제 폴더까지 넣을지(적힌 목록을 고칠 때만 False).
    """
    try:
        out, why = config_exclude_dirs(vault_dir)
        if why:
            return [], why
        db = (db_path or os.environ.get("KM_BODY_FTS_DB", "")).strip() or (default_db_path(vault_dir) if vault_dir else "")
        in_index = _index_exclude_dirs(full(db)) if db else None
        if in_index and vault_dir:
            whose, of = whose_index(db, vault_dir)
            if whose == "other" and os.path.isdir(of):   # 다른 볼트가 뺀 폴더다. 어느 볼트의 것인지 모르면(안 적힘 · 그 폴더가 없음) 함께 뺀다
                in_index = None
        if not in_index and not (vault_dir and os.path.isdir(os.path.expanduser(vault_dir))):
            why = _why_without_vault()
            if why:
                return [], why
        out = merge_exclude_dirs(out, in_index or [])
        return (with_link_targets(out, vault_dir) if out and links else out), ""
    except Exception as exc:
        return [], "뺄 폴더 목록을 읽다가 멈춤(%s)" % type(exc).__name__


def exclude_dirs_for_vault(vault_dir: str, db_path: str = "") -> list:
    """exclude_state 의 목록 · 모르면 [EVERYTHING] 과 경고 한 줄(stderr KM_EXCLUDE_WARN=)."""
    out, why = exclude_state(vault_dir, db_path)
    if why:
        _warn_once(why + " · 그때까지 이 볼트의 노트를 보여 주지 않음")
        return [EVERYTHING]
    return out


def is_hidden(rel: str, vault_dir: str, excludes) -> bool:
    """is_excluded + 뺀 폴더 안을 가리키는 링크(파일이든 폴더든)로 적힌 경로 · 전체 경로도 받는다(볼트 밖이면 아니오)."""
    rel = (rel or "").replace("\\", "/")
    if excludes and _is_full(rel):
        rel = rel_in_vault(rel, vault_dir) or ""
    if not excludes or not rel or is_excluded(rel, excludes):
        return bool(excludes and rel)
    vault = real_path(vault_dir) if vault_dir else ""
    full = os.path.join(vault, *_parts(rel))
    real = os.path.realpath(full) if vault else full
    return real != full and is_excluded(rel_in_vault(real, vault) or "", excludes)


def drop_excluded(paths, vault_dir: str, excludes) -> list:
    """경로 목록(볼트 상대 또는 전체 경로)에서 뺀 폴더 안의 것을 뺀다 · 볼트 밖 전체 경로는 그대로 둔다 · 목록을 모르면(EVERYTHING) 하나도 안 남긴다."""
    return [] if EVERYTHING in excludes else [p for p in paths if not is_hidden(p, vault_dir, excludes)]


class ShownLines:
    """지도 · 구조 문서 · 링크 목록의 한 줄을 보여도 되나 — 뺀 폴더 안의 경로나, 뺀 폴더에만 있는 노트 · 폴더의 이름이 적힌 줄은 통째로 안 보인다.

    경로는 적힌 글로 보고(그 파일이 지금 없어도), 이름만 적힌 링크는 볼트에 실제로 있는 파일로 본다 — 같은 이름이 뺀 폴더 밖에도 있으면 보인다.
    줄의 꼴은 안 가린다: `| 폴더 | [[이름]] | 경로 |` · `- [[../폴더/이름|제목]] · `폴더`` · `./폴더/아래` · `├── 이름/`.
    """
    CELL = re.compile(r"[|`\"«»<>]|\[\[|\]\]|\]\(")
    LINK = re.compile(r"\[\[([^\]|#\n]+)|\]\(\s*<?([^)#>\n]+)")
    WHOLE = re.compile(r"\[\[[^\]\n]*\]\]|\]\([^)\n]*\)")
    HEAD = re.compile(r"\s+(?:[—–#(:·←]|-\s)|\s{2,}|:\s")          # 이름 뒤에 붙는 설명의 시작
    BULLET = re.compile(r"^[\s│├└─*+-]+")

    def __init__(self, vault_dir: str, excludes):
        self.vault = full(vault_dir)
        self.excludes = list(excludes)
        self.dirs = [fold_path(d) for d in self.excludes]
        self.roots = [fold_path(r.replace("\\", "/")).rstrip("/") + "/" for r in dict.fromkeys((self.vault, real_path(self.vault)))]
        names = "|".join(re.escape(d) for d in sorted(self.dirs, key=len, reverse=True))
        # 경로의 시작(앞이 이름의 일부가 아님 · ../ ./ / 는 넘김) + 뺀 폴더 + («/» 또는, 이름에 / 가 든 폴더면 이름의 끝)
        self.path = re.compile(r"(?<![\w/.~#-])(?:\.{1,2}/)*/?(?P<dir>%s)(?=/|(?P<end>(?![\w-]|\.\w)))" % names)
        self._names = {}

    def _has(self, hidden: bool, target: str) -> bool:
        """그 이름(이나 경로의 뒷부분)으로 끝나는 파일 · 폴더가 뺀 폴더 안(밖)에 있나."""
        if hidden not in self._names:
            keep = lambda rel: is_excluded(rel, self.excludes) == hidden
            found = self._names[hidden] = {}
            for d in self.dirs if hidden else ():
                found.setdefault(d.rsplit("/", 1)[-1], set()).add(d)
            for top in [f for d in self.excludes for f in folders_on_disk(self.vault, d)] if hidden else [self.vault]:
                for here, dirs, files in os.walk(top):
                    base = os.path.relpath(here, self.vault).replace(os.sep, "/") + "/"
                    base = "" if base == "./" else base
                    dirs[:] = [d for d in dirs if d not in SKIP_DIRS and keep(base + d)]
                    for rel in [base + n for n in dirs + files]:
                        key = re.sub(r"\.md$", "", fold_path(rel))
                        found.setdefault(key.rsplit("/", 1)[-1], set()).add(key)
        return any(p == target or p.endswith("/" + target) for p in self._names[hidden].get(target.rsplit("/", 1)[-1], ()))

    def hides(self, name: str) -> bool:
        """그 이름의 노트가 뺀 폴더에 있나(같은 이름이 밖에 또 있어도) — 이름만으로 노트를 고르는 바깥 도구에 묻기 전에 본다."""
        return EVERYTHING in self.excludes or self._has(True, re.sub(r"\.md$", "", fold_path(name.strip().replace("\\", "/")).strip("/")))

    def _only_hidden(self, target: str) -> bool:
        t = re.sub(r"\.md$", "", re.sub(r"^(?:\.{0,2}/)+", "", target.strip()).rstrip("/ "))
        return bool(t) and self._has(True, t) and not self._has(False, t)

    def _other_folder(self, text: str, m) -> bool:
        """걸린 글이 빈칸이 든 다른 폴더 이름의 일부인가(«My Private/…» · «Projects/Private Notes/…») — 그런 안 뺀 폴더가 실제로 있을 때만 «예»."""
        cell_from = max([x.end() for x in self.CELL.finditer(text, 0, m.start())] or [0])
        before = text[cell_from:m.start("dir")]
        after = re.split(r"[/|`\]]", text[m.end("dir"):], maxsplit=1)[0]
        for i in [0] + [x.end() for x in re.finditer(r"\s+", before)]:
            name = re.sub(r"^(?:\.{0,2}/)+", "", before[i:] + m.group("dir") + after).strip()
            if name != m.group("dir") and not is_excluded(name, self.excludes) and folders_on_disk(self.vault, name):
                return True
        return False

    def __call__(self, line: str) -> bool:
        if EVERYTHING in self.excludes:
            return False
        for text in dict.fromkeys((line, urllib.parse.unquote(line))):
            text = fold_path(text.replace("\\|", "|").replace("\\", "/"))
            for root in self.roots:
                text = text.replace(root, "|/")
            for m in self.path.finditer(text):
                if (text[m.end("dir"):m.end("dir") + 1] == "/" or "/" in m.group("dir")) and not self._other_folder(text, m):
                    return False
            if any(self._only_hidden(a or b) for a, b in self.LINK.findall(text)):
                return False
            for cell in self.CELL.split(self.WHOLE.sub("|", text)):
                whole = self.BULLET.sub("", cell).strip()
                head = self.HEAD.split(whole, maxsplit=1)[0]
                if any(re.sub(r"^(?:\.{0,2}/)+", "", x).rstrip("/") in self.dirs for x in (whole, head)):
                    return False
                if ("/" in head or head.endswith(".md") or re.search("[├└]", cell)) and self._only_hidden(head):
                    return False
        return True


def shown_lines(vault_dir: str, db_path: str = ""):
    """그 볼트의 지도 줄을 거르는 함수(줄 → 보여도 되나) · 뺀 폴더가 없으면 None(모두 보임)."""
    excludes = exclude_dirs_for_vault(vault_dir, db_path)
    return ShownLines(vault_dir, excludes) if excludes else None


def keep_shown(text: str, kind: str, vault_dir: str, excludes) -> str:
    """drop-excluded 가 받은 글에서 뺀 폴더 안의 것을 뺀 글 — 뺄 것이 없으면 받은 글자 그대로.

    kind = "path"(한 줄에 경로 하나) · "map"(지도 · 구조 문서의 줄) · "json"(목록, 또는 검색 서버의 답 {"results": [...]} · {"note_path": …}).
    json 에서 어느 노트인지 적히지 않은 결과와 읽을 수 없는 글은 가릴 수 없으므로 내지 않는다.
    """
    if kind != "json":
        lines = text.split("\n")
        end = "\n" if lines[-1] == "" else ""
        lines = lines[:-1] if end else lines
        shown = ShownLines(vault_dir, excludes) if kind == "map" else None
        kept = [x for x in lines if shown(x)] if shown else drop_excluded(lines, vault_dir, excludes)
        return "\n".join(kept) + (end if kept else "")
    try:
        got = json.loads(text) if text.strip() else []
    except ValueError:
        return ""
    answer = got if isinstance(got, dict) else None
    items = answer.get("results") if answer is not None else got
    where = lambda x: x if isinstance(x, str) else str(x.get("file") or x.get("path") or x.get("source_note") or x.get("note_path") or "") if isinstance(x, dict) else ""
    if not isinstance(items, list):  # 노트 하나의 원문 답
        return text if answer is not None and where(answer) and drop_excluded([where(answer)], vault_dir, excludes) else ""
    kept = [x for x in items if where(x) and drop_excluded([where(x)], vault_dir, excludes)]
    if len(kept) == len(items):
        return text
    if answer is None:
        return json.dumps(kept, ensure_ascii=False) if kept else ""
    answer.update({"results": kept}, **({"total": len(kept)} if "total" in answer else {}))
    return json.dumps(answer, ensure_ascii=False)


def build_ws_uni_db(
    vault_dir: str,
    db_path: str = None,
    cfg_path: str = None,
    compress_level: int = 6,
    exclude_dirs=None,
    put_aside: bool = False,
    only_ours: bool = False,
    was=...,
) -> dict:
    """Build single self-contained compact SQLite DB from a user's local Markdown vault.

    Writes to a temporary sibling file and atomically replaces `db_path` so an
    interrupted build never corrupts an existing DB.
    put_aside = 사람이 짓기를 직접 시켰다 — 어느 볼트의 것인지 안 적힌 색인이 그 자리에 있으면, 다 지은 뒤에 옆에 남기고 바꾼다(아니면 거절).
    was = exclude_dirs 를 정할 때 설정에 적혀 있던 것 — 짓는 사이에 바뀌었으면 놓지 않고 ExcludesChanged(옛 목록이 색인에 남아 되살아나지 않게).
    only_ours = 저절로 하는 새로 고침이다 — 이 볼트의 색인이 끝까지 그 자리에 있을 때만 바꾼다.
    """
    fts_ok, info = check_fts5_available()
    if not fts_ok:
        raise RuntimeError(f"SQLite FTS5 unicode61 is unavailable: {info}")

    vault_abs = full(vault_dir)
    if not os.path.isdir(vault_abs):
        raise FileNotFoundError(f"Vault directory not found: {vault_abs}")
    excludes = normalize_exclude_dirs(exclude_dirs, vault_abs)
    exclude_matched = [d for d in excludes if folders_on_disk(vault_abs, d)]
    left_out = with_link_targets(excludes, vault_abs)

    if not db_path:
        db_path = default_db_path(vault_abs)
    db_abs = full(db_path)
    if _where().lost(db_abs):   # 폴더를 만들거나 있는 색인을 덮기 전에
        raise FileNotFoundError("색인을 둘 폴더를 열 수 없음: %s" % db_abs)
    _check_db_overwrite_safe(db_abs, vault_abs, put_aside)

    t0 = time.perf_counter()
    built_at = time.time()  # 노트를 읽기 «전» 시각 — 이 뒤에 고친 노트는 이 색인에 없을 수 있다(index_built_at)
    if cfg_path:
        with open(cfg_path, "rb") as f:
            cfg_raw = f.read()
        cfg_sha = hashlib.sha256(cfg_raw).hexdigest()
        cfg_json_str = cfg_raw.decode("utf-8")
    else:
        cfg_json_str = json.dumps(DEFAULT_FROZEN_CONFIG, ensure_ascii=False)
        cfg_sha = hashlib.sha256(cfg_json_str.encode("utf-8")).hexdigest()

    db_dir = os.path.dirname(db_abs)
    os.makedirs(db_dir, exist_ok=True)
    tmp_fd, tmp_db = tempfile.mkstemp(
        prefix=f".{os.path.basename(db_abs)}.tmp.",
        suffix=".db",
        dir=db_dir,
    )
    os.close(tmp_fd)
    created_tmp = True

    conn = None
    try:
        conn = sqlite3.connect(tmp_db)
        cur = conn.cursor()
        cur.executescript(
            """
            PRAGMA journal_mode = OFF;
            PRAGMA synchronous = OFF;
            PRAGMA temp_store = MEMORY;
            PRAGMA cache_size = -128000;
            PRAGMA page_size = 8192;

            CREATE TABLE db_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE notes_docs (
                id INTEGER PRIMARY KEY,
                note_path TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                headings TEXT NOT NULL,
                tags TEXT NOT NULL,
                body_zlib BLOB NOT NULL
            );

            CREATE VIRTUAL TABLE notes_fts_uni USING fts5(
                note_path UNINDEXED,
                path_tokens,
                title,
                headings,
                tags,
                body,
                content='',
                tokenize='unicode61 remove_diacritics 2'
            );

            CREATE TABLE notes_scan (
                note_path TEXT PRIMARY KEY,
                mtime_ns INTEGER NOT NULL,
                size INTEGER NOT NULL,
                ok INTEGER NOT NULL,
                head TEXT NOT NULL,
                links TEXT NOT NULL,
                tags TEXT NOT NULL
            );

            CREATE TABLE sections_meta (
                sec_id INTEGER PRIMARY KEY,
                note_id INTEGER NOT NULL,
                heading TEXT NOT NULL
            );

            CREATE VIRTUAL TABLE sections_fts_uni USING fts5(
                note_path UNINDEXED,
                path_tokens,
                title,
                headings,
                tags,
                body,
                content='',
                tokenize='unicode61 remove_diacritics 2'
            );
            """
        )

        t_scan = time.perf_counter()
        vault_real = os.path.realpath(vault_abs)
        md_files = []
        skipped_symlinks = 0
        for root, dirs, files in os.walk(vault_abs, followlinks=False):
            kept_dirs = []
            for d in dirs:
                if d in SKIP_DIRS:
                    continue
                d_abs = os.path.join(root, d)
                if os.path.islink(d_abs):
                    skipped_symlinks += 1
                    continue
                if left_out and is_excluded(os.path.relpath(d_abs, vault_abs).replace(os.sep, "/"), left_out):
                    continue
                kept_dirs.append(d)
            dirs[:] = kept_dirs
            for fname in files:
                if fname.endswith(".md"):
                    abs_p = os.path.join(root, fname)
                    if os.path.islink(abs_p):
                        skipped_symlinks += 1
                        continue
                    try:
                        real_p = os.path.realpath(abs_p)
                        if os.path.commonpath([vault_real, real_p]) != vault_real:
                            skipped_symlinks += 1
                            continue
                    except ValueError:
                        skipped_symlinks += 1
                        continue
                    rel_p = nfc(os.path.relpath(abs_p, vault_abs).replace(os.sep, "/"))
                    md_files.append((rel_p, abs_p))
        md_files.sort(key=lambda x: x[0])
        scan_s = time.perf_counter() - t_scan

        t_insert = time.perf_counter()
        doc_batch = []
        w_fts_batch = []
        sec_meta_batch = []
        sec_fts_batch = []
        total_chars = 0
        read_errors = 0
        sec_id = 0
        secs_per_note = []

        scan_batch = []
        for note_id, (rel_p, abs_p) in enumerate(md_files, start=1):
            try:
                raw_bytes, f_st = _read_regular_file_bytes(abs_p)
                raw = raw_bytes.decode("utf-8", errors="replace")
            except OSError:
                read_errors += 1
                raw_bytes, f_st, raw = b"", None, ""
            title, path_tokens, headings, tags, body = parse_markdown(rel_p, raw)
            if f_st is not None:
                # BOM 이 없으면 엄격 해독(utf-8-sig) 글 = 위 글 → 태그를 다시 구하지 않는다
                same = not raw_bytes.startswith(b"\xef\xbb\xbf")
                scan_batch.append((rel_p, f_st.st_mtime_ns, f_st.st_size) + scan_row(rel_p, raw_bytes, tags if same else None))
            total_chars += len(body)
            body_z = zlib.compress(body.encode("utf-8"), compress_level)

            doc_batch.append((note_id, rel_p, title, headings, tags, body_z))
            w_fts_batch.append((note_id, rel_p, path_tokens, title, headings, tags, body))

            secs = split_note_into_h2_h3_sections(title, body)
            secs_per_note.append(len(secs))
            for bc_str, sec_body in secs:
                sec_id += 1
                sec_meta_batch.append((sec_id, note_id, bc_str))
                sec_fts_batch.append((sec_id, rel_p, path_tokens, title, bc_str, tags, sec_body))

            if len(scan_batch) >= 1000:
                cur.executemany("INSERT INTO notes_scan VALUES (?, ?, ?, ?, ?, ?, ?)", scan_batch)
                scan_batch.clear()
            if len(doc_batch) >= 1000:
                cur.executemany(
                    "INSERT INTO notes_docs (id, note_path, title, headings, tags, body_zlib) VALUES (?, ?, ?, ?, ?, ?)",
                    doc_batch,
                )
                cur.executemany(
                    "INSERT INTO notes_fts_uni (rowid, note_path, path_tokens, title, headings, tags, body) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    w_fts_batch,
                )
                doc_batch.clear()
                w_fts_batch.clear()
            if len(sec_fts_batch) >= 2000:
                cur.executemany(
                    "INSERT INTO sections_meta (sec_id, note_id, heading) VALUES (?, ?, ?)",
                    sec_meta_batch,
                )
                cur.executemany(
                    "INSERT INTO sections_fts_uni (rowid, note_path, path_tokens, title, headings, tags, body) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    sec_fts_batch,
                )
                sec_meta_batch.clear()
                sec_fts_batch.clear()

        if scan_batch:
            cur.executemany("INSERT INTO notes_scan VALUES (?, ?, ?, ?, ?, ?, ?)", scan_batch)
            scan_batch.clear()
        if doc_batch:
            cur.executemany(
                "INSERT INTO notes_docs (id, note_path, title, headings, tags, body_zlib) VALUES (?, ?, ?, ?, ?, ?)",
                doc_batch,
            )
            cur.executemany(
                "INSERT INTO notes_fts_uni (rowid, note_path, path_tokens, title, headings, tags, body) VALUES (?, ?, ?, ?, ?, ?, ?)",
                w_fts_batch,
            )
            doc_batch.clear()
            w_fts_batch.clear()
        if sec_meta_batch:
            cur.executemany(
                "INSERT INTO sections_meta (sec_id, note_id, heading) VALUES (?, ?, ?)",
                sec_meta_batch,
            )
            sec_meta_batch.clear()
        if sec_fts_batch:
            cur.executemany(
                "INSERT INTO sections_fts_uni (rowid, note_path, path_tokens, title, headings, tags, body) VALUES (?, ?, ?, ?, ?, ?, ?)",
                sec_fts_batch,
            )
            sec_fts_batch.clear()

        conn.commit()
        insert_s = time.perf_counter() - t_insert

        t_opt = time.perf_counter()
        cur.execute("INSERT INTO notes_fts_uni(notes_fts_uni) VALUES('optimize')")
        cur.execute("INSERT INTO sections_fts_uni(sections_fts_uni) VALUES('optimize')")
        meta_rows = [
            ("schema_version", "km_ws_uni_v1_compact"),
            ("config_sha256", cfg_sha),
            ("config_json", cfg_json_str),
            ("note_count", str(len(md_files))),
            ("section_count", str(sec_id)),
            ("sqlite_version", sqlite3.sqlite_version),
            ("built_at", "%.3f" % built_at),
            ("vault", real_path(vault_abs)),
        ]
        if excludes:
            meta_rows.append(("exclude_dirs", json.dumps(excludes, ensure_ascii=False)))
        cur.executemany("INSERT INTO db_meta (key, value) VALUES (?, ?)", meta_rows)
        conn.commit()
        cur.execute("VACUUM")
        conn.close()
        conn = None
        with _where().locked(db_abs):   # 누구의 것인지 다시 보고 · 옆에 남기고 · 바꾸는 것을 한 번에 — 그 사이에 다른 볼트가 지은 것을 덮지 않는다
            if only_ours and not os.path.lexists(db_abs):
                raise FileNotFoundError("그 사이에 색인이 없어져 새로 만들지 않음: %s" % db_abs)
            if was is not ... and written_exclude_dirs(vault_abs) != was:
                raise ExcludesChanged("그 사이에 뺄 폴더 목록이 바뀜 — 다시 지으세요")
            kept, back = _put_aside(db_abs) if _check_db_overwrite_safe(db_abs, vault_abs, put_aside) else ("", None)
            try:
                os.replace(tmp_db, db_abs)
            except BaseException:
                if back:
                    back()
                raise
        created_tmp = False
        opt_s = time.perf_counter() - t_opt
    except Exception:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        if created_tmp and os.path.exists(tmp_db):
            try:
                os.remove(tmp_db)
            except OSError:
                pass
        raise

    total_s = time.perf_counter() - t0
    db_bytes = os.path.getsize(db_abs)
    result = {
        "vault_dir": vault_abs,
        "db_path": db_abs,
        "kept_index": kept,
        "note_count": len(md_files),
        "section_count": sec_id,
        "mean_sections_per_note": round(sec_id / max(1, len(md_files)), 2),
        "median_sections_per_note": int(statistics.median(secs_per_note)) if secs_per_note else 0,
        "max_sections_per_note": max(secs_per_note) if secs_per_note else 0,
        "skipped_symlinks": skipped_symlinks,
        "read_errors": read_errors,
        "total_body_chars": total_chars,
        "db_size_bytes": db_bytes,
        "db_size_mb": round(db_bytes / (1024 * 1024), 2),
        "db_sha256": sha256_file(db_abs),
        "config_sha256": cfg_sha,
        "sqlite_version": sqlite3.sqlite_version,
        "timings_s": {
            "scan": round(scan_s, 2),
            "parse_insert_docs_and_sections": round(insert_s, 2),
            "fts5_optimize_and_vacuum": round(opt_s, 2),
            "total": round(total_s, 2),
        },
    }
    if excludes:  # 기본(뺀 폴더 없음) 출력의 열쇠는 그대로 — 뺄 때만 더한다
        result["exclude_dirs"] = excludes
        result["exclude_dirs_matched"] = exclude_matched
    return result


class WSUniSearcher:
    """Read-only Whole+Section `unicode61` 1:1 RRF (k=60) retriever on a single compact DB."""

    def __init__(self, db_path: str, cfg: dict = None):
        self.db_path = full(db_path)
        self.conn = sqlite3.connect(_sqlite_ro_uri(self.db_path), uri=True)
        self.conn.execute("PRAGMA query_only = ON")
        self.conn.execute("PRAGMA cache_size = -128000")
        self.conn.execute("PRAGMA temp_store = MEMORY")

        if cfg is None:
            try:
                row = self.conn.execute("SELECT value FROM db_meta WHERE key = 'config_json'").fetchone()
                cfg = json.loads(row[0]) if row else DEFAULT_FROZEN_CONFIG
            except sqlite3.OperationalError:
                cfg = DEFAULT_FROZEN_CONFIG
        self.cfg = prepare_config(cfg)
        self.w_sql = self.cfg["_bm25_weights_sql"]

        self.note_id_to_path = dict(self.conn.execute("SELECT id, note_path FROM notes_docs").fetchall())
        self.path_to_note_id = {p: nid for nid, p in self.note_id_to_path.items()}
        self.sec_to_note = {}
        self.sec_to_heading = {}
        for sid, nid, h in self.conn.execute("SELECT sec_id, note_id, heading FROM sections_meta"):
            self.sec_to_note[sid] = nid
            self.sec_to_heading[sid] = h

        self.total_docs = len(self.note_id_to_path)
        self.total_secs = len(self.sec_to_note)
        self.skip = frozenset()  # 순위에 넣지 않을 노트 번호 — 색인을 지은 뒤에 정해진 뺄 폴더 안의 노트(search_ws_uni 가 넣음 · 보통 비어 있음)
        self._w_df = {}
        self._s_df = {}

    def close(self):
        self.conn.close()

    def _df(self, table: str, cache: dict, total_n: int, expr: str) -> int:
        v = cache.get(expr)
        if v is None:
            try:
                v = self.conn.execute(f"SELECT count(*) FROM {table} WHERE {table} MATCH ?", (expr,)).fetchone()[0]
            except sqlite3.OperationalError:
                v = total_n
            cache[expr] = v
        return v

    def _run_whole(self, match_expr: str, limit: int):
        if not match_expr:
            return []
        w = self.w_sql
        sql = (
            f"SELECT rowid, -bm25(notes_fts_uni, {w}) AS score "
            f"FROM notes_fts_uni WHERE notes_fts_uni MATCH ? "
            f"ORDER BY bm25(notes_fts_uni, {w}) LIMIT ?"
        )
        try:
            rows = self.conn.execute(sql, (match_expr, -1 if self.skip else limit)).fetchall()
        except sqlite3.OperationalError:
            return []
        if self.skip:
            rows = [r for r in rows if r[0] not in self.skip][:limit]
        return [(nid, self.note_id_to_path[nid], score) for nid, score in rows if nid in self.note_id_to_path]

    def _run_sec_maxp(self, match_expr: str, limit: int, overfetch_mult: int = 6):
        if not match_expr:
            return [], {}
        w = self.w_sql
        sec_lim = max(limit * overfetch_mult, 300)
        sql = (
            f"SELECT rowid, -bm25(sections_fts_uni, {w}) AS score "
            f"FROM sections_fts_uni WHERE sections_fts_uni MATCH ? "
            f"ORDER BY bm25(sections_fts_uni, {w}) LIMIT ?"
        )
        try:
            rows = self.conn.execute(sql, (match_expr, -1 if self.skip else sec_lim)).fetchall()
        except sqlite3.OperationalError:
            return [], {}
        if self.skip:
            rows = [r for r in rows if self.sec_to_note.get(r[0]) not in self.skip][:sec_lim]
        best_by_note = {}
        best_sid_by_note = {}
        out = []
        for sid, score in rows:
            nid = self.sec_to_note.get(sid)
            if nid is None or nid not in self.note_id_to_path:
                continue
            if nid not in best_by_note:
                best_by_note[nid] = score
                best_sid_by_note[nid] = sid
                out.append((nid, self.note_id_to_path[nid], score))
                if len(out) >= limit:
                    break
        return out, best_sid_by_note

    def _search_branch(self, terms, phrases, use_sec: bool, branch_top_k: int, negated=()):
        tr_cfg = self.cfg["tracks"]
        uni_items = []
        for t in terms:
            expr = uni_token_expr(t, self.cfg)
            if use_sec:
                df = self._df("sections_fts_uni", self._s_df, self.total_secs, expr)
            else:
                df = self._df("notes_fts_uni", self._w_df, self.total_docs, expr)
            if df > 0:
                uni_items.append((df, t, expr))
        uni_items.sort(key=lambda x: x[0])

        tracks = []
        best_sid_for_note = {}

        def run_u(expr, lim):
            if use_sec:
                hits, sid_map = self._run_sec_maxp(expr, lim)
                for nid, sid in sid_map.items():
                    if nid not in best_sid_for_note:
                        best_sid_for_note[nid] = sid
                return hits
            return self._run_whole(expr, lim)

        if len(uni_items) >= 2:
            if len(uni_items) <= tr_cfg["uni_and_all"]["max_uni_terms"]:
                hits = run_u(" AND ".join(x[2] for x in uni_items), tr_cfg["uni_and_all"]["limit"])
                if hits:
                    tracks.append(("uni_and_all", tr_cfg["uni_and_all"]["weight"], hits))
            n3 = tr_cfg["uni_and_3"]["n_anchors"]
            anchors3 = [x[2] for x in uni_items[:n3]]
            hits3 = run_u(" AND ".join(anchors3), tr_cfg["uni_and_3"]["limit"]) if len(anchors3) >= n3 else []
            if hits3:
                tracks.append(("uni_and_3", tr_cfg["uni_and_3"]["weight"], hits3))
            if len(hits3) < tr_cfg["uni_and_2"]["fallback_if_and3_lt"]:
                n2 = tr_cfg["uni_and_2"]["n_anchors"]
                anchors2 = [x[2] for x in uni_items[:n2]]
                hits2 = run_u(" AND ".join(anchors2), tr_cfg["uni_and_2"]["limit"])
                if hits2:
                    tracks.append(("uni_and_2", tr_cfg["uni_and_2"]["weight"], hits2))

        if uni_items:
            hits_uor = run_u(" OR ".join(x[2] for x in uni_items), tr_cfg["uni_or"]["limit"])
            if hits_uor:
                tracks.append(("uni_or", tr_cfg["uni_or"]["weight"], hits_uor))

        if phrases:
            p_exprs = [f'"{fts_escape(p)}"' for p in phrases]
            ph_hits = run_u(" OR ".join(p_exprs), tr_cfg["phrase_uni"]["limit"])
            if ph_hits:
                tracks.append(("phrase_uni", tr_cfg["phrase_uni"]["weight"], ph_hits))

        if negated:
            near = [f"NEAR({uni_token_expr(t, self.cfg)} {no}, {NOT_NEAR})" for t in negated for no in NOT_IN_NOTES]
            no_hits = run_u(" OR ".join(near), NOT_LIMIT)
            if no_hits:
                tracks.append(("negation", NOT_WEIGHT / max(1, len(uni_items)), no_hits))

        rrf_k = float(self.cfg["fusion"]["rrf_k"])
        alpha = float(self.cfg["fusion"]["bm25_tiebreak_alpha"])
        scores = collections.defaultdict(float)
        id_to_path = {}
        for _tname, weight, rows in tracks:
            max_bm = max((r[2] for r in rows), default=1.0) or 1.0
            for rank, (nid, path, bm_score) in enumerate(rows, start=1):
                id_to_path[nid] = path
                norm_bm = max(0.0, bm_score) / max_bm
                scores[nid] += weight * (1.0 / (rrf_k + rank)) + alpha * weight * norm_bm

        ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:branch_top_k]
        paths = [id_to_path[nid] for nid, _sc in ranked]
        return paths, best_sid_for_note

    def _snippet_for_note(self, nid: int, matched_heading: str, terms: list, phrases: list, max_bytes: int) -> str:
        row = self.conn.execute(
            "SELECT title, headings, body_zlib FROM notes_docs WHERE id = ?",
            (nid,),
        ).fetchone()
        if not row:
            return ""
        title, headings, body_z = row
        body = zlib.decompress(body_z).decode("utf-8", errors="replace") if body_z else ""
        return _extract_highlighted_snippet(body, title, headings, matched_heading, terms, phrases, max_bytes)

    def search_ws_uni(
        self,
        question: str,
        top_k: int = 30,
        snippet_max_bytes: int = 160,
        rrf_k: float = 60.0,
        w_sec: float = 1.0,
    ):
        """Run 1:1 Whole+Section `unicode61` RRF search.

        Returns list of `(note_path, score, matched_heading, snippet_160b)` tuples.
        """
        if self.total_docs == 0:
            return []
        terms, phrases = extract_query_terms(question, self.cfg)
        if not terms and not phrases:
            return []

        branch_k = max(100, int(top_k))
        negated = negated_terms(question, self.cfg)
        whole_paths, _ = self._search_branch(terms, phrases, use_sec=False, branch_top_k=branch_k, negated=negated)
        sec_paths, sec_best_sid = self._search_branch(terms, phrases, use_sec=True, branch_top_k=branch_k, negated=negated)

        ra = {p: i + 1 for i, p in enumerate(whole_paths)}
        rb = {p: i + 1 for i, p in enumerate(sec_paths)}
        union = set(ra.keys()) | set(rb.keys())

        scored = []
        for p in union:
            s = 0.0
            if p in ra:
                s += 1.0 / (rrf_k + ra[p])
            if p in rb:
                s += w_sec / (rrf_k + rb[p])
            scored.append((-s, min(ra.get(p, 999999), rb.get(p, 999999)), ra.get(p, 999999), p))
        scored.sort()

        out = []
        for neg_s, _, _, note_path in scored[:top_k]:
            nid = self.path_to_note_id[note_path]
            sid = sec_best_sid.get(nid)
            matched_heading = self.sec_to_heading.get(sid, "") if sid is not None else ""
            snippet_160b = self._snippet_for_note(nid, matched_heading, terms, phrases, snippet_max_bytes)
            out.append((note_path, round(-neg_s, 6), matched_heading, snippet_160b))
        return out


# Lightweight process-level read-only searcher cache keyed by (realpath, mtime_ns, size)
_SEARCHER_CACHE = {}


def _get_cached_searcher(db_path: str) -> WSUniSearcher:
    real = real_path(db_path)
    st = os.stat(real)
    key = (real, st.st_mtime_ns, st.st_size)
    s = _SEARCHER_CACHE.get(key)
    if s is None:
        for k in [k for k in _SEARCHER_CACHE if k[0] == real]:
            try:
                _SEARCHER_CACHE.pop(k).close()
            except Exception:
                pass
        s = WSUniSearcher(real)
        _SEARCHER_CACHE[key] = s
    return s


def close_cached_searchers():
    for s in list(_SEARCHER_CACHE.values()):
        try:
            s.close()
        except Exception:
            pass
    _SEARCHER_CACHE.clear()


def search_ws_uni(db_path: str, question: str, top_k: int = 30, snippet_max_bytes: int = 160, excludes=()):
    """Standalone zero-dependency query entrypoint.

    Performs 1:1 Whole+Section `unicode61` RRF (k=60) over `db_path`.
    Returns list of `(note_path, score, matched_heading, snippet_160b)` tuples.
    excludes = 지금의 뺀 폴더 목록(exclude_dirs_for_vault) — 그 목록이 정해지기 전에 지은 색인에 남은 노트도 순위에 넣지 않는다.
    """
    searcher = _get_cached_searcher(db_path)
    searcher.skip = frozenset(n for n, p in searcher.note_id_to_path.items() if is_excluded(p, excludes)) if excludes else frozenset()
    hits = searcher.search_ws_uni(question, top_k=top_k, snippet_max_bytes=snippet_max_bytes)
    # 구조 문서(지도 · 폴더 나무 · 태그 목록)에는 폴더를 빼기 전에 적힌 이름과 태그가 남아 있을 수 있다 — 자리만 내고 제목과 글은 안 낸다
    return [(p, s, "", "") if excludes and fold_path(p).startswith("000-start-here/") else (p, s, h, text) for p, s, h, text in hits]


def _resolve_cli_db(args) -> str:
    if getattr(args, "db", None):
        return full(args.db)
    if getattr(args, "vault", None):
        return default_db_path(args.vault)
    raise SystemExit("error: specify --db <path> or --vault <vault_dir>")


def _fmt_mb(n_bytes) -> str:
    return f"{n_bytes / (1024 * 1024):.2f}MB" if n_bytes >= 102400 else f"{n_bytes / 1024:.1f}KB"


def format_build_lines(meta: dict) -> str:
    """build 결과를 사람이 읽는 한국어 줄 글로(기본 JSON 은 그대로 둔다)."""
    lines = [
        "색인 만들기 완료",
        f"- 노트 {meta['note_count']}개 · 절 {meta['section_count']}개",
        f"- 색인 파일: {meta['db_path']} ({_fmt_mb(meta['db_size_bytes'])})",
        f"- 걸린 시간: {meta['timings_s']['total']}초",
        f"- 볼트: {meta['vault_dir']}",
    ]
    if meta.get("kept_index"):
        lines.append(f"- 어느 볼트의 것인지 적혀 있지 않던 앞 색인은 옆에 남겼습니다: {meta['kept_index']}")
    if meta.get("exclude_dirs"):
        matched = set(meta.get("exclude_dirs_matched", []))
        parts = [f"{d}/" + ("" if d in matched else " (그런 폴더 없음)") for d in meta["exclude_dirs"]]
        lines.append("- 색인에서 뺀 폴더: " + " · ".join(parts))
    if meta.get("skipped_symlinks") or meta.get("read_errors"):
        lines.append(f"- 건너뜀: 링크 {meta.get('skipped_symlinks', 0)}개 · 읽기 실패 {meta.get('read_errors', 0)}개")
    return "\n".join(lines)


_STATUS_KO = {
    "ok": "정상",
    "missing": "색인 파일이 없습니다 — build 를 먼저 치세요",
    "fts5_unavailable": "이 파이썬의 SQLite 가 FTS5 를 지원하지 않습니다",
    "corrupt_db": "색인 파일이 손상됐습니다 — build 를 다시 치세요",
}


def format_status_lines(out: dict) -> str:
    """status 결과를 사람이 읽는 한국어 줄 글로(기본 JSON 은 그대로 둔다)."""
    reason = out["reason"]
    ko = _STATUS_KO.get(reason) or (f"색인 구조가 맞지 않습니다({reason}) — build 를 다시 치세요" if reason.startswith("bad_schema") else reason)
    lines = [
        "색인 상태: " + ko,
        "- FTS5 지원: " + ("예" if out["fts5_available"] else "아니오") + f" (SQLite {out['sqlite_info']})",
        f"- 색인 파일: {out['db_path']}" + (f" ({_fmt_mb(os.path.getsize(out['db_path']))})" if out["db_exists"] else " (없음)"),
    ]
    meta = out["meta"]
    if out["valid"]:
        lines.append(f"- 노트 {meta.get('note_count', '?')}개 · 절 {meta.get('section_count', '?')}개")
        ts, _src = index_built_at(out["db_path"], meta)
        if ts is not None:
            lines.append("- 마지막으로 만든 시각: " + time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts)))
        if meta.get("exclude_dirs"):
            try:
                lines.append("- 색인에서 뺀 폴더: " + " · ".join(f"{d}/" for d in json.loads(meta["exclude_dirs"])))
            except ValueError:
                pass
    return "\n".join(lines)


def main(argv=None) -> int:
    import argparse

    ap = argparse.ArgumentParser(
        description="Build or query a local Whole+Section SQLite FTS5 (unicode61) vault index."
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    pb = sub.add_parser("build", help="Build compact local FTS5 DB from a Markdown vault")
    pb.add_argument("--vault", required=True, help="Path to your Obsidian/Markdown vault")
    pb.add_argument("--db", default=None, help="Output SQLite DB path (defaults to per-user cache dir)")
    pb.add_argument("--config", default=None, help="Optional custom JSON config path")
    pb.add_argument("--exclude", action="append", default=None, metavar="DIR",
                    help="Vault-relative folder to leave out of the index (repeatable; default: none)")
    pb.add_argument("--format", choices=("json", "lines"), default="json", help="Output format (lines = Korean summary)")

    pq = sub.add_parser("query", help="Run a query against a built FTS5 DB")
    pq.add_argument("--db", default=None, help="SQLite DB path")
    pq.add_argument("--vault", default=None, help="Vault path (resolves default local cache DB)")
    pq.add_argument("--q", required=True, help="Search question or keywords")
    pq.add_argument("--top-k", type=int, default=10, help="Max ranked notes to return (default: 10)")
    pq.add_argument("--snippet-max-bytes", type=int, default=160, help="UTF-8 byte cap per snippet (default: 160)")
    pq.add_argument("--format", choices=("json", "lines"), default="json", help="Output format")

    ps = sub.add_parser("status", help="Check SQLite FTS5 support and local DB health")
    ps.add_argument("--db", default=None, help="SQLite DB path")
    ps.add_argument("--vault", default=None, help="Vault path (resolves default local cache DB)")
    ps.add_argument("--format", choices=("json", "lines"), default="json", help="Output format (lines = Korean summary)")

    pd = sub.add_parser("drop-excluded", help="Read paths on stdin, print those not inside a folder left out of the index")
    pd.add_argument("--vault", default="", help="Vault path (paths may be vault-relative or absolute inside it)")
    pd.add_argument("--db", default=None, help="SQLite DB path (default: KM_BODY_FTS_DB, then the per-vault cache DB)")
    how = pd.add_mutually_exclusive_group()
    how.add_argument("--json", dest="kind", action="store_const", const="json", default="path", help="stdin = JSON list (strings or objects with file/path/source_note): prints the kept list, or nothing when none is left · stdin = a search server answer {\"results\": [...]}: prints that answer with only the kept results")
    how.add_argument("--map", dest="kind", action="store_const", const="map", help="stdin = lines of a map or structure note: a line naming a left-out path or note is dropped whole")
    how.add_argument("--check", dest="kind", action="store_const", const="check", help="reads nothing: prints why and exits 3 when it is not known which folders to leave out (ask no server then), else prints nothing and exits 0")

    args = ap.parse_args(argv)
    if args.cmd == "drop-excluded":
        if args.kind == "check":
            _dirs, why = exclude_state(args.vault, args.db or "")
            print(why, end="\n" if why else "")
            return 3 if why else 0
        data = sys.stdin.buffer.read()
        excludes = exclude_dirs_for_vault(args.vault, args.db or "")
        if excludes:  # 뺀 폴더가 없으면 받은 글을 열어 보지도 않는다
            data = keep_shown(data.decode("utf-8", "surrogateescape"), args.kind, args.vault, excludes).encode("utf-8", "surrogateescape")
        sys.stdout.buffer.write(data)
        return 0
    if args.cmd == "build":
        try:
            meta = build_ws_uni_db(args.vault, db_path=args.db, cfg_path=args.config, exclude_dirs=args.exclude, put_aside=True)
        except (OSError, RuntimeError, ValueError) as exc:
            if args.format == "lines":
                print(f"색인 만들기 실패: {exc}")
            else:
                print(json.dumps({"error": str(exc)}, ensure_ascii=False))
            return 2
        print(format_build_lines(meta) if args.format == "lines" else json.dumps(meta, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "status":
        db_p = _resolve_cli_db(args)
        fts_ok, info = check_fts5_available()
        ok, reason, meta = validate_db(db_p)
        out = {
            "fts5_available": fts_ok,
            "sqlite_info": info,
            "db_path": db_p,
            "db_exists": os.path.isfile(db_p),
            "valid": ok,
            "reason": reason,
            "meta": {k: v for k, v in meta.items() if k != "config_json"},
        }
        print(format_status_lines(out) if args.format == "lines" else json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "query":
        db_p = _resolve_cli_db(args)
        ok, reason, _meta = validate_db(db_p)
        theirs = other_vault(db_p, args.vault) if ok and args.vault else ""
        if theirs:
            ok, reason = False, theirs
        if not ok:
            print(json.dumps({"error": reason, "db_path": db_p, "n_hits": 0, "hits": []}, ensure_ascii=False))
            return 2
        t0 = time.perf_counter()
        hits = search_ws_uni(db_p, args.q, top_k=args.top_k, snippet_max_bytes=args.snippet_max_bytes,
                             excludes=exclude_dirs_for_vault(args.vault, db_p) if args.vault else (_index_exclude_dirs(db_p) or ()))
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if args.format == "lines":
            if not hits:
                print(f'검색 결과 0건 — "{args.q}"')
            for path, score, heading, snip in hits:
                h_part = f" § {heading}" if heading else ""
                print(f"[fts] {path}{h_part} ({score:.4f})")
                if snip:
                    print(f"[fts-snip] {path} | {snip}")
        else:
            print(json.dumps({"latency_ms": ms, "n_hits": len(hits), "hits": hits}, ensure_ascii=False, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
