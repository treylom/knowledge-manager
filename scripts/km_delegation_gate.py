#!/usr/bin/env python3
"""km_delegation_gate.py - /km:bulk · /km:setup 의 «서브에이전트 위임» 관문 (KM 1.8.23).

위임 명세(같은 폴더의 km_delegation.yaml)를 읽어 발주 표를 찍고, 끝에 일꾼 영수증과 실제 생긴 노트를 맞대어 본다.

  plan    --command bulk  --vault V --plan-json P [--assign A] [--only N,N] [--dry-run] [--runs-dir D] [--json]
  plan    --command setup --vault V [--dry-run] [--runs-dir D] [--json]
  receipt --run R --id N --status ok|skip|fail [--note 볼트상대경로] [--source 원본] [--model 이름] [--reason 까닭]
  shape   --run R --id N               (bulk · 일꾼이 ok 를 돌려줄 때마다 — 발주 표 자리(note_path)에 노트가 있고 꼴이 맞는지 · 0 / 1)
  moc     --run R                      (bulk · 일꾼이 다 끝난 뒤 한 번 — 목차 노트 만들기 + 링크 줄 붙이기 · 같은 입력이면 같은 바이트)
  check   --run R [--json]

plan:   bulk  = km_bulk_plan.py --json --vault V 출력(P · 파일마다 대본이 정한 저장 폴더 folder 가 실려 있음)
                → 파일마다 «일꾼 번호 · 원본 · 저장 폴더 · 목차 노트 이름(있음/만들 것) · 영수증 자리» 표.
                A({"원본 상대경로": "저장 폴더"})는 덮어쓰기용(선택) — /km:bulk 는 쓰지 않는다.
                노트의 source 값(볼트 안 = 볼트 상대 경로 · 홈 안 = ~/… · 그 밖 = 원본 폴더 이름/상대 경로 · 절대 경로 ❌)을 여기서 정해 일꾼에게 넘기고,
                볼트에 같은 원본의 노트가 이미 있으면(source 가 새 꼴 · 절대 경로 · ~ 꼴 · 파일 이름만 가운데 하나와 같음)
                일꾼에게 맡기지 않고 «이미 있음» 으로 따로 적는다.
        setup = 명세의 tasks(볼트가 크면 볼트 훑기를 최상위 폴더별로 나눔) → 일꾼 표.
        --dry-run 이면 표만 찍고 아무것도 쓰지 않는다. 아니면 기록 폴더(기본 ${TMPDIR:-/tmp}/km-runs/<명령>-<시각>/ · 볼트 밖)에
        run.json 과 receipts/ 를 만들고 마지막 줄에 RUN=<기록 폴더> 를 찍는다.
receipt: 일꾼이 자기 일 끝에 부른다 — receipts/<번호>.json 한 줄을 쓴다(같은 번호는 덮어씀 = 다시 맡긴 일꾼의 것이 남음).
check:  영수증 수 < 최소 일꾼 수 · (bulk) 영수증 없는 새 노트 · 영수증이 말한 노트가 없음 · 노트 꼴 어긋남
        (명세 note_frontmatter · note_sections) → exit 1 과 까닭.
plan(bulk) 은 정리 방식(prefs)도 정한다 — 프로필의 roles · info_flow 낱말 → 없으면 명세 prefs_default. 묻지 않는다.

exit: plan 0 = 표 찍음(기록 만듦) / 2 = 측정 불가(명세·입력·볼트 문제)
      receipt 0 = 씀 / 2 = 기록 폴더 없음·번호가 발주에 없음
      check 0 = 통과 / 1 = 미통과(까닭 표시) / 2 = 측정 불가(기록 없음·깨짐) — 2 를 통과로 세지 않는다.

한계: 이 관문은 도구 호출(Agent 를 실제로 띄웠는지)을 직접 보지 못한다. 영수증 파일과 볼트 파일로만 판정한다 —
본 세션이 영수증을 대신 쓰면 막지 못한다. 모델 이름은 일꾼이 적은 값을 그대로 옮길 뿐 검증하지 않는다.
표준 라이브러리만 사용한다(파이썬 3.9 이상).
"""
import argparse
import datetime
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SPEC = os.path.join(HERE, "km_delegation.yaml")
SKIP_DIRS = {".git", ".obsidian", ".trash", "node_modules"}
NOT_NOTE_TOP = {"000-START-HERE", "_meta"}
LOG_NAME = "_km-log.md"
STATUSES = ("ok", "skip", "fail")


class Unmeasurable(Exception):
    pass


# ── 단순 YAML 읽기(명세 파일이 쓰는 꼴만) ─────────────────────────────
KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(?:\s+(.*))?$")


def _scalar(text):
    t = text.strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'":
        return t[1:-1]
    if re.fullmatch(r"-?\d+", t):
        return int(t)
    if t in ("true", "false"):
        return t == "true"
    return t


