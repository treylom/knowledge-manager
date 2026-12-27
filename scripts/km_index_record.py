#!/usr/bin/env python3
"""km_index_record.py — 그래프 색인 하나가 어느 볼트의 것인지 색인 안에 적고 읽는 한 곳 (표준 라이브러리만 · 모델 호출 없음 · 서버에 안 물음).

  km_index_record.py build  --db 색인파일 --vault 노트폴더 -- 엔진의 build 명령…
      새 자리에 짓고, 다 되면 기록을 적어 바꾼다(멈추면 앞 색인이 그대로). 다른 볼트의 노트가 섞였을 수 있는 색인이면 이어 짓지 않고 새로 지어, 앞 것은 옆으로 옮긴다.
      옮긴 것은 KM 이 지우지 않는다 — 그 볼트를 다시 지을 때 거기에 이어 짓고 제자리로 되돌린다.
  km_index_record.py record --db 색인파일 --vault 노트폴더 --engine 엔진대본폴더      (엔진의 파이썬으로)
      KM 이 아닌 것이 지은 색인에 기록만 쓴다 — 색인의 노트가 모두 이 볼트의 것인지 내용까지 견준 뒤에만. 아니면 까닭 한 줄, 끝 번호 1.

기록 = 색인 안의 표 km_index_record, 줄 하나:
  format · vault_id(임의의 값 — 지금은 적어만 둔다) · vault(진짜 경로) · started · finished(그때 색인에 가장 늦게 들어온 노트의 시각) · written_by · made(그 폴더가 만들어진 때 — 모르면 비움)
같음 = 그 vault 가 이 볼트이고, finished 뒤에 색인에 들어온 노트마다 이 볼트에 그 파일이 있고 started 뒤에 만졌다(정상 증분은 만진 노트만 다시 넣는다).
그 밖은 «모름» 또는 «다름» — 겹치는 정도로 짐작하지 않는다.
"""
import argparse
import calendar
import contextlib
import glob
import json
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.parse
import uuid

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from km_where import NoLock, full, lock_elsewhere, lost, real_path, same_folder, seize  # noqa: E402

FORMAT = 1
TG = "graphrag-ops/tofugraph.sh"      # 프로젝트에만 설치하면(install-to-project.sh) 이 대본이 없다 — 그때 /km:tofugraph 를 하라고 말하지 않는다. 찾는 자리는 commands/tofugraph.md 와 같다
OPS = os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), TG)) or bool(glob.glob(os.path.expanduser("~/.claude/plugins/cache/*/km/*/scripts/" + TG)))
AGAIN = "이 볼트에서 /km:tofugraph record 를 한 번 하면 다시 나옵니다(안 되면 /km:tofugraph build)" if OPS else "볼트 안의 검색은 그대로 됩니다"
BEFORE = re.compile(r"\.before(-\d+)?$")   # 옆으로 옮긴 색인 — .before · .before-2 · …
WAIT = 600   # 다른 프로그램이 색인을 쓰는 동안 기다리는 초
SIDE = ("", "-wal", "-shm", "-journal")
VECTORS = ("embeddings.npy", "embedding_meta.json", "entity_embeddings.npy", "entity_meta.json")   # 엔진이 색인 곁에 두는 것 — 색인과 함께 움직인다
WORK = ".km-building"


def stamp(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t))   # 엔진의 last_indexed 와 같은 꼴


def seconds(s):
    return calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M:%S"))


def beside(db, side):
    """SQLite 가 쓰는 곁 파일의 자리 — 색인이 링크면 링크가 아니라 그 파일의 곁이다."""
    return real_path(db) + side


def mark(db):
    """그 색인이 지금 어떤 것인가 — 누가 고치면 달라진다. 빈 -wal 은 없는 것과 같다. 열지 않고 stat 만 — 파일을 열었다 닫으면 이 프로세스의 SQLite 가 쥔 잠금이 풀린다(POSIX)."""
    got = []
    for p in (db, beside(db, "-wal")):
        try:
            s = os.stat(p)
            got.append((s.st_ino, s.st_size, s.st_mtime_ns) if s.st_size else None)
        except OSError:
            got.append(None)
    return got


