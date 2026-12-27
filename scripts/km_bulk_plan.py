#!/usr/bin/env python3
"""km_bulk_plan.py - /km:bulk 의 «폴더 안 원본 목록 + 계획 표» 도구 (KM 1.8.21 · 머리글 1.8.23).

원본 폴더를 훑어 «노트로 넣을 파일» 과 «건너뛸 파일(까닭 포함)» 을 나눠 보여 준다.
넣을지 말지는 이름·크기·종류만으로 정한다. 원본은 어떤 경우에도 고치지 않는다.
이름(원본 폴더 안쪽의 상위 폴더 이름까지)에 특수 글자(ODD)가 든 파일은 건너뛰고, 표와 JSON 어디에도 그 글자를 그대로 적지 않는다(□ 로 바꿔 적음).
원본 폴더 자체의 경로에 그 글자가 있으면 시작하지 않는다.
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
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import km_first_fetch  # noqa: E402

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
R_NAME = "이름에 특수 글자 — 이름을 바꾼 뒤 다시"
# 이 명령이 다루지 않는 이름 글자: $ · 백틱 · 큰따옴표 · 역슬래시 · 제어 글자(줄바꿈 포함) · 깨진 글자
ODD = re.compile("[$`\"\\\\\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]")
ODD_WORDS = "$ · 백틱 · 큰따옴표 · 역슬래시 · 줄바꿈 같은 글자"
TEXT_EXT = (".md", ".markdown", ".txt")
HEAD_BYTES = 16384
HEAD_CHARS = 400
FM_VALUE_CHARS = 200


def odd(path):
    """경로에 특수 글자가 들었나. 노트 이름과 source 값은 NFC 로 맞춰 적으므로 그 꼴로도 본다. 윈도우의 경로 구분 역슬래시는 세지 않는다."""
    path = path.replace(os.sep, "/")
    return bool(ODD.search(path) or ODD.search(unicodedata.normalize("NFC", path)))


def shown(path):
    """화면과 JSON 에 적는 이름 — 특수 글자는 □ 로."""
    return ODD.sub("□", unicodedata.normalize("NFC", path)) if odd(path) else path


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


# ── 저장 폴더 판정 (1.8.23 · 한 건 처리 5-0 순서를 코드로) ─────────────────────
# 같은 입력이면 늘 같은 출력: 글자는 NFC + 소문자로 맞춘 뒤 아래 표를 위에서부터 본다.
# KINDS 의 순서 = 여러 종류에 걸릴 때의 우선순위(위가 이긴다).
#   key: (종류 이름, ㉣ 고정 표 폴더, ㉢ Mine/Library 폴더)
KINDS = [
    ("chat",     "기타 외부 리소스(대화 기록)", "60-자료",     "Library/Resources"),
    ("paper",    "학술 논문",                  "10-논문",     "Library/Papers"),
    ("lecture",  "강의 자료",                  "70-내강의",   "Mine/Lectures"),
    ("research", "대규모 리서치",              "30-리서치",   "Library/Research"),
    ("web",      "YouTube/웹 정리",            "20-웹정리",   "Library/Zettelkasten"),
    ("threads",  "외부 Threads",               "40-스레드모음", "Library/Threads"),
    ("clipping", "웹 클리핑/가이드",           "50-클리핑",   "Library/Clippings"),
    ("essay",    "에세이/분석",                "71-내글",     "Mine/Essays"),
    ("alookso",  "얼룩소 원문",                "72-얼룩소",   "Mine/얼룩소"),
    ("work",     "업무 산출물",                "74-업무",     "Mine/Projects"),
]
OTHER = ("other", "그 밖(기타 외부 리소스)", "60-자료", "Library/Resources")
# ① frontmatter 의 종류 칸(type · category · kind · 종류 · 분류)의 값이 이 낱말과 같으면 그 종류
FM_KIND_KEYS = ("type", "category", "kind", "종류", "분류")
FM_KIND_WORDS = {
    "paper": ("paper", "papers", "논문", "article-paper"),
    "lecture": ("lecture", "lectures", "강의", "강의자료", "수업"),
    "research": ("research", "리서치"),
    "web": ("web", "웹", "웹정리", "youtube"),
    "threads": ("threads", "스레드"),
    "clipping": ("clipping", "clip", "클리핑"),
    "essay": ("essay", "에세이"),
    "alookso": ("alookso", "얼룩소"),
    "work": ("work", "업무", "project"),
}
# ② 이름 낱말 — 파일 이름 · 원본 안 하위 폴더 이름 · 첫 제목 줄 · frontmatter title (영문 낱말은 낱말 경계로)
NAME_WORDS = {
    "chat": ("kakaotalk", "카카오톡", "slack", "슬랙", "대화내보내기"),
    "paper": ("논문", "paper", "papers", "arxiv", "doi"),
    "lecture": ("강의", "수업", "lecture", "촬영", "커리큘럼", "curriculum"),
    "research": ("리서치", "research"),
    "web": ("웹정리", "웹글"),
    "threads": ("threads", "스레드"),
    "clipping": ("클리핑", "clipping", "스크랩"),
    "essay": ("에세이", "essay", "칼럼"),
    "alookso": ("얼룩소", "alookso"),
    "work": ("업무", "회의록", "이력서"),
}
# ③ 머리글 본문 앞 400자 — 이름으로 안 갈릴 때만
TEXT_WORDS = {
    "paper": ("arxiv", "doi.org", "abstract", "초록"),
    "lecture": ("커리큘럼", "강의안", "강의 계획", "수업 계획"),
}
TEXT_WEB_SOURCE = re.compile(r"(?:^|\s)(?:출처|원문|source|url)\s*[:：]\s*https?://", re.I)
# ㉡ 구조 문서가 있는 볼트: 맨 위 폴더 이름(앞 번호 뗌)에 이 낱말이 든 폴더가 종류마다 정확히 하나면 그 폴더
FOLDER_WORDS = {
    "chat": ("자료", "resources"), "other": ("자료", "resources"),
    "paper": ("논문", "paper", "papers"), "lecture": ("강의", "lecture", "lectures"),
    "research": ("리서치", "research"), "web": ("웹", "web"), "threads": ("스레드", "threads"),
    "clipping": ("클리핑", "clipping", "clippings"), "essay": ("내글", "essay", "essays"),
    "alookso": ("얼룩소",), "work": ("업무", "project", "projects"),
}


def norm(text):
    return unicodedata.normalize("NFC", text or "").lower()


def has_word(text, word):
    if re.fullmatch(r"[a-z0-9.\-]+", word):
        return re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", text) is not None
    return word.replace(" ", "") in text.replace(" ", "").replace("-", "").replace("_", "") or word in text


def pick(words_by_kind, text):
    for key, *_ in KINDS:
        for w in words_by_kind.get(key, ()):
            if has_word(text, w):
                return key, w
    return None, None


def classify_kind(rel, head):
    """(종류 key, 근거 한 낱말). ① frontmatter 종류 칸 → ② 이름 낱말 → ③ 머리글 → 그 밖."""
    fm = {norm(k): norm(v) for k, v in (head or {}).get("frontmatter", {}).items()}
    for k in FM_KIND_KEYS:
        val = fm.get(k, "").strip()
        if not val:
            continue
        for key, words in FM_KIND_WORDS.items():
            if val in words:
                return key, "frontmatter:%s" % val
    stem = os.path.splitext(rel)[0]
    names = " ".join([norm(stem.replace("/", " ")), norm((head or {}).get("title", "")), fm.get("title", "")])
    key, w = pick(NAME_WORDS, names)
    if key:
        return key, "이름:%s" % w
    text = norm((head or {}).get("text", ""))
    key, w = pick(TEXT_WORDS, text)
    if key:
        return key, "머리글:%s" % w
    if TEXT_WEB_SOURCE.search(text):
        return "web", "머리글:출처주소"
    return "other", "그밖"


def vault_branch(vault):
    """(갈래, 맨 위 폴더 목록). ㉢ = 맨 위에 Mine/ 또는 Library/ · ㉣ = 그 밖."""
    if not vault or not os.path.isdir(vault):
        return "㉣", []
    tops = sorted(d for d in os.listdir(vault)
                  if os.path.isdir(os.path.join(vault, d)) and not d.startswith(".") and d not in ("000-START-HERE", "_meta"))
    return ("㉢" if ("Mine" in tops or "Library" in tops) else "㉣"), tops


def structure_folder(vault, tops, key):
    """㉡: 구조 문서가 있고, 맨 위 폴더 가운데 이 종류 낱말이 든 것이 정확히 하나면 그 폴더."""
    if not vault or not os.path.isfile(os.path.join(vault, "000-START-HERE", "VAULT-STRUCTURE.md")):
        return None
    hits = []
    for d in tops:
        bare = norm(re.sub(r"^\d+-", "", unicodedata.normalize("NFC", d)))
        if any(has_word(bare, w) for w in FOLDER_WORDS.get(key, ())):
            hits.append(unicodedata.normalize("NFC", d))
    return hits[0] if len(hits) == 1 else None


def decide_folder(rel, head, vault, user_folder):
    key, basis = classify_kind(rel, head)
    row = next((r for r in KINDS if r[0] == key), OTHER)
    if user_folder:
        return {"kind": row[1], "folder": user_folder.strip().strip("/"), "basis": "㉠사용자지정"}
    branch, tops = vault_branch(vault)
    sf = structure_folder(vault, tops, key)
    if sf:
        return {"kind": row[1], "folder": sf, "basis": "㉡구조문서·" + basis}
    folder = row[3] if branch == "㉢" else row[2]
    return {"kind": row[1], "folder": folder, "basis": branch + "·" + basis}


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
                skip.append({"path": shown(rel) + "/", "size": None, "reason": R_HIDDEN})
            elif os.path.islink(full):
                skip.append({"path": shown(rel) + "/", "size": None, "reason": R_LINK})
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
                skip.append({"path": shown(rel), "size": None, "reason": R_ERR})
                continue
            ok, why = classify(f, size, is_link, max_bytes)
            if ok and odd(rel):
                ok, why = False, R_NAME
            if ok:
                include.append({"path": rel, "size": size, "ext": os.path.splitext(f)[1].lower()})
            else:
                skip.append({"path": shown(rel), "size": size, "reason": why})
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
    named = sum(1 for e in skip if e["reason"] == R_NAME)
    lines = [
        "원본 폴더: %s" % source,
        "넣을 파일: %d건 (%s)" % (len(include), ext_text),
        "건너뛸 것: %d건" % len(skip),
        *(["이름 때문에 뺀 것: %d건 — 파일이나 폴더 이름에 %s가 있어요. 이름을 바꾼 뒤 다시 해 주세요(아래 표에는 그 글자를 □ 로 적음)" % (named, ODD_WORDS)] if named else []),
        *([km_first_fetch.SAY] if by_ext.get(".pdf") and km_first_fetch.first_time() else []),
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
    ap.add_argument("--vault", help="노트가 들어갈 볼트(저장 폴더 갈래 ㉡·㉢·㉣ 판정용 · --json 에서만 씀)")
    ap.add_argument("--folder", help="사용자가 저장 폴더를 지정했을 때(㉠ · 모든 파일에 그대로)")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    source = os.path.abspath(os.path.expanduser(args.source))
    if odd(source):
        print("측정 불가: 원본 폴더 경로에 %s가 있어 시작하지 않았습니다. 폴더 이름을 바꾼 뒤 다시 해 주세요 — %s" % (ODD_WORDS, shown(source)), file=sys.stderr)
        return 2
    if not os.path.isdir(source):
        print("측정 불가: 폴더가 아니거나 없습니다 — %s" % source, file=sys.stderr)
        return 2
    include, skip = scan(source, max(args.max_mb, 0) * 1048576)
    if args.json:
        vault = os.path.abspath(os.path.expanduser(args.vault)) if args.vault else None
        for e in include:
            e["head"] = read_head(os.path.join(source, e["path"]), e["ext"])
            e.update(decide_folder(e["path"], e["head"], vault, args.folder))
        print(json.dumps({"source": source, "supported": list(SUPPORTED), "include": include,
                          "skip": skip, "counts": {"include": len(include), "skip": len(skip)}},
                         ensure_ascii=False, indent=2))
    else:
        print(render(source, include, skip))
    return 0 if include else 1


if __name__ == "__main__":
    sys.exit(main())