def parse_yaml(text):
    lines = []
    for no, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise Unmeasurable("명세 %d행: 들여쓰기에 탭" % no)
        body = raw.strip()
        if body[:1] in ("&", "*", "[", "{", "|", ">") or body.endswith((" |", " >")):
            raise Unmeasurable("명세 %d행: 읽지 못하는 YAML 꼴" % no)
        lines.append((len(raw) - len(raw.lstrip()), body, no))
    pos = [0]

    def block(indent):
        if pos[0] >= len(lines):
            return None
        ind, body, no = lines[pos[0]]
        if ind != indent:
            raise Unmeasurable("명세 %d행: 들여쓰기가 맞지 않음" % no)
        return seq(indent) if body.startswith("- ") or body == "-" else mapping(indent)

    def mapping(indent):
        out = {}
        while pos[0] < len(lines):
            ind, body, no = lines[pos[0]]
            if ind < indent:
                break
            if ind > indent or body.startswith("- "):
                raise Unmeasurable("명세 %d행: 들여쓰기가 맞지 않음" % no)
            m = KEY_RE.match(body)
            if not m:
                raise Unmeasurable("명세 %d행: «키: 값» 꼴이 아님" % no)
            key, val = m.group(1), m.group(2)
            if key in out:
                raise Unmeasurable("명세 %d행: 같은 키 두 번(%s)" % (no, key))
            pos[0] += 1
            if val is None or val == "":
                nxt = lines[pos[0]][0] if pos[0] < len(lines) else -1
                out[key] = block(nxt) if nxt > indent else None
            elif val[:1] in ("&", "*", "[", "{", "|", ">"):
                raise Unmeasurable("명세 %d행: 읽지 못하는 YAML 꼴(%s)" % (no, val[:1]))
            else:
                out[key] = _scalar(val)
        return out

    def seq(indent):
        out = []
        while pos[0] < len(lines):
            ind, body, no = lines[pos[0]]
            if ind < indent:
                break
            if ind > indent or not body.startswith("- "):
                raise Unmeasurable("명세 %d행: 목록 들여쓰기가 맞지 않음" % no)
            item = body[2:].strip()
            m = KEY_RE.match(item)
            if m:  # «- 키: 값» = 목록 안의 묶음 — 같은 묶음의 다음 키는 «- » 뒤 칸에 맞춰 들여 쓴다
                lines[pos[0]] = (indent + 2, item, no)
                out.append(mapping(indent + 2))
            else:
                pos[0] += 1
                out.append(_scalar(item))
        return out

    if not lines:
        raise Unmeasurable("명세가 비어 있음")
    result = block(lines[0][0])
    if pos[0] != len(lines):
        raise Unmeasurable("명세 %d행: 읽지 못하고 남음" % lines[pos[0]][2])
    return result


def load_spec(path, command):
    try:
        with open(path, encoding="utf-8") as fh:
            spec = parse_yaml(fh.read())
    except OSError as e:
        raise Unmeasurable("명세 파일을 읽지 못함: %s (%s)" % (path, e.strerror))
    cmd = ((spec or {}).get("commands") or {}).get(command)
    if not isinstance(cmd, dict):
        raise Unmeasurable("명세에 commands.%s 가 없음: %s" % (command, path))
    for key in ("agent", "model", "batch", "min_workers"):
        if key not in cmd:
            raise Unmeasurable("명세 commands.%s.%s 가 없음" % (command, key))
    if not isinstance(cmd["batch"], int) or cmd["batch"] < 1:
        raise Unmeasurable("명세 commands.%s.batch 는 1 이상 정수" % command)
    return cmd


def project_install():
    """이 대본이 <프로젝트>/.claude/scripts/ 에 있으면 프로젝트 설치."""
    return os.path.basename(os.path.dirname(HERE)) == ".claude"


# ── 볼트 훑기 ─────────────────────────────────────────────────────
def frontmatter(text):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    out = []
    for line in lines[1:]:
        if line.strip() in ("---", "..."):
            break
        out.append(line)
    return out


def is_moc_file(full):
    if os.path.basename(full).lower().endswith("-moc.md"):
        return True
    try:
        with open(full, encoding="utf-8", errors="replace") as fh:
            head = fh.read(4000)
    except OSError:
        return False
    fm = frontmatter(head)
    for line in fm:
        m = re.match(r"^type:\s*[\"']?moc[\"']?\s*$", line.strip(), re.I)
        if m:
            return True
    tags_block = "\n".join(fm)
    return bool(re.search(r"(?im)^tags:.*\bmoc\b", tags_block) or re.search(r"(?im)^\s*-\s*[\"']?moc[\"']?\s*$", tags_block))


def scan_notes(vault):
    """볼트의 노트(.md) 상대 경로 목록 — 숨김 폴더·SKIP_DIRS 는 뺀다."""
    out = []
    for root, dirs, names in os.walk(vault):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for n in names:
            if n.lower().endswith(".md") and not n.startswith("."):
                out.append(os.path.relpath(os.path.join(root, n), vault).replace(os.sep, "/"))
    return sorted(out)


def nfc(text):
    return unicodedata.normalize("NFC", text or "")


def vault_rel(vault, note):
    """일꾼이 적은 노트 경로 → 볼트 상대 경로(NFC · / 구분). 볼트 밖 절대 경로는 그대로 둔다."""
    n = (note or "").strip().replace("\\", "/")
    if os.path.isabs(n):
        real_v = nfc(os.path.realpath(vault).replace(os.sep, "/").rstrip("/")) + "/"
        real_n = nfc(os.path.realpath(n).replace(os.sep, "/"))
        return real_n[len(real_v):] if real_n.startswith(real_v) else real_n
    return nfc(n)