def look(db, do, wait=3):
    """색인을 읽기만 한다 → do(연결). SQLite 는 읽기로 열기만 해도 곁에 -wal 과 -shm 을 만든다 — 아무도 안 쓰는 색인이면 그것도 안 만든다(immutable).
    그 방식은 남이 그사이에 고치는 것을 못 보니, 읽는 동안 누가 열었거나 고쳤으면 읽은 것을 버리고 보통대로 다시 읽는다.
    쓰다가 끊겨 -journal 이 남은 색인은 되돌려야 읽히는데 읽기로는 못 되돌린다 — 둘을 복사해 사본에서 되돌려 읽는다."""
    def ask(how, path=db):
        conn = sqlite3.connect("file:%s?%s" % (urllib.parse.quote(path), how), uri=True, timeout=wait)
        try:
            return do(conn)
        finally:
            conn.close()

    def alone():
        return not any(os.path.exists(beside(db, s)) for s in SIDE[1:])
    was = mark(db)
    if alone():
        got = failed = None
        try:
            got = ask("mode=ro&immutable=1")
        except Exception as e:
            failed = e
        if alone() and mark(db) == was:
            if failed:
                raise failed
            return got
    try:
        return ask("mode=ro")
    except sqlite3.OperationalError:
        journal = beside(db, "-journal")
        if not (os.path.exists(journal) and os.path.getsize(journal)):
            raise
        with tempfile.TemporaryDirectory() as d:
            was, to = mark(db) + mark(journal), os.path.join(d, "copy.db")
            shutil.copyfile(db, to)
            shutil.copyfile(journal, to + "-journal")
            if mark(db) + mark(journal) != was:   # 끊긴 것이 아니라 지금 쓰는 중이다
                raise
            return ask("mode=rw", to)


def read(db, sql, args=()):
    """색인을 읽기만 한다 → 줄들 · 읽지 못하면 None."""
    try:
        return look(db, lambda conn: conn.execute(sql, args).fetchall())
    except (sqlite3.Error, UnicodeError):
        return None


def place(vault, rel):
    """색인에 적힌 노트의 자리 — 한글 이름을 모아 쓴 꼴과 풀어 쓴 꼴이 다른 디스크(리눅스)에서는 있는 쪽으로."""
    for form in (rel, unicodedata.normalize("NFC", rel), unicodedata.normalize("NFD", rel)):
        if os.path.exists(os.path.join(vault, form)):
            return os.path.join(vault, form)
    return os.path.join(vault, rel)


def legible(path):
    """엔진이 읽는 그대로 끝까지 글(UTF-8)로 읽히나."""
    try:
        with open(path, encoding="utf-8") as f:
            f.read()
        return True
    except (OSError, ValueError):
        return False


def touched(path):
    """그 파일을 마지막으로 만진 때(이름을 바꾸거나 옮겨 온 것도) · 파일이 없으면 None."""
    try:
        s = os.stat(path)
        return max(s.st_mtime, s.st_ctime)
    except (OSError, ValueError):
        return None


def born(folder):
    """폴더가 만들어진 때 · 알 수 없는 컴퓨터(리눅스)에서는 None."""
    try:
        return getattr(os.stat(folder), "st_birthtime", None)
    except OSError:
        return None


def replaced(db, vault):
    """적힌 자리는 같은데 그 폴더가 새로 만든 다른 볼트인가 — 만들어진 때가 다르고, 색인의 노트가 반 넘게 여기에 없다(백업에서 되돌린 같은 볼트는 노트가 있다)."""
    made = (read(db, "SELECT made FROM km_index_record") or [(None,)])[0][0]
    if not made or made == born(vault):
        return False
    notes = read(db, "SELECT note_path FROM note_graph_state") or []
    return sum(os.path.isfile(place(vault, str(n))) for n, in notes) * 2 < len(notes)


def judge(db, vault):
    """→ (same|other|unknown, 까닭)."""
    rows = read(db, "SELECT format, vault, started, finished FROM km_index_record")
    if not rows:
        return "unknown", "색인에 어느 볼트의 것인지 적혀 있지 않음"
    form, of, started, finished = rows[0]
    if len(rows) != 1 or form != FORMAT:
        return "unknown", "색인의 기록을 읽을 수 없음"
    if not finished:
        return "unknown", "색인의 기록이 덜 적힘"
    if not same_folder(of, vault):
        return "other", "다른 볼트의 색인"
    late = read(db, "SELECT note_path FROM note_graph_state WHERE last_indexed > ?", (finished,))
    if late is None:
        return "unknown", "색인을 읽을 수 없음"
    for rel, in late:
        when = touched(place(vault, str(rel)))
        if when is None or when < seconds(started):
            return "unknown", "기록 뒤에 폴더를 옮겼거나 KM 밖에서 색인을 고침"
    return "same", "색인 기록"


