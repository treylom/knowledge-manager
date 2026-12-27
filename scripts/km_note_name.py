#!/usr/bin/env python3
"""km_note_name.py — 저장하려는 노트의 파일 이름이 그 폴더에서 쓰는 이름 모양과 다르면 알맞은 이름을 하나 권한다. 읽기만 한다(이름을 바꾸거나 저장을 막지 않는다).

  km_note_name.py --vault V --from place.txt [place-2.txt …] [--config km-config.json …]   저장하기 전 — 자리(볼트 상대 «폴더/이름.md»)는 파일로만 받는다
  km_note_name.py --vault V --run <기록 폴더>                [--config …]                    /km:bulk 가 끝난 뒤 — 새로 넣은 노트 가운데 몇 개가 다른지 한 줄

이름 모양 = 설정 storage.obsidian.noteName(예: "YYYY-MM-DD 제목" · false 면 말하지 않음) → 없으면 같은 폴더의 노트들이 뚜렷하게 따르는 모양.
뚜렷하게 = 다섯 이상이고 열에 여덟 이상이 같음. 보는 것은 둘뿐이다: 날짜의 자리와 꼴 · 낱말 사이의 글자(빈칸 - _). 애매하면 말하지 않는다.
찍는 줄(자리마다): NAME=ok | NAME=quiet(<까닭>) | NAME=suggest + NAME_NOW · NAME_TRY · NAME_WHY
exit 0 = 봄(말할 것이 없어도) · 2 = 못 봄(볼트나 자리 파일이 없음). 표준 라이브러리만(파이썬 3.9 이상).
"""
import argparse
import collections
import datetime
import json
import os
import re
import sys
import unicodedata

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from km_config import at, read_config  # noqa: E402
from km_delegation_gate import plain  # noqa: E402

LEAST, SHARE = 5, 0.8
DATES = (("YYYY-MM-DD-HHmm", r"\d{4}-\d\d-\d\d-\d{4}", "%Y-%m-%d-%H%M"), ("YYYY-MM-DD", r"\d{4}-\d\d-\d\d", "%Y-%m-%d"), ("YYYY.MM.DD", r"\d{4}\.\d\d\.\d\d", "%Y.%m.%d"),
         ("YYYY_MM_DD", r"\d{4}_\d\d_\d\d", "%Y_%m_%d"), ("YYYYMMDD", r"(?:19|20)\d{6}", "%Y%m%d"), ("YYMMDD", r"\d{6}", "%y%m%d"))
GAP = r"(?:\s*[-_.·]\s*|\s+)"
NUMBERED = re.compile(r"\d{1,3}(?:[-.]\d{1,3})*[\s._-]+(?=\D)")
GUIDE = re.compile(r"(?i)(?:readme|index)$|(?:.*[-_ ])?MOC(?:[-_ ]|$)")   # 폴더를 안내하는 노트 — 이름 모양을 따르지 않아도 된다
SPOKEN = {" ": "빈칸", "-": "-", "_": "_"}
Name = collections.namedtuple("Name", "place form gap date title")   # place: 앞 · 뒤 · 홀로(날짜뿐) · ""(날짜 없음)


def nfc(s):
    return unicodedata.normalize("NFC", s)


def read_date(form, text):
    try:
        return datetime.datetime.strptime(text, next(f for n, _, f in DATES if n == form))
    except ValueError:
        return None


def split(stem):
    """이름 → 날짜의 자리 · 꼴 · 제목과의 사이 · 날짜 · 제목."""
    for form, rx, _ in DATES:
        for place, whole in (("홀로", "(?P<d>%s)" % rx), ("앞", "(?P<d>%s)(?P<g>%s)(?P<t>.+)" % (rx, GAP)), ("뒤", "(?P<t>.+?)(?P<g>%s)(?P<d>%s)" % (GAP, rx))):
            m = re.fullmatch(whole, stem)
            day = m and read_date(form, m["d"])
            if day:
                got = m.groupdict()
                return Name(place, form, got.get("g", ""), day, got.get("t", ""))
    return Name("", "", "", None, stem)


def between(title):
    """낱말 사이의 글자 — 한 낱말이면 "" · 빈칸이 하나라도 있으면 빈칸."""
    title = NUMBERED.sub("", title, count=1) if NUMBERED.match(title) else title
    return " " if re.search(r"\s", title) else max("-_", key=title.strip("-_").count) if re.search("[-_]", title.strip("-_")) else ""