def counts_as_new_note(rel, mocs):
    top = rel.split("/", 1)[0]
    if top in NOT_NOTE_TOP or os.path.basename(rel) == LOG_NAME:
        return False
    return nfc(os.path.basename(rel)[:-3]) not in mocs


def norm_folder(folder):
    f = (folder or "").strip().replace("\\", "/").strip("/")
    parts = [p for p in f.split("/") if p not in ("", ".")]
    if not parts or ".." in parts or os.path.isabs(folder.strip()):
        raise Unmeasurable("저장 폴더가 볼트 안 상대 경로가 아님: %r" % folder)
    if parts[0] in NOT_NOTE_TOP:
        raise Unmeasurable("저장 폴더로 쓸 수 없는 자리: %s (000-START-HERE · _meta 는 노트 자리가 아님)" % folder)
    return "/".join(parts)


def mocmap_planned(vault):
    """000-START-HERE/MOC-Map.md 의 «생성 예정» 행: {폴더: MOC 이름}."""
    path = os.path.join(vault, "000-START-HERE", "MOC-Map.md")
    out = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if "생성 예정" not in line:
                    continue
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) >= 3:
                    m = re.search(r"\[\[([^\]|#]+)", cells[1])
                    if m:
                        out[cells[2].strip("/")] = m.group(1).strip()
    except OSError:
        pass
    return out


def pick_moc(vault, folder, notes, planned):
    """한 건 처리 STEP 3.5 의 이름 규칙: 폴더에 MOC 가 있으면 그것 · MOC-Map 생성 예정 이름 ·
    <폴더이름>-MOC · 그 이름이 볼트 다른 곳에 있으면 <상위>-<폴더이름>-MOC."""
    inside = sorted(r for r in notes if os.path.dirname(r) == folder)
    for rel in inside:
        if is_moc_file(os.path.join(vault, rel)):
            return os.path.basename(rel)[:-3], "있음"
    stems = {}
    for rel in notes:
        stems.setdefault(os.path.basename(rel)[:-3].lower(), []).append(rel)
    if folder in planned and planned[folder].lower() not in stems:
        return planned[folder], "만들 것"
    parts = folder.split("/")
    name = parts[-1] + "-MOC"
    if name.lower() in stems and len(parts) >= 2:
        name = parts[-2] + "-" + parts[-1] + "-MOC"
    if name.lower() in stems:
        raise Unmeasurable("목차 노트 이름이 볼트에 이미 있음(다른 폴더): %s.md — 저장 폴더 %s" % (name, folder))
    return name, "만들 것"


# ── plan ───────────────────────────────────────────────────────────
def source_value(source_abs, vault, source_root=None):
    """노트 frontmatter source 값 — 절대 경로를 남기지 않는다(사용자 이름이 찍히지 않게).
    볼트 안 = 볼트 상대 경로 · 홈 안 = ~/… · 그 밖(WSL /mnt/c/… · 외장 볼륨 · 임시 폴더) = <원본 폴더 이름>/<원본 안 상대 경로>
    (원본 폴더를 모르면 파일 이름만)."""
    real = nfc(os.path.realpath(source_abs).replace(os.sep, "/"))
    real_v = nfc(os.path.realpath(vault).replace(os.sep, "/").rstrip("/")) + "/"
    if real.startswith(real_v):
        return real[len(real_v):]
    home = nfc(os.path.realpath(os.path.expanduser("~")).replace(os.sep, "/").rstrip("/")) + "/"
    if real.startswith(home):
        return "~/" + real[len(home):]
    if source_root:
        root = nfc(os.path.realpath(source_root).replace(os.sep, "/").rstrip("/"))
        if real.startswith(root + "/"):
            return os.path.basename(root) + "/" + real[len(root) + 1:]
    return os.path.basename(real)


def existing_sources(vault, notes):
    """{정규화한 source 값: 노트 상대 경로} — frontmatter 의 source 한 줄만 본다."""
    out = {}
    for rel in notes:
        if rel.split("/", 1)[0] in NOT_NOTE_TOP:
            continue
        try:
            with open(os.path.join(vault, rel), encoding="utf-8", errors="replace") as fh:
                head = fh.read(4000)
        except OSError:
            continue
        for line in frontmatter(head):
            m = re.match(r"^source:\s*(.+?)\s*$", line)
            if m:
                val = nfc(m.group(1).strip().strip("\"'"))
                if val:
                    out.setdefault(val, rel)
                break
    return out


def already_in(source_abs, value, have):
    real = nfc(os.path.realpath(source_abs).replace(os.sep, "/"))
    for cand in (value, real, nfc(source_abs.replace(os.sep, "/")), os.path.basename(real)):
        if cand in have:
            return have[cand]
    return None


