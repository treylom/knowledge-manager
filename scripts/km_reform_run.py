#!/usr/bin/env python3
"""km_reform_run.py — /km:reform apply 한 번의 기록 · 링크 고치기 · 되돌리기(commands/reform.md 의 ① · ② · ⑥).

원칙: 되돌리는 것은 이 정리가 바꿨다고 기록에 있는 노트뿐이고, 정리가 남긴 그 상태에서 한 글자도 안 달라졌을 때만이다. 본 것과 바꾸는 것은 한 동작이다(km_swap).
사용자가 정리 뒤에 고치거나 새로 쓴 것, 정리 도중에 다른 창에서 고친 것, git 이 관리하는 다른 파일(.obsidian 의 것 따위)은 건드리지 않고 이름만 말한다.

  ready --vault V [--yes]           정리한 노트를 되돌릴 수 있는 디스크인가. 아니면 그렇다고 말하고 3 (--yes = 사용자가 그래도 하겠다고 함)
  begin --vault V --ts T            태그 km-reform-pre-T 를 만든 뒤 기록을 연다. 못 열면 정리를 시작하지 않는다
  relink --vault V --ts T [--dry-run] [--all]   옮긴 노트 하나로만 읽히던 링크(코드 밖)와 캔버스의 파일 카드를 새 자리로 고친다. 나머지는 그대로 두고 자리와 까닭을 말한다(3)
  changed --vault V --ts T [--all]  정리가 바꾼 자리와 정리가 바꾸지 않은 변경의 이름. 커밋은 사용자가 한다 — 이 대본의 어느 명령도 스테이지와 커밋을 건드리지 않는다
  show --vault V --ts T             되돌릴 노트 · 그대로 둘 노트 · 정리가 바꾼 것인지 모르는 변경, 그리고 지문. 노트는 안 바꾼다
  undo --vault V --ts T --yes 지문   그 지문으로 보여 준 것만 되돌린다. 도중에 꺼졌으면 같은 줄을 다시 치면 이어진다

기록 = <볼트>/.km-kept/reform/<때>.jsonl. 바꾸기 앞에 한 줄(하려는 것) · 뒤에 한 줄(된 것)을 km_swap 이 적는다. 정리의 번호를 넘긴 것만 적힌다.
exit 0 = 됨 · 1 = 못 함(까닭을 말한다) · 3 = 일부는 그대로 둠. 표준 라이브러리만 · 모델과 망 없음.
"""
import argparse
import bisect
import collections
import contextlib
import json
import os
import pathlib
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse

sys.dont_write_bytecode = True
if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import km_reform_notes  # noqa: E402
import km_swap as sw  # noqa: E402 — 사용자의 파일을 바꾸는 한 곳

SHOW = 20
SIDE = (".git", ".obsidian", ".trash", ".team-os", sw.KEEP)


class Stop(Exception):
    pass


def git(vault, *args):
    try:
        r = subprocess.run(["git", "-C", vault, "-c", "core.quotepath=off", *args], capture_output=True, env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))      # 보기만 하는 명령이 index 를 다시 쓰지 않게
    except OSError as e:
        raise Stop("git 을 부르지 못함: %s" % e)
    if r.returncode:
        raise Stop(r.stderr.decode("utf-8", "replace").strip().split("\n")[0][:200] or "git %s 가 실패함" % args[0])
    return r.stdout


def words(raw):
    return [os.fsdecode(x) for x in raw.split(b"\0") if x]


def key(path, case=True):
    """맥과 윈도우에서 같은 파일로 보는 이름은 같은 글자로"""
    path = unicodedata.normalize("NFC", path)
    return path.casefold() if case else path


# ── 기록 ───────────────────────────────────────────────────────────
def room(vault):
    folder = os.path.join(sw._top(vault), "reform")
    if os.path.islink(folder):
        raise Stop("기록을 둘 폴더가 링크라 쓰지 않습니다: %s" % folder)
    os.makedirs(folder, mode=0o700, exist_ok=True)


def ready(vault, yes):
    """덮지 않고 한 번에 옮기는 기능이 없으면 옮긴 노트를 제자리로 못 돌린다(WSL 에서 쓰는 윈도우 폴더 따위) — 정리하기 앞에 말한다."""
    room(vault)
    if yes or can(vault)[1]:
        return 0
    print("이 폴더에서는 KM 이 되돌리지 못합니다(글은 정리 전 태그에 남습니다). 노트는 아직 바꾸지 않았습니다. 그래도 정리할지 사용자에게 물어보세요.")
    return 3


def begin(vault, ts):
    tag = "km-reform-pre-" + ts
    commit = git(vault, "rev-parse", "-q", "--verify", "refs/tags/%s^{commit}" % tag).decode().strip()
    room(vault)
    path = sw.log_of(vault, ts)
    sw._write(path, (json.dumps({"begin": ts, "commit": commit}) + "\n").encode())
    print("기록: %s" % path)
    late(vault)
    return 0


def late(vault):
    """앞서 남긴 파일에 그 뒤에 저장된 글이 있으면 그 자리를 한 번 말한다."""
    for text, path in sw.changed(vault):
        print(text)
        sw.told(path)


def rows_of(vault, ts):
    """기록의 줄들 · 기록이 없으면 None. 깨진 줄은 건너뛰되 하나 있을 때마다 {"torn": 줄} 을 남긴다 — 쓰다 꺼진 줄이면 바꾸기 앞이라 괜찮지만, 상한 것이면 빠진 노트가 있을 수 있다."""
    raw = sw.read(sw.log_of(vault, ts))
    if raw is None:
        return None
    out = []
    for line in raw.decode("utf-8", "surrogatepass").split("\n"):
        try:
            row = json.loads(line)
        except ValueError:
            row = {"torn": line} if line.strip() else None
        if isinstance(row, dict):
            out.append(row)
    return out


def torn(rows):
    n = sum("torn" in r for r in rows)
    if n:
        print("이 정리의 기록에 읽지 못한 줄이 %d개 있습니다. 빠진 노트가 있을 수 있으니 git 의 변경도 함께 보세요." % n)