def write(db, vault, started, by):
    """기록 줄 하나를 바꿔 쓴다(한 거래). 같은 볼트면 번호를 이어 쓴다."""
    old = read(db, "SELECT vault_id, vault FROM km_index_record") or []
    number = next((n for n, v in old if n and same_folder(v, vault)), "") or uuid.uuid4().hex
    conn = sqlite3.connect(db, timeout=60)
    try:
        with conn:
            conn.execute("CREATE TABLE IF NOT EXISTS km_index_record (format INTEGER, vault_id TEXT, vault TEXT, started TEXT, finished TEXT, written_by TEXT, made REAL)")
            conn.execute("DELETE FROM km_index_record")
            conn.execute("INSERT INTO km_index_record SELECT ?, ?, ?, ?, max(last_indexed), ?, ? FROM note_graph_state",
                         (FORMAT, number, os.path.realpath(vault), stamp(started), by, born(vault)))
    finally:
        conn.close()


def check(db, vault, engine):
    """색인의 노트가 모두 이 볼트의 것인가 → (started 로 적을 때, 까닭, 색인에 없는 옛 노트의 수). 까닭이 비지 않으면 아니다. 엔진의 파이썬에서만 돈다."""
    sys.path.insert(0, engine)
    from incremental import detect_changes
    since = time.time()

    def compare(conn):   # 엔진의 get_connection 은 열기만 해도 저장 방식과 표를 고쳐 쓴다
        conn.row_factory = sqlite3.Row
        return dict(conn.execute("SELECT note_path, last_indexed FROM note_graph_state").fetchall()), detect_changes(conn, vault)
    when, got = look(db, compare, 60)
    if not when:
        return 0, "색인에 노트가 없음", 0
    if got["deleted"]:
        return 0, "색인의 노트 %d개 가운데 %d개가 이 볼트에 없음" % (len(when), len(got["deleted"])), 0
    dark = sum(not legible(place(vault, str(rel))) for rel in when)   # 엔진은 못 읽은 노트를 말없이 건너뛴다 — 견준 것이 아니다
    if dark:
        return 0, "읽을 수 없는 노트가 %d개 있어 확인하지 못함" % dark, 0
    for rel in got["modified"]:
        t = touched(os.path.join(vault, rel))
        if t is None or t < seconds(when[rel]):
            return 0, "만진 적 없는 노트의 내용이 색인과 다름", 0
        since = min(since, t)
    same = len(when) - len(got["modified"])
    if same * 2 <= len(when):      # 이름이 같은 노트는 다른 볼트에도 있고, 만진 때는 베끼기만 해도 바뀐다 — 글이 같은 노트가 반을 넘어야 이 볼트의 색인이라고 본다
        return 0, "색인의 노트 %d개 가운데 이 볼트와 글이 같은 것이 %d개뿐임" % (len(when), same), 0
    last, missed = seconds(max(when.values())), 0
    for rel in got["added"]:   # 색인 뒤에 쓴 노트 — 기록 뒤의 증분이 넣어도 이 볼트의 것으로 읽히게
        t = touched(os.path.join(vault, rel))
        if t and t >= last:
            since = min(since, t)
        else:
            missed += 1
    return since - 1, "", missed


class Changed(Exception):
    """짓는 사이에 누가 색인을 고쳤다."""


