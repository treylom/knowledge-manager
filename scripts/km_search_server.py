#!/usr/bin/env python3
"""km_search_server.py — 그래프 검색 서버에 묻기 앞뒤로 보는 한 곳 (표준 라이브러리만 · 모델 호출 없음).

  km_search_server.py ask --vault 노트폴더
      묻기 전. 한 줄 «on|off|unknown 보이기(0|1) 주소 까닭» — off = 사용자가 꺼 둠 · unknown = 설정을 읽지 못했거나 어느 볼트인지 모름. on 일 때만, 그 주소에만 묻는다.
  km_search_server.py address --vault 노트폴더
      물을 주소 한 줄(끝 번호 0). 묻지 않을 때는 까닭 한 줄을 표준오류로(끝 번호 1).
  km_search_server.py whose --vault 노트폴더 --endpoint 주소 [--show-other 1] < 서버의 답(JSON)
      물은 뒤. 첫 줄 «VAULT_MODE=same|other why=…», 숨겼으면 «KM_SERVER_NOTE=…» 한 줄 더, 마지막 줄 = 쓸 답(JSON).
      --plain 이면 표준출력에는 답만(알릴 줄은 표준오류로). --known same = 이 검색에서 이미 same 으로 본 서버 — 다시 보지 않고 줄만 새로 짓는다.

규칙 셋
  1. 설정은 «찾는 볼트»의 것만 본다(km_where.for_vault) — 어느 폴더에서 쳐도 같다. 그 볼트의 파일 가운데 하나라도 끔이면 끔, 없고 켬이 적혔으면 켬,
     그 볼트의 파일이 말이 없을 때만 모든 폴더용 파일을 따른다(거기서도 끔이 이긴다). 못 읽는 파일이 있으면 묻지 않는다(설정 파일이 어디 있는지 적은 목록도).
     그 볼트의 폴더가 없으면(경로가 잘렸거나 드라이브가 끊김) 꺼 두었는지도 알 수 없고 결과도 어차피 숨기므로 묻지 않는다. 경로를 아예 받지 못했을 때는 다른 볼트의 결과 보이기를 켠 때만 묻는다.
  2. 이 볼트의 색인인가는 색인에 적힌 기록으로만 정한다(km_index_record.judge). 어느 색인인가 = 그 번호에서 듣고 있는 프로세스가 열어 둔 색인 파일
     (맥 lsof · 리눅스와 WSL /proc). 서버가 하는 말(/ready)은 근거가 아니다 — ssh 로 넘겨 온 다른 컴퓨터의 서버도 이 컴퓨터에 있는 경로를 말할 수 있다.
     모르면 다른 것과 같이 숨긴다. 이 컴퓨터의 프로세스가 아닌 서버는 사용자가 이 볼트의 설정 search.sameVaultServer 에 그 주소를 적었을 때만 same.
  3. 화면에 나가는 글자는 이 볼트의 파일에서 확인된 것만 — 서버의 줄을 거르지 않고 새로 짓는다: 이 볼트에 있는 파일의 경로, 그 파일 안에 있는 이름
     (없으면 그 파일의 이름), 숫자. 설명 글과 그 밖의 칸은 버린다.
"""
import argparse
import ipaddress
import json
import math
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import unicodedata
import urllib.parse

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import km_index_record  # noqa: E402
import km_where  # noqa: E402
from km_config import USUAL, at, read_config, same_address  # noqa: E402

LINUX = os.path.isdir("/proc/self/fd")
HIDDEN = "연결된 검색 서버의 결과를 숨겼습니다(%s). "
SHOW = "다른 볼트의 결과라도 보려면 이 볼트의 km-config.json 의 \"search\" 안에 \"showOtherVaultIndex\": true 를 적으세요."
NOTES = {
    "other": HIDDEN + "이 볼트에서 /km:tofugraph build 와 /km:tofugraph serve 를 차례로 하면 이 볼트의 결과가 나옵니다. " + SHOW,
    "unknown": HIDDEN + km_index_record.AGAIN + ".",
    "stale": HIDDEN + "검색 서버를 껐다가 다시 켜면 지금 색인으로 나옵니다(KM 으로 켠 서버면 /km:tofugraph serve).",
    "lost": HIDDEN + "/km:setup 으로 노트 폴더를 정하면 나옵니다.",
    "far": HIDDEN + "다른 컴퓨터 · 도커 · 다른 계정에서 도는 서버이거나 Claude Code 를 모래상자(sandbox) 안에서 쓰고 있으면, 그 서버가 이 볼트를 색인한 것이 맞을 때 이 볼트의 노트 폴더가 적힌 km-config.json 의 \"search\" 안에 "
                    "\"sameVaultServer\": \"%s\" 를 적으세요. 그때는 이 길뿐입니다.",
}
if not km_index_record.OPS:
    NOTES.update(
        other=HIDDEN + "볼트 안의 검색은 그대로 됩니다. " + SHOW,
        unknown=HIDDEN + "이 설치에는 어느 볼트의 색인인지 확인하는 명령(/km:tofugraph)이 없습니다. 그 서버가 이 볼트를 색인한 것이 맞을 때만 이 볼트의 노트 폴더가 적힌 km-config.json 의 \"search\" 안에 "
                         "\"sameVaultServer\": \"%s\" 를 적으세요. 모르면 적지 마세요. 볼트 안의 검색은 그대로 됩니다.",
        stale=HIDDEN + "검색 서버를 껐다가 다시 켜면 지금 색인으로 나옵니다.")


