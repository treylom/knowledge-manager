#!/usr/bin/env python3
"""km_note_find.py — `/km:reform find`: 찾던 노트가 왜 안 나왔는지 보고, 허락한 것만 고치고, 색인을 다시 지어 같은 질문으로 다시 찾는다.

  km_note_find.py look --vault V --ask ask.txt --note note.txt                                              보기만 한다(볼트에 쓰지 않음)
  km_note_find.py fix  --vault V --ask ask.txt --note note.txt [--alias F] [--moc F] [--link F]             사용자가 고른 것만 · 고치기 전 사본을 남김
  km_note_find.py undo --at <사본 폴더>                                                                      고친 것을 되돌림(그 뒤에 사용자가 고친 노트는 그대로)

질문 · 노트 이름 · 별칭 · 노트 자리는 모두 한 줄짜리 파일로만 받는다(명령에 적지 않음).
FIND= ok(앞 5개 안에 있음) · low(없음 · 권할 것이 따라 나옴) · which(노트가 여럿) · missing · hidden(뺀 폴더) · unknown(뺀 폴더를 모름)
      · no-index · other-index(다른 볼트의 색인) · stale(색인이 노트보다 낡음) · unread(색인이 읽지 않는 파일) · no-words(찾을 낱말이 없음)
순위 = 로컬 본문 색인에서 /km:search 가 쓰는 것과 같은 찾기(km_fts5_ws.search_ws_uni)의 순위. 표준 라이브러리만 · 모델과 망 없음.
exit 0 = 됨 · 1 = 고치지 않음(FIX=no · 까닭) · 2 = 못 봄.
"""
import argparse
import contextlib
import difflib
import io
import json
import os
import re
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import km_fts5_ws as fts  # noqa: E402
import km_index  # noqa: E402
import km_swap  # noqa: E402 — 노트를 바꾸는 함수가 거기 하나 있다
from km_delegation_gate import is_moc_file, nfc, plain, scan_notes  # noqa: E402
from km_where import locked  # noqa: E402

TOP, DEEP = 5, 100   # 100 = 검색이 갈래마다 보는 깊이와 같아 순위가 같다
MAP = re.compile(r"(?i)(?:^|[-_ ])MOC$")
RELATED = re.compile(r"(?i)관련|연결|related|see also")
ODD_NAME = re.compile(r"[\[\]|#^]")
FM_LINES = 120       # km_fts5_ws.parse_markdown 이 머리말 끝을 찾는 폭


class No(Exception):
    """고칠 수 없는 까닭 — 이때 볼트는 그대로다. rows = 까닭 뒤에 더 찍을 줄 · by_hand = 사용자가 직접 고쳐야 하는 자리."""
    rows, by_hand = (), False


def one_line(path):
    with open(path, encoding="utf-8-sig") as f:
        rows = [x.strip() for x in f.read(20000).split("\n") if x.strip()]
    if len(rows) != 1:
        raise ValueError("%s 에 한 줄만 있어야 합니다" % os.path.basename(path))
    return nfc(rows[0])


def stem(rel):
    return os.path.splitext(os.path.basename(nfc(rel)))[0]


def squeeze(s):
    return re.sub(r"[\s_-]+", "", nfc(s)).lower()


