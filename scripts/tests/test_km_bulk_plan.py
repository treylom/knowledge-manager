#!/usr/bin/env python3
"""test_km_bulk_plan.py — /km:bulk 의 목록 도구(scripts/km_bulk_plan.py)를 합성 폴더로 시험한다.

  python3 -I -B scripts/tests/test_km_bulk_plan.py

보는 것: 지원·미지원 갈래와 까닭 · 하위 폴더 · 숨김·링크·빈 파일·큰 파일 · 한글 이름 ·
종료 코드(0 넣을 것 있음 / 1 없음 / 2 측정 불가) · JSON 모양 · 같은 입력이면 같은 출력 ·
원본 폴더가 바이트·수정 시각까지 그대로인지 · --json 머리글(frontmatter 칸 · 첫 제목 · 본문 앞 400자 · PDF 빈 값 · 표에는 안 실림). 임시 폴더만 만들고 지운다. 표준 라이브러리만.
"""
import json
import os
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

if fails:
    print("\nFAILED: %d — %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("\nALL PASS")