class Note:
    """정리가 바꾼 노트 하나: 정리 앞의 자리와 글(지문) → 지금 있어야 할 자리와 글(지문)."""

    def __init__(self, home, first, at, last):
        self.home, self.first, self.at, self.last = home, first, at, last      # home None = 정리가 새로 만듦
        self.mixed, self.kept, self.made, self.open = "", [], [], None


def replay(vault, rows):
    """기록 → [Note]. 앞줄만 있고 뒷줄이 없는 것(바꾸다 꺼짐)은 그 뒤의 기록이나 디스크를 보고 됐는지 안다. 알 수 없으면 손대지 않는다."""
    ends = {r["of"]: r for r in rows if "of" in r}
    notes, at = [], {}

    def step(note, r):
        if r["do"] == "move":
            if at.get(note.at) is note:
                del at[note.at]
            if r["to"] in at:
                at[r["to"]].mixed = "정리하는 동안 그 자리에 다른 노트가 옴"
            note.at = r["to"]
            at[note.at] = note
            note.made += r.get("made") or []
        else:
            note.last = r["after"]

    def settle(note, r=None):
        """바꾸다 꺼진 것이 됐나. r = 그 뒤에 이 노트에 한 다음 일(없으면 디스크를 본다)."""
        p, note.open = note.open, None
        if p["do"] == "edit":
            now = r["before"] if r else digest_at(vault, note.at)
            if now == p["after"]:
                step(note, p)
            elif now != p["before"]:
                note.mixed = "바꾸다 꺼진 뒤에 달라짐"
        else:
            here, there = (r["path"] == p["path"], r["path"] == p["to"]) if r else (digest_at(vault, p[k]) == p["before"] for k in ("path", "to"))
            if there and not here:
                step(note, p)
            elif here == there:
                note.mixed = "옮기다 꺼져 두 자리에 있거나 어디에도 없음"

    for r in rows:
        if "do" not in r:
            continue
        end = ends.get(r["id"])
        if end and not end["ok"]:
            continue
        if r["do"] == "new":
            if end or digest_at(vault, r["path"]) == r["after"]:
                if r["path"] in at:
                    at[r["path"]].mixed = "정리하는 동안 그 자리에 다른 노트가 옴"
                note = Note(None, "", r["path"], r["after"])
                note.made += r.get("made") or []
                notes.append(note)
                at[r["path"]] = note
            continue
        note = at.get(r["path"]) or next((n for n in notes if n.open and n.open.get("to") == r["path"]), None)
        if note is None:
            note = Note(r["path"], r["before"], r["path"], r["before"])
            notes.append(note)
            at[r["path"]] = note
        if note.open:
            settle(note, r)
        if note.last != r["before"]:
            note.mixed = note.mixed or "정리하는 동안 다른 곳에서도 고침"
        if end:
            step(note, r)
            if end.get("kept"):
                note.kept.append(end["kept"])
        else:
            note.open = r
    for note in notes:
        if note.open:
            settle(note)
    return notes


# ── 지금 볼트 ──────────────────────────────────────────────────────
def full(vault, rel):
    return os.path.join(vault, *rel.split("/"))


def text_at(vault, rel):
    """그 자리에 있는 보통 파일의 글 · 없거나 링크나 폴더면 None"""
    path = full(vault, rel)
    if os.path.islink(path) or not os.path.isfile(path):
        return None
    return sw.read(path)


def digest_at(vault, rel):
    data = text_at(vault, rel)
    return "" if data is None else sw.digest(data)


def can(vault):
    """이 디스크가 한 번에 하는 것 → (두 파일을 서로 바꾸기, 덮지 않고 옮기기). 남기는 폴더 안에 만든 빈 파일로 해 본다."""
    room = tempfile.mkdtemp(prefix="try-", dir=os.path.join(sw._top(vault), "reform"))
    a, b, c = (os.path.join(room, n) for n in "abc")
    try:
        sw._write(a, b"a")
        sw._write(b, b"b")
        return sw.exchange(a, b) is True, slide(a, c) is True
    finally:
        shutil.rmtree(room, True)


def slide(src, dst):
    """덮지 않고 한 번에 옮긴다 → True · False(그 자리에 있음) · None(그런 기능이 없음 — 하드 링크로 두 번에 나눠 옮기지 않는다)."""
    if os.name == "nt":
        return sw.shift(src, dst)
    return sw._call(src, dst, 4, 1)


def first_text(vault, tag, item):
    """정리 앞의 글 — 남긴 앞 파일이나 태그에서, 지문이 맞는 것만"""
    for rel in item["kept"]:
        data = text_at(vault, rel)
        if data is not None and sw.digest(data) == item["first"]:
            return data
    try:
        data = git(vault, "cat-file", "--filters", "%s:./%s" % (tag, item["home"]))      # 줄 끝 바꾸기 같은 설정까지 거친, 디스크에 있던 글
    except Stop:
        return None
    return data if sw.digest(data) == item["first"] else None


def spelled(vault, rel):
    """폴더에 적힌 이름이 대소문자까지 이 글자인가"""
    path = full(vault, rel)
    try:
        return key(os.path.basename(path), False) in {key(n, False) for n in os.listdir(os.path.dirname(path))}
    except OSError:
        return False