# ── 정리 방식(prefs) — bulk 는 묻지 않고 여기서 정한다 ──────────────────
PREF_KEYS = ("detail", "focus", "link", "split")
# (프로필 칸, 낱말, 바꿀 값) — 한 건 처리 STEP 1 의 «프로필 → 기본값 유도» 예를 그대로 옮긴 것 · 칸마다 위에서 먼저 걸린 것
PREF_RULES = [
    ("roles", ("코드", "기술", "개발", "code", "engineer"), {"focus": "기술/코드"}),
    ("roles", ("글쓰기", "리서치", "연구", "writing", "research"), {"focus": "개념/이론", "detail": "상세"}),
    ("info_flow", ("링크", "pdf", "못 찾", "못찾"), {"link": "최대"}),
]


def profile_fields(text):
    """USER-PROFILE.md frontmatter 의 칸 → 그 칸(과 아래 들여쓴 줄)의 글자(NFC · 소문자). frontmatter 가 없으면 None."""
    fm = frontmatter(text)
    if not fm:
        return None
    out, key = {}, None
    for line in fm:
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", line)
        if m:
            key = m.group(1)
            out[key] = m.group(2)
        elif key and (line.startswith((" ", "-")) or not line.strip()):
            out[key] += " " + line.strip()
    return {k: nfc(v).lower() for k, v in out.items()}


def read_prefs(vault, spec):
    base = spec.get("prefs_default")
    if not isinstance(base, dict) or any(not base.get(k) for k in PREF_KEYS):
        raise Unmeasurable("명세 commands.bulk.prefs_default 에 %s 가 다 있어야 함" % " · ".join(PREF_KEYS))
    prefs = {k: str(base[k]) for k in PREF_KEYS}
    places = [(os.path.join(vault, "_meta", "USER-PROFILE.md"), "볼트 _meta/USER-PROFILE.md"),
              (os.path.join(os.path.expanduser("~"), ".claude", "USER-PROFILE.md"), "~/.claude/USER-PROFILE.md")]
    found = next(((f, label) for f, label in places if os.path.isfile(f)), None)
    if not found:
        prefs["from"] = "기본값(프로필 없음)"
        return prefs
    try:
        with open(found[0], encoding="utf-8", errors="strict") as fh:
            fields = profile_fields(fh.read(20000))
    except (OSError, UnicodeDecodeError):
        fields = None
    if fields is None:
        prefs["from"] = "기본값(프로필 못 읽음: %s)" % found[1]
        return prefs
    changed = set()
    for field, words, change in PREF_RULES:
        text = fields.get(field, "")
        if any(w in text for w in words):
            for k, v in change.items():
                if k not in changed:
                    prefs[k] = v
                    changed.add(k)
    prefs["split"] = str(base["split"])  # 일꾼은 노트 한 장만 쓴다
    prefs["from"] = ("프로필 값(%s)" % found[1]) if changed else ("기본값(%s 에 바꿀 낱말 없음)" % found[1])
    return prefs


def prefs_line(prefs):
    return "정리 방식: 상세 수준 %s · 중점 %s · 연결 수준 %s · 노트 분할 %s (%s)" % (
        prefs["detail"], prefs["focus"], prefs["link"], prefs["split"], prefs["from"])


# ── 노트 꼴 ──────────────────────────────────────────────────────────
def shape_missing(full, fields, sections):
    """노트에 빠진 frontmatter 칸과 «## 절» 제목 목록. 파일을 못 읽으면 ["(읽지 못함)"]."""
    try:
        with open(full, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError:
        return ["(읽지 못함)"]
    keys = set()
    for line in frontmatter(text):
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):", line)
        if m:
            keys.add(m.group(1))
    heads, fence = set(), False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
            continue
        m = None if fence else re.match(r"^##\s+(.+?)\s*#*\s*$", line)
        if m:
            heads.add(nfc(m.group(1)))
    miss = ["칸 " + k for k in fields if k not in keys]
    miss += ["절 ## " + h for h in sections if nfc(h) not in heads]
    return miss


def note_shape_spec(spec):
    fields, sections = spec.get("note_frontmatter"), spec.get("note_sections")
    if not isinstance(fields, list) or not isinstance(sections, list) or not fields or not sections:
        raise Unmeasurable("명세 commands.bulk.note_frontmatter · note_sections 가 목록이어야 함")
    return [str(x) for x in fields], [str(x) for x in sections]


# ── 노트 파일 이름 · 목차 노트 · 확인 창 글 ─────────────────────────────
BAD_NAME = re.compile(r'[\\/:*?"<>|]')


def note_stem(rel):
    """원본 파일 이름에서 확장자를 뗀 것(NFC) · 파일 이름에 못 쓰는 글자(\\ / : * ? " < > |)만 «-» 로."""
    stem = os.path.splitext(os.path.basename(nfc(rel)))[0]
    stem = BAD_NAME.sub("-", stem).strip().rstrip(".") or "노트"
    return stem


def assign_note_names(tasks, notes):
    """번호 순으로 note_name · note_path 를 정한다. 볼트의 노트·목차 노트·앞 번호의 이름과 겹치면(대소문자 무시)
    « (2)» « (3)» … — 링크가 이름으로 찾아가므로 볼트 안에서 하나여야 한다."""
    taken = {nfc(os.path.basename(r)[:-3]).lower() for r in notes}
    taken |= {nfc(t["moc"]).lower() for t in tasks}
    for t in tasks:
        base = note_stem(t["source_rel"])
        name, n = base, 1
        while name.lower() in taken:
            n += 1
            name = "%s (%d)" % (base, n)
        taken.add(name.lower())
        t["note_name"] = name
        t["note_path"] = "%s/%s.md" % (t["folder"], name)