def habit(names):
    """같은 폴더의 이름들이 뚜렷하게 따르는 모양 → (날짜 모양 | None, 낱말 사이 | "", 까닭들) · 번호나 날짜뿐인 이름을 쓰는 폴더면 None."""
    rows = [split(n) for n in names]
    if len(rows) < LEAST:
        return None
    if sum(bool(NUMBERED.match(r.title)) for r in rows) * 2 > len(rows) or sum(r.place == "홀로" for r in rows) * 2 > len(rows):
        return None                                       # 다음 번호나 날짜를 지어 줄 수 없다
    why, dated, gap = [], None, ""
    top, n = collections.Counter((r.place, r.form, r.gap) for r in rows).most_common(1)[0]
    if top[0] in ("앞", "뒤") and n >= SHARE * len(rows):
        dated = top
        why.append("이 폴더의 노트 %d개 가운데 %d개가 «%s» 모양입니다" % (len(rows), n, "%s%s제목" % top[1:] if top[0] == "앞" else "제목%s%s" % (top[2], top[1])))
    many = [b for b in (between(r.title) for r in rows) if b]
    if len(many) >= LEAST:
        c, n = collections.Counter(many).most_common(1)[0]
        if n >= SHARE * len(many):
            gap = c
            why.append("낱말이 둘 이상인 이름 %d개 가운데 %d개가 낱말 사이에 «%s»를 씁니다" % (len(many), n, SPOKEN[c]))
    return dated, gap, why


def respace(title, gap):
    """낱말 사이를 gap 으로. 붙임표가 낱말의 일부일 수 있으면(하나뿐 · 숫자 옆) 그대로 둔다."""
    now = between(title)
    if not gap or not now or now == gap or now != " " and "-" in title and "_" in title:   # 둘이 섞이면 하나는 낱말의 일부다(아이디 · 전화번호)
        return title
    if now == "-":
        spots = re.findall(r"(?<=[^\W\d_])-(?=[^\W\d_])", title)
        return re.sub(r"(?<=[^\W\d_])-(?=[^\W\d_])", gap, title) if len(spots) >= 2 and len(spots) == title.count("-") else title
    return re.sub(r"\s+" if now == " " else "_+", gap, re.sub(r"\s+([-_])\s+", lambda m: gap if gap == m[1] else m[0], title))


def written(form, day):
    return day.strftime(next(f for n, _, f in DATES if n == form))


def by_habit(stem, names, now):
    """→ (권할 이름 | None, 까닭)"""
    seen = habit(names)
    if seen is None:
        return None, ""
    dated, gap, why = seen
    old = split(stem)
    if old.place == "홀로":
        return None, ""
    title, said = respace(old.title, gap), []
    if title != old.title:
        said.append(why[-1])
    place, form, sep, day = old.place, old.form, old.gap, old.date
    if dated and (place, form, sep) != dated and (day or not re.match(r"\d+[-_. ]", title)):   # 번호나 해로 시작하는 이름에는 날짜를 보태지 않는다
        (place, form, sep), day = dated, day or now
        said.insert(0, why[0])
    if not said:
        return None, ""
    new = title if not place else written(form, day) + sep + title if place == "앞" else title + sep + written(form, day)
    return new, " · ".join(said)


TOKENS = (("YYYY", r"\d{4}", "%Y"), ("YY", r"\d\d", "%y"), ("MM", r"\d\d", "%m"), ("DD", r"\d\d", "%d"), ("HHmm", r"\d{4}", "%H%M"))


def by_setting(stem, shape, now):
    """설정에 적은 모양 → (권할 이름 | None, 까닭) · 제목 자리가 하나가 아니면 ValueError."""
    parts = re.split(r"(YYYY|YY|MM|DD|HHmm|제목|title)", nfc(shape))
    if sum(p in ("제목", "title") for p in parts) != 1:
        raise ValueError
    known = {t: (rx, f) for t, rx, f in TOKENS}
    if re.fullmatch("".join("(.+)" if p in ("제목", "title") else known[p][0] if p in known else re.escape(p) for p in parts), stem):
        return None, ""
    old = split(stem)
    if not old.title:
        return None, ""
    day = old.date or now
    return "".join(old.title if p in ("제목", "title") else day.strftime(known[p][1]) if p in known else p for p in parts), "설정에 적은 이름 모양이 «%s»입니다" % shape