def plan(vault, tag, notes):
    """→ ([되돌릴 것], [(노트, 까닭)] 그대로 둘 것, 이미 되돌린 수). 아무것도 안 바꾼다."""
    swaps, moves = can(vault)
    todo, left, back = [], [], 0
    for n in notes:
        now, home = digest_at(vault, n.at), n.home and digest_at(vault, n.home)
        same = n.home == n.at or n.home and sw.same_name(full(vault, n.home), full(vault, n.at))
        if n.home and n.home == n.at and n.first == n.last and not n.mixed:
            continue                                     # 고쳤다가 제 글로 돌아온 것
        it = {"home": n.home, "at": n.at, "first": n.first, "last": n.last, "now": now, "kept": n.kept, "made": n.made, "ino": 0}
        why = ""
        if n.mixed:
            why = n.mixed
        elif n.home is None and not now or n.home and home == n.first and (n.home == n.at or now not in (n.first, n.last) or same and spelled(vault, n.home)):
            back += 1
            continue
        elif n.home and not now and home == n.last:      # 되돌리다 꺼짐 — 자리는 돌아왔고 글이 남았다
            it.update(at=n.home, now=home)
        elif not now:
            why = "정리한 자리에 없음(그 뒤에 옮기거나 지움)" if not os.path.lexists(full(vault, n.at)) else "링크나 폴더로 바뀜"
        elif now not in (n.last, n.home and n.first):
            why = "정리한 뒤에 고친 글"
        if not why and n.home:
            path = full(vault, it["at"])
            if it["at"] != n.home and not moves and not same:
                why = "이 디스크에서는 안전하게 옮길 수 없음"
            elif it["now"] != n.first and (not swaps or os.stat(path).st_nlink > 1):
                why = "이 디스크에서는 안전하게 바꿀 수 없음" if not swaps else "다른 이름과 이어진 파일(하드 링크)"
            elif it["now"] != n.first and first_text(vault, tag, it) is None:
                why = "정리 앞의 글을 찾지 못함"
        if why:
            left.append((n, why))
            continue
        it["ino"] = os.stat(full(vault, it["at"])).st_ino
        it["twin"] = bool(same and n.home != it["at"])
        todo.append(it)
    while True:          # 옛 자리가 비어 있거나, 그 자리의 것도 함께 비켜날 때만. 서로 물린 것(가 → 나 → 가)은 한 번에 못 옮긴다
        free, rest = {i["at"] for i in todo}, []
        for it in todo:
            if it["home"] and it["home"] != it["at"] and not it["twin"] and os.path.lexists(full(vault, it["home"])) and (it["home"] not in free or loops(it, todo)):
                left.append((it, "옛 자리에 다른 노트가 있음" if it["home"] not in free else "다른 노트와 자리가 서로 엇갈림"))
            else:
                rest.append(it)
        if len(rest) == len(todo):
            return todo, left, back
        todo = rest


def loops(it, todo):
    by, seen, x = {i["at"]: i for i in todo}, set(), it
    while x and x["home"] and x["home"] != x["at"]:
        if x["at"] in seen:
            return True
        seen.add(x["at"])
        x = by.get(x["home"])
    return False


def unknown(vault, tag, notes):
    """태그와 지금이 다른데(git 이 아직 모르는 새 파일도) 기록에 없는 것 — 정리가 바꾼 것인지 알 수 없다"""
    ours = {key(p) for n in notes for p in (n.home, n.at) if p and (n.mixed or n.home != n.at or n.first != n.last)}
    out = []
    for p in {*words(git(vault, "diff", "--name-only", "--no-renames", "--no-ext-diff", "--relative", "-z", tag, "--", ".")), *words(git(vault, "ls-files", "--others", "--exclude-standard", "-z"))}:
        parts = p.split("/")
        if key(p) not in ours and not (parts[0] == "_meta" and parts[-1].startswith("REFORM-")) and parts[-1] != ".DS_Store" and not re.match(r"\.obsidian/workspace[^/]*\.json$", p):
            out.append(p)
    return sorted(out)


# ── 보기 ───────────────────────────────────────────────────────────
def names(head, rows, every=False):
    if rows:
        top = len(rows) if every else SHOW
        print("%s %d개%s" % (head, len(rows), "(앞 %d개)" % top if len(rows) > top else ""))
        for r in rows[:top]:
            print("  " + r)


def tag_of(vault, ts):
    tag = "km-reform-pre-" + ts
    try:
        git(vault, "rev-parse", "-q", "--verify", "refs/tags/" + tag)
    except Stop:
        print("%s 태그가 없습니다 — 되돌리지 않습니다. 있는 태그:" % tag)
        print("\n".join(git(vault, "tag", "-l", "km-reform-pre-*").decode("utf-8", "replace").split()) or "  없음")
        return ""
    return tag


def show(vault, ts):
    tag = tag_of(vault, ts)
    if not tag:
        return 1
    rows = rows_of(vault, ts)
    one = "  하나만 보기(안 바꿈): git -C %s show '%s:./<노트 경로>'" % (shlex.quote(vault), tag)
    if rows is None:
        print("이 정리에는 무엇을 바꿨는지 적은 기록이 없어 KM 이 되돌리지 않습니다. 정리 앞과 지금이 다른 파일은 아래와 같고, 정리가 바꾼 것인지 직접 바꾼 것인지는 모릅니다.")
        names("정리 앞과 다른 파일", unknown(vault, tag, []))
        print(one)
        return 0
    notes = replay(vault, rows)
    todo, left, back = plan(vault, tag, notes)
    arrow = lambda i: "%s → %s%s" % (i["at"], i["home"], "" if i["now"] == i["first"] else " (글도 정리 앞으로)")
    names("제자리로 옮길 노트", [arrow(i) for i in todo if i["home"] and i["home"] != i["at"]])
    names("글을 정리 앞으로 되돌릴 노트", [i["at"] for i in todo if i["home"] == i["at"]])
    names("정리가 새로 만들어 치워 둘 노트", [i["at"] for i in todo if not i["home"]])
    names("그대로 둘 노트(직접 보세요)", ["%s — %s" % (n["at"] if isinstance(n, dict) else n.at, why) for n, why in left])
    strange = unknown(vault, tag, notes)
    names("정리의 기록에 없어 손대지 않는 변경", strange)
    torn(rows)
    if back:
        print("이미 정리 앞과 같은 노트 %d개" % back)
    if left or strange:
        print(one)
    if not todo:
        print("되돌릴 노트가 없습니다")
        return 0
    data = json.dumps({"ts": ts, "todo": todo}, ensure_ascii=False, sort_keys=True).encode("utf-8", "surrogatepass")
    mark = sw.digest(data)[:16]
    try:
        sw._write(plan_file(vault, ts, mark), data)
    except FileExistsError:
        pass
    print("지문: %s" % mark)
    return 0


def plan_file(vault, ts, mark):
    return "%s.%s.json" % (sw.log_of(vault, ts)[:-6], mark)


# ── 되돌리기 ───────────────────────────────────────────────────────
def where(vault, it, homes):
    """이 노트는 지금 어디까지 왔나 → start(보여 준 그대로) · mid(자리만 돌아옴) · done · other(그 뒤에 달라짐). homes = 다른 노트가 돌아갈 자리들."""
    path = full(vault, it["at"])
    if digest_at(vault, it["at"]) == it["now"] and (it["at"] not in homes or os.lstat(path).st_ino == it["ino"]):
        return "done" if it["home"] == it["at"] and it["now"] == it["first"] else "start"
    if not it["home"]:
        return "other" if os.path.lexists(path) else "done"
    home = digest_at(vault, it["home"])
    return "done" if home == it["first"] else "mid" if home == it["now"] and it["home"] != it["at"] else "other"