CONFIRM_HEADER = "확인"


def confirm_text(vault, tasks, already, prefs):
    """확인 창(AskUserQuestion) 질문 글 — 본 세션은 이 글을 한 글자도 바꾸지 않고 넣는다."""
    by_folder = {}
    for t in tasks:
        by_folder[t["folder"]] = by_folder.get(t["folder"], 0) + 1
    _home = os.path.realpath(os.path.expanduser("~")).rstrip(os.sep)
    _rv = os.path.realpath(vault)
    shown = ("~" + _rv[len(_home):]) if (_rv == _home or _rv.startswith(_home + os.sep)) else vault  # 화면에 사용자 이름이 안 보이게
    lines = ["노트 %d개를 넣을까요? (볼트: %s)" % (len(tasks), shown),
             "- 저장 폴더: " + " · ".join("%s %d" % kv for kv in sorted(by_folder.items()))]
    if already:
        lines.append("- 이미 있어 건너뜀: %d" % len(already))
    lines.append("- " + prefs_line(prefs))
    return "\n".join(lines)


def moc_body_line(name):
    return "- [[%s]]" % name


def build_bulk(args, spec, vault):
    if not args.plan_json:
        raise Unmeasurable("bulk 는 --plan-json 이 필요")
    assign = {}
    try:
        with open(args.plan_json, encoding="utf-8") as fh:
            plan = json.load(fh)
        if args.assign:
            with open(args.assign, encoding="utf-8") as fh:
                assign = json.load(fh)
    except (OSError, ValueError) as e:
        raise Unmeasurable("입력 JSON 을 읽지 못함: %s" % e)
    if not isinstance(assign, dict):
        raise Unmeasurable("--assign 은 {\"원본 상대경로\": \"저장 폴더\"} 꼴 JSON")
    source, include = plan.get("source"), plan.get("include")
    if not source or not isinstance(include, list):
        raise Unmeasurable("--plan-json 이 km_bulk_plan.py --json 출력 꼴이 아님")
    numbered = list(enumerate(include, 1))
    if args.only:
        try:
            keep = {int(x) for x in re.split(r"[,\s]+", args.only.strip()) if x}
        except ValueError:
            raise Unmeasurable("--only 는 쉼표로 이은 번호: %r" % args.only)
        numbered = [(i, it) for i, it in numbered if i in keep]
    if not numbered:
        raise Unmeasurable("넣을 파일이 0건")
    notes = scan_notes(vault)
    planned = mocmap_planned(vault)
    have = existing_sources(vault, notes)
    tasks, moc_cache, already = [], {}, []
    width = max(2, len(str(len(include))))
    for i, item in numbered:  # 번호 = 계획 표의 원래 번호(«일부만» 이어도 바꾸지 않음)
        rel = item.get("path")
        chosen = assign.get(rel) or item.get("folder")
        if not chosen:
            raise Unmeasurable("저장 폴더가 정해지지 않은 파일: %s (km_bulk_plan.py --json --vault 출력을 넣어야 함)" % rel)
        folder = norm_folder(str(chosen))
        src_abs = os.path.join(source, rel)
        value = source_value(src_abs, vault, source)
        tid = str(i).zfill(width)
        hit = already_in(src_abs, value, have)
        if hit:
            already.append({"id": tid, "source_rel": rel, "note": hit})
            continue
        if folder not in moc_cache:
            moc_cache[folder] = pick_moc(vault, folder, notes, planned)
        moc, state = moc_cache[folder]
        tasks.append({"id": tid, "source": src_abs, "source_rel": rel, "source_value": value,
                      "kind": item.get("kind", ""), "basis": item.get("basis", ""),
                      "folder": folder, "moc": moc, "moc_state": state})
    args.already = already
    args.prefs = read_prefs(vault, spec)
    args.shape = note_shape_spec(spec)
    for t in tasks:
        t["moc_path"] = "%s/%s.md" % (t["folder"], t["moc"])
    assign_note_names(tasks, notes)
    args.confirm = confirm_text(vault, tasks, already, args.prefs)
    floor = spec.get("min_workers_floor", 0) or 0
    need = len(tasks) if spec["min_workers"] == "tasks" else int(spec["min_workers"])
    if len(tasks) >= floor:
        need = max(need, floor)
    return tasks, need, notes


