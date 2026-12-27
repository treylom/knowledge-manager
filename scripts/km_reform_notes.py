#!/usr/bin/env python3
"""km_reform_notes.py — /km:reform apply 의 확인 둘. 읽기만 한다(볼트도 git 도 바꾸지 않는다).

  left-out --vault <볼트> [--all]
      시작할 때: 지금 글이 커밋에 담겨 있지 않아 정리 앞의 글을 git 에서 꺼낼 수 없는 노트. 정리에서 뺀다.
      갈래를 이름으로 적어 막지 않고 거꾸로 센다 — 디스크에 있는 노트 가운데 커밋에 그 자리로 담긴 것이 아니면 모두 나온다.
      --all = 경로만 한 줄에 하나씩(정리 대상에서 빼는 데 쓴다)
  count --vault <볼트> --tag <태그나 커밋 번호> [--all]
      끝난 뒤: 그때 있던 노트가 지금 볼트에 있는지 이름이 아니라 내용으로 센다(덮어쓴 노트는 이름이 남는다). 노트마다 넷 중 하나다.
        그대로      글자까지 같은 노트가 있다(하나에 하나씩)
        내용이 바뀜  글자까지 같은 것은 없고, 옛 글이 가장 많이 남은 노트와 하나에 하나씩 짝을 지었다
        사라짐      짝이 없다
        확인 못 함   나머지 전부 — 견줄 글이 없거나, 똑같은 글이던 노트가 줄었거나, 읽지 못했다
      «모두 있습니다»는 전부 «그대로»일 때만 말한다. 넷을 더한 것이 그때의 노트와 다르면 세지 못한 것이다.
      --all = 이름을 20개에서 끊지 않고 모두

노트 = 이름이 .md 로 끝나는 파일(정리가 만든 계획서 · 리포트와 숨은 폴더 몇은 뺀다).
exit 0 = 이름을 보여 줄 노트가 없음 · 3 = 사라졌거나, 확인하지 못했거나, 살펴볼 노트가 있음 · 그 밖 = 세지 못함(«모두 있음»으로 읽지 않는다). 표준 라이브러리만 쓴다.
"""
import argparse
import collections
import os
import re
import shlex
import stat
import subprocess
import sys
import unicodedata

SHOW = 20
KEPT = 0.5          # 옛 낱말이 이만큼 남아 있어야 같은 노트를 고친 것으로 본다
WHOLE = 0.9         # 그 가운데 이만큼이 안 남았으면 이름을 보여 준다(중간에 잘린 노트)
SKIP = {".git", ".obsidian", ".trash", ".team-os"}


class Unmeasured(Exception):
    pass


def git(folder, *args, data=None):
    try:
        r = subprocess.run(["git", "-C", folder, *args], input=data, capture_output=True)
    except OSError as e:
        raise Unmeasured("git 을 부르지 못함: %s" % e)
    if r.returncode:
        raise Unmeasured(r.stderr.decode("utf-8", "replace").strip().split("\n")[0][:200])
    return r.stdout


def rows(folder, *args):
    return [os.fsdecode(x) for x in git(folder, *args).split(b"\0") if x]


def is_note(rel):
    parts = rel.split("/")
    return rel.lower().endswith(".md") and not SKIP & set(parts[:-1]) and not (len(parts) == 2 and parts[0] == "_meta" and parts[1].startswith("REFORM-"))


def committed(vault, ref):
    """{노트: 내용 번호} — 링크와 다른 저장소는 글이 커밋에 없으므로 안 나온다"""
    out = {}
    for row in rows(vault, "ls-tree", "-r", "-z", ref):
        head, path = row.split("\t", 1)
        if head.startswith("100") and is_note(path):
            out[path] = head.split()[2]
    return out