def undo_new(vault, it):
    """정리가 만든 노트를 치워 둔다(지우지 않는다) → 못 한 까닭 또는 빈 글"""
    path = full(vault, it["at"])
    kept = sw.aside(path, vault)
    if sw.digest(sw._look(kept)) == it["now"]:
        sw.told(kept)
        print("  치워 둠: %s (있는 곳: %s)" % (it["at"], kept))
        return ""
    if sw._back(kept, path):
        return "그 사이에 저장된 글이 있어 그대로 둠"
    sw.told(kept)
    return "그 사이에 저장된 글이 있음. 있는 곳: %s" % kept


def undo_move(vault, it):
    src, dst = full(vault, it["at"]), full(vault, it["home"])
    if it["twin"]:
        if not sw.same_name(src, dst):
            return "그 사이에 옛 자리에 다른 노트가 생김"
        os.rename(src, dst)
        got = True
    else:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        got = slide(src, dst)
    if not got:
        return "이 디스크에서는 안전하게 옮길 수 없음" if got is None else "그 사이에 옛 자리에 다른 노트가 생김"
    if digest_at(vault, it["home"]) != it["now"]:
        if not it["twin"] and slide(dst, src):
            return "그 사이에 저장된 글이 있어 그대로 둠"
        return "옮기는 사이에 저장된 글이 있음. 그 글은 %s 에 있음" % it["home"]
    return ""


def undo_text(vault, tag, it):
    data = first_text(vault, tag, it)
    if data is None:
        return "정리 앞의 글을 찾지 못함"
    how, kept = sw.swap(full(vault, it["home"]), data, lambda b: sw.digest(b) == it["now"], vault)
    if kept:
        sw.told(kept)
    return {"done": "", "no": "이 디스크에서는 안전하게 바꿀 수 없음",
            "changed": "그 사이에 저장된 글이 있어 그대로 둠" + (". 함께 저장된 다른 글: %s" % kept if kept else "")}[how]


def undo(vault, ts, mark):
    tag = tag_of(vault, ts)
    if not tag:
        return 1
    raw = sw.read(plan_file(vault, ts, mark)) if re.fullmatch("[0-9a-f]{16}", mark) else None
    if raw is None or sw.digest(raw)[:16] != mark:
        print("그 지문으로 보여 드린 목록이 없습니다 — 되돌리지 않았습니다. 다시 보여 주고(show) 여쭌 뒤에 새 지문으로 치세요.")
        return 1
    todo = json.loads(raw.decode("utf-8", "surrogatepass"))["todo"]
    homes = lambda it: {i["home"] for i in todo if i is not it and i["home"] and i["home"] != i["at"]}
    odd = [i["at"] for i in todo if where(vault, i, homes(i)) == "other"]
    if odd:
        names("보여 드린 뒤에 달라져 아무것도 되돌리지 않았습니다. 다시 보여 주고(show) 여쭈세요. 달라진 노트", odd)
        return 1
    try:                 # 이 번호로는 더 바꾸지 못하게 닫는다
        sw._write(sw.log_of(vault, ts)[:-6] + ".closed", b"")
    except FileExistsError:
        pass
    failed, done, rest = [], [], sorted(todo, key=lambda i: bool(i["home"]))      # 새로 만든 것부터 비켜나야 옛 자리가 빈다
    while rest:
        later = []
        for it in rest:
            state, why = where(vault, it, homes(it)), ""
            try:
                if state == "start" and it["home"] and it["home"] != it["at"] and not it["twin"] and os.path.lexists(full(vault, it["home"])):
                    later.append(it)          # 그 자리의 노트가 비켜난 다음에
                    continue
                if state == "other":
                    why = "그 사이에 달라짐"
                elif state == "start" and not it["home"]:
                    why = undo_new(vault, it)
                elif state != "done":
                    if state == "start" and it["home"] != it["at"]:
                        why = undo_move(vault, it)
                    if not why and it["now"] != it["first"]:
                        why = undo_text(vault, tag, it)
            except OSError as e:
                why = "%s" % (e.strerror or type(e).__name__)
            (failed.append((it, why)) if why else done.append(it))
        if len(later) == len(rest):
            failed += [(it, "옛 자리에 다른 노트가 있음") for it in later]
            break
        rest = later
    for d in sorted({d for i in done for d in i["made"]}, key=len, reverse=True):      # 정리가 만든 폴더 가운데 빈 것만
        try:
            os.rmdir(full(vault, d))
        except OSError:
            pass
    print("되돌림: 노트 %d개" % len(done))
    names("되돌리지 못한 노트", ["%s — %s" % (i["at"], why) for i, why in failed])
    if done:
        names("KM 은 커밋하지 않습니다. 커밋은 직접 하세요. 되돌린 자리", [i["at"] if i["home"] == i["at"] else "%s → %s" % (i["at"], i["home"] or "(치워 둠)") for i in done])
    late(vault)
    return 3 if failed else 0


# ── 바뀐 자리 ──────────────────────────────────────────────────────
def changed(vault, ts, every=False):
    """정리가 바꾼 자리와, 정리의 기록에 없는 변경의 이름. KM 은 스테이지에 올리지도 커밋하지도 않는다 — 무엇을 담을지는 사용자가 정한다."""
    tag, rows = tag_of(vault, ts), rows_of(vault, ts)
    if not tag or rows is None:
        print("이 번호의 정리 기록이 없습니다: %s" % ts)
        return 1
    notes = replay(vault, rows)
    names("정리가 바꾼 자리" if not os.path.exists(sw.log_of(vault, ts)[:-6] + ".closed") else "되돌리기를 시작한 정리입니다. 정리가 바꿨던 자리", [n.at if n.home == n.at else "%s → %s" % (n.home, n.at) if n.home else "%s (새로 만듦)" % n.at for n in notes if n.mixed or n.home != n.at or n.first != n.last], every)
    names("정리의 기록에 없는 변경(정리가 바꾼 것이 아닙니다)", unknown(vault, tag, notes), every)
    torn(rows)
    late(vault)
    print("KM 은 커밋하지 않습니다. 커밋은 직접 하세요. 커밋하기 전에는 다음 정리가 시작하지 않습니다.")
    return 0