def build_setup(args, spec, vault):
    base = spec.get("tasks") or []
    if not isinstance(base, list) or not all(isinstance(t, dict) and t.get("id") for t in base):
        raise Unmeasurable("명세 commands.setup.tasks 가 «- id: …» 목록이 아님")
    notes = scan_notes(vault) if os.path.isdir(vault) else []
    split_over = spec.get("split_over_notes") or 0
    max_split = spec.get("max_split") or 0
    tasks = []
    for t in base:
        if t["id"] == "vault-scan" and split_over and len(notes) > split_over and max_split:
            tops = sorted({r.split("/", 1)[0] for r in notes if "/" in r and r.split("/", 1)[0] not in NOT_NOTE_TOP})
            groups = [tops[i::max_split] for i in range(min(max_split, len(tops)))] or [[]]
            groups[0] = ["(볼트 맨 위 파일)"] + groups[0]
            for g in groups:
                tasks.append({"id": "vault-scan-%d" % (len(tasks) + 1), "work": t.get("work", ""), "folders": g})
        else:
            tasks.append({"id": str(t["id"]), "work": t.get("work", "")})
    need = int(spec["min_workers"])
    if len(tasks) < need:
        raise Unmeasurable("명세의 setup 일꾼 %d개 < 최소 %d개" % (len(tasks), need))
    return tasks, need, notes


def cmd_plan(args):
    spec = load_spec(args.spec, args.command)
    vault = os.path.abspath(os.path.expanduser(args.vault))
    if args.command == "bulk" and not os.path.isdir(vault):
        raise Unmeasurable("볼트 폴더가 없음: %s" % vault)
    agent = spec.get("agent_project_install") if project_install() and spec.get("agent_project_install") else spec["agent"]
    if args.command == "bulk":
        tasks, need, notes = build_bulk(args, spec, vault)
    else:
        tasks, need, notes = build_setup(args, spec, vault)
    batch = spec["batch"]
    rounds = (len(tasks) + batch - 1) // batch
    run_dir = None
    if not args.dry_run:
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        runs = os.path.abspath(os.path.expanduser(args.runs_dir)) if args.runs_dir else os.path.join(os.environ.get("TMPDIR") or "/tmp", "km-runs")
        run_dir = os.path.join(runs, "%s-%s" % (args.command, stamp))
        n = 1
        while os.path.exists(run_dir):
            n += 1
            run_dir = os.path.join(runs, "%s-%s-%d" % (args.command, stamp, n))
        for t in tasks:
            t["receipt"] = os.path.join(run_dir, "receipts", t["id"] + ".json")
        os.makedirs(os.path.join(run_dir, "receipts"))
        record = {"command": args.command, "created": stamp, "vault": vault, "agent": agent,
                  "model": spec["model"], "batch": batch, "min_workers": need, "retry": spec.get("retry", 0),
                  "tasks": tasks, "already": getattr(args, "already", []), "prefs": getattr(args, "prefs", None),
                  "confirm_text": getattr(args, "confirm", None),
                  "note_frontmatter": (getattr(args, "shape", None) or [[], []])[0],
                  "note_sections": (getattr(args, "shape", None) or [[], []])[1],
                  "notes_before": notes if args.command == "bulk" else []}
        with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8") as fh:
            json.dump(record, fh, ensure_ascii=False, indent=1)
    if args.json:
        print(json.dumps({"command": args.command, "agent": agent, "model": spec["model"], "batch": batch,
                          "rounds": rounds, "min_workers": need, "run": run_dir, "tasks": tasks,
                          "already": getattr(args, "already", []), "prefs": getattr(args, "prefs", None),
                          "confirm_header": CONFIRM_HEADER if args.command == "bulk" else None,
                          "confirm_text": getattr(args, "confirm", None)},
                         ensure_ascii=False, indent=1))
        return 0
    print("발주 표 — /km:%s · 일꾼 %d개 · 에이전트 %s · model %s · 한 번에 %d개(묶음 %d번) · 최소 일꾼 %d"
          % (args.command, len(tasks), agent, spec["model"], batch, rounds, need))
    if args.command == "bulk":
        print(prefs_line(args.prefs))
        print("| 번호 | 원본 | 종류 | 저장 자리 | 근거 | 목차 노트 |")
        print("|---|---|---|---|---|---|")
        for t in tasks:
            print("| %s | %s | %s | %s | %s | [[%s]] (%s) |" % (t["id"], t["source_rel"], t["kind"] or "—", t["note_path"],
                                                     t["basis"] or "지정", t["moc"], t["moc_state"]))
        for a in getattr(args, "already", []):
            print("| %s | %s | — | 이미 있음 → %s | — | — |" % (a["id"], a["source_rel"], a["note"]))
        if tasks:
            print("--- 확인 창 글(제목 «%s» · 아래 줄 그대로) ---" % CONFIRM_HEADER)
            print(args.confirm)
            print("--- 끝 ---")
    else:
        print("| 번호 | 맡는 일 |")
        print("|---|---|")
        for t in tasks:
            extra = (" — 폴더: " + ", ".join(t["folders"])) if t.get("folders") else ""
            print("| %s | %s%s |" % (t["id"], t["work"], extra))
    if run_dir:
        print("RUN=%s" % run_dir)
    else:
        print("(미리 보기 — 기록을 만들지 않았어요)")
    return 0


# ── receipt ────────────────────────────────────────────────────────
def load_run(run):
    path = os.path.join(run, "run.json")
    try:
        with open(path, encoding="utf-8") as fh:
            rec = json.load(fh)
    except (OSError, ValueError) as e:
        raise Unmeasurable("기록을 읽지 못함: %s (%s)" % (path, e))
    if not isinstance(rec.get("tasks"), list) or "min_workers" not in rec:
        raise Unmeasurable("기록 꼴이 아님: %s" % path)
    return rec


