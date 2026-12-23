#!/usr/bin/env python3
"""km_link_gate.py - 노트별 링크 게이트 (KM 1.3.0 · 스펙 §8 D8).

노트마다 (1) wikilink >= 1 (2) 그 중 MOC 로 가는 링크 >= 1 을 요구한다.
노트 자신이 MOC 면 면제(PASS, reason=moc-self).

--notes 와 세 값(--consistency · --suggestions · --coverage)을 주면 표 아래에 품질 점수를 한 줄 더 찍는다.
점수는 표와 exit 번호를 바꾸지 않는다. 못 매기면 «못 매김 — 까닭» 한 줄이고, 노트는 읽기만 한다.

exit 0 = 전건 통과 / 1 = 미통과 1건 이상 / 2 = 측정 불가(통과 취급 금지).
표준 라이브러리만 사용한다.
"""
import argparse
import fnmatch
import json
import os
import re
import signal
import subprocess
import sys
import time

DEFAULT_EXCLUDE = "_meta/*,templates/*"
LINK_RE = re.compile(r"\[\[([^\]\|#]+)(?:#[^\]\|]*)?(?:\|[^\]]*)?\]\]")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
SKIP_DIRS = {".git", ".obsidian", ".trash", "node_modules"}
DRAFTS = "_meta/drafts/"
SCORE_TOOL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "agent-office", "km-tools", "km-tools.py")
SCORE_VALUES = {"consistency": "일관성", "suggestions": "제안", "coverage": "커버리지"}
SCORE_SECONDS = 5.0  # 노트가 몇 장이든 모두 합쳐서