# ---------- 묻기 전 ----------

def settings(vault="", more=()):
    """→ ([(파일, 설정)] 이 볼트의 것, [(파일, 설정)] 모든 폴더용). 읽지 못한 파일의 설정은 None."""
    def load(p):
        try:
            cfg = read_config(p)
            return p, cfg if isinstance(at(cfg, "search"), (dict, type(None))) else None      # "search": false 처럼 묶음이 아니면 무엇을 적은 것인지 모른다
        except (OSError, ValueError, RecursionError):
            return p, None
    return tuple([load(p) for p in group] for group in km_where.for_vault(vault, more=more))


def switch(rows):
    """그 파일들이 말하는 켬 · 끔 → (on|off|unknown|"", 까닭). 켬도 끔도 아닌 값은 끔이다."""
    said = [(p, None if c is None else at(c, "search", "graphrag")) for p, c in rows]
    for p, v in said:
        if v is not None and v is not True and v != "true":
            return "off", "search.graphrag: false — %s" % km_where.flat(p)
    for p, c in rows:
        if c is None:
            try:
                read_config(p)
            except km_where.CutOff as e:
                return "unknown", str(e)
            except (OSError, ValueError, RecursionError):
                pass
            return "unknown", "설정 파일을 읽지 못함: %s — 고친 뒤 다시 하세요" % km_where.flat(p)
    return ("on" if any(v is not None for _, v in said) else ""), ""


def choices(vault="", more=()):
    """→ {"ask": on|off|unknown, "show": bool, "address": 물을 주소, "trusted": 주소 또는 "", "why": 까닭}."""
    vault = km_where.full(vault) if vault.strip() else ""
    mine, every = settings(vault, more)
    blind = km_where.unread()
    ask, why = switch(mine)
    if not ask:
        ask, why = switch(every)

    def first(rows, *keys):
        return next((v for v in (at(c, *keys) for _, c in rows if c) if v is not None), None)

    def clean(v):
        v = v.strip() if isinstance(v, str) and len(v.split()) == 1 else ""
        return "http://" + v if re.match(r"[\w.-]+:\d+(/|$)", v) else v
    show = first(mine + every, "search", "showOtherVaultIndex") is True
    if ask in ("", "on") and vault and not os.path.isdir(vault):
        ask, why = "unknown", "볼트 폴더를 찾지 못함: %s — 경로가 중간에서 잘리지 않았는지(띄어쓰기) 보고, 맞으면 그 드라이브가 연결됐는지 보세요" % km_where.flat(vault)
    elif ask in ("", "on") and blind:
        ask, why = "unknown", "설정 파일들의 자리를 적은 목록을 읽지 못함: %s — 읽을 수 있게 고친 뒤 다시 하세요" % km_where.flat(blind)
    elif ask in ("", "on") and not vault and not show:
        ask, why = "unknown", "어느 볼트인지 모름 — /km:setup 으로 노트 폴더를 정하면 됩니다"
    return {"ask": ask or "on", "why": why, "show": show,
            "address": clean(first(mine + every, "linking", "semantic_adapter", "endpoint")) or os.environ.get("GRAPHRAG_API_URL") or USUAL,
            "trusted": clean(first(mine, "search", "sameVaultServer"))}


# ---------- 물은 뒤: 어느 색인인가 ----------

def here(endpoint):
    """그 주소가 이 컴퓨터의 것이면 (IP 들, 번호) · 아니면 ((), 0). 이 컴퓨터의 주소에만 소켓을 붙일 수 있다(보내는 것 없음)."""
    try:
        u = urllib.parse.urlsplit(endpoint)
        host, port = (u.hostname or "").lower(), u.port or (443 if u.scheme == "https" else 80)
        if host == "localhost":
            return ("127.0.0.1", "::1"), port
        host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(host, host)
        if not ipaddress.ip_address(host).is_loopback:
            with socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.bind((host, 0))
        return (host,), port
    except (OSError, ValueError):
        return (), 0