def cmd_receipt(args):
    rec = load_run(args.run)
    ids = {t["id"] for t in rec["tasks"]}
    if args.id not in ids:
        raise Unmeasurable("발주에 없는 번호: %s (있는 번호: %s)" % (args.id, ", ".join(sorted(ids))))
    src = args.source or ""
    if src and os.path.isabs(os.path.expanduser(src)):  # 영수증에도 절대 경로를 남기지 않는다 — 발주 표의 값으로
        task = next(t for t in rec["tasks"] if t["id"] == args.id)
        src = task.get("source_value") or source_value(os.path.expanduser(src), rec.get("vault") or "/")
    line = {"id": args.id, "status": args.status, "note": args.note or "", "source": src,
            "model": args.model or "unknown", "reason": args.reason or "",
            "at": datetime.datetime.now().isoformat(timespec="seconds")}
    path = os.path.join(args.run, "receipts", args.id + ".json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")
    os.replace(tmp, path)
    print("영수증 씀: %s" % path)
    return 0


# ── shape ──────────────────────────────────────────────────────────
def task_of(rec, tid):
    for t in rec["tasks"]:
        if t["id"] == tid:
            return t
    raise Unmeasurable("발주에 없는 번호: %s" % tid)


def cmd_shape(args):
    rec = load_run(args.run)
    if rec.get("command") != "bulk":
        raise Unmeasurable("shape 는 bulk 기록에서만")
    vault = rec["vault"]
    note = task_of(rec, args.id)["note_path"]
    if not os.path.isfile(os.path.join(vault, note)):
        print("SHAPE=어긋남 — 발주 표의 자리에 노트가 없음: %s" % note)
        return 1
    miss = shape_missing(os.path.join(vault, note), rec.get("note_frontmatter") or [], rec.get("note_sections") or [])
    if miss:
        print("SHAPE=어긋남 — %s (빠진 것: %s)" % (note, ", ".join(miss)))
        return 1
    print("SHAPE=OK — %s" % note)
    return 0


