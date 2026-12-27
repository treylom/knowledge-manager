#!/usr/bin/env python3
"""km_vault_find.py — 저장(/km:knowledge-manager) 때 볼트에서 노트를 찾는다. 찾을 글은 명령에 적지 않고 파일(한 줄에 하나)로만 받는다.

  km_vault_find.py word   --vault V --from word.txt    낱말이 든 노트(가까운 순)
  km_vault_find.py title  --vault V --from title.txt   파일 이름 · title 칸 · 첫 # 줄에 그 글이 든 노트와 폴더(똑같은 것 먼저)
  km_vault_find.py link   --vault V --from word.txt    그 글이 든 [[링크]] 를 건 노트와 가장 많이 이어진 노트
  km_vault_find.py source --vault V --from url.txt     앞머리에 글자 그대로 같은 주소, 또는 같은 파일이 적힌 노트
  km_vault_find.py folder --vault V --from title.txt   그 폴더(이름이나 볼트 안 경로 · 볼트 전체는 .)에 든 노트 — 최근에 고친 순
  km_vault_find.py graph  --vault V --from word.txt    그래프 DB(--db)의 개체 · 이웃 · 같은 커뮤니티(이름 | 노트) — 이 볼트의 색인일 때만

볼트의 _meta · 000-START-HERE · 기록 파일과 볼트 밖을 가리키는 링크는 보지 않는다. 읽기만 한다.
이을 노트를 찾는 word · link · graph 는 `/km:index exclude` 로 뺀 폴더도 보지 않는다. title · source · folder 는 본다(같은 노트를 두 번 만들지 않게) —
뺀 폴더의 노트는 이름과 자리만 찍고 «(뺀 폴더 …)» 를 붙인다. 그 안의 글(제목 칸 · 앞머리)은 견주는 데만 쓰고 찍지 않는다.
exit 0 = 찾아봄(0개여도) · 2 = 못 찾아봄(볼트나 찾을 글이 없음). 표준 라이브러리만(파이썬 3.9 이상).
"""
import argparse
import collections
import importlib.util
import itertools
import os
import pathlib
import re
import sqlite3
import sys
import time

_spec = importlib.util.spec_from_file_location("km_delegation_gate", os.path.join(os.path.dirname(os.path.abspath(__file__)), "km_delegation_gate.py"))
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)
nfc, plain = gate.nfc, gate.plain
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import km_index_record  # noqa: E402
import km_search_server  # noqa: E402
LINK = re.compile(r"(?<!!)\[\[([^\[\]|#^\n]+)")
GRAPH = (("개체", 20, "SELECT name, source_note FROM entities WHERE name LIKE ? OR name_ko LIKE ?"),
         ("이웃", 30, "SELECT DISTINCT e2.name, e2.source_note FROM relationships r JOIN entities e2 ON r.target_id=e2.id "
                    "WHERE r.source_id IN (SELECT id FROM entities WHERE name LIKE ?)"),
         ("같은 커뮤니티", 15, "WITH m AS (SELECT community_id, MIN(rowid) AS first, MIN(name) AS lo, MAX(name) AS hi FROM entities WHERE name LIKE ? GROUP BY community_id) "
                         "SELECT DISTINCT e.name, e.source_note FROM m JOIN entities e ON e.community_id=m.community_id WHERE e.name!=m.lo OR e.name!=m.hi ORDER BY m.first, e.rowid"))


def asked(path):
    """찾을 글 — 줄마다 글자 그대로(앞뒤 빈칸만 뺌) · 많아야 12줄."""
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            rows = [nfc(x.strip()) for x in fh.read(20000).splitlines()]
    except OSError:
        rows = []
    rows = list(dict.fromkeys(x for x in rows if x))[:12]
    if not rows:
        raise gate.Unmeasurable("찾을 글이 없음. 찾을 글은 명령에 적지 않고, 파일 쓰기 도구로 한 줄에 하나씩 적은 파일의 자리를 --from 에 넘긴다")
    return rows


