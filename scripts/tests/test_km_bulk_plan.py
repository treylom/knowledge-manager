#!/usr/bin/env python3
"""test_km_bulk_plan.py — /km:bulk 의 목록 도구(scripts/km_bulk_plan.py)를 합성 폴더로 시험한다.

  python3 -I -B scripts/tests/test_km_bulk_plan.py

보는 것: 지원·미지원 갈래와 까닭 · 하위 폴더 · 숨김·링크·빈 파일·큰 파일 · 한글 이름 ·
종료 코드(0 넣을 것 있음 / 1 없음 / 2 측정 불가) · JSON 모양 · 같은 입력이면 같은 출력 ·
원본 폴더가 바이트·수정 시각까지 그대로인지 · --json 머리글(frontmatter 칸 · 첫 제목 · 본문 앞 400자 · PDF 빈 값 · 표에는 안 실림) ·
이름에 특수 글자가 든 파일은 건너뛰고 표에 몇 건인지 적는지 · 띄어쓰기 · 작은따옴표 · 괄호 · & · 맨 앞 «-» 가 든 이름은 일꾼의 명령까지 그대로 가는지. 임시 폴더만 만들고 지운다. 표준 라이브러리만.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(REPO, "scripts", "km_bulk_plan.py")
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" — " + detail if detail else ""))
    if not ok:
        fails.append(name)


def run(*args):
    p = subprocess.run([sys.executable, "-I", "-B", SCRIPT] + list(args),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
    return p.returncode, p.stdout, p.stderr


def snapshot(root):
    snap = {}
    for dp, dn, fn in os.walk(root):
        for n in dn + fn:
            full = os.path.join(dp, n)
            st = os.lstat(full)
            body = open(full, "rb").read() if os.path.isfile(full) and not os.path.islink(full) else None
            snap[os.path.relpath(full, root)] = (st.st_mtime_ns, st.st_size, body)
    return snap


def write(root, rel, data=b"x"):
    full = os.path.join(root, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as fh:
        fh.write(data)


with tempfile.TemporaryDirectory() as tmp:
    src = os.path.join(tmp, "원본 자료")
    os.makedirs(src)
    write(src, "a.md", b"# a\nhello\n")
    write(src, "b.txt", b"plain text\n")
    write(src, "하위/c.markdown", b"# c\n")
    write(src, "하위/한글 보고서.md", b"# k\n")
    write(src, "paper.PDF", b"%PDF-1.4\n")
    write(src, "image.png", b"\x89PNG")
    write(src, "README", b"no ext")
    write(src, "empty.md", b"")
    write(src, ".secret.md", b"hidden")
    write(src, ".git/config.md", b"hidden dir")
    write(src, "big.md", b"x" * (2 * 1048576 + 1))
    try:
        os.symlink(os.path.join(src, "a.md"), os.path.join(src, "link.md"))
        have_link = True
    except (OSError, NotImplementedError, AttributeError):
        have_link = False

    before = snapshot(src)
    rc, out, err = run(src, "--json", "--max-mb", "2")
    check("exit-0-when-supported-present", rc == 0, "rc=%d err=%s" % (rc, err.strip()[:80]))
    data = json.loads(out)
    inc = [e["path"] for e in data["include"]]
    skp = {e["path"]: e["reason"] for e in data["skip"]}
    check("include-set", inc == ["a.md", "b.txt", "paper.PDF", "하위/c.markdown", "하위/한글 보고서.md"], str(inc))
    check("include-sorted", inc == sorted(inc))
    check("skip-unsupported-reason", "지원하지 않는 종류" in skp.get("image.png", "") and ".png" in skp.get("image.png", ""), str(skp.get("image.png")))
    check("skip-no-extension", "확장자 없음" in skp.get("README", ""), str(skp.get("README")))
    check("skip-empty", skp.get("empty.md") == "빈 파일(0바이트)", str(skp.get("empty.md")))
    check("skip-hidden-file", skp.get(".secret.md") == "숨김 파일·폴더", str(skp.get(".secret.md")))
    check("skip-hidden-dir-once-not-descended", skp.get(".git/") == "숨김 파일·폴더" and ".git/config.md" not in skp and ".git/config.md" not in inc)
    check("skip-too-big", "크기 초과" in skp.get("big.md", ""), str(skp.get("big.md")))
    if have_link:
        check("skip-symlink", "심볼릭 링크" in skp.get("link.md", ""), str(skp.get("link.md")))
        check("symlink-not-in-include", "link.md" not in inc)
    check("counts", data["counts"] == {"include": len(inc), "skip": len(skp)}, str(data["counts"]))
    check("source-untouched", snapshot(src) == before)
    heads = {e["path"]: e.get("head") for e in data["include"]}
    check("head-md-title-and-text", heads["a.md"] == {"frontmatter": {}, "title": "a", "text": "# a hello"}, str(heads["a.md"]))
    check("head-txt-no-title", heads["b.txt"] == {"frontmatter": {}, "title": "", "text": "plain text"}, str(heads["b.txt"]))
    check("head-pdf-empty", heads["paper.PDF"] == {"frontmatter": {}, "title": "", "text": ""}, str(heads["paper.PDF"]))

    fm_dir = os.path.join(tmp, "fm")
    os.makedirs(fm_dir)
    long_body = "가" * 1000
    write(fm_dir, "p.md", ("---\ntitle: \"주의 집중\"\nauthor: Vaswani\ntags:\n  - nlp\n  - paper\n---\n# Attention\n\n" + long_body + "\nZZQXTAIL\n").encode("utf-8"))
    write(fm_dir, "broken.md", b"---\ntitle: never closed\n# H\nbody\n")
    rc_f, out_f, _ = run(fm_dir, "--json")
    hf = {e["path"]: e["head"] for e in json.loads(out_f)["include"]}
    check("head-frontmatter-fields", hf["p.md"]["frontmatter"] == {"title": "주의 집중", "author": "Vaswani", "tags": "nlp, paper"}, str(hf["p.md"]["frontmatter"]))
    check("head-first-heading", hf["p.md"]["title"] == "Attention")
    check("head-text-400-chars", len(hf["p.md"]["text"]) == 400 and "ZZQXTAIL" not in hf["p.md"]["text"], str(len(hf["p.md"]["text"])))
    check("head-unclosed-frontmatter-is-body", hf["broken.md"]["frontmatter"] == {} and hf["broken.md"]["title"] == "H", str(hf["broken.md"]))
    rc_t, out_t, _ = run(fm_dir)
    check("table-has-no-head-text", "Vaswani" not in out_t and "가가가" not in out_t)

    # ── 저장 폴더 판정(코드) · 결정성 ─────────────────────────
    import unicodedata
    cls = os.path.join(tmp, "cls")
    os.makedirs(cls)
    write(cls, "논문-폴더/x.txt", "제목 x".encode("utf-8"))
    write(cls, "강의기획.txt", "부별 구성".encode("utf-8"))
    write(cls, unicodedata.normalize("NFD", "촬영일정.txt"), "가상 순서".encode("utf-8"))
    write(cls, "KakaoTalk_20261130_질문방.txt", "강의 질문방 대화".encode("utf-8"))
    write(cls, "읽을거리.txt", "목록 https://example.com/a 와 논문 하나".encode("utf-8"))
    write(cls, "웹글.md", "메모\n출처: https://example.com/post\n".encode("utf-8"))
    write(cls, "fm.md", "---\ntype: paper\n---\n본문".encode("utf-8"))
    write(cls, "abs.txt", "Abstract — arXiv 2401.00001".encode("utf-8"))
    write(cls, "잡동사니.txt", "아무 말".encode("utf-8"))
    empty_vault = os.path.join(tmp, "빈볼트")
    os.makedirs(empty_vault)
    rc_c1, out_c1, _ = run(cls, "--json", "--vault", empty_vault)
    rc_c2, out_c2, _ = run(cls, "--json", "--vault", empty_vault)
    check("folder-deterministic-bytes", rc_c1 == 0 and out_c1 == out_c2)
    got = {unicodedata.normalize("NFC", e["path"]): (e["folder"], e["basis"]) for e in json.loads(out_c1)["include"]}
    want = {"논문-폴더/x.txt": "10-논문", "강의기획.txt": "70-내강의", "촬영일정.txt": "70-내강의",
            "KakaoTalk_20261130_질문방.txt": "60-자료", "읽을거리.txt": "60-자료", "웹글.md": "20-웹정리",
            "fm.md": "10-논문", "abs.txt": "10-논문", "잡동사니.txt": "60-자료"}
    for k, v in want.items():
        check("folder-rule-" + k, got.get(k, ("",))[0] == v, str(got.get(k)))
    check("folder-basis-frontmatter", got["fm.md"][1] == "㉣·frontmatter:paper", got["fm.md"][1])
    check("folder-basis-chat-before-lecture", got["KakaoTalk_20261130_질문방.txt"][1] == "㉣·이름:kakaotalk")
    lib_vault = os.path.join(tmp, "lib-vault")
    os.makedirs(os.path.join(lib_vault, "Library"))
    rc_l, out_l, _ = run(cls, "--json", "--vault", lib_vault)
    gl = {unicodedata.normalize("NFC", e["path"]): e["folder"] for e in json.loads(out_l)["include"]}
    check("folder-library-branch", gl["fm.md"] == "Library/Papers" and gl["강의기획.txt"] == "Mine/Lectures", str(gl))
    sd_vault = os.path.join(tmp, "sd-vault")
    write(sd_vault, "000-START-HERE/VAULT-STRUCTURE.md", b"x")
    os.makedirs(os.path.join(sd_vault, "Papers-모음"))
    rc_s, out_s, _ = run(cls, "--json", "--vault", sd_vault)
    gs = {unicodedata.normalize("NFC", e["path"]): e["folder"] for e in json.loads(out_s)["include"]}
    check("folder-structure-doc-branch", gs["fm.md"] == "Papers-모음" and gs["강의기획.txt"] == "70-내강의", str(gs))
    rc_u, out_u, _ = run(cls, "--json", "--folder", "내가/정한")
    check("folder-user-given", all(e["folder"] == "내가/정한" for e in json.loads(out_u)["include"]))
    check("decoy-table-has-no-folder-column", "60-자료" not in run(cls, "--vault", empty_vault)[1])

    rc_a, out_a, _ = run(src, "--max-mb", "2")
    rc_b, out_b, _ = run(src, "--max-mb", "2")
    check("same-input-same-output", rc_a == rc_b == 0 and out_a == out_b)
    check("table-has-columns-and-korean-name", "| # | 처리 | 파일 | 크기 | 까닭 |" in out_a and "하위/한글 보고서.md" in out_a)
    check("table-summary-line", "넣을 파일: 5건" in out_a and ".md 2" in out_a and ".pdf 1" in out_a, out_a.splitlines()[1])

    # 기본 한도(20MB)에서는 2MB 파일이 들어간다 — 한도 인자가 실제로 갈래를 바꾼다
    rc_d, out_d, _ = run(src, "--json")
    check("default-limit-includes-2mb", "big.md" in [e["path"] for e in json.loads(out_d)["include"]])

    only_skip = os.path.join(tmp, "only-skip")
    os.makedirs(only_skip)
    write(only_skip, "pic.png", b"x")
    write(only_skip, "empty.txt", b"")
    rc1, out1, _ = run(only_skip)
    check("exit-1-when-nothing-to-add", rc1 == 1 and "넣을 파일: 0건" in out1, "rc=%d" % rc1)

    empty = os.path.join(tmp, "empty-dir")
    os.makedirs(empty)
    rc_e, _, _ = run(empty)
    check("exit-1-empty-folder", rc_e == 1)

    rc2, _, err2 = run(os.path.join(tmp, "does-not-exist"))
    check("exit-2-missing-folder", rc2 == 2 and "측정 불가" in err2, "rc=%d" % rc2)
    rc3, _, err3 = run(os.path.join(src, "a.md"))
    check("exit-2-file-not-folder", rc3 == 2 and "측정 불가" in err3, "rc=%d" % rc3)

    # ── 이름에 특수 글자 ─────────────────────────────────────
    odd_dir = os.path.join(tmp, "이름")
    made = 0
    for n in ("가격 $100.md", "따옴표 \"안\".txt", "글자 `한 쌍`.md", "역\\슬래시.txt", "줄\n바꿈.txt", "합치면 달라짐 \u1fef.txt", "폴더 $/안쪽.pdf"):
        try:
            write(odd_dir, n)
            made += 1
        except OSError:      # 그 글자를 못 쓰는 파일 시스템
            pass
    fine = ["& 와 (괄호) ! # %.txt", "-맨 앞 줄.txt", "Tom's 노트.md", "폴더/안쪽.md"]
    for n in fine:
        write(odd_dir, n)
    rc_o, out_o, _ = run(odd_dir, "--json", "--vault", empty_vault)
    data = json.loads(out_o)
    check("odd-names-left-out", rc_o == 0 and [e["path"] for e in data["include"]] == fine, str([e["path"] for e in data["include"]]))
    named = [e for e in data["skip"] if e["reason"] == "이름에 특수 글자 — 이름을 바꾼 뒤 다시"]
    check("odd-names-reason-each", made >= 2 and len(named) == made and data["counts"] == {"include": len(fine), "skip": made}, str(data["skip"]))
    check("odd-letters-shown-as-box", {"가격 □100.md", "폴더 □/안쪽.pdf"} <= {e["path"] for e in named} and not [e for e in named if re.search("[$`\"\\\\\n]", e["path"])], str(named))
    _, table_o, _ = run(odd_dir)
    check("odd-names-counted-in-table", "\n이름 때문에 뺀 것: %d건 — " % made in table_o and "이름을 바꾼 뒤 다시 해 주세요" in table_o, table_o[:300])
    check("ordinary-table-has-no-such-line", "이름 때문에" not in out_a and "이름 때문에" not in run(cls)[1])
    rc_p, out_p, err_p = run(os.path.join(odd_dir, "폴더 $"), "--json")
    check("odd-source-folder-does-not-start", rc_p == 2 and out_p == "" and "이름을 바꾼 뒤 다시" in err_p and "$/" not in err_p and "폴더 □" in err_p, err_p)

    # ── 일꾼 글에 적힌 명령에 그 밖의 이름을 그대로 채워 친다 ──
    gate = os.path.join(REPO, "scripts", "km_delegation_gate.py")
    env = dict(os.environ, TMPDIR=os.path.join(tmp, "t"), LANG="en_US.UTF-8")
    os.makedirs(env["TMPDIR"])

    def gate_plan(vault, plan_text, *more):
        write(tmp, "plan.json", plan_text.encode("utf-8"))
        return subprocess.run([sys.executable, "-I", "-B", gate, "plan", "--command", "bulk", "--vault", vault, "--plan-json", os.path.join(tmp, "plan.json"), "--json"] + list(more),
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8")

    plan = json.loads(gate_plan(empty_vault, out_o).stdout)
    check("odd-names-never-ordered", [t["source_rel"] for t in plan["tasks"]] == fine, str(plan["tasks"]))
    with open(os.path.join(REPO, "agents", "bulk-worker.md"), encoding="utf-8") as fh:
        worker = fh.read()
    with open(os.path.join(REPO, "commands", "bulk.md"), encoding="utf-8") as fh:
        bulk = fh.read()
    look = re.search(r"^grep -rlF .*$", worker, re.M).group(0)
    leave = re.search(r"^ *(python3 .* receipt .*)$", bulk, re.M).group(1)
    check("receipt-reason-is-a-set-word", "<까닭 낱말" in leave and "«이미 있음» «칸 없음» «본문 없음» «PDF 못 읽음» «못 씀»" in worker and "«이미 있음» «칸 없음» «본문 없음» «PDF 못 읽음» «못 씀»" in bulk)
    for shell in [s for s in ("bash", "zsh") if shutil.which(s)]:
        for t in plan["tasks"] + [dict(plan["tasks"][0], source_value="-맨 앞 줄.txt")]:
            note = os.path.join(empty_vault, "찾을 노트.md")
            with open(note, "w", encoding="utf-8") as fh:
                fh.write("---\nsource: \"%s\"\n---\n" % t["source_value"])
            cmds = [look, leave]
            for slot, value in (("<KM_GATE>", gate), ("<KM_RUN>", plan["run"]), ("<볼트>", empty_vault), ("<원본>", t["source"]), ("<source 값>", t["source_value"]), ("<저장 자리>", t["note_path"]), ("<번호>", t["id"]),
                                ("<ok|skip|fail>", "ok"), ("<너의 모델 이름 · 모르면 unknown>", "haiku"), ("<까닭 낱말 · 성공이면 빈칸>", "")):
                cmds = [c.replace(slot, value) for c in cmds]
            done = [subprocess.run([shell, "-c", c], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8") for c in cmds]
            with open(os.path.join(plan["run"], "receipts", t["id"] + ".json"), encoding="utf-8") as fh:
                left = json.loads(fh.read())
            check("%s-%s" % (shell, t["source_value"]), done[0].stdout.strip() == note and done[1].returncode == 0 and (left["note"], left["source"]) == (t["note_path"], t["source_value"]),
                  "".join(d.stdout + d.stderr for d in done)[-200:])
            os.remove(note)
    odd_vault = os.path.join(tmp, "볼트 $")
    os.makedirs(odd_vault)
    p = gate_plan(odd_vault, out_o)
    check("odd-vault-path-does-not-start", p.returncode == 2 and p.stdout == "" and "볼트 경로에" in p.stderr and "이름을 바꾼 뒤 다시" in p.stderr, p.stderr)
    p = gate_plan(empty_vault, run(odd_dir, "--json", "--folder", "자료 $")[1])
    check("odd-save-folder-does-not-start", p.returncode == 2 and p.stdout == "" and "저장 자리에" in p.stderr, p.stderr)

if fails:
    print("\nFAILED: %d — %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("\nALL PASS")