class Vault:
    def __init__(self, path):
        self.root = os.path.abspath(os.path.expanduser(path))
        if not os.path.isdir(self.root):
            raise ValueError("볼트 폴더가 없음: %s" % self.root)
        self.names = scan_notes(self.root)
        self.db = km_index.db_for(fts, self.root)
        self.skip, self.why = fts.exclude_state(self.root, self.db)
        self.rows = None

    def hidden(self, rel):
        return fts.is_hidden(rel, self.root, self.skip)

    def named(self, text):
        """사용자가 말한 노트 → 볼트에 적힌 자리들. 자리 그대로 → 이름 그대로 → 띄어쓰기 · 대소문자만 다른 이름 → 그 말이 든 이름."""
        want = re.sub(r"(?i)\.md$", "", text.replace("\\", "/").strip("/"))
        for same in (lambda r: nfc(r)[:-3] == want, lambda r: stem(r) == want, lambda r: squeeze(stem(r)) == squeeze(want), lambda r: squeeze(want) and squeeze(want) in squeeze(stem(r))):
            got = [r for r in self.names if same(r)]
            if got:
                return got
        return []

    def index_state(self):
        ok, reason, meta = fts.validate_db(self.db)
        if not ok:
            return "no-index"
        self.rows = {nfc(k): v for k, v in (fts.load_scan_rows(self.db) or {}).items()}
        if fts.other_vault(self.db, self.root):
            return "other-index"
        self.built = fts.index_built_at(self.db, meta)[0] or 0
        return ""

    def fresh(self, rel):
        """그 노트가 색인에 지금 글로 들어 있나."""
        st, row = os.stat(os.path.join(self.root, rel)), self.rows.get(nfc(rel))
        return bool(row) and (row[0], row[1]) == (st.st_mtime_ns, st.st_size) if self.rows else st.st_mtime < self.built

    def rank(self, ask):
        return [nfc(h[0]) for h in fts.search_ws_uni(self.db, ask, top_k=DEEP, excludes=self.skip)]

    def refresh(self):
        """색인을 앞에서 다시 짓는다(뺀 폴더는 그대로 뺀다) → "" 또는 못 한 까닭."""
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            was = fts.written_exclude_dirs(self.root)
            have, why = km_index.current_excludes(fts, self.db, self.root)
            bad = km_index.do_build(fts, self.root, self.db, have, "lines", why=why, was=was)
        return said.getvalue().strip().splitlines()[-1] if bad else ""


def place(ranks, rel):
    return ranks.index(nfc(rel)) + 1 if nfc(rel) in ranks else 0


def shown(n):
    return str(n) if n else "없음"


