#!/usr/bin/env python3
"""km_bulk_plan.py - /km:bulk 의 «폴더 안 원본 목록 + 계획 표» 도구 (KM 1.8.21 · 머리글 1.8.23).

원본 폴더를 훑어 «노트로 넣을 파일» 과 «건너뛸 파일(까닭 포함)» 을 나눠 보여 준다.
넣을지 말지는 이름·크기·종류만으로 정한다. 원본은 어떤 경우에도 고치지 않는다.
--json 일 때만 «넣기» 파일마다 머리글(head)을 싣는다 — 글 파일(.md .markdown .txt)의 앞 HEAD_BYTES 바이트만 읽어
frontmatter 칸들 · 첫 제목 줄 · 본문 앞 HEAD_CHARS 자. PDF 처럼 글자를 바로 못 꺼내는 파일은 빈 값.
/km:bulk 본 세션이 본문 전체를 읽지 않고 저장 폴더 종류를 정하는 재료다(표 출력에는 싣지 않는다).

  python3 -I -B scripts/km_bulk_plan.py <원본폴더> [--json] [--max-mb N]

exit 0 = 넣을 파일 1건 이상 / 1 = 넣을 파일 0건 / 2 = 측정 불가(폴더 없음·폴더 아님 · 통과 취급 금지).
표준 라이브러리만 사용한다(파이썬 3.9 이상).
"""
import argparse
import json
import os
import sys

# 한 건 처리(/km:knowledge-manager)가 파일 그대로 받을 수 있는 종류만. docx·xlsx·이미지 등은
# 외부 도구가 더 필요해 이번 판에서는 건너뛴다(까닭에 그대로 적힘).
SUPPORTED = (".md", ".markdown", ".txt", ".pdf")
DEFAULT_MAX_MB = 20

R_EXT = "지원하지 않는 종류"
R_EMPTY = "빈 파일(0바이트)"
R_BIG = "크기 초과"
R_HIDDEN = "숨김 파일·폴더"
R_LINK = "심볼릭 링크(따라가지 않음)"
R_ERR = "읽을 수 없음"
TEXT_EXT = (".md", ".markdown", ".txt")
HEAD_BYTES = 16384
HEAD_CHARS = 400
FM_VALUE_CHARS = 200


def read_head(full, ext):
    """머리글 = {"frontmatter": {칸: 값}, "title": 첫 제목 줄, "text": 본문 앞 HEAD_CHARS 자}. 못 꺼내면 빈 값."""
    head = {"frontmatter": {}, "title": "", "text": ""}
    if ext not in TEXT_EXT:
        return head
    try:
        with open(full, "rb") as fh:
            raw = fh.read(HEAD_BYTES)
    except OSError:
        return head
    text = raw.decode("utf-8", errors="replace").lstrip("\ufeff")
    lines = text.splitlines()
    body_start = 0
    last_key = None
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                body_start = i + 1
                break
            line = lines[i]
            item = line.strip()
            if item.startswith("- ") and last_key:  # «칸:» 아래 목록 줄 → 그 칸에 쉼표로 이어 붙임
                cur = head["frontmatter"][last_key]
                head["frontmatter"][last_key] = ((cur + ", ") if cur else "") + item[2:].strip().strip("\"'")
                head["frontmatter"][last_key] = head["frontmatter"][last_key][:FM_VALUE_CHARS]
                continue
            if line[:1] in (" ", "\t", "#") or ":" not in line:
                continue
            key, _, val = line.partition(":")
            key = key.strip()
            last_key = None
            if key and key not in head["frontmatter"]:
                head["frontmatter"][key] = val.strip().strip("\"'")[:FM_VALUE_CHARS]
                last_key = key
        else:
            head["frontmatter"] = {}
            body_start = 0
    body = lines[body_start:]
    for line in body:
        if line.startswith("#") and line.lstrip("#").startswith(" "):
            head["title"] = line.lstrip("#").strip()[:FM_VALUE_CHARS]
            break
    head["text"] = " ".join(" ".join(body).split())[:HEAD_CHARS]
    return head