def lsof(*args):
    try:
        return subprocess.run([shutil.which("lsof") or "/usr/sbin/lsof", "-nP", *args], capture_output=True, text=True, errors="replace", timeout=10,
                              env=dict(os.environ, LC_ALL="en_US.UTF-8")).stdout.splitlines()
    except (OSError, subprocess.SubprocessError):
        return []


def fds(pid):
    try:
        return ["/proc/%s/fd/%s" % (pid, fd) for fd in os.listdir("/proc/%s/fd" % pid)]
    except OSError:
        return []


def link(fd):
    try:
        return os.readlink(fd)
    except OSError:
        return ""


def listeners(ips, port):
    """그 번호에서 듣고 있는 프로세스들 · 하나라도 알 수 없으면 비어 있음. 그 주소에서 듣는 것이 모든 주소에서 듣는 것보다 먼저다."""
    exact, every = set(), set()
    if not LINUX:
        names, pid = {("n[%s]:%d" if ":" in ip else "n%s:%d") % (ip, port) for ip in ips}, ""
        for line in lsof("-iTCP:%d" % port, "-sTCP:LISTEN", "-Fpn"):
            if line[:1] == "p":
                pid = line[1:]
            elif line in names:
                exact.add(pid)
            elif line == "n*:%d" % port:
                every.add(pid)
        return exact or every
    names = set()
    for ip in ips:
        raw = ipaddress.ip_address(ip).packed
        name = "".join("%08X" % w for w in struct.unpack("=%dI" % (len(raw) // 4), raw))
        names |= {name, "%016X%08X" % (0, struct.unpack("=I", b"\0\0\xff\xff")[0]) + name}
    for table in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(table) as f:
                rows = [line.split() for line in f][1:]
        except OSError:
            continue
        for r in rows:
            address, _, number = r[1].partition(":")
            if r[3] == "0A" and int(number, 16) == port:
                if address in names:
                    exact.add("socket:[%s]" % r[9])
                elif not address.strip("0"):
                    every.add("socket:[%s]" % r[9])
    wanted, seen, pids = exact or every, set(), set()
    for pid in filter(str.isdigit, os.listdir("/proc") if wanted else ()):
        got = wanted.intersection(map(link, fds(pid)))
        if got:
            seen |= got
            pids.add(pid)
    return pids if seen == wanted else set()


def opened(pid):
    """그 프로세스가 열어 둔 파일들 → (경로, 그 자리에 지금 있는 파일이 그 파일인가)."""
    if LINUX:
        for fd in fds(pid):
            path = link(fd)
            if path.startswith("/"):
                gone = " (deleted)"
                yield (path[:-len(gone)], False) if path.endswith(gone) else (path, km_where.same_folder(fd, path))
        return
    inode = ""
    for line in lsof("-a", "-p", pid, "-d", "0-999999", "-Ffin"):
        if line[:1] == "f":
            inode = ""
        elif line[:1] == "i":
            inode = line[1:]
        elif line[:2] == "n/":
            try:
                yield line[1:], str(os.stat(line[1:]).st_ino) == inode
            except OSError:
                yield line[1:], False


def indexes(endpoint):
    """그 주소에서 듣고 있는 프로세스가 열어 둔 색인 파일들 · 알 수 없으면 비어 있음 · 연 뒤에 지워지거나 다른 파일로 바뀌었으면 None."""
    found = set()
    for pid in listeners(*here(endpoint)):
        files = list(opened(pid))
        got = {p for p, there in files if there and not p.endswith(("-wal", "-shm")) and os.path.isfile(p) and is_index(p)}
        if not got:
            return None if any(not there and (p.endswith((".db", ".sqlite")) or km_index_record.BEFORE.search(p)) for p, there in files) else set()
        found |= got
    return found


def is_index(path):
    try:
        with open(path, "rb") as f:
            if f.read(16) != b"SQLite format 3\0":
                return False
    except OSError:
        return False
    return bool(km_index_record.read(path, "SELECT 1 FROM sqlite_master WHERE name = 'note_graph_state'"))


def whose(vault, endpoint, trusted=""):
    """→ (same|other|unknown|stale|lost|far, 까닭) — same 이 아니면 모두 숨긴다. far = 이 컴퓨터의 프로세스로 확인하지 못함."""
    if not vault or not os.path.isdir(vault):
        return "lost", "이 볼트의 폴더를 모름"
    if trusted and same_address(trusted, endpoint):
        return "same", "설정(search.sameVaultServer)"
    dbs = indexes(endpoint)
    if dbs is None:
        return "stale", "서버가 이제 없는 색인 파일을 들고 있음"
    if not dbs:
        return "far", "그 주소의 서버가 연 색인을 이 컴퓨터에서 찾지 못함"
    got = [km_index_record.judge(db, vault) for db in sorted(dbs)]
    bad = next((g for g in got if g[0] != "same"), None)
    if bad and any(km_index_record.BEFORE.search(db) for db in dbs):
        return "stale", "서버가 다시 짓기 전의 색인을 들고 있음"
    return bad or got[0]


# ---------- 물은 뒤: 화면에 나갈 줄 ----------

def inside(vault, rel):
    """볼트 안에 정말 있는 파일의 전체 경로 · 아니면 ""."""
    if not isinstance(rel, str) or not rel.strip() or "\0" in rel or os.path.isabs(rel) or ".." in rel.replace("\\", "/").split("/"):
        return ""
    root = os.path.realpath(vault)
    try:
        full = os.path.realpath(km_index_record.place(root, rel))
        return full if os.path.commonpath([root, full]) == root and os.path.isfile(full) else ""
    except (OSError, ValueError):
        return ""


def known_name(vault, rel, name):
    """그 노트에서 확인되는 이름이면 그대로, 아니면 그 파일의 이름 — 확인 = 파일 이름이거나 지금 그 파일 안에 글자 그대로 있음."""
    def fold(s):
        return unicodedata.normalize("NFC", s).casefold().strip()
    stem = os.path.splitext(os.path.basename(rel))[0]
    if isinstance(name, str) and fold(name) and km_where.flat(name) == name:
        if fold(name) == fold(stem):
            return name
        try:
            with open(inside(vault, rel), encoding="utf-8", errors="replace") as f:
                if fold(name) in fold(f.read(1 << 20)):
                    return name
        except OSError:
            pass
    return stem


def ours(vault, rows):
    """서버의 줄 → 이 볼트의 파일에서 확인된 것만으로 새로 지은 줄."""
    out = []
    for r in rows:
        rel = r.get("source_note") if isinstance(r, dict) else None
        if inside(vault, rel):
            new = {"entity": known_name(vault, rel, r.get("entity")), "source_note": rel}
            new.update((k, r[k]) for k in ("score", "rerank_score") if type(r.get(k)) in (int, float) and math.isfinite(r[k]))
            if (new["entity"], rel) not in [(x["entity"], x["source_note"]) for x in out]:
                out.append(new)
    return out


def sort_out(data, vault, endpoint, show=False, trusted="", known=""):
    """서버의 답 하나 → (쓸 답, same|other, 까닭, 알릴 글)."""
    rows = data.get("results") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return {"results": [], "total": 0}, "other", "답의 꼴이 다름", ""
    mode, why = ("same", "앞에서 확인함") if known == "same" else whose(vault, endpoint, trusted)
    if mode == "same":
        kept = ours(vault, rows)
        return {"results": kept, "total": len(kept)}, "same", why, ""
    if show:
        return data, "other", why, ""
    note = NOTES[mode] % ((why, endpoint)[:NOTES[mode].count("%s")]) if rows else ""   # 모름과 다름은 밖에서 볼 때 같다(other) — 알리는 글만 다르다
    return {"results": [], "total": 0}, "other", why, note


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="그래프 검색 서버에 묻기 앞뒤로 보는 한 곳")
    ap.add_argument("cmd", choices=("ask", "address", "whose"))
    ap.add_argument("--vault", default="")
    ap.add_argument("--endpoint", default="")
    ap.add_argument("--show-other", default="")
    ap.add_argument("--known", default="")
    ap.add_argument("--plain", action="store_true")
    a = ap.parse_args(argv)
    vault = km_where.full(a.vault) if a.vault.strip() else ""
    got = choices(vault)
    if a.cmd == "ask":
        print(got["ask"], int(got["show"]), got["address"], got["why"])
        return 0
    if a.cmd == "address":
        if got["ask"] != "on":
            print("검색 서버에 묻지 않음 — %s" % got["why"], file=sys.stderr)
            return 1
        print(got["address"])
        return 0
    raw = sys.stdin.read()
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        data = None
    data, mode, why, note = sort_out(data, vault, a.endpoint or got["address"], a.show_other == "1", got["trusted"], a.known)
    if not a.plain:
        print("VAULT_MODE=%s why=%s" % (mode, why))
    if note:
        print("KM_SERVER_NOTE=" + note, file=sys.stderr if a.plain else sys.stdout)
    print(json.dumps(data, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