# ── moc ────────────────────────────────────────────────────────────
def cmd_moc(args):
    """일꾼이 다 끝난 뒤 한 번: 발주 표의 목차 노트가 없으면 1.8.22 꼴(frontmatter type: MOC)로 만들고,
    ok 영수증이 있고 발주 표 자리에 실제로 생긴 노트를 번호 순으로 «- [[이름]]» 한 줄씩 붙인다(이미 있는 줄은 건너뜀)."""
    rec = load_run(args.run)
    if rec.get("command") != "bulk":
        raise Unmeasurable("moc 는 bulk 기록에서만")
    vault = rec["vault"]
    rdir = os.path.join(args.run, "receipts")
    ok_ids = set()
    for t in rec["tasks"]:
        f = os.path.join(rdir, t["id"] + ".json")
        try:
            with open(f, encoding="utf-8") as fh:
                if json.loads(fh.read().strip().splitlines()[0]).get("status") == "ok":
                    ok_ids.add(t["id"])
        except (OSError, ValueError, IndexError):
            pass
    made, added, kept = [], 0, 0
    for t in sorted(rec["tasks"], key=lambda x: x["id"]):
        moc_full = os.path.join(vault, t["moc_path"])
        if not os.path.isfile(moc_full):
            os.makedirs(os.path.dirname(moc_full), exist_ok=True)
            with open(moc_full, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("---\ntype: MOC\n---\n")
            made.append(t["moc_path"])
        if t["id"] not in ok_ids or not os.path.isfile(os.path.join(vault, t["note_path"])):
            continue
        line = moc_body_line(t["note_name"])
        with open(moc_full, encoding="utf-8", errors="replace") as fh:
            body = fh.read()
        if line in body.splitlines():
            kept += 1
            continue
        with open(moc_full, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(("" if body.endswith("\n") or not body else "\n") + line + "\n")
        added += 1
    print("목차 노트: 새로 만듦 %d · 링크 줄 붙임 %d · 이미 있어 건너뜀 %d" % (len(made), added, kept))
    for m in made:
        print("  만듦: %s" % m)
    return 0


# ── check ──────────────────────────────────────────────────────────
def cmd_check(args):
    rec = load_run(args.run)
    tasks = {t["id"]: t for t in rec["tasks"]}
    rdir = os.path.join(args.run, "receipts")
    receipts, broken = {}, []
    for name in sorted(os.listdir(rdir)) if os.path.isdir(rdir) else []:
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(rdir, name), encoding="utf-8") as fh:
                r = json.loads(fh.read().strip().splitlines()[0])
            if r.get("id") not in tasks or r.get("status") not in STATUSES or name != r["id"] + ".json":
                raise ValueError("번호·상태가 발주와 맞지 않음")
            receipts[r["id"]] = r
        except (OSError, ValueError, IndexError, AttributeError) as e:
            broken.append("%s (%s)" % (name, e))
    reasons = []
    need = rec["min_workers"]
    if len(receipts) < need:
        missing = [i for i in sorted(tasks) if i not in receipts]
        reasons.append("영수증 %d개 < 최소 일꾼 %d개 — 영수증 없는 번호: %s" % (len(receipts), need, ", ".join(missing) or "-"))
    if broken:
        reasons.append("읽지 못한 영수증: " + "; ".join(broken))
    unclaimed, vanished = [], []
    if rec.get("command") == "bulk":
        vault = rec["vault"]
        if not os.path.isdir(vault):
            raise Unmeasurable("볼트 폴더가 없음: %s" % vault)
        mocs = {nfc(t["moc"]) for t in rec["tasks"]}
        claimed, misshaped, misplaced = set(), [], []
        fields, sections = rec.get("note_frontmatter") or [], rec.get("note_sections") or []
        for r in sorted(receipts.values(), key=lambda x: x["id"]):
            if r["status"] == "ok":
                note = vault_rel(vault, r.get("note", ""))
                claimed.add(note)
                want = nfc(tasks[r["id"]].get("note_path", "")) if tasks[r["id"]].get("note_path") else None
                if not note or os.path.isabs(note) or not os.path.isfile(os.path.join(vault, note)):
                    vanished.append("%s → %s" % (r["id"], note or "(경로 없음)"))
                elif want and nfc(note) != want:
                    misplaced.append("%s %s (발주 표 자리 %s)" % (r["id"], note, want))
                elif fields or sections:
                    miss = shape_missing(os.path.join(vault, note), fields, sections)
                    if miss:
                        misshaped.append("%s %s (빠진 것: %s)" % (r["id"], note, ", ".join(miss)))
        before = {nfc(x) for x in rec.get("notes_before") or []}
        for rel in scan_notes(vault):
            if nfc(rel) not in before and nfc(rel) not in claimed and counts_as_new_note(rel, mocs):
                unclaimed.append(rel)
        if unclaimed:
            reasons.append("영수증 없는 새 노트 %d개: %s" % (len(unclaimed), ", ".join(unclaimed)))
        if vanished:
            reasons.append("영수증이 말한 노트가 없음: " + ", ".join(vanished))
        if misshaped:
            reasons.append("꼴 어긋남 %d개: %s" % (len(misshaped), "; ".join(misshaped)))
        if misplaced:
            reasons.append("자리 어긋남 %d개: %s" % (len(misplaced), "; ".join(misplaced)))
    models = {}
    for r in receipts.values():
        models[r.get("model") or "unknown"] = models.get(r.get("model") or "unknown", 0) + 1
    stat = {s: sum(1 for r in receipts.values() if r["status"] == s) for s in STATUSES}
    ok = not reasons
    if args.json:
        print(json.dumps({"pass": ok, "receipts": len(receipts), "min_workers": need, "status": stat,
                          "models": models, "unclaimed": unclaimed, "reasons": reasons}, ensure_ascii=False, indent=1))
    else:
        print("위임 확인 — /km:%s · 영수증 %d/%d (최소 %d) · ok %d · skip %d · fail %d · 일꾼이 적은 모델: %s"
              % (rec.get("command"), len(receipts), len(tasks), need, stat["ok"], stat["skip"], stat["fail"],
                 ", ".join("%s×%d" % kv for kv in sorted(models.items())) or "-"))
        for r in reasons:
            print("  - " + r)
        print("(이 확인은 도구 호출을 직접 보지 못하고 영수증과 파일로만 판정해요)")
        print("DELEGATION_CHECK=%s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="km 서브에이전트 위임 관문 (plan · receipt · shape · check)")
    sub = ap.add_subparsers(dest="action")
    p = sub.add_parser("plan")
    p.add_argument("--command", required=True, choices=("bulk", "setup"))
    p.add_argument("--vault", required=True)
    p.add_argument("--plan-json")
    p.add_argument("--assign")
    p.add_argument("--only", help="bulk: 계획 표의 «넣기» 번호만(쉼표) — 확인에서 «일부만» 골랐을 때")
    p.add_argument("--runs-dir")
    p.add_argument("--spec", default=DEFAULT_SPEC)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--json", action="store_true")
    r = sub.add_parser("receipt")
    r.add_argument("--run", required=True)
    r.add_argument("--id", required=True)
    r.add_argument("--status", required=True, choices=STATUSES)
    r.add_argument("--note")
    r.add_argument("--source")
    r.add_argument("--model")
    r.add_argument("--reason")
    sh = sub.add_parser("shape")
    sh.add_argument("--run", required=True)
    sh.add_argument("--id", required=True)
    m = sub.add_parser("moc")
    m.add_argument("--run", required=True)
    c = sub.add_parser("check")
    c.add_argument("--run", required=True)
    c.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if not args.action:
        ap.print_help(sys.stderr)
        return 2
    try:
        return {"plan": cmd_plan, "receipt": cmd_receipt, "shape": cmd_shape, "moc": cmd_moc, "check": cmd_check}[args.action](args)
    except Unmeasurable as e:
        sys.stderr.write("측정 불가: %s - exit 2 는 통과 취급 ❌\n" % e)
        return 2
    except OSError as e:
        sys.stderr.write("측정 불가: %s - exit 2 는 통과 취급 ❌\n" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