def patient(begun):
    """다른 프로그램이 쓰는 동안 기다린다 — 처음 한 번 말하고, 너무 길면 그만둔다."""
    if not begun:
        begun.append(time.time())
        with contextlib.suppress(OSError):   # 창이 닫혀 찍을 데가 없어도 멈추지 않는다
            print("build: 다른 프로그램이 이 색인을 쓰고 있어 끝나기를 기다립니다(길어도 %d분)." % (WAIT // 60), flush=True)
    if time.time() - begun[0] > WAIT:
        raise sqlite3.OperationalError("다른 프로그램이 색인을 계속 쓰고 있음")


def lock(db):
    """이 색인을 아무도 못 쓰게 쥔 연결 — 저장을 안 누른 창이 있으면 기다린다. 쥘 수 없는 것(깨짐)이면 None."""
    conn, begun = sqlite3.connect(db, timeout=1, isolation_level=None), []
    while True:
        try:
            conn.execute("BEGIN IMMEDIATE")
            return conn
        except sqlite3.DatabaseError as e:
            if "locked" not in str(e):
                conn.close()
                return None
        patient(begun)


def watch(db):
    """이 색인을 지켜본다 → (그대로인가를 말하는 함수, 닫는 함수)."""
    was = mark(db)
    if os.path.exists(beside(db, "-shm")):   # 누가 열어 두었다 — 그쪽이 닫으며 파일을 정리해도 내용이 같으면 그대로다
        with contextlib.suppress(sqlite3.Error):
            eye = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(db), uri=True, timeout=1)
            version = eye.execute("PRAGMA data_version").fetchone()
            return lambda: (mark(db)[0] or [0])[0] == (was[0] or [0])[0] and eye.execute("PRAGMA data_version").fetchone() == version, eye.close
    return lambda: mark(db) == was, lambda: None


def copy(old, new, still=None):
    """색인 하나를 통째로 옮겨 적는다(한 거래) — new 를 서버가 열어 읽고 있어도 된다. still = new 가 그대로인지 보는 함수: 아니면 아무것도 안 쓰고 Changed."""
    begun, seen = [], []

    def same():
        try:
            return still()
        except sqlite3.Error:   # 쓰는 중에는 못 읽는 저장 방식 — 기다린 적이 있으면 그사이를 모른다
            return not begun

    def step(code, _left, _all):   # backup 은 잠긴 동안 끝없이 다시 해 본다
        if code in (5, 6):   # SQLITE_BUSY · SQLITE_LOCKED
            patient(begun)
        elif still and not seen:   # 첫 쪽을 적었으니 이제 아무도 못 쓴다 — 기다리는 사이에 저장된 것이 있으면 여기서 되돌린다
            seen.append(1)
            if not same():
                raise Changed
            to_the_end()
    if still and not same():
        raise Changed
    b = sqlite3.connect(new, timeout=1)
    try:
        look(old, lambda a: a.backup(b, pages=1 if still else -1, progress=step), 1)
    finally:
        b.close()


def to_the_end():
    """여기서부터 색인을 바꾼다 — 창을 닫거나 Ctrl-C 를 눌러도 끝까지 간다(몇 초). 색인만 새것이고 벡터는 앞의 것인 채로 남지 않게."""
    for name in ("SIGINT", "SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), signal.SIG_IGN)


def room(work, size):
    """바꾸는 데 들 만큼의 자리가 디스크에 있나 — 바꾸는 도중이 아니라 아무것도 안 바꾼 지금 막히게(모자라면 OSError)."""
    block, path = os.urandom(1 << 20), os.path.join(work, "room")
    with open(path, "wb") as f:
        for _ in range(size // len(block) + 1 if size else 0):
            f.write(block)
        f.flush()
        os.fsync(f.fileno())
    os.unlink(path)


def unseen(vault, engine, python, db=""):
    """지금 지으면 안 되는 볼트인가(db = 이어 지을 색인) → 까닭 · 괜찮으면 "". 읽을 수 있는 노트가 하나도 없거나(드라이브가 끊겨 빈 폴더만 남음 · 이름만 보이는 클라우드 폴더 · 모두 UTF-8 이 아님), 색인에 있는 노트를 못 읽는다(권한).
    그대로 지으면 엔진은 «다 됨»이라 하고 못 읽은 노트의 벡터를 버린다. 색인에 있는데 여기에 없는 노트는 지운 것으로 본다."""
    def opens(path):   # True · False = 없음 · None = 있는데 못 읽음
        try:
            with open(path, "rb") as f:
                f.read(1)
            return True
        except (FileNotFoundError, NotADirectoryError, IsADirectoryError):
            return False
        except (OSError, ValueError):
            return None

    def flat(p):
        return unicodedata.normalize("NFC", p).replace(os.sep, "/")
    shut, notes = [], []
    for top, _dirs, names in os.walk(vault, onerror=lambda e: shut.append(e.filename)):
        notes += [os.path.join(top, name) for name in names if name.endswith(".md")]
    has = [str(n) for n, in (read(db, "SELECT note_path FROM note_graph_state") if db else None) or []]
    ask = ("import json, pathlib, sys; sys.path.insert(0, sys.argv[1]); from vault_filter import is_excluded_path, walk_vault_md; "
           "print(json.dumps([[str(p) for p in walk_vault_md(pathlib.Path(sys.argv[2]))], [n for n in json.load(sys.stdin) if not is_excluded_path(n.split('/'))]]))")
    try:   # 엔진이 안 보는 폴더(뺀 폴더)는 못 읽어도 되고, 거기에만 있는 노트는 없는 것이다
        seen, has = json.loads(subprocess.run([python, "-I", "-B", "-c", ask, engine, vault], input=json.dumps(has), capture_output=True, text=True).stdout)
        notes = seen or [p for p in notes if opens(p) is None]   # 엔진이 못 읽는 노트를 아예 안 세는 판도 있다 — 까닭은 «없음»이 아니라 «못 읽음»이다
    except (OSError, ValueError):
        pass
    kept = {flat(n) for n in has}
    for folder in shut:
        rel = flat(os.path.relpath(folder, vault))
        if rel == "." or any(n.startswith(rel + "/") for n in kept):
            return "볼트의 폴더를 읽을 수 없습니다 — %s" % folder
    for n in has:
        if opens(place(vault, n)) is None:
            return "노트를 읽을 수 없습니다 — %s" % place(vault, n)
    if notes and not any(legible(p) for p in notes):
        return "볼트의 노트를 하나도 읽을 수 없습니다(권한 · 내려받지 않은 파일 · UTF-8 이 아닌 글) — %s" % vault
    return "" if notes else "색인할 노트가 없습니다 — %s" % vault


def parts(db, tail=""):
    """색인 하나를 이루는 파일들의 자리(tail = 옆으로 옮긴 것의 꼬리)."""
    return [db + tail + s for s in SIDE] + [os.path.join(os.path.dirname(db), name + tail) for name in VECTORS]


def spare(db):
    """옆으로 옮길 때 쓸, 비어 있는 꼬리 — 앞서 옮긴 것을 덮지 않는다."""
    n = 1
    while any(os.path.exists(p) for p in parts(db, ".before" if n == 1 else ".before-%d" % n)):
        n += 1
    return ".before" if n == 1 else ".before-%d" % n


def set_aside(db, vault):
    """옆으로 옮겨 둔 색인들의 꼬리 — 이 볼트라고 적힌 것부터, 그다음은 새것부터."""
    files = sorted((p for p in glob.glob(glob.escape(db) + ".before*") if BEFORE.search(p)), key=os.path.getmtime, reverse=True)
    return [p[len(db):] for p in sorted(files, key=lambda p: judge(p, vault)[0] != "same")]


def whole(db):
    return read(db, "PRAGMA quick_check(1)") == [("ok",)]


def flush(db, wait=5):
    """-wal 에 있는 것을 색인 파일에 모두 넣고, 쓰다 끊긴 -journal 이 있으면 되돌린다(파일 하나만 복사해 두는 사람도 온전히 갖게)."""
    with contextlib.suppress(sqlite3.Error):
        conn = sqlite3.connect(db, timeout=wait)
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        finally:
            conn.close()


def shift(db, a, b, held=None):
    """색인 하나를 꼬리 a 에서 꼬리 b 로 옮긴다 — 그동안 아무도 못 쓰게 쥐고(held = 벌써 쥔 연결). 파일은 지우지 않고 이름만 바꾼다: 열어 둔 창이 그 뒤에 저장한 것도 옮긴 색인으로 간다."""
    old, new = parts(db, a), parts(db, b)
    held = held or (lock(old[0]) if os.path.isfile(old[0]) else None)
    try:
        if held and os.path.exists(old[1]):   # 파일을 하나씩 옮기다 꺼져도 잃는 것이 없게
            conn = sqlite3.connect(old[0], timeout=1)
            _busy, all_of_it, done = conn.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
            conn.close()
            if all_of_it != done:   # 누가 옛 읽기를 붙들고 있어 색인 파일에 다 못 넣음 — 옮길 자리에 온전한 사본부터 둔다
                copy(old[0], new[0])
                move(old[1:len(SIDE)], new[1:len(SIDE)])
        move(old, new)
    finally:
        if held:
            held.close()
    if os.path.isfile(new[0]):
        flush(new[0])   # 따라온 빈 곁 파일을 치운다


def aside(db, held=None):
    """앞 색인을 곁 파일까지 옆으로 옮긴다 → 옮긴 자리."""
    tail = spare(db)
    shift(db, "", tail, held)
    return db + tail


def move(old, new):
    for a, b in zip(old, new):
        if os.path.exists(a):
            os.replace(a, b)


def hold(db):
    """이 색인을 짓거나 기록하는 동안 쥐는 잠금 → (잠금 파일, 넘겨줄 칸) · 다른 창이 쥐고 있으면 (None, {})."""
    lock = open(beside(db, ".km-lock"), "w")   # 색인을 링크로 주어도 같은 잠금
    got = seize(lock.fileno())
    if got is None:   # 잠금이 없는 디스크 — 이 컴퓨터 안에서라도 겹치지 않게
        lock.close()
        lock = os.fdopen(lock_elsewhere(db, os.path.basename(real_path(db))), "w")
        got = seize(lock.fileno())
        if got is None:
            lock.close()
            raise NoLock("동시에 고치는 것을 막을 잠금을 걸 수 없어 쓰지 않았습니다: %s" % db)
    if not got:
        lock.close()
        return None, {}
    return lock, {} if os.name == "nt" else {"pass_fds": (lock.fileno(),)}   # 이 대본만 끝나고 엔진이 남아도 잠금은 엔진이 쥔다


def slow(vault, engine):
    """1.6.1 앞의 엔진은 build 시간이 노트 수의 제곱으로 는다(8,000장에 1시간 넘게) — 노트가 많을 때만 알릴 글 · 판을 모르면 ""."""
    root = os.path.normpath(os.path.join(engine, "..", "..", ".."))
    try:
        with open(os.path.join(root, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            said = json.load(f)["version"]
        version = tuple(int(x) for x in said.split("."))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ""
    if len(version) != 3 or version >= (1, 6, 1):
        return ""
    notes = sum(name.endswith(".md") for _, _, names in os.walk(vault) for name in names)
    how = "git -C \"%s\" pull" % root if os.path.exists(os.path.join(root, ".git")) else "ThisCode 를 새로 받으세요"
    return "" if notes < 3000 else "build: 노트가 %d장이고 검색 엔진(ThisCode)은 %s 입니다. 이 판은 노트가 많으면 오래 걸립니다(8,000장에 1시간 넘게). 먼저 엔진을 1.6.1 로 올리면 훨씬 빨리 끝납니다: %s — 올린 뒤에는 새 버전의 설치 프로그램을 한 번 실행해야 그 엔진이 쓰입니다(ThisCode 의 docs/06-graphrag-setup.md «업데이트할 때»)" % (notes, said, how)


def build(db, vault, engine, command):
    """새 자리에 짓고 다 된 뒤에만 바꾼다 — 도중에 멈춰도 앞 색인은 그대로다."""
    folder = os.path.dirname(db)

    def left():
        return " 앞 색인은 그대로 있습니다." if os.path.isfile(db) else ""
    why = unseen(vault, engine, command[0])
    if why:   # 아무것도 만들거나 바꾸기 전에
        print("build: %s.%s" % (why, left()))
        return 1
    os.makedirs(folder, exist_ok=True)
    lock, held = hold(db)
    if not lock:
        print("build: 이 색인을 다른 창에서 짓고 있습니다. 끝난 뒤에 다시 하세요.")
        return 1
    name = os.path.basename(db)
    work = os.path.join(folder, WORK if name == "vault_graph.db" else "%s-%s" % (WORK, name))   # 한 폴더에 색인이 둘이면 잠금도 둘이다 — 서로의 짓던 것을 치우지 않게
    shutil.rmtree(work, True)
    os.makedirs(work)
    begun = []   # 색인을 바꾸기 시작했나
    try:
        return build_in(work, db, vault, engine, command, held, begun)
    except Changed:
        print("build: 짓는 동안 다른 프로그램이 이 색인을 고쳐서, 그것을 덮지 않으려고 바꾸지 않았습니다. 앞 색인은 그대로 있습니다. 자동으로 색인을 갱신하는 것이 있으면 잠시 멈추고 다시 build 하세요.")
        return 1
    except (OSError, sqlite3.Error) as e:   # 디스크가 참 · 권한이 없음
        print("build: 색인을 바꾸는 도중에 막혔습니다 — %s. 일부만 바뀌었을 수 있습니다. 디스크를 확인한 뒤 build 를 한 번 더 하면 맞춰집니다." % e if begun else "build: 짓지 못했습니다 — %s.%s" % (e, left()))
        return 1
    finally:
        shutil.rmtree(work, True)


def build_in(work, db, vault, engine, command, held, begun):
    new = os.path.join(work, os.path.basename(db))
    eyes = {p: watch(p) for p in [db] + [db + t for t in set_aside(db, vault)] if os.path.isfile(p)}   # 견주고 짓는 사이에 서버나 사람이 고친 것을 덮지 않게
    bare = os.path.isfile(db) and read(db, "SELECT 1 FROM note_graph_state LIMIT 1") == [] and not read(db, "SELECT 1 FROM entities LIMIT 1")   # 노트가 없는 색인(짓기 전에 켠 서버가 만든 것)
    here = os.path.isfile(db) and os.path.getsize(db) > 0 and not bare
    why = claim(db, vault, engine, command[0]) if here else "색인이 없음"
    tails = set_aside(db, vault) if why else []   # 앞서 다른 볼트를 짓느라 옮겨 둔 것들
    tail = next((t for t in tails if not claim(db + t, vault, engine, command[0]) and whole(db + t)), "")
    base = db if not why else db + tail if tail else ""   # 이 볼트의 색인 — 거기에 이어 짓고 그 파일에 넣는다
    others = [] if base else ([""] if here else []) + tails
    seed = next((t for t in others if not record(db + t, vault, engine, command[0], look=True)[1] and whole(db + t)), None)   # 다른 볼트라고 적혔지만 노트가 모두 여기에 있는 것(복사한 볼트 · 이름을 바꾼 볼트)
    if here and why:
        print("build: 지금 색인은 이 볼트의 것만 담고 있다고 볼 수 없습니다(%s). 다 지은 뒤 %s 로 옮겨 둡니다. 디스크를 그만큼 더 쓰고, KM 은 지우지 않습니다. 필요 없으면 지워도 되지만 직접 손본 관계도 함께 없어집니다." % (why, db + spare(db)), flush=True)
    if tail:
        print("build: 전에 옮겨 둔 이 볼트의 색인에 이어 짓습니다 — %s" % base, flush=True)
    elif seed is not None:
        print("build: 노트가 모두 이 볼트에 있는 색인이라 그 사본에 이어 짓습니다 — %s" % (db + seed), flush=True)
    elif here and why:
        print("build: 이 볼트는 새 파일에 처음부터 짓습니다. 관계를 직접 손본 적이 있으면 새 색인에는 없고, 옮겨 둔 앞 색인에 그대로 있습니다.", flush=True)
    first = tail if base else seed
    known = [db + first] if first is not None else [db + t for t in ([""] if here else []) + tails if judge(db + t, vault)[0] != "other"]   # 이 볼트의 노트가 들었을 수 있는 색인
    why_not = next(filter(None, (unseen(vault, engine, command[0], p) for p in known)), "")
    if why_not:
        print("build: %s.%s" % (why_not, " 앞 색인은 그대로 있습니다." if here else ""))
        return 1
    if first is not None:   # 사본에 이어 짓는다(손본 관계와 이미 만든 벡터가 산다 · 지운 노트는 엔진 1.6.1부터 관계와 함께 빠지고, 1.6.0까지는 남아 화면에서만 빠진다)
        copy(db + first, new)
        for old, to in list(zip(parts(db, first)[len(SIDE):-2], VECTORS)) + ([] if first else [(os.path.join(os.path.dirname(db), ".cortex.db"), ".cortex.db")]):
            if os.path.exists(old):
                shutil.copy2(old, os.path.join(work, to))
    late = slow(vault, engine)
    if late:
        print(late, flush=True)
    start = time.time()
    code = subprocess.call([new if full(x) == db else x for x in command], **held)
    notes = read(new, "SELECT 1 FROM note_graph_state LIMIT 1")
    if notes is None and not code and not here:   # 지은 것이 여기에 없다 — 다른 자리에 짓는 엔진
        return 0
    if code or not notes:
        print("build: %s%s" % ("짓지 못했습니다." if code else "색인할 노트가 없습니다 — %s" % vault, " 앞 색인은 그대로 있습니다." if here else ""))
        if code and notes and "--skip-embeddings" not in command:
            print("build: 뜻 검색에 쓰는 모델을 받지 못했거나 메모리가 모자라 멈췄으면, /km:tofugraph build --skip-embeddings 로 낱말로 찾는 색인만 지을 수 있습니다.")
        return code or 1
    why_not = next(filter(None, (unseen(vault, engine, command[0], p) for p in known or [""])), "")   # 짓는 동안 드라이브가 끊겼어도 엔진은 «다 됨»이라 한다
    if why_not:
        print("build: %s.%s" % (why_not, " 앞 색인은 그대로 있습니다." if here else ""))
        return 1
    write(new, vault, start, "build")

    def tables(p):
        return {n for n, in read(p, "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'") or []}
    if bare and tables(db) <= tables(new):   # 엔진이 모르는 표가 있으면 덮지 않고 옆에 둔다
        base, tail = db, ""

    def size(*files):
        return sum(os.path.getsize(p) for p in files if os.path.exists(p))
    busy = base != db and size(beside(db, "-wal"))   # 이름만 바꿔 옮기지 못하고 통째로 옮겨 적을 수도 있다
    room(work, (2 * size(new) if base else 0) + (size(db, beside(db, "-wal")) if busy else 0))
    pen = lock(db) if base != db and os.path.isfile(db) else None   # 저장을 안 누른 창이 있으면 아무것도 안 바꾼 지금 기다리고, 옮길 때까지 쥔다
    late = ""
    if base:   # 서버가 열어 둔 그 파일에 그대로 넣는다
        still = eyes[base][0]
        if os.path.exists(beside(base, "-journal")) and still():   # 쓰다 끊긴 것은 넣기 전에 되돌린다 — 넣으면서 되돌리면 남이 고친 것으로 보인다. 지금 쓰는 중인 것이면 안 기다리고 아래로
            begun.append(1)
            flush(base, 0)
            still = watch(base)[0]
        copy(new, base, still)
        begun.append(1)
    for _, close in eyes.values():
        close()
    if base:
        flush(base)
        move(parts(new)[len(SIDE):], parts(db, tail)[len(SIDE):])
    if base != db:
        begun.append(1)
        to_the_end()
        if os.path.isfile(db) and os.path.getsize(db):   # 짓는 사이에 생긴 것도 덮지 않는다
            where = aside(db, pen)
            late = "" if here else "build: 이 자리에 있던 다른 색인을 %s 로 옮겨 두었습니다." % where
        for left in parts(db)[1:]:   # 색인은 없는데 남아 있던 곁 파일 — 새 색인에 붙지 않게
            if os.path.exists(left):
                os.unlink(left)
        if base:
            shift(db, tail, "")
        else:
            move(parts(new), parts(db))
    if late:
        with contextlib.suppress(OSError):
            print(late, flush=True)
    return 0


def claim(db, vault, engine, python):
    """이 볼트의 색인인가(기록이 없으면 견주어 본다) → "" · 아니면 까닭. 읽기만 한다 — 기록은 다 지은 새 색인에 적고, 바꿀 때 함께 들어간다."""
    said = judge(db, vault)[0]
    if said == "other" or replaced(db, vault):   # 노트가 모두 여기에 있어도(복사한 볼트 · 잠깐 안 보이는 볼트의 사본) 그 파일을 가져오지 않는다
        return "다른 볼트의 색인"
    return "" if said == "same" else record(db, vault, engine, python, look=True)[1]


def record(db, vault, engine, python="", look=False):
    """기록만 쓴다(look = 견주기만) → (끝 번호, 까닭, 색인에 없는 옛 노트의 수)."""
    if python:   # build 가 견주기만 할 때 — 엔진의 부품은 엔진의 파이썬에만 있다
        p = subprocess.run([python, "-I", "-B", os.path.abspath(__file__), "record", "--look", "--db", db, "--vault", vault, "--engine", engine], capture_output=True, text=True)
        out = p.stdout.strip().rsplit("\n", 1)[-1]
        return p.returncode, "" if p.returncode == 0 else out[len("record: "):].split(" — ")[0] if out.startswith("record: ") else "이 볼트의 것인지 확인하지 못함", 0
    if not os.path.isfile(db):
        return 1, "색인 파일이 없음", 0
    if not look and judge(db, vault)[0] == "other" and os.path.isdir(read(db, "SELECT vault FROM km_index_record")[0][0] or ""):
        return 1, "다른 볼트의 색인", 0   # 그 볼트가 그대로 있으면 노트가 모두 여기에도 있어도(복사한 볼트) 그 볼트의 것이다
    try:
        since, why, missed = check(db, vault, engine)
    except Exception as e:   # 엔진이 다른 판이거나 색인이 깨짐
        since, why, missed = 0, "이 볼트의 것인지 확인하지 못함(%s)" % type(e).__name__, 0
    if why:
        return 1, why, 0
    if not look:
        write(db, vault, since, "record")
    return 0, "", missed


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="그래프 색인이 어느 볼트의 것인지 적고 읽기")
    ap.add_argument("cmd", choices=("build", "record"))
    ap.add_argument("--db", required=True)
    ap.add_argument("--vault", required=True)
    ap.add_argument("--engine", default="")
    ap.add_argument("--quiet", action="store_true", help="이미 적혀 있으면 말이 없다")
    ap.add_argument("--look", action="store_true", help="견주기만 하고 적지 않는다(build 가 부름 · 잠금은 build 가 쥐고 있다)")
    argv = sys.argv[1:] if argv is None else argv
    cut = argv.index("--") if "--" in argv else len(argv)
    a = ap.parse_args(argv[:cut])
    db, vault = full(a.db), full(a.vault)
    if not os.path.isdir(vault):
        print("%s: 이 볼트의 폴더가 없습니다 — %s" % (a.cmd, vault))
        return 1
    if lost(db):   # 폴더를 만들거나 잠금 파일을 두기 전에
        print("%s: 색인을 둘 폴더를 열 수 없습니다 — %s" % (a.cmd, db))
        return 1
    try:
        if a.cmd == "build":
            return build(db, vault, a.engine, argv[cut + 1:])
        lock = True if a.look or not os.path.isfile(db) else hold(db)[0]   # 견주는 사이에 다른 창의 build 가 색인을 바꾸지 않게
    except NoLock as e:
        print("%s: %s" % (a.cmd, e))
        return 1
    if not lock:
        print("record: 이 색인을 다른 창에서 짓고 있습니다. 끝난 뒤에 다시 하세요")
        return 1
    if not a.look and judge(db, vault)[0] == "same":
        a.quiet or print("record: 이 색인에는 이 볼트의 것이라고 이미 적혀 있습니다")
        return 0
    code, why, missed = record(db, vault, a.engine, look=a.look)
    print("record: %s 적지 않았습니다. /km:tofugraph build 를 하세요(앞 색인은 지우지 않고 옆에 남깁니다)" % (why + " —") if why else "record: 이 색인이 이 볼트의 것임을 확인하고 적었습니다")
    if missed:
        print("record: 다만 색인에 빠진 노트가 %d개 있습니다. 서버에서는 안 나오니 /km:tofugraph build 를 한 번 하세요" % missed)
    return code


if __name__ == "__main__":
    sys.exit(main())