def commit_of(vault, name):
    """태그 이름이나 커밋 번호 → 커밋 번호"""
    for ref in () if name.startswith("-") else ("refs/tags/" + name, name):
        try:
            return git(vault, "rev-parse", "-q", "--verify", ref + "^{commit}").decode().strip()
        except Unmeasured:
            pass
    raise Unmeasured("이 볼트에 없는 태그나 커밋: %s" % name)


def hidden_from_git(vault):
    """git 이 고침을 보지 않게 해 둔 파일(skip-worktree = S · assume-unchanged = 작은 글자)"""
    return {r[2:] for r in rows(vault, "ls-files", "-v", "-z") if r[0].islower() or r[0] == "S"}


def on_disk(vault):
    """(노트, 링크를 지났나) — 정리 대본이 볼트를 훑을 때처럼 링크도 따라가 본다. 진짜 폴더를 먼저 본다"""
    todo, later, seen = [("", False)], [], set()
    while todo or later:
        rel, linked = todo.pop() if todo else later.pop()
        here = os.path.join(vault, rel) if rel else vault
        real = os.path.realpath(here)
        if real in seen:
            continue
        seen.add(real)
        for e in os.scandir(here):
            name = rel + "/" + e.name if rel else e.name
            link = linked or e.is_symlink()
            if e.is_dir():
                if e.name not in SKIP:
                    (later if link else todo).append((name, link))
            elif is_note(name) and e.is_file():
                yield name, link


def left_out(vault, every):
    marks = hidden_from_git(vault)
    fold = git(vault, "config", "--type=bool", "--default", "false", "core.ignorecase").strip() == b"true"

    def key(p):   # 맥과 윈도우는 자모 꼴이나 대소문자만 다른 이름을 같은 파일로 본다
        p = unicodedata.normalize("NFC", p)
        return p.casefold() if fold else p
    held = {key(p) for p in committed(vault, "HEAD") if p not in marks}
    out = sorted(p for p, link in on_disk(vault) if link or key(p) not in held)
    if every:
        return "\n".join(out)
    ignored = {key(p) for p in rows(vault, "ls-files", "-o", "-i", "--exclude-standard", "-z")}
    first = [p for p in out if key(p) in ignored]
    other = [p for p in out if key(p) not in ignored]
    lines = []
    if first:
        lines += ["git 이 무시하는 노트 %d개는 이번 정리에서 뺍니다 — 정리 앞의 글이 git 에 남지 않습니다. (앞 %d개)" % (len(first), SHOW)] + first[:SHOW]
    if other:
        lines += ["정리 앞의 글을 git 에서 꺼낼 수 없는 노트 %d개도 이번 정리에서 뺍니다 — 볼트 안의 다른 git 저장소에 있거나, 링크이거나, git 이 고침을 보지 않게 해 둔 노트입니다. (앞 %d개)" % (len(other), SHOW)] + other[:SHOW]
    if max(len(first), len(other)) > SHOW:
        lines.append("빼는 노트 전부 보기: python3 -I -B %s left-out --vault %s --all" % (shlex.quote(os.path.abspath(__file__)), shlex.quote(vault)))
    return "\n".join(lines)


# ── 끝난 뒤 셈 ─────────────────────────────────────────────────────
Text = collections.namedtuple("Text", "body every prose urls")     # 본문의 낱말과 바깥 주소 · 앞머리까지 모든 낱말 · 본문에서 링크를 뺀 낱말 · 앞머리까지 모든 바깥 주소


def urls(text):
    """바깥 주소. 둘러싼 괄호나 따옴표, 뒤에 붙은 마침표는 정리하면서 바뀔 수 있어 뺀다"""
    return [u.rstrip(".,;:!?*_~") for u in re.findall(r"(?i)https?://[^\s<>()\[\]{}\"'`|]+", text)]