def notes(vault, size=-1):
    for rel in gate.scan_notes(vault):
        if rel.split("/", 1)[0] not in gate.NOT_NOTE_TOP and os.path.basename(rel) != gate.LOG_NAME:
            raw = gate.note_bytes(vault, rel, size)
            if raw is not None:
                yield rel, nfc(raw.decode("utf-8", "replace"))


def report(label, rows, limit):
    print(plain("FIND=%d — %s%s" % (len(rows), label, " (앞 %d개만)" % limit if len(rows) > limit else "")))
    for row in rows[:limit]:
        print(plain("- " + row))


def name_only(hidden, rel):
    """뺀 폴더의 노트(폴더)에 붙일 말 · 아니면 ""."""
    return "" if not hidden(rel) else " (뺀 폴더%s · 이름과 자리만 — 열지 않음)" % ("인지 알 수 없음" if hidden.unknown else "")


def by_word(vault, path, limit, hidden):
    words = gate.read_words(path) or asked(path)
    rows = gate.find_notes(vault, words, limit + 1, bad_name=re.compile("[%s]" % gate.HIDDEN))
    report("낱말: " + " · ".join(words) + (" · 더 있음" if len(rows) > limit else ""), ["%s — 맞은 낱말: %s · %s" % (rel, ", ".join(hit), line) for rel, hit, line in rows[:limit]], limit)


def by_title(vault, path, limit, hidden):
    rows, folders = {q: [] for q in asked(path)}, set()
    for rel, text in notes(vault, 20000):
        folders.update(str(p) for p in pathlib.PurePosixPath(rel).parents if str(p) != ".")
        field = next((x.split(":", 1)[1].strip(" \"'") for x in gate.frontmatter(text) if x.startswith("title:")), "")
        head = re.search(r"^# +(.+?)\s*$", text, re.M)
        names = [nfc(os.path.basename(rel)[:-3]), field] + ([head.group(1)] if head else [])
        for q in rows:
            near = [n for n in names if q.lower() in n.lower()]
            if near:
                same, out = q.lower() in [n.lower() for n in near], name_only(hidden, rel)
                rows[q].append((not same, rel, ("똑같음" if same else "비슷함" if out else "비슷함: " + near[0]) + out))
    for q, found in rows.items():
        report("제목 «%s»" % q, ["%s — %s" % (rel, how) for _, rel, how in sorted(found)]
               + ["%s/ — 폴더%s" % (d, name_only(hidden, d)) for d in sorted(folders) if q.lower() in nfc(d.rsplit("/", 1)[-1]).lower()], limit)


def by_link(vault, path, limit, hidden):
    rows = {q: ([], collections.Counter()) for q in asked(path)}
    for rel, text in notes(vault):
        if hidden(rel):
            continue
        ends = sorted({t.strip(" \\").rsplit("/", 1)[-1] for t in LINK.findall(text)})
        for q, (found, hubs) in rows.items():
            hit = [t for t in ends if q.lower() in t.lower() and hidden.shown("[[%s]]" % t)]
            if hit:
                found.append("%s → %s" % (rel, " · ".join("[[%s]]" % t for t in hit[:5])))
                hubs.update(hit)
    for q, (found, hubs) in rows.items():
        report("«%s» 이 든 링크를 건 노트%s" % (q, " · 많이 이어진 노트: " + " · ".join("[[%s]] %d곳" % x for x in hubs.most_common(5)) if hubs else ""), found, limit)


def same_source(q):
    """앞머리 한 줄이 이 원본을 가리키나 — 주소는 글자 그대로(끝의 / 만 안 가림), 파일은 어느 폴더에 있든 이름이 그대로."""
    if "://" in q:
        before, what = r"(?:^|(?<=[\s\"'<(\[,]))", re.escape(q.rstrip("/")) + "/?"
    else:
        before, what = r"(?:^|(?<=[/\\\"'<(\[])|(?<=: )|(?<=- ))", re.escape(re.split(r"[/\\]", q)[-1])
    return re.compile(before + what + r"(?=[\s\"'>)\],]|$)").search