def text_of(v, rel):
    full = os.path.join(v.root, rel)
    if os.path.islink(full) or os.path.commonpath([os.path.realpath(v.root), os.path.realpath(full)]) != os.path.realpath(v.root):
        raise No("링크 파일이라 고치지 않습니다: %s" % nfc(rel))
    with open(full, "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        raise No("UTF-8 글이 아니라 고치지 않습니다: %s" % nfc(rel))
    if text.startswith("﻿"):
        raise No("파일 맨 앞에 보이지 않는 표시(BOM)가 있어 고치지 않습니다: %s" % nfc(rel))
    return raw, text


def link_line(v, rel):
    name = stem(rel)
    if ODD_NAME.search(nfc(rel)):
        return ""
    return "- [[%s]]" % name if sum(stem(r) == name for r in v.names) == 1 else "- [[%s|%s]]" % (nfc(rel)[:-3], name)


def points_at(target, rel):
    target = re.sub(r"(?i)\.md$", "", nfc(target).strip()).lower()
    return target == nfc(rel)[:-3].lower() or target == stem(rel).lower()


def linkers(v, rel):
    """그 노트를 가리키는 노트들(뺀 폴더 · 구조 문서 말고)."""
    return [p for p, row in v.rows.items() if p != nfc(rel) and any(points_at(t, rel) for t in json.loads(row[4])) and not structure(p) and not v.hidden(p)]


def structure(rel):
    return nfc(rel).lower().startswith("000-start-here/")


def is_map(v, rel):
    return bool(MAP.search(stem(rel))) or is_moc_file(os.path.join(v.root, rel))


def map_for(v, rel, ranks):
    """넣을 목차 노트 하나 — 같은 폴더 → 위 폴더들 → 이 질문에 가장 먼저 나온 목차 노트."""
    here = os.path.dirname(rel)
    while True:
        got = [r for r in v.names if os.path.dirname(r) == here and r != rel and not structure(r) and not v.hidden(r) and is_map(v, r)]
        if got:
            return min(got, key=lambda r: (place(ranks, r) or DEEP + 1, r))
        if not here:
            break
        here = os.path.dirname(here)
    disk = {nfc(r): r for r in v.names}
    return next((disk[p] for p in ranks if p in disk and p != nfc(rel) and MAP.search(stem(p)) and not structure(p)), "")


def look(v, ask, note):
    out = []
    say = lambda k, x: out.append("%s=%s" % (k, plain(nfc(str(x)))))
    found = [r for r in v.named(note)]
    if not found:
        say("FIND", "missing")
        say("FIND_VAULT", v.root)
        return out
    if v.why:
        say("FIND", "unknown")
        say("FIND_WHY", v.why)
        return out
    if len(found) > 1:
        say("FIND", "which")
        for r in found[:10]:
            say("FIND_NOTE", r)
        if len(found) > 10:
            say("FIND_MORE", len(found) - 10)
        return out
    rel = found[0]
    if v.hidden(rel):
        say("FIND", "hidden")
        say("FIND_NOTE", rel)
        for d in v.skip:
            if fts.is_excluded(nfc(rel), [d]):
                say("FIND_FOLDER", d)
        return out
    state = v.index_state()
    if not state and os.path.islink(os.path.join(v.root, rel)):
        state = "unread"
    if not state and not v.fresh(rel):
        state = "stale"
    if state:
        say("FIND", state)
        say("FIND_NOTE", rel)
        if state == "other-index":
            say("FIND_WHY", fts.other_vault(v.db, v.root))
        return out
    words = fts.extract_query_terms(ask, fts.prepare_config())
    if not any(words):
        say("FIND", "no-words")
        return out
    ranks = v.rank(ask)
    at = place(ranks, rel)
    say("FIND", "ok" if 0 < at <= TOP else "low")
    say("FIND_NOTE", rel)
    say("FIND_RANK", shown(at))
    for p in ranks[:TOP]:
        say("FIND_TOP", p)
    if 0 < at <= TOP:
        return out
    with open(os.path.join(v.root, rel), "rb") as f:
        text = nfc(f.read().decode("utf-8", "replace"))
    title = fts.parse_markdown(nfc(rel), text)[0].lower()
    absent = [w for w in words[0] if w.lower() not in title]
    lacks = [w for w in absent if w.lower() not in text.lower()]
    if lacks:
        say("FIND_LACKS", " · ".join(lacks))
    if len(absent) > len(lacks):
        say("FIND_BODY_ONLY", " · ".join(w for w in absent if w not in lacks))
    if absent:
        say("FIND_ALIAS", " ".join(absent[:5]))
    line, froms = link_line(v, rel), linkers(v, rel) if v.rows else []
    disk = {nfc(r): r for r in v.names}
    if line:
        say("FIND_LINE", line)
        moc = "" if any(p in disk and is_map(v, disk[p]) for p in froms) else map_for(v, rel, ranks)
        if moc:
            say("FIND_MOC", moc)
        near = "" if any(p in disk and not is_map(v, disk[p]) for p in froms) else next((p for p in ranks if p in disk and p != nfc(rel) and not structure(p) and not is_map(v, disk[p])), "")
        if near:
            say("FIND_LINK", near)
    return out


# ── 고치기 ────────────────────────────────────────────────────────
def add_alias(rel, text, alias):
    """머리말에 별칭 한 줄을 더한 글. 다른 글자는 그대로 둔다."""
    old = fts.parse_markdown(nfc(rel), text)
    if alias.lower() in (t.lower() for t in old[0].split(" | ")):
        return text
    rows = text.splitlines(keepends=True)
    nl = "\r\n" if rows and rows[0].endswith("\r\n") else "\n"
    item = '- "%s"' % alias
    if not rows or rows[0] not in ("---\n", "---\r\n"):
        new = "---" + nl + "aliases:" + nl + "  " + item + nl + "---" + nl + nl + text
    else:
        end = next((i for i in range(1, min(len(rows), FM_LINES)) if rows[i].strip() in ("---", "...")), None)
        if end is None:
            raise No("머리말이 %d줄 안에서 끝나지 않아 고치지 않습니다: %s" % (FM_LINES, nfc(rel)))
        keys = [(i, m) for i in range(1, end) for m in [re.match(r"(?i)(alias(?:es)?)(\s*:)[ \t]*(.*?)[ \t]*(?=\r?\n)", rows[i])] if m]
        at, m = next(((i, m) for i, m in keys if m[1].lower() == "aliases"), keys[0] if keys else (None, None))
        if at is None:
            rows.insert(end, "aliases:" + nl + "  " + item + nl)
        elif re.fullmatch(r"\[.*\]", m[3]):
            inside = m[3][1:-1].strip()
            rows[at] = m[1] + m[2] + " [" + (inside.rstrip(", ") + ", " if inside else "") + '"%s"]' % alias + nl
        elif m[3].startswith(("[", "{", "|", ">", "&", "*", "#")):
            raise No("별칭이 여러 줄에 걸쳐 있거나 드문 꼴이라 고치지 않습니다: %s" % nfc(rel))
        elif m[3] in ("", "~", "null", '""', "''"):
            last, gap = at, "  "
            for i in range(at + 1, end):
                got = re.match(r"([ \t]*)- ", rows[i])
                if got:
                    last, gap = i, got[1]
                elif rows[i].strip():
                    break
            rows[at] = m[1] + ":" + nl if m[3] else rows[at]
            rows.insert(last + 1, gap + item + nl)
        else:
            rows[at] = m[1] + ":" + nl + "  - " + m[3] + nl + "  " + item + nl
        new = "".join(rows)
    now, same = fts.parse_markdown(nfc(rel), new), lambda s: s.strip().splitlines()   # 줄 끝(CRLF)만 다른 것은 같은 글
    if now[0] != old[0] + " | " + alias or [*map(same, now[2:5])] != [*map(same, old[2:5])]:
        raise No("머리말을 안전하게 고칠 수 없습니다: %s" % nfc(rel))   # 별칭 말고 다른 것이 달라지면 쓰지 않는다
    return new


def head_end(rows):
    """머리말을 닫는 줄의 차례 · 머리말이 없으면 -1."""
    return next((i for i, row in enumerate(rows[1:], 1) if row.strip() in ("---", "...")), 0) if rows and rows[0].strip() == "---" else -1


def add_line(text, line, heading=None):
    """목록 한 줄을 더한 글. heading 이 없으면(목차 노트) 링크 목록이 가장 긴 절의 끝에, 있으면(관련 노트) 그런 제목 절의 목록 끝에. 그런 자리가 없으면 맨 끝에."""
    rows = text.splitlines(keepends=True)
    nl = "\r\n" if rows and rows[0].endswith("\r\n") else "\n"
    spots, cur, fence = [], None, ""
    head = head_end(rows)
    for i, row in enumerate(rows):
        if i <= head:   # 머리말의 칸에도 링크 목록이 있을 수 있다
            continue
        elif fence:   # 연 것과 같은 글자로, 같거나 더 길게 닫는다
            fence = "" if re.fullmatch(re.escape(fence) + re.escape(fence[0]) + "*", row.strip()) else fence
            continue
        elif re.match(r"\s*(```|~~~)", row):
            fence = re.match(r"`+|~+", row.strip())[0]
        elif re.match(r"#{1,6}\s", row):
            cur = None
            if heading is None or heading.search(row):
                spots.append([0, i])
                cur = spots[-1]
        elif re.match(r"[-*+] .*\[\[", row):
            if cur is None and heading is None and not spots:
                spots.append([0, i])
                cur = spots[-1]
            if cur is not None:
                cur[0], cur[1] = cur[0] + 1, i
    best = max(spots, key=lambda s: s[0], default=None)
    if best and best[0]:
        at = best[1]
        mark = rows[at][0]
        for i in range(at + 1, len(rows)):   # 그 항목에 딸린 들여 쓴 줄과, 빈 줄 없이 이어 쓴 글까지는 그 항목의 것이다
            if rows[i].strip():
                if rows[i][0] not in " \t" and (not rows[i - 1].strip() or re.match(r"[-*+>|#`~%<$]|\d+[.)]", rows[i])):
                    break
                at = i
        rows[at] = rows[at] if rows[at].endswith("\n") else rows[at] + nl
        rows.insert(at + 1, mark + line[1:] + nl)
        return "".join(rows)
    tail = "" if not text or text.endswith("\n") else nl
    return text + tail + (nl if text else "") + ("## 관련 노트" + nl + nl if heading else "") + line + nl


def with_line(rel, text, line, heading=None):
    """add_line 의 글을 다시 견주어 본 것 — 본문에 그 한 줄(새로 만든 절이면 그 제목까지)만 더해지고 다른 줄은 차례까지 그대로일 때만."""
    new = add_line(text, line, heading)
    old, now = ([r.rstrip() for r in t.splitlines() if r.strip()] for t in (text, new))
    more = len(now) - len(old)
    at = next((i for i, (a, b) in enumerate(zip(old, now)) if a != b), len(old))
    put, rest = now[at:at + more], now[at + more:]
    if more < 1 or rest != old[at:] or [r[1:] for r in put[-1:]] != [line[1:]] or put[:-1] not in ([], ["## 관련 노트"]) or at <= head_end(old) or rest and rest[0][0] in " \t":
        raise No("그 노트에 한 줄을 안전하게 더할 수 없습니다: %s" % nfc(rel))
    return new


def other_names(v, rel):
    """다른 노트의 이름과 별칭(소문자) → 그 자리."""
    out = {stem(r).lower(): r for r in v.names if r != rel and not v.hidden(r)}
    for p, row in (v.rows or {}).items():
        if p != nfc(rel) and "alias" in row[3].lower() and not v.hidden(p):
            out.update({t.lower(): p for t in fts.parse_markdown(p, row[3])[0].split(" | ")})
    return out


digest = km_swap.digest


def write_note(root, rel, raw, new):
    """노트의 글을 raw 에서 new 로 → 남긴 앞 파일들. 만든 날(Obsidian 의 차례)과 색 표시는 옮긴다(km_swap.dress)."""
    full = os.path.realpath(os.path.join(root, rel))
    with locked(full):   # 두 창이 한 노트를 함께 고쳐도 뒤의 것이 앞의 것을 보고 멈춘다
        how, kept = km_swap.swap(full, new, lambda b: b == raw, root)
    if how == "done":
        return [kept] if kept else []
    if how == "no":
        e = No("이 디스크나 컴퓨터에서는 있는 노트를 안전하게 바꿀 수 없어 손대지 않았습니다. 아래 줄을 노트에 직접 넣으세요: %s" % nfc(rel))
        e.by_hand = True
        raise e
    e = No("그 사이에 노트가 바뀌어 고치지 않습니다: %s" % nfc(rel))
    e.rows = [_kept(root, kept)] if kept else ()
    raise e


def _kept(root, path):
    """앞 파일을 남긴 자리 한 줄."""
    km_swap.told(path)
    return "FIX_KEPT=" + plain(nfc(os.path.relpath(path, os.path.realpath(root))))


def earlier(root, once=True):
    """앞서 남긴 파일 가운데 그 뒤에 달라진 것을 알리는 줄들. 지우거나 옮기지 않는다. once = 다음에는 다시 말하지 않게 적어 둔다."""
    got = km_swap.changed(root)
    if once:
        km_swap.told(*[path for _, path in got])
    return ["FIX_LATE=" + plain(nfc(text)) for text, _ in got]


def added(raw, new):
    """고치면 달라지는 줄들."""
    old = raw.decode("utf-8").splitlines()
    return [r[2:] for r in difflib.ndiff(old, new.decode("utf-8").splitlines()) if r.startswith("+ ") and r[2:].strip()]


def fix(v, ask, note, alias, moc, link):
    found = v.named(note)
    if len(found) != 1:
        raise No("노트가 %s" % ("없습니다" if not found else "여럿입니다"))
    rel = found[0]
    if v.why:
        raise No("어느 폴더를 빼야 하는지 모릅니다: %s" % v.why)
    if v.hidden(rel):
        raise No("검색에서 뺀 폴더의 노트입니다: %s" % nfc(rel))
    indexed = not v.index_state()
    todo = {}
    if alias:
        if not 2 <= len(alias) <= 60 or re.search(r"[\x00-\x1f\x7f\",\\\[\]{}|#`]", alias) or alias != alias.strip("' "):
            raise No("별칭은 2~60자이고 쉼표 · 큰따옴표 · 대괄호 · # · | 같은 글자가 없어야 합니다")
        whose = other_names(v, rel).get(alias.lower())
        if whose:
            raise No("«%s»은(는) 다른 노트의 이름이거나 별칭입니다: %s" % (alias, nfc(whose)))
        todo[rel] = lambda t: add_alias(rel, t, alias)
    for path, head in ((moc, None), (link, RELATED)):
        if not path:
            continue
        got = [r for r in v.names if nfc(r) == path]
        line = link_line(v, rel)
        if not got or got[0] == rel or v.hidden(got[0]):
            raise No("볼트에서 고칠 수 있는 노트가 아닙니다: %s" % path)
        if not line:
            raise No("이름에 [ ] | # ^ 가 있어 링크를 만들 수 없습니다: %s" % nfc(rel))
        todo[got[0]] = lambda t, r=got[0], head=head: t if any(points_at(x, rel) for x in fts.SCAN_WIKILINK.findall(nfc(t))) else with_line(r, t, line, head)
    if not todo:
        raise No("고칠 것을 하나도 받지 않았습니다")
    plan = []
    for r, change in todo.items():
        raw, text = text_of(v, r)
        if not os.access(os.path.join(v.root, r), os.W_OK):
            raise No("쓰기가 막힌 노트입니다: %s" % nfc(r))
        new = change(text).encode("utf-8")
        if new != raw:
            plan.append((r, raw, new))
    if not plan:
        return ["FIX=same"]
    before = v.rank(ask) if indexed else []
    near = list(dict.fromkeys([p for p in before[:10] + (v.rank(alias)[:10] if indexed and alias else []) if p != nfc(rel)]))[:15]
    own = {p: place(v.rank(stem(p)), p) for p in near}
    keep = os.path.join(os.path.dirname(os.path.abspath(v.db)), "note-find", time.strftime("%Y%m%d-%H%M%S-") + os.urandom(3).hex())
    os.makedirs(keep, mode=0o700)
    with open(os.path.join(keep, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"vault": v.root, "files": [{"rel": r, "copy": "%d.md" % i, "after": digest(new)} for i, (r, _, new) in enumerate(plan)]}, f, ensure_ascii=False)
    for i, (_, raw, _) in enumerate(plan):
        with open(os.path.join(keep, "%d.md" % i), "xb") as f:
            f.write(raw)
    done, kept = [], []
    try:
        for r, raw, new in plan:
            kept += write_note(v.root, r, raw, new)
            done.append((r, raw, new))
    except (No, OSError) as e:
        stop = e if isinstance(e, No) else No("노트를 쓰지 못했습니다: %s" % (e.strerror or type(e).__name__))
        stop.rows = list(stop.rows)
        if stop.by_hand:
            stop.rows += ["FIX_LINE=" + plain(nfc(r) + " · " + x) for r, raw, new in plan for x in added(raw, new)]
        for r, raw, new in done:      # 앞에서 고친 것을 되돌린다. 하나가 안 되어도 나머지는 마저 되돌린다
            try:
                kept += write_note(v.root, r, new, raw)
            except (No, OSError):
                stop.rows.append("FIX_LEFT=" + plain(nfc(r)))
        km_swap.told(*kept)
        raise stop
    out = ["FIX=done"] + ["FIX_CHANGED=" + plain(nfc(r)) for r, _, _ in plan] + [_kept(v.root, p) for p in kept]
    if not indexed:
        out.append("FIX_INDEX=none")
    else:
        bad = v.refresh()
        out.append("FIX_INDEX=" + (plain("못 지음 — " + bad) if bad else "ok"))
        if not bad:
            after = v.rank(ask)
            out.append("FIX_RANK=%s → %s" % (shown(place(before, rel)), shown(place(after, rel))))
            out += ["FIX_TOP=" + plain(p) for p in after[:TOP]]
            for p, was in own.items():
                now = place(v.rank(stem(p)), p)
                if was == 1 != now or 0 < was <= TOP and not 0 < now <= TOP:
                    out.append(plain("FIX_PUSHED=%s · 제 이름으로 찾을 때 %d위 → %s" % (p, was, "%d위" % now if now else "없음")))
    return out + ["FIX_UNDO=" + keep]


def undo(keep):
    with open(os.path.join(keep, "manifest.json"), encoding="utf-8") as f:
        m = json.load(f)
    out, n = [], 0
    v = Vault(m["vault"])
    for x in m["files"]:
        try:
            raw, _ = text_of(v, x["rel"])
        except (No, OSError):
            raw = b""
        if digest(raw) != x["after"]:
            out.append("UNDO_KEPT=" + plain(nfc(x["rel"])))
            continue
        with open(os.path.join(keep, os.path.basename(x["copy"])), "rb") as f:
            back = f.read()
        try:
            out += [_kept(v.root, p) for p in write_note(v.root, x["rel"], raw, back)]
        except (No, OSError) as e:
            out += ["UNDO_KEPT=" + plain(nfc(x["rel"]) + " · " + str(e)), *getattr(e, "rows", ())]
            continue
        n += 1
        out.append("UNDO_DONE=" + plain(nfc(x["rel"])))
    if n and fts.validate_db(v.db)[0]:
        bad = v.refresh()
        out.append("FIX_INDEX=" + (plain("못 지음 — " + bad) if bad else "ok"))
    return ["UNDO=" + ("done" if n else "none")] + out + earlier(v.root)


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="찾던 노트가 안 나올 때 — 보기 · 고치기 · 되돌리기")
    sub = ap.add_subparsers(dest="do", required=True)
    for name in ("look", "fix"):
        p = sub.add_parser(name)
        for k in ("vault", "ask", "note"):
            p.add_argument("--" + k, required=True)
        if name == "fix":
            for k in ("alias", "moc", "link"):
                p.add_argument("--" + k, metavar="FILE")
    sub.add_parser("undo").add_argument("--at", required=True)
    a = ap.parse_args(argv)
    try:
        if a.do == "undo":
            out = undo(os.path.abspath(a.at))
        elif a.do == "look":
            out = look(Vault(a.vault), one_line(a.ask), one_line(a.note)) + earlier(a.vault, once=False)
        else:
            try:
                words = [one_line(getattr(a, k)) if getattr(a, k) else "" for k in ("alias", "moc", "link")]
            except ValueError as e:
                raise No(str(e))
            out = fix(Vault(a.vault), one_line(a.ask), one_line(a.note), *words) + earlier(a.vault)
    except No as e:
        print("\n".join(["FIX=no — " + plain(str(e)), *e.rows]))
        return 1
    except (OSError, ValueError, KeyError) as e:
        print("FIND=못 봄 — " + plain(str(e)))
        return 2
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