def read_words(text):
    """견줄 글. 노트끼리의 링크에서 자리와 폴더는 정리가 고치는 것이라 뺀다"""
    text = unicodedata.normalize("NFC", text)
    m = re.match(r"\ufeff?---[ \t]*\r?\n.*?^---[ \t]*$", text, re.S | re.M)

    def cut(t):
        t = re.sub(r"\]\([^)\n]*\)|https?://\S+", "] ", t)
        return re.sub(r"\[\[[^\]|#\n]*/", "[[", t).casefold()
    raw = text[m.end():] if m else text
    body = cut(raw)
    return Text(re.findall(r"\w+", body) + urls(raw), re.findall(r"\w+", cut(text)), re.findall(r"\w+", re.sub(r"\[\[[^\]\n]*\]\]", " ", body)), urls(text))


def runs(ws):
    """이어진 두 낱말(첫 낱말은 혼자)과 그 수"""
    return collections.Counter(hash(x) for x in zip([""] + ws, ws))


def share(want, have):
    """want 가운데 have 에 남은 몫(수까지 센다)"""
    total = sum(want.values())
    return sum(min(k, have[w]) for w, k in want.items() if w in have) / total if total else 0


def pair(old, new, look):
    """look(노트, 옛것인가) 가 같은 것끼리 하나에 하나씩 짝짓고 뺀다 — 같은 자리 · 같은 이름 · 나머지 차례로"""
    made = {}
    for near in (lambda p: p, os.path.basename, lambda p: ""):
        slots = collections.defaultdict(list)
        for n in sorted(new):
            slots[(near(n), look(n, False))].append(n)
        for o in sorted(old):
            free = slots.get((near(o), look(o, True)))
            if free:
                made[o] = free.pop()
        old -= set(made)
        new -= set(made.values())
    return made


def closest(old, new, olds, news):
    """옛 글이 가장 많이 남은 짝부터 하나에 하나씩. 지금 노트 하나를 옛 노트 둘이 차지하지 못하므로, 덮인 노트는 짝이 없이 남는다"""
    index, names = collections.defaultdict(list), collections.defaultdict(list)
    for o in old:
        for u in sorted(runs(olds[o].body))[:40]:   # 노트마다 40개만 골라 찾아보기를 만든다
            index[u].append(o)
        names[os.path.basename(o)].append(o)
    found = []
    for n in new:
        have, line = collections.Counter(news[n].body + news[n].urls), runs(news[n].every)
        line.update(runs(news[n].body))
        line.update(runs(news[n].urls))
        hits = collections.Counter(o for u in line for o in (index.get(u) or ()) if len(index[u]) <= 50)   # 어느 노트에나 있는 말로는 찾지 않는다
        near = {o for o, _ in hits.most_common(8)} | set(names.get(os.path.basename(n), ())[:50]) | ({n} & old)
        for o in near:
            want = olds[o].body
            kept = share(collections.Counter(want), have)
            alike = os.path.basename(n) == os.path.basename(o)
            if not alike and kept >= KEPT:       # 이름이 다르면 낱말이 이어진 꼴까지 같아야 한다 — 새 목차에 이름만 적힌 것과 가린다
                kept = min(kept, share(runs(want), line))
            if kept >= KEPT:
                found.append((round(kept, 3), len(want) / (len(news[n].every) + len(news[n].urls) or 1), n == o, alike, o, n))
    made, taken = {}, set()
    for *_, o, n in sorted(found, reverse=True):
        if o not in made and n not in taken:
            made[o] = n
            taken.add(n)
    old -= set(made)
    new -= taken
    return made


def texts(vault, shas):
    """{내용 번호: 글}"""
    out, raw, at = {}, git(vault, "cat-file", "--batch", data="".join(s + "\n" for s in shas).encode()), 0
    while at < len(raw):
        end = raw.index(b"\n", at)
        sha, _, size = raw[at:end].split()
        out[sha.decode()] = raw[end + 1:end + 1 + int(size)].decode("utf-8", "replace")
        at = end + 2 + int(size)
    return out