# ── 링크 ───────────────────────────────────────────────────────────
# 고치는 것은 둘뿐이다: 노트의 글에서 옮긴 노트 하나로만 읽히던 링크, 캔버스의 파일 카드. 나머지는 글자 그대로 두고 자리와 까닭을 말한다.
WIKI = re.compile(r"(?<!\\)(\[\[)([^\[\]|#\n\\]+)((?:#[^\[\]|\n]*)?(?:\\?\|[^\[\]\n]*)?\]\])")
TITLE = r"""(?:"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|\((?:[^()\\\n]|\\.)*\))[ \t]*\)"""      # 주소 뒤에 붙는 제목과 닫는 괄호
UNIT = r"(?:[^()<>\s#\\]|\\.|\((?:[^()<>\s#\\]|\\.|\([^()<>\s#\\]*\))*\))"      # 주소의 글자 하나 또는 짝이 맞는 괄호 한 덩이(두 겹까지)
MARKDOWN = re.compile(r"((?<!\\)\]\([ \t]*)(%s+(?: +(?!%s)%s+)*)((?:#(?:%s|#| (?! *%s))*)?(?:[ \t]+%s|[ \t]*\)))" % (UNIT, TITLE, UNIT, UNIT, TITLE, TITLE))
ANGLED = re.compile(r"((?<!\\)\]\([ \t]*<)([^<>#\n]+)((?:#[^<>\n]*)?>(?:[ \t]+%s|[ \t]*\)))" % TITLE)
UNREAD = re.compile(r"""(?<!\\)\]\((?:(?!\]\()[^\n]){1,999}|<a\s[^<>]{0,999}?\bhref\s*=\s*(?:"[^"\n]*"|'[^'\n]*')""", re.I)      # 위의 둘로 못 읽었을 때 옮긴 노트의 이름이 들었는지 볼 자리
REFERENCE = re.compile(r"(?m)^([ \t>]*\[[^\]\n]+\]:[ \t]*<?)([^\s<>#]+(?: [^<>#\n]+(?=>))?)(>?)")
CARD = re.compile(r'"file"\s*:\s*("(?:[^"\\]|\\.)*")')
ITEM = r"(?:[-*+]|\d{1,9}[.)])[ \t]+"
GAP = re.compile(r"\n(?: {0,3}>[ \t]?)*[ \t]*\r?\n")      # 문단의 끝
FRONT = re.compile("(?P<bar>[ \\t>]*(?:%s[ \\t>]*)*)" % ITEM)
TOKEN = re.compile(r"\\.|(?P<run>`+|~{3,})|(?P<open><!--|%%|\$\$|<(?P<tag>pre|code|script|style|textarea)\b)", re.I)


def dead(text, lines):
    """노트에서 링크를 고치지 않을 토막들 → [(시작, 끝, 어디)] — 머리말 · 코드 · 주석 · 수식. 어디서 끝나는지 헷갈리면 넓게 잡는다(안 고치고 말한다)."""
    out, i, end, shut = [], 0, len(text), set()
    head = re.match(r"\ufeff?---[ \t]*\r?\n(?s:.*?)^(?:---|\.\.\.)[ \t]*\r?$", text, re.M)
    if head:
        i = head.end()
        out.append((0, i, "머리말"))
    wide = lambda s: len(s.replace(">", " ").expandtabs(4))
    while True:
        m = TOKEN.search(text, i)
        if not m:
            return out
        i, line = m.end(), text.rfind("\n", 0, m.start()) + 1
        eol = text.find("\n", m.end())
        eol = end if eol < 0 else eol
        if m["open"]:
            if m.start() in shut:
                continue
            stop = re.compile("</" + m["tag"] if m["tag"] else {"<!--": "-->", "%%": "%%", "$$": r"\$\$"}[m["open"]], re.I).search(text, i)
            stop = stop.start() if stop else -1
            if stop >= 0 or m["open"] != "$$":
                shut.add(stop)           # 닫는 글자. 그 안의 ``` 도 이어서 본다 — 풀이기마다 어느 쪽을 먼저 치는지 다르다
                stop = end if stop < 0 else stop + 2
                if "`" in text[i:stop]:      # 그 안의 ` 가 밖의 것과 짝일 수 있다 — 그 문단 끝까지
                    gap = GAP.search(text, stop)
                    stop = gap.start() if gap else end
                out.append((m.start(), stop, "코드나 주석 안"))
        elif m["run"]:
            mark, before = m["run"], text[line:m.start()]
            if len(mark) > 2 and FRONT.fullmatch(before) and (mark[0] == "~" or "`" not in text[i:eol]):
                at, deep, stop = wide(before), before.count(">"), end      # 닫는 줄은 여는 줄과 같은 칸에 있을 때만 믿는다. 다른 칸이거나 그 앞에 덜 들여 쓴 줄이 있으면 어디서 끝났는지 모른다
                pos = eol + 1 if not (line and lines.tag[lines.at(line) - 1]) else end + 1
                while pos <= end and eol < end:
                    e = text.find("\n", pos)
                    e = end if e < 0 else e
                    row = text[pos:e].rstrip()
                    lead = re.match(r"(?: {0,3}>[ \t]?){%d}[ \t]*" % deep, row)
                    if row and (not lead or wide(lead[0]) < at):
                        break
                    if row and wide(lead[0]) <= at + 3 and re.fullmatch("%s{%d,}" % (mark[0], len(mark)), row[lead.end():]):
                        stop = e if wide(lead[0]) == at else end
                        break
                    if e == end:
                        break
                    pos = e + 1
                i = stop
                out.append((line, stop, "코드나 주석 안"))
            elif mark[0] == "`":
                close = re.compile("(?<!`)`{%d}(?!`)" % len(mark)).search(text, i, eol)
                if close:
                    i = close.end()
                    out.append((m.start(), i, "코드나 주석 안"))
                else:                    # 짝이 이 줄에 없다 — 그 문단은 어디까지 코드인지 모른다
                    gap = GAP.search(text, i)
                    out.append((m.start(), gap.start() if gap else end, "코드나 주석 안"))
                    i = eol