def read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def frontmatter_lines(text):
    """맨 앞 --- ... --- 블록의 본문 줄만 돌려준다(없으면 빈 목록)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    out = []
    for line in lines[1:]:
        if line.strip() in ("---", "..."):
            break
        out.append(line)
    return out


def is_moc(path, text=None):
    """MOC 판정 3축: 파일명 -MOC.md · frontmatter type: MOC · tags 에 moc."""
    if os.path.basename(path).lower().endswith("-moc.md"):
        return True
    if text is None:
        text = read_text(path)
    tags, in_tags = [], False
    for line in frontmatter_lines(text):
        m = re.match(r"^type:\s*(.+?)\s*$", line, re.I)
        if m and m.group(1).strip().strip("\"'").lower() == "moc":
            return True
        m = re.match(r"^tags:\s*(.*)$", line, re.I)
        if m:
            in_tags = True
            tags += re.findall(r"[A-Za-z0-9_/-]+", m.group(1))
            continue
        if in_tags:
            m = re.match(r"^\s*-\s*(.+?)\s*$", line)
            if m:
                tags.append(m.group(1).strip("\"'"))
                continue
            in_tags = False
    return any(t.lower() == "moc" for t in tags)


def strip_fences(text):
    """코드펜스(``` / ~~~) 안쪽은 링크 추출에서 제외한다."""
    out, fence = [], None
    for line in text.splitlines():
        m = FENCE_RE.match(line)
        if fence is None:
            if m:
                fence = m.group(1)
                continue
            out.append(line)
        elif m and m.group(1) == fence:
            fence = None
    return "\n".join(out)


def extract_links(text):
    return [m.group(1).strip() for m in LINK_RE.finditer(strip_fences(text))]


def scan_md(vault):
    rels = []
    for root, dirs, names in os.walk(vault):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in names:
            if name.lower().endswith(".md"):
                full = os.path.join(root, name)
                rels.append(os.path.relpath(full, vault).replace(os.sep, "/"))
    return sorted(rels)


def excluded(rel, globs):
    return any(fnmatch.fnmatch(rel, g) for g in globs)


def resolve(target, index):
    """target -> vault 내 같은 basename 1건 매칭(.md 생략 허용). 모호/부재 = None."""
    stem = os.path.basename(target.strip()).strip()
    if stem.lower().endswith(".md"):
        stem = stem[:-3]
    hits = index.get(stem.lower(), [])
    return hits[0] if len(hits) == 1 else None


def judge(vault, rel, index, moc_of):
    text = read_text(os.path.join(vault, rel))
    if moc_of[rel]:
        return {"note": rel, "moc_links": 0, "links": 0,
                "verdict": "PASS", "reason": "moc-self"}
    links = extract_links(text)
    moc_links = 0
    for target in links:
        hit = resolve(target, index)
        if hit is not None and moc_of.get(hit):
            moc_links += 1
    if not links:
        reason, verdict = "no-link", "FAIL"
    elif moc_links == 0:
        reason, verdict = "no-moc-link", "FAIL"
    else:
        reason, verdict = "ok", "PASS"
    return {"note": rel, "moc_links": moc_links, "links": len(links),
            "verdict": verdict, "reason": reason}


def die_unmeasurable(msg):
    sys.stderr.write("측정 불가: %s - exit 2 는 통과 취급 ❌\n" % msg)
    return 2


def read_values(args):
    """점수에 넣을 세 값. 하나라도 없거나 0~1 의 수가 아니면 ValueError(까닭)."""
    raw = {name: getattr(args, name) for name in SCORE_VALUES}
    if not any(raw.values()):
        raise ValueError("세 값이 없음. 이 줄 끝에 --consistency 0~1 --suggestions 0~1 --coverage 0~1 을 붙여 한 번 더")
    values = []
    for name, text in raw.items():
        try:
            value = float(text or "")
        except ValueError:
            value = -1.0
        if not 0.0 <= value <= 1.0:
            raise ValueError("--%s 값이 0~1 의 수가 아님" % name)
        values.append(value)
    return values


def score_note(path, values, deadline):
    """점수 도구의 결과. 셸을 거치지 않고 부르고, 시한이 지나면 도구가 띄운 자식까지 끝낸다."""
    late = ValueError("점수 도구가 %g초 안에 끝나지 않음" % SCORE_SECONDS)
    if not os.path.isfile(SCORE_TOOL):
        raise ValueError("점수 도구가 없음")
    if time.monotonic() >= deadline:
        raise late
    cmd = [sys.executable or "python3", "-I", "-B", "-X", "utf8", SCORE_TOOL, "lint", path]
    for name, value in zip(SCORE_VALUES, values):
        cmd += ["--" + name, repr(value)]
    posix = os.name == "posix"
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, start_new_session=posix)
    try:
        out = p.communicate(timeout=max(0.0, deadline - time.monotonic()))[0]
    except subprocess.TimeoutExpired:
        raise late
    finally:
        if p.returncode is None:  # 아직 거두지 않은 번호라 다른 프로세스의 것일 수 없다
            try:
                os.killpg(p.pid, signal.SIGKILL) if posix else p.kill()
            except OSError:
                pass
            p.stdout.close()
            p.wait(timeout=1)
    try:
        got = json.loads(out.decode("utf-8"))
        return got["lint_score"], got["passed"], got["threshold"], got["breakdown"]
    except (ValueError, KeyError, TypeError):
        raise ValueError("점수 도구가 점수를 내지 못함(끝 번호 %s)" % p.returncode)


def lacking(parts):
    """점수를 깎은 것들."""
    fields = [k for k, ok in parts["completeness"]["detail"].items() if not ok]
    out = ["앞머리 " + " · ".join(fields)] if fields else []
    if parts["connections"]["value"] < 1:
        out.append("링크 %d개(3~8개가 알맞음)" % parts["connections"]["detail"]["count"])
    return out + ["%s %g" % (label, parts[name]["value"])
                  for name, label in SCORE_VALUES.items() if parts[name]["value"] < 0.7]


def score_lines(vault, targets, args, failed):
    """품질 점수 줄. 세 값을 안 주면 초안에만 «못 매김»을 알린다 — 볼트의 노트를 검사하는 다른 명령에서는 나오는 글이 그대로다.
    고쳐서 다시 매기라는 말은 초안에만 한다. 볼트에 있는 노트는 사용자가 쓴 것일 수 있다.
    링크 검사에 걸린 초안(failed)에는 점수와 상관없이 링크부터 고치라고만 한다."""
    asked = any(getattr(args, name) is not None for name in SCORE_VALUES)
    deadline = time.monotonic() + SCORE_SECONDS
    for rel in targets:
        draft = rel.startswith(DRAFTS)
        if not (asked or draft):
            continue
        name = "" if len(targets) == 1 else " · " + re.sub(r"[\x00-\x1f\x7f]", "?", rel)
        try:
            score, passed, bar, parts = score_note(os.path.join(vault, rel), read_values(args), deadline)
            line = "품질 점수 %s%s (통과 기준 %s" % (score, name, bar)
            if not draft:
                yield line + " · 볼트에 있는 노트라 참고만, 이 점수로 노트를 고치지 않음)"
                continue
            line += ")" if passed else " 아래 · 모자란 것: %s)" % ", ".join(lacking(parts))
            if rel in failed:
                line += " — 링크 검사부터 고치고 이 줄을 한 번 더"
            elif not passed:
                line += " — 초안을 고치고 이 줄을 한 번 더(고치는 것은 최대 3번). 그래도 아래면 남은 문제를 답에 적고 저장"
            yield line
        except Exception as e:
            yield "품질 점수는 못 매김%s — %s" % (name, e if type(e) is ValueError else type(e).__name__)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="노트별 MOC 링크>=1 · 링크>=1 게이트 (exit 0/1/2)")
    ap.add_argument("vault", help="vault 루트 경로")
    ap.add_argument("--notes", default="",
                    help="검사할 노트(vault 상대경로) 쉼표 목록. 지정 시 exclude 무시")
    ap.add_argument("--exclude", default=None,
                    help="제외 글롭 쉼표 목록(기본 %s · '' 로 해제)" % DEFAULT_EXCLUDE)
    ap.add_argument("--json", action="store_true", help="JSON 만 출력")
    for name, label in SCORE_VALUES.items():  # 글로 받는다 — 값이 틀려도 링크 검사는 그대로 돈다
        ap.add_argument("--" + name, nargs="?", const="",
                        help="품질 점수에 넣을 %s 0~1 (--notes 와 함께 · --json 이면 안 찍음)" % label)
    args = ap.parse_args(argv)

    raw_exclude = DEFAULT_EXCLUDE if args.exclude is None else args.exclude
    globs = [g.strip() for g in raw_exclude.split(",") if g.strip()]
    vault = os.path.abspath(os.path.expanduser(args.vault))
    if not os.path.isdir(vault):
        return die_unmeasurable("vault 없음 %s" % vault)
    all_md = scan_md(vault)
    if not all_md:
        return die_unmeasurable("md 0건 %s" % vault)

    index = {}
    for rel in all_md:
        index.setdefault(os.path.basename(rel)[:-3].lower(), []).append(rel)
    moc_of = {rel: is_moc(rel, read_text(os.path.join(vault, rel)))
              for rel in all_md}

    if args.notes.strip():
        targets = [n.strip().replace(os.sep, "/")
                   for n in args.notes.split(",") if n.strip()]
        missing = [n for n in targets if n not in all_md]
        if missing:
            return die_unmeasurable("노트 없음 %s" % ",".join(missing))
    else:
        targets = [r for r in all_md if not excluded(r, globs)]
    if not targets:
        return die_unmeasurable("검사 대상 0건(exclude 과다?) %s" % vault)

    rows = [judge(vault, rel, index, moc_of) for rel in targets]
    failed = [r for r in rows if r["verdict"] == "FAIL"]
    payload = {"exclude": raw_exclude, "checked": len(rows),
               "passed": len(rows) - len(failed),
               "failed": [{k: r[k] for k in ("note", "moc_links", "links", "reason")}
                          for r in failed]}
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("exclude: %s" % (raw_exclude if globs else "(none)"))
        width = max([len(r["note"]) for r in rows] + [4])
        print("%-*s  %9s  %5s  %-7s  %s"
              % (width, "note", "moc_links", "links", "verdict", "reason"))
        for r in rows:
            print("%-*s  %9d  %5d  %-7s  %s"
                  % (width, r["note"], r["moc_links"], r["links"],
                     r["verdict"], r["reason"]))
        print("checked=%d passed=%d failed=%d"
              % (payload["checked"], payload["passed"], len(failed)))
        if args.notes.strip():
            sys.stdout.flush()
            for line in score_lines(vault, targets, args, {r["note"] for r in failed}):
                try:
                    print(line)
                except UnicodeEncodeError:  # 한글을 못 찍는 창
                    print(line.encode("ascii", "backslashreplace").decode())
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