def setting(configs):
    """설정의 이름 모양 — 글이면 그 모양 · false 면 False · 안 적었거나 못 읽으면 None."""
    for path in configs:
        try:
            v = at(read_config(path), "storage", "obsidian", "noteName")
        except (OSError, ValueError):
            continue
        if v is False or isinstance(v, str) and v.strip():
            return v if v is False else v.strip()
    return None


def look(vault, rel, shape, now, new=()):
    """자리 하나 → (상태, 권할 자리, 까닭) · new = 이번에 함께 넣은 자리들(버릇을 셀 때 뺀다)."""
    folder, stem = os.path.split(nfc(rel))
    stem = stem[:-3]
    real = os.path.realpath(os.path.join(vault, folder))
    if os.path.commonpath([os.path.realpath(vault), real]) != os.path.realpath(vault):
        return "quiet(볼트 밖)", "", ""
    if shape is False:
        return "quiet(설정에서 끔)", "", ""
    if GUIDE.match(stem):
        return "quiet(목차 노트)", "", ""
    try:
        there = {nfc(e.name) for e in os.scandir(real) if e.name.lower().endswith(".md")}
    except OSError:
        there = set()                                      # 새 폴더
    low, new = {x.lower() for x in there}, {os.path.basename(nfc(x)).lower() for x in new if os.path.dirname(nfc(x)) == folder}
    if stem.lower() + ".md" in low and not new:
        return "quiet(이미 있는 노트)", "", ""
    names = [x[:-3] for x in there if x[0] not in "._" and x.lower() not in new and not GUIDE.match(x[:-3])]
    try:
        try_, why = by_setting(stem, shape, now) if shape else by_habit(stem, names, now)
    except ValueError:
        return "quiet(설정 noteName 에 «제목» 자리가 하나 있어야 함)", "", ""
    if not try_ or try_ == stem:
        return "ok", "", ""
    if try_.lower() + ".md" in low:
        return "quiet(권할 이름의 노트가 이미 있음)", "", ""
    return "suggest", os.path.join(folder, try_ + ".md"), why


def places(files):
    rows = []
    for path in files:
        with open(path, encoding="utf-8-sig") as f:
            rows += [x.strip().replace("\\", "/") for x in f.read(20000).splitlines() if x.strip()]
    if not rows or any(not x.lower().endswith(".md") or x.startswith("/") for x in rows):
        raise ValueError("저장할 자리(볼트 상대 «폴더/이름.md»)를 한 줄에 하나씩 적은 파일이 있어야 합니다")
    return rows


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="저장할 노트의 이름 모양 보기(읽기만)")
    ap.add_argument("--vault", required=True)
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--from", dest="files", nargs="+", metavar="FILE")
    what.add_argument("--run", help="/km:bulk 의 기록 폴더")
    ap.add_argument("--config", action="append", default=[])
    a = ap.parse_args(argv)
    vault, now = os.path.abspath(os.path.expanduser(a.vault)), datetime.datetime.now()
    try:
        if not os.path.isdir(vault):
            raise ValueError("볼트 폴더가 없음: %s" % vault)
        if a.run:
            with open(os.path.join(a.run, "run.json"), encoding="utf-8") as f:
                rows = [t["note_path"] for t in json.load(f)["tasks"] if os.path.isfile(os.path.join(vault, t["note_path"]))]
        else:
            rows = places(a.files)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print("NAME=못 봄 — %s" % plain(str(e)), file=sys.stderr)
        return 2
    shape = setting(a.config or ["km-config.json", os.path.join(vault, "km-config.json")])
    found = [(rel, *look(vault, rel, shape, now, rows if a.run else ())) for rel in rows]
    if a.run:
        n = sum(x[1] == "suggest" for x in found)
        print("NAME=suggest\n이름 모양: 넣은 노트 %d개 가운데 %d개의 이름이 그 폴더에서 쓰던 모양과 다릅니다(이름은 바꾸지 않았습니다)" % (len(found), n) if n else "NAME=ok")
        return 0
    for rel, state, new, why in found:
        print("NAME=" + state)
        if state == "suggest":
            print("\n".join(plain(x) for x in ("NAME_NOW=" + rel, "NAME_TRY=" + new, "NAME_WHY=" + why)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