def by_source(vault, path, limit, hidden):
    tests = {q: (same_source(q), []) for q in asked(path)}
    for rel, text in notes(vault, 20000):
        for same, found in tests.values():
            line = next((x for x in gate.frontmatter(text) if same(x)), None)
            if line:
                out = name_only(hidden, rel)
                found.append("%s — %s" % (rel, "같은 원본" + out if out else line.strip()[:200]))
    for q, (_, found) in tests.items():
        report("같은 원본 «%s»" % q, found, limit)


def by_folder(vault, path, limit, hidden):
    rows = {q: [] for q in asked(path)}
    for rel, _ in notes(vault, 0):
        up = [nfc(str(p)).lower() for p in pathlib.PurePosixPath(rel).parents]
        for q, found in rows.items():
            want = q.replace("\\", "/").strip("/").lower() or "."
            if any(d == want or d.endswith("/" + want) for d in up):
                found.append((-os.path.getmtime(os.path.join(vault, rel)), rel))
    for q, found in rows.items():
        report("폴더 «%s» 의 노트" % q, ["%s — %s 고침%s" % (rel, time.strftime("%Y-%m-%d", time.localtime(-t)), name_only(hidden, rel) if n < limit else "")
                                        for n, (t, rel) in enumerate(sorted(found))], limit)


def by_graph(vault, db, path, hidden):
    """색인 파일을 바로 읽는다 — 이 볼트의 색인이라고 적혀 있을 때만, 이 볼트의 파일에서 확인된 이름만(km_search_server.py 의 규칙 2 · 3)."""
    words = asked(path)
    if not os.path.isfile(db):
        print("FIND=0 — 그래프 DB 가 없음")
        return
    mode, why = km_index_record.judge(km_index_record.full(db), vault)
    if mode != "same":
        print("FIND=0 — 그래프 DB 를 읽지 않음(%s). %s" % (why, km_index_record.AGAIN))
        return
    con = sqlite3.connect(pathlib.Path(db).absolute().as_uri() + "?mode=ro", uri=True)
    for q in words:
        for label, most, sql in GRAPH:
            try:
                got = con.execute(sql, ("%" + q + "%",) * sql.count("?"))
                seen = ((name, rel) for name, rel in got if not hidden(str(rel or "")) and km_search_server.inside(vault, rel))  # 뺀 폴더와 이 볼트에 없는 노트를 거른 뒤에 자른다
                rows = ["%s | %s" % (km_search_server.known_name(vault, rel, name)[:200], rel) for name, rel in itertools.islice(seen, most)]
                report("그래프 %s «%s»" % (label, q), rows, 30)
            except sqlite3.Error as e:
                print(plain("그래프 %s «%s»: 못 봄(%s)" % (label, q, e)))
    con.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description="저장 때 볼트에서 노트 찾기(찾을 글은 파일로만)")
    ap.add_argument("how", choices=("word", "title", "link", "source", "folder", "graph"))
    ap.add_argument("--vault", required=True)
    ap.add_argument("--from", dest="path", required=True, help="찾을 글을 한 줄에 하나씩 적은 파일")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--db", default=".team-os/graphrag/index/vault_graph.db")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    vault = km_index_record.full(args.vault)
    try:
        if args.how != "graph" and not os.path.isdir(vault):
            raise gate.Unmeasurable("볼트 폴더가 없음: %s" % vault)
        hidden = gate.left_out(vault)
        if hidden.any and not hidden.unknown:
            print("뺀 폴더가 있는 볼트 — 찾기는 이 대본으로만 한다(Obsidian CLI · Obsidian MCP 의 찾기와 목록은 뺀 폴더를 모름)")
        if args.how == "graph":
            by_graph(vault, args.db, args.path, hidden)
        else:
            {"word": by_word, "title": by_title, "link": by_link, "source": by_source, "folder": by_folder}[args.how](vault, args.path, args.limit, hidden)
    except gate.Unmeasurable as e:
        print("못 찾아봄: %s" % plain(str(e)), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