def closed(path):
    """있는데 읽지 못하는가(권한이 없는 파일이나 폴더)"""
    try:
        if stat.S_ISREG(os.stat(path).st_mode):
            with open(path, "rb") as fh:
                fh.read(1)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True
    return False


def present(vault, marks):
    """{지금 볼트의 노트: 내용 번호} · 그 가운데 git 이 무시하지 않는 것 · 읽지 못한 노트. 커밋한 그대로인 노트는 다시 읽지 않는다"""
    now = {}
    for row in rows(vault, "ls-files", "-s", "-z"):
        head, path = row.split("\t", 1)
        if head.startswith("100") and is_note(path) and path not in marks:
            now[path] = head.split()[1]
    seen = set(now) | {p for p in rows(vault, "ls-files", "-o", "--exclude-standard", "-z")}
    look = {p for p in rows(vault, "ls-files", "-m", "-d", "-z") if p in now}
    for p in look:                               # 고쳤거나, 지웠거나, 링크나 폴더로 바뀐 노트 — 옛 내용 번호를 믿지 않는다
        del now[p]
    look |= {p for p in rows(vault, "ls-files", "-o", "-z") if is_note(p)}
    dark = {p for p in look if closed(os.path.join(vault, p))}
    look = sorted(p for p in look - dark if os.path.isfile(os.path.join(vault, p)) and not os.path.islink(os.path.join(vault, p)))
    if look:
        root, prefix = (os.fsdecode(git(vault, "rev-parse", x)).rstrip("\r\n") for x in ("--show-toplevel", "--show-prefix"))
        ids = git(root, "hash-object", "--stdin-paths", data=b"".join(os.fsencode(prefix + p) + b"\n" for p in look)).decode().split()
        if len(ids) != len(look):
            raise Unmeasured("노트 %d개를 읽지 못함" % abs(len(look) - len(ids)))
        now.update(zip(look, ids))
    return now, seen, dark


def count(vault, tag):
    marks = hidden_from_git(vault)               # 시작할 때 뺀 노트
    before = {p: s for p, s in committed(vault, commit_of(vault, tag)).items() if p not in marks}
    if not before:
        raise Unmeasured("그때 이 폴더에 노트가 하나도 없었음 — 볼트 자리를 확인해 주세요")
    now, seen, dark = present(vault, marks)
    old, new = set(before), set(now)
    same = pair(old, new, lambda p, was: (before if was else now)[p])
    edited, unsure, olds, news = {}, {}, {}, {}
    if old:
        held = texts(vault, sorted({before[o] for o in old}))
        olds = {o: read_words(held[before[o]]) for o in old}
        for n in new:
            with open(os.path.join(vault, n), encoding="utf-8", errors="replace") as fh:
                news[n] = read_words(fh.read())
        unsure = {o: "본문에 견줄 글이 없음" for o in old if not olds[o].body}
        old -= set(unsure)
        edited = pair(old, new, lambda p, was: tuple((olds if was else news)[p].body))
        edited.update(closest(old, new, olds, news))
    whole, part = {before[o] for o in same}, {before[o] for o in edited}
    for o in old:
        if before[o] in whole | part:
            unsure[o] = "똑같은 글이던 노트가 줄었음 · " + ("같은 글은 다른 노트에 남아 있음" if before[o] in whole else "남은 노트도 내용이 바뀌었음")
        elif dark:
            unsure[o] = "읽지 못함" if o in dark else "읽지 못한 노트가 있어 모름(%s)" % sorted(dark)[0]
    gone = sorted(old - set(unsure))
    if sorted([*same, *edited, *gone, *unsure]) != sorted(before) or len({*same.values(), *edited.values()}) != len(same) + len(edited):
        raise Unmeasured("넷으로 나눈 것이 정리 전 노트 %d개와 맞지 않음" % len(before))
    check = {}
    for o, n in edited.items():
        want, why = collections.Counter(olds[o].prose), []
        lost, away = sum((want - collections.Counter(news[n].every)).values()), len(set(olds[o].urls) - set(news[n].urls))
        if lost >= 3 and lost > sum(want.values()) * (1 - WHOLE):
            why.append("글이 많이 줄어듦")
        if away:
            why.append("바깥 주소 %d개가 빠짐" % away)
        if why:
            check[n] = " · ".join(why)
    return {"total": len(before), "same": len(same), "edited": len(edited), "gone": gone, "unsure": unsure, "check": check, "added": len(new & seen - set(unsure))}