class Lines:
    """노트의 줄마다: 들여 쓴 칸(col) · 목록이면 그 글이 시작하는 칸(item) · 인용의 깊이(deep) · 이어진 문단의 첫 줄(top) · 그 문단에 HTML 로 시작한 줄이 있었나(tag)"""

    def __init__(self, text):
        self.rows, self.starts = text.split("\n"), [0]
        self.col, self.item, self.deep, self.some, self.top, self.tag = [], [], [], [], [], []
        for n, raw in enumerate(self.rows):
            self.starts.append(self.starts[-1] + len(raw) + 1)
            quote = re.match(r"(?: {0,3}>[ \t]?)*", raw)
            row = raw[quote.end():].expandtabs(4).rstrip()
            item = None if re.fullmatch(r"[-*+_ ]*", row) else re.match(" *" + ITEM, row)
            self.col.append(len(row) - len(row.lstrip()))
            self.item.append(item and item.end())
            self.deep.append(quote[0].count(">"))
            self.some.append(bool(row))
            self.top.append(self.top[-1] if n and self.some[n - 1] else n)
            self.tag.append(bool(raw.strip()) and (raw[FRONT.match(raw).end():][:1] == "<" or bool(n and self.tag[-1])))

    def at(self, pos):
        return bisect.bisect_right(self.starts, pos) - 1

    def code(self, n):
        """n 번째 줄이 들여 쓴 코드일 수 있나 — 목록 안에 든 것이 확실할 때만 아니라고 한다."""
        while True:
            row = self.rows[n]
            if re.match(r"[ >]*(?:%s[ >]*)*?(?:[-*+]|\d{1,9}[.)]|>) {5,}" % ITEM, row.expandtabs(4)) or {">", "\t"} <= set(FRONT.match(row)[0]):      # 목록 글머리 뒤를 다섯 칸 넘게 띄운 것도 코드다. 인용 안의 탭은 칸을 세는 법이 풀이기마다 다르다
                return True
            wide, gap, low = self.col[n], False, 999      # gap = 사이에 빈 줄이 있다 · low = 사이의 줄이 가장 덜 들여 쓴 칸
            if wide < 4:
                return False
            for k in range(n - 1, max(-1, n - 500), -1):
                if self.deep[k] != self.deep[n] and self.rows[k].strip():
                    return True
                if self.some[k] and (self.col[k] == 0 or self.item[k] and self.col[k] < wide):
                    break
                gap, low = gap or not self.some[k], min(low, self.col[k]) if self.some[k] else low
            else:
                return True
            top, item = self.top[k], self.item[k]
            if not item or not item <= wide < item + 4 or self.tag[k] or low < item or gap and (not self.item[top] or self.col[top] > 3):      # 그 사이에 목록이 끝났거나, 목록 줄이 아니었을(빈 줄 앞의 문단이 글로 시작한다) 수 있다
                return True
            n = k


class Places:
    """볼트에 있는 파일들. read = 그 링크를 어떻게 읽든(그 폴더에서 · 맨 위에서 · 경로의 끝 · 이름만) 가리킬 수 있는 파일 모두"""

    def __init__(self, paths):
        self.by = {}
        for p in paths:
            self.by.setdefault(key(posixpath.basename(p)), []).append(p)

    def read(self, text, folder):
        text, out = text.strip(), set()
        near, top = (key(posixpath.normpath(p)) for p in (posixpath.join(folder, text), text.lstrip("/") or "."))
        for tail in ("", ".md"):
            for p in self.by.get(posixpath.basename(near) + tail, ()):
                k = key(p)
                if k == near + tail or not text.startswith(("./", "../")) and (k == top + tail or k.endswith("/" + top + tail)):
                    out.add(p)
        return out

    def exact(self, path):
        return [p for p in self.by.get(key(posixpath.basename(path)), ()) if key(p) == key(posixpath.normpath(path))]