def classify(name, size, is_link, max_bytes):
    """파일 하나의 (넣을지, 까닭). 이름·크기·링크 여부만 쓴다."""
    if name.startswith("."):
        return False, R_HIDDEN
    if is_link:
        return False, R_LINK
    ext = os.path.splitext(name)[1].lower()
    if ext not in SUPPORTED:
        return False, "%s(%s)" % (R_EXT, ext if ext else "확장자 없음")
    if size == 0:
        return False, R_EMPTY
    if size > max_bytes:
        return False, "%s(%.1fMB > %dMB)" % (R_BIG, size / 1048576.0, max_bytes // 1048576)
    return True, ""


def scan(source, max_bytes):
    """원본 폴더를 훑는다. 돌려주는 값 = (넣을 목록, 건너뛸 목록) — 상대 경로 순."""
    include, skip = [], []
    for root, dirs, files in os.walk(source, followlinks=False):
        rel_root = os.path.relpath(root, source)
        rel_root = "" if rel_root == "." else rel_root.replace(os.sep, "/")
        keep = []
        for d in sorted(dirs):
            rel = (rel_root + "/" + d) if rel_root else d
            full = os.path.join(root, d)
            if d.startswith("."):
                skip.append({"path": rel + "/", "size": None, "reason": R_HIDDEN})
            elif os.path.islink(full):
                skip.append({"path": rel + "/", "size": None, "reason": R_LINK})
            else:
                keep.append(d)
        dirs[:] = keep
        for f in sorted(files):
            rel = (rel_root + "/" + f) if rel_root else f
            full = os.path.join(root, f)
            is_link = os.path.islink(full)
            try:
                size = os.lstat(full).st_size
            except OSError:
                skip.append({"path": rel, "size": None, "reason": R_ERR})
                continue
            ok, why = classify(f, size, is_link, max_bytes)
            if ok:
                include.append({"path": rel, "size": size, "ext": os.path.splitext(f)[1].lower()})
            else:
                skip.append({"path": rel, "size": size, "reason": why})
    include.sort(key=lambda e: e["path"])
    skip.sort(key=lambda e: e["path"])
    return include, skip


def human(size):
    if size is None:
        return "-"
    if size < 1024:
        return "%dB" % size
    if size < 1048576:
        return "%.1fKB" % (size / 1024.0)
    return "%.1fMB" % (size / 1048576.0)


def render(source, include, skip):
    by_ext = {}
    for e in include:
        by_ext[e["ext"]] = by_ext.get(e["ext"], 0) + 1
    ext_text = " · ".join("%s %d" % (k, by_ext[k]) for k in sorted(by_ext)) or "없음"
    lines = [
        "원본 폴더: %s" % source,
        "넣을 파일: %d건 (%s)" % (len(include), ext_text),
        "건너뛸 것: %d건" % len(skip),
        "지원 종류: %s" % " ".join(SUPPORTED),
        "",
        "| # | 처리 | 파일 | 크기 | 까닭 |",
        "|---|---|---|---|---|",
    ]
    n = 0
    for e in include:
        n += 1
        lines.append("| %d | 넣기 | %s | %s | |" % (n, e["path"], human(e["size"])))
    for e in skip:
        n += 1
        lines.append("| %d | 건너뜀 | %s | %s | %s |" % (n, e["path"], human(e["size"]), e["reason"]))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="km bulk: 폴더 안 원본 목록과 계획 표(원본은 고치지 않음 · --json 은 글 파일 머리글만 읽어 실음)")
    ap.add_argument("source", help="원본 폴더 경로")
    ap.add_argument("--json", action="store_true", help="표 대신 JSON 으로 출력(넣기 파일마다 머리글 head 포함)")
    ap.add_argument("--max-mb", type=int, default=DEFAULT_MAX_MB, help="이보다 큰 파일은 건너뜀(기본 %d)" % DEFAULT_MAX_MB)
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    source = os.path.abspath(os.path.expanduser(args.source))
    if not os.path.isdir(source):
        print("측정 불가: 폴더가 아니거나 없습니다 — %s" % source, file=sys.stderr)
        return 2
    include, skip = scan(source, max(args.max_mb, 0) * 1048576)
    if args.json:
        for e in include:
            e["head"] = read_head(os.path.join(source, e["path"]), e["ext"])
        print(json.dumps({"source": source, "supported": list(SUPPORTED), "include": include,
                          "skip": skip, "counts": {"include": len(include), "skip": len(skip)}},
                         ensure_ascii=False, indent=2))
    else:
        print(render(source, include, skip))
    return 0 if include else 1


if __name__ == "__main__":
    sys.exit(main())