def say(vault, tag, c, every):
    cut, part = (None, "모두") if every else (SHOW, "앞 %d개" % SHOW)
    added = "새로 생긴 것은 %s." % ("%d개입니다" % c["added"] if c["added"] else "없습니다")
    if c["same"] == c["total"]:
        return "정리 전 노트 %d개가 모두 있습니다. %s" % (c["total"], added)
    bins = ((c["same"], "그대로 있습니다"), (c["edited"], "내용이 바뀌었습니다"), (len(c["gone"]), "글이 사라졌습니다"), (len(c["unsure"]), "확인하지 못했습니다"))
    out = ["정리 전 노트 %d개 가운데 %s %s" % (c["total"], " ".join("%d개는 %s." % x for x in bins if x[0]), added)]
    if c["edited"]:
        out.append("노트끼리의 링크가 빠진 것은 세지 않습니다. 볼트 안 그림과 프론트매터가 바뀐 것도 세지 않습니다.")
    if c["gone"]:
        first = c["gone"][0]
        out += ["글이 사라진 노트 %d개 — 지금 볼트에 짝이 되는 노트가 없습니다. 이름이 남아 있으면 다른 글로 덮였거나 잘린 것입니다. (%s)" % (len(c["gone"]), part)] + c["gone"][:cut]
        out += ["하나만 되찾으려면(다른 이름으로 저장하고, 있는 파일은 덮지 않습니다 · 다른 노트는 이름만 바꿔서):",
                "(set -C; git -C %s show %s > %s)" % (shlex.quote(vault), shlex.quote("%s:./%s" % (tag, first)), shlex.quote(os.path.join(vault, "되찾은 " + os.path.basename(first))))]
    for names, what in ((c["unsure"], "확인하지 못한 노트 %d개 — 남아 있는지 사라졌는지 말할 수 없습니다. 열어서 확인해 주세요. (%s)"), (c["check"], "살펴볼 노트 %d개 — 내용이 바뀐 노트 가운데 빠진 것이 있습니다. (%s)")):
        if names:
            out += [what % (len(names), part)] + ["%s — %s" % x for x in sorted(names.items())[:cut]]
    if not every and max(len(c["gone"]), len(c["unsure"]), len(c["check"])) > SHOW:
        out.append("이름 전부 보기: python3 -I -B %s count --vault %s --tag %s --all" % tuple(shlex.quote(x) for x in (os.path.abspath(__file__), vault, tag)))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="/km:reform apply 의 확인 둘(읽기만)")
    sub = ap.add_subparsers(dest="what", required=True)
    for name in ("left-out", "count"):
        p = sub.add_parser(name)
        p.add_argument("--vault", required=True)
        p.add_argument("--all", action="store_true")
        if name == "count":
            p.add_argument("--tag", required=True)
    a = ap.parse_args(argv)
    vault = os.path.abspath(os.path.expanduser(a.vault))
    try:
        if a.what == "left-out":
            text = left_out(vault, a.all)
            if text:
                print(text)
            return 0
        got = count(vault, a.tag)
        print(say(vault, a.tag, got, a.all))
        return 3 if got["gone"] or got["unsure"] or got["check"] else 0
    except Exception as e:                       # 무엇으로 멈추든 «모두 있음»으로 넘어가지 않게
        print("%s — %s: %s" % ("노트를 세지 못했습니다" if a.what == "count" else "확인하지 못했습니다", e.__class__.__name__, e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