class Relink:
    def __init__(self, before, now, moved):
        self.before, self.now, self.moved = Places(before), Places(now), moved      # moved = {옛 자리: 새 자리 · 어디로 갔는지 모르면 ""}
        stems = sorted({re.escape(re.sub(r"\.md$", "", key(posixpath.basename(p)))) for p in moved}, key=len, reverse=True)
        self.names = re.compile(r"(?<!\w)(?:%s)(?!\w)" % "|".join(stems)) if stems else None

    def fixable(self, was, now):
        """옛 자리로 읽히던 파일들과 지금 읽히는 파일들 → 못 고치는 까닭 · 고칠 수 있으면 빈 글"""
        [home, *more] = was
        if more:
            return "이름이 같은 파일이 여럿이라 어느 것인지 모름"
        if home not in self.moved:
            return "옮긴 노트 안의 상대 경로" if home not in now else "정리한 뒤에 이름이 같은 파일이 더 생김"
        if not home.lower().endswith(".md"):
            return "노트가 아닌 첨부 파일"
        if not self.moved[home]:
            return "옮긴 자리에 있는 것이 그 노트인지 모름(그 뒤에 달라졌거나 없음)"
        return "옛 자리나 옛 이름에 지금 다른 파일이 있음" if set(now) - {self.moved[home]} else ""

    def link(self, text, old_dir, new_dir, wiki):
        """링크의 글자 → (새 글자, 못 고친 까닭) · 그대로 이어지거나 처음부터 안 이어지던 것은 ("", "")"""
        was = self.before.read(text, old_dir)
        now = self.now.read(text, new_dir)
        if not was or now == {self.moved.get(h, h) for h in was} and (len(was) == 1 or not was & set(self.moved)):
            return "", ""
        why = self.fixable(was, now)
        if why:
            return "", why
        [home] = was
        to = self.moved[home]
        near = posixpath.relpath(to, new_dir or ".")
        near = near if near.startswith("../") else "./" + near
        if text.startswith(("./", "../")):
            ways = [near]
        elif not wiki and key(posixpath.normpath(posixpath.join(old_dir, text))) == key(home):
            ways = [near[2:] if near.startswith("./") else near, near]
        else:
            ways = ([] if "/" in text else [posixpath.basename(to)]) + [("/" if text.startswith("/") else "") + to]
        bare = key(posixpath.basename(text.strip())) != key(posixpath.basename(home))      # .md 를 빼고 적었다
        for new in ways:
            new = new[:-3] if bare else new
            if self.now.read(new, new_dir) == {to} and not (wiki and re.search(r"[\[\]|#^\\]", new)):
                return new, ""
        return "", "새 자리를 한 가지로 읽히게 적을 수 없음"

    def note(self, text, old_dir, new_dir):
        """→ (고친 글, [(줄 번호, 링크, 까닭)] 안 고친 것)"""
        lines, left, puts = Lines(text), [], []
        spans = dead(text, lines)
        for a, b, _ in spans:            # 여러 줄에 걸친 코드나 주석 안의 «- …» 는 목록이 아니다
            for n in range(lines.at(a), lines.at(b) + 1) if lines.at(a) < lines.at(b) else ():
                lines.tag[n] = True
        inline, known = (MARKDOWN, ANGLED), set()
        for wiki, pattern in ((True, WIKI), (False, MARKDOWN), (False, ANGLED), (False, REFERENCE)):
            for m in pattern.finditer(text):
                target = m[2] if wiki else urllib.parse.unquote(re.sub(r"\\([!-/:-@\[-`{-~])", r"\1", m[2]))
                if not wiki and re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                    continue
                if pattern is not MARKDOWN or " " not in m[2] or self.before.read(target, old_dir):      # 빈칸까지 주소로 읽었는데 그런 파일이 없으면 못 읽은 것이다
                    known.add(m.start())
                new, why = self.link(target, old_dir, new_dir, wiki)
                if not new and not why:
                    continue
                n = lines.at(m.start())
                if new:
                    why = next((spot for a, b, spot in spans if a < m.end() and m.start() < b), "")
                    if not why and lines.code(n):
                        why = "코드나 주석 안"
                    if not why and (pattern is REFERENCE or pattern in inline and "[" not in text[lines.starts[n]:m.start()]):
                        why = "아래에 따로 적은 링크 주소"
                if why:
                    left.append((n + 1, m[0].lstrip("](").strip() if pattern in inline else m[0].strip(), why))
                    continue
                if not wiki:
                    new = urllib.parse.quote(new, safe="/") if "%" in m[2] else re.sub(r"[<>#%]" if m[1].endswith("<") else r"[<>#% ()]", lambda c: "%%%02X" % ord(c[0]), new)
                puts.append((m.start(2), m.end(2), new))
        for m in UNREAD.finditer(text) if self.names else ():      # 못 읽은 꼴을 «0개 고침»으로 넘기지 않는다
            said = m[0] if m[0][0] == "<" else m[0][:m[0].rfind(")") + 1] or m[0]
            if m.start() not in known and not re.match(r"\]\([ \t]*<?[a-zA-Z][a-zA-Z0-9+.-]*:", said) and self.names.search(key(urllib.parse.unquote(said.replace("\\", "")))):
                left.append((lines.at(m.start()) + 1, said.lstrip("](").strip()[:80], "KM 이 읽지 못하는 꼴의 링크"))
        return patch(text, puts), left

    def canvas(self, text):
        """파일 카드의 자리만 고친다. 고친 뒤 다시 읽어 그 카드 하나만 달라졌을 때만 받는다."""
        data = json.loads(text)
        cards = data.get("nodes") if isinstance(data, dict) else None
        cards = cards if isinstance(cards, list) else []
        left, puts = [], []
        for m in CARD.finditer(text):
            value = json.loads(m[1])
            was = self.before.exact(value)
            if not set(was) & set(self.moved):
                continue
            why = self.fixable(was, self.now.exact(value))
            if not why:
                to = self.moved[was[0]]
                new = json.dumps(to, ensure_ascii=False)
                got = json.loads(patch(text, [(m.start(1), m.end(1), new)]))
                if not any(isinstance(c, dict) and c.get("type") == "file" and c.get("file") == value and got == {**data, "nodes": [*cards[:k], {**c, "file": to}, *cards[k + 1:]]} for k, c in enumerate(cards)):
                    why = "파일 카드의 자리가 아닌 칸"
                else:
                    puts.append((m.start(1), m.end(1), new))
            if why:
                left.append((text.count("\n", 0, m.start()) + 1, value, why))
        for c in cards:
            if isinstance(c, dict) and isinstance(c.get("text"), str):
                new, more = self.note(c["text"], "", "")
                left += [(0, link, "글 카드 안의 링크") for _, link, _ in more] or ([(0, c["text"].split("\n")[0][:60], "글 카드 안의 링크")] if new != c["text"] else [])
        return patch(text, puts), left


def patch(text, puts):
    out, last = [], 0
    for a, b, new in sorted(puts):
        if a >= last:
            out += [text[last:a], new]
            last = b
    return "".join(out) + text[last:]


def relink(vault, ts, dry, every=False):
    """옮긴 노트를 가리키던 링크 → 새 자리. exit 0 = 남긴 것 없음 · 3 = 남긴 것이 있음(자리와 까닭을 말한다)."""
    rows = rows_of(vault, ts)
    if rows is None:
        print("이 번호의 정리 기록이 없습니다: %s" % ts)
        return 1
    notes = replay(vault, rows)
    seats = collections.Counter(n.at for n in notes)
    kept = {id(n) for n in notes if n.last and digest_at(vault, n.at) == n.last and seats[n.at] == 1}      # 그 자리에 정리가 남긴 그 글이 있다. 링크를 고친 것도 기록에 남아 다음에 칠 때 따라온다
    moved = {n.home: n.at if id(n) in kept else "" for n in notes if n.home and n.home != n.at}
    unsure = {key(n.at) for n in notes if n.home != n.at and id(n) not in kept}      # 옮기거나 만든 자리에 다른 글이 있다
    back = {b: a for a, b in moved.items() if b}
    tag = "km-reform-pre-" + ts
    hidden = km_reform_notes.hidden_from_git(vault)
    known = [row.split("\t", 1) for row in km_reform_notes.rows(vault, "ls-tree", "-r", "-z", tag)]
    made = {key(n.at) for n in notes if n.home is None and id(n) in kept}
    ours = {key(p) for head, p in known if head.startswith("100") and (km_reform_notes.is_note(p) or p.lower().endswith(".canvas")) and p not in hidden} | made
    now, linked, blind = set(), [], []

    def shut(e):
        raise Stop("읽지 못하는 폴더가 있어 링크를 하나도 고치지 않았습니다 — 그 안에 이름이 같은 노트가 있을 수 있습니다: %s" % e.filename)
    for here, folders, files in os.walk(vault, onerror=shut):
        folders[:] = [d for d in folders if d not in SIDE]
        links = [d for d in folders if os.path.islink(os.path.join(here, d))]
        linked += [sw.spot(vault, os.path.join(here, d)) for d in links]
        folders[:] = [d for d in folders if d not in links]
        now |= {sw.spot(vault, os.path.join(here, f)) for f in files}
    before = {back.get(p, p) for p in now if key(p) not in made} | {p for _, p in known if p.split("/")[0] not in SIDE} | set(moved)      # 정리 앞에 있던 자리들
    links, fixed, bad, skipped, left, by_hand = Relink(before, now, moved), 0, 0, [], [], []

    said = [p for home, to in moved.items() for p in (home, *([posixpath.basename(home)] if key(posixpath.basename(home)) != key(posixpath.basename(to)) else []))]
    gone = {posixpath.dirname(home) for home in moved} - {""} - {d for p in now for d in map(str, pathlib.PurePosixPath(p).parents)}      # 옮기고 나니 빈 폴더
    old_words = "|".join(re.escape(key(w[:-3] if w.lower().endswith(".md") else w)) for w in said)
    old_words = re.compile(r"""(?:^|["'\[(\s:])(?:%s)(?:\.md)?(?=$|["'\]|#),\s])|["'](?:%s)/?["']""" % (old_words, "|".join(re.escape(key(d)) for d in gone) or "(?!)"))
    for rel in [*sorted(p for p in now if p.lower().endswith((".base", ".canvas"))), ".obsidian/bookmarks.json"] if moved else ():
        text = (text_at(vault, rel) or b"").decode("utf-8", "replace")
        if rel.lower().endswith(".canvas"):
            with contextlib.suppress(ValueError):      # 읽히는 캔버스는 아래에서 본다
                json.loads(text)
                continue
        if old_words.search(key(text)):
            by_hand.append(rel)

    for rel in sorted(p for p in now if p.lower().endswith((".md", ".canvas")) and p not in by_hand) if moved else ():
        raw = text_at(vault, rel)
        try:
            text = raw.decode("utf-8")
            new, rest = links.canvas(text) if rel.lower().endswith(".canvas") else links.note(text, posixpath.dirname(back.get(rel, rel)), posixpath.dirname(rel))
        except (ValueError, AttributeError, TypeError, RecursionError):
            if not os.path.islink(full(vault, rel)):
                blind.append(rel)
            continue
        left += ["%s%s — %s — %s" % (rel, ":%d" % n if n else "", link, why) for n, link, why in sorted(rest)]
        if new == text:
            continue
        if key(rel) in unsure or key(back.get(rel, rel)) not in ours:      # 정리에서 뺀 노트(git 이 모르는 것)와 정리 도중에 다른 창에서 쓴 노트는 고치지 않는다
            skipped.append(rel)
            continue
        if dry:
            print("  [DRY-RUN] 링크를 고칠 노트: %s" % rel)
            fixed += 1
            continue
        try:
            why = sw.edit(full(vault, rel), raw, new.encode("utf-8"), vault, ts)
        except OSError as e:
            why = e.strerror or type(e).__name__
        if why:
            print("  [ERROR] %s: %s" % (rel, why))
            bad += 1
        else:
            fixed += 1
    names("링크가 옛 자리를 가리키지만 정리 대상이 아니라 안 고친 노트", skipped, every)
    names("고치지 않고 그대로 둔 링크", left, every)
    names("옮긴 노트의 옛 자리나 이름이 적혀 있지만 KM 이 고치지 못하는 파일(직접 보세요)", by_hand, every)
    names("글을 읽지 못해 링크를 보지 못한 노트", blind, every)
    names("링크로 이어진 폴더라 그 안은 보지 않음(이름이 같은 노트가 있으면 링크가 그리로 갈 수 있음)", linked, every)
    if not every and max(map(len, (skipped, left, by_hand, blind, linked))) > SHOW:
        print("모두 보려면 같은 줄 끝에 --all 을 붙이세요")
    print("링크를 %s 노트: %d개%s" % ("고칠" if dry else "고친", fixed, " · 못 고친 노트: %d개" % bad if bad else ""))
    rest = bad or skipped or left or by_hand or blind or linked
    print("남긴 것이 있습니다(위의 목록)" if rest else "남긴 것 없음")
    return 3 if rest else 0


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="정리 한 번의 기록 · 링크 고치기 · 되돌리기")
    sub = ap.add_subparsers(dest="do", required=True)
    for name in ("ready", "begin", "relink", "changed", "show", "undo"):
        p = sub.add_parser(name)
        p.add_argument("--vault", required=True)
        if name == "ready":
            p.add_argument("--yes", action="store_true")
            p.set_defaults(ts="-")
            continue
        p.add_argument("--ts", required=True)
        if name == "relink":
            p.add_argument("--dry-run", action="store_true")
        if name in ("relink", "changed"):
            p.add_argument("--all", action="store_true")
        if name == "undo":
            p.add_argument("--yes", required=True, metavar="지문")
    a = ap.parse_args(argv)
    try:
        vault = os.path.realpath(os.path.expanduser(a.vault))
        if not re.fullmatch(r"[\w-]+", a.ts) or not os.path.isdir(vault):
            raise Stop("볼트 폴더나 정리한 때가 맞지 않습니다")
        if a.do == "ready":
            return ready(vault, a.yes)
        if a.do == "relink":
            return relink(vault, a.ts, a.dry_run, a.all)
        if a.do == "changed":
            return changed(vault, a.ts, a.all)
        return begin(vault, a.ts) if a.do == "begin" else show(vault, a.ts) if a.do == "show" else undo(vault, a.ts, a.yes)
    except (Stop, km_reform_notes.Unmeasured, OSError, ValueError, KeyError) as e:
        print("못 함: %s" % (getattr(e, "strerror", "") or e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
