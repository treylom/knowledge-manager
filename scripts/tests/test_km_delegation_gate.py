#!/usr/bin/env python3
"""test_km_delegation_gate.py — /km:bulk · /km:setup 위임 관문(scripts/km_delegation_gate.py)을 합성 볼트로 시험한다.

  python3 -I -B scripts/tests/test_km_delegation_gate.py

보는 것: 명세(km_delegation.yaml)를 표준 라이브러리로 읽는가(model haiku · bulk 한 번에 4 · setup 최소 2) ·
bulk plan 표와 기록 · 목차 노트 이름 규칙(폴더에 있음 / MOC-Map 생성 예정 / 이름 겹침 → 상위 접두) ·
--dry-run 은 쓰지 않음 · check 통과 1 · 영수증 모자람 1 · 영수증 없는 새 노트 1 · 영수증이 말한 노트 없음 1 ·
절대 경로·NFD 한글 이름 영수증 · --only 번호 유지 · related(낱말 파일로 관련 노트 찾기 · 예전 찾기에서 나오던 원본은 여기서도 나옴) · setup 은 빈 볼트에서도 일꾼 2 · 큰 볼트는 나눔 · 측정 불가 = exit 2. 임시 폴더만 만들고 지운다. 표준 라이브러리만.
"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(REPO, "scripts", "km_delegation_gate.py")
SPEC = os.path.join(REPO, "scripts", "km_delegation.yaml")
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" — " + detail if detail else ""))
    if not ok:
        fails.append(name)


RUN_ENV = dict(os.environ)
GOOD_NOTE = ("---\ntitle: \"n\"\ntype: literature\ntags: [a]\naliases: [\"n\"]\nauthor: \"미상\"\ndate: 2026-12-13\n"
             "created: 2026-12-13\nsource: \"x.txt\"\nrelated: [\"[[m]]\"]\n---\n# n\n\n## 요약\n.\n\n## 핵심 내용\n.\n\n"
             "## 인용\n원본에서 그대로 옮긴 문장 없음\n\n## 관련 노트\n- [[m]]\n")


def run(*args):
    p = subprocess.run([sys.executable, "-I", "-B", SCRIPT] + list(args), env=RUN_ENV,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
    return p.returncode, p.stdout, p.stderr


def write(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def run_dir_of(out):
    for line in out.splitlines():
        if line.startswith("RUN="):
            return line[4:]
    return None


def bulk_fixture(tmp):
    src = os.path.join(tmp, "src")
    vault = os.path.join(tmp, "vault")
    write(os.path.join(src, "a.md"), "a")
    write(os.path.join(src, "sub", "b 논문.pdf"), "b")
    write(os.path.join(src, "c.txt"), "c")
    # 폴더에 MOC 가 이미 있음(이름이 폴더와 다름) · 다른 폴더에 같은 이름 MOC · MOC-Map 생성 예정 행
    write(os.path.join(vault, "Library", "Papers", "논문-허브.md"), "---\ntype: MOC\n---\n# 허브\n")
    write(os.path.join(vault, "old", "20-웹정리-MOC.md"), "---\ntype: MOC\n---\n")
    write(os.path.join(vault, "000-START-HERE", "MOC-Map.md"),
          "| 도메인 | 허브 MOC | 범위 | 상태 |\n|---|---|---|---|\n| 30-리서치 | [[리서치-목차]] | 30-리서치/ | 생성 예정 |\n")
    write(os.path.join(vault, "기존.md"), "# 기존 노트\n")
    plan_json = os.path.join(tmp, "plan.json")
    p = subprocess.run([sys.executable, "-I", "-B", os.path.join(REPO, "scripts", "km_bulk_plan.py"), src, "--json"],
                       stdout=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
    write(plan_json, p.stdout)
    assign = os.path.join(tmp, "assign.json")
    write(assign, json.dumps({"a.md": "Library/Papers", "sub/b 논문.pdf": "web/20-웹정리", "c.txt": "30-리서치"},
                             ensure_ascii=False))
    return src, vault, plan_json, assign


def related_cases(tmp):
    """일꾼이 낱말 파일을 쓰고 치는 related — 나와야 하는 노트 · 나오면 안 되는 노트 · 낱말이 없을 때 · 예전 찾기와 견주기."""
    import unicodedata
    vault, src = os.path.join(tmp, "rv"), os.path.join(tmp, "rv", "00-원본")
    nfd = lambda s: unicodedata.normalize("NFD", s)
    head = "---\ntitle: \"t\"\n---\n# 제목\n\n## 요약\n"
    write(os.path.join(vault, "20-웹정리", "LLM 위키 정리.md"), head + "위키를 에이전트로 정리하는 법 \U0001f600\n")
    write(os.path.join(vault, "20-웹정리", nfd("기억 구조") + ".md"), head + nfd("에이전트의 기억을 나눠 적는다\n"))
    write(os.path.join(vault, "10-논문", "Paged-Context.md"), head + "Agentic MEMORY and LONG context\n")
    write(os.path.join(vault, "70-내강의", "강의 소개.md"), head + "Second Brain 강의 스물\n")
    write(os.path.join(vault, "메모", "모두 든 글.md"), head + "위키 · 에이전트 · wiki\n")
    for rel in ("_meta/위키.md", "000-START-HERE/위키.md", "Library/Research/_km-log.md", "60-자료/a[b]위키.md", "60-자료/c#위키.md", "60-자료/d^위키.md", "60-자료/60-자료-MOC.md", "잡담.md"):
        write(os.path.join(vault, *rel.split("/")), "위키 에이전트 기억\n" if rel != "잡담.md" else "딴 이야기\n")
    docs = {"가.md": "위키\n에이전트\nwiki", "나.md": "context agentic\nZZQX", "다.md": "- 강의\n- second brain", "라.md": "기억, 구조", "마.md": "ZZQX없는말"}
    for name in docs:
        write(os.path.join(src, name), "위키 에이전트 기억 agentic memory 강의\n")
    plan = os.path.join(tmp, "rplan.json")
    p = subprocess.run([sys.executable, "-I", "-B", os.path.join(REPO, "scripts", "km_bulk_plan.py"), src, "--json", "--vault", vault, "--folder", "60-자료"],
                       stdout=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
    write(plan, p.stdout)
    rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan, "--json")
    rec = json.loads(out)
    ids = {t["source_rel"]: t["id"] for t in rec["tasks"]}
    ask = lambda name: run("related", "--run", rec["run"], "--id", ids[name])
    rc, out, err = ask("가.md")
    check("related-no-words-file", rc == 0 and out.startswith("RELATED=0 — 찾을 낱말이 없음: ") and os.path.join(rec["run"], "words", ids["가.md"] + ".txt") in out, out + err)
    write(os.path.join(rec["run"], "words", ids["가.md"] + ".txt"), " \n-\n")
    check("related-empty-words-file", ask("가.md")[1].startswith("RELATED=0 — 찾을 낱말이 없음: "))
    got, old = {}, {}
    for name, words in docs.items():
        write(os.path.join(rec["run"], "words", ids[name] + ".txt"), words + "\n")
        rc, out, err = ask(name)
        lines = out.splitlines()
        got[name] = [x.split("]]")[0][4:] for x in lines[1:]]
        check("related-count-line-" + ids[name], rc == 0 and lines[0].startswith("RELATED=%d — 낱말: " % len(got[name])), out + err)
        # 예전 일꾼 글의 찾기: 낱말마다 볼트를 grep(_meta · 000-START-HERE 는 뺌) — 원본 자신과 목차 노트는 어차피 잇지 않음
        g = subprocess.run(["grep", "-rliF", "--include=*.md"] + [x for w in words.replace(",", "\n").splitlines() for x in ("-e", w.strip("- "))] + ["."], cwd=vault,
                           stdout=subprocess.PIPE, universal_newlines=True, encoding="utf-8").stdout.split("\n")
        old[name] = [x for x in g if x and not x.startswith(("./_meta/", "./000-START-HERE/", "./00-원본/")) and not x.endswith(("-MOC.md", "_km-log.md")) and not set(x) & set("[#^")]
    check("related-word-in-the-name-counts-more", got["가.md"] == ["LLM 위키 정리", "모두 든 글", "기억 구조"], str(got["가.md"]))
    check("related-english-any-case-and-words-apart", got["나.md"] == ["Paged-Context"] and got["다.md"] == ["강의 소개"], str(got))
    check("related-nfd-name-and-comma-words", got["라.md"] == ["기억 구조"], str(got["라.md"]))
    check("decoy-related-nothing-for-unknown-word", got["마.md"] == [], str(got["마.md"]))
    check("related-notes-as-many-as-the-old-search", {n for n in docs if old[n]} <= {n for n in docs if got[n]} and sum(map(bool, old.values())) >= 2, str(old))
    first = ask("가.md")[1].splitlines()[1]
    check("related-line-says-where-what-and-why", first.startswith("- [[LLM 위키 정리]] — 20-웹정리 · 맞은 낱말: 위키, 에이전트 · 위키를 에이전트로 정리하는 법"), first)
    config = os.path.join(vault, "km-config.json")
    write(config, json.dumps({"search": {"excludeDirs": ["20-웹정리"]}}, ensure_ascii=False))
    out = ask("가.md")[1]
    check("related-skips-folders-left-out-of-the-index", [x.split("]]")[0][4:] for x in out.splitlines()[1:]] == ["모두 든 글"], out)
    os.unlink(config)
    spec = importlib.util.spec_from_file_location("gate", SCRIPT)
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)

    def on_old_screen(*args):  # 옛 한국어 윈도우 화면(cp949)에서 나가는 바이트
        raw = io.BytesIO()
        with contextlib.redirect_stdout(io.TextIOWrapper(raw, encoding="cp949")):
            rc = gate.main(list(args))
            sys.stdout.flush()
            return rc, raw.getvalue().decode("utf-8", "replace")
    write(os.path.join(vault, "메모", "麒麟 \U0001f600 위키.md"), "위키\n")
    rc, out = on_old_screen("related", "--run", rec["run"], "--id", ids["가.md"])
    check("related-names-survive-an-old-korean-screen", rc == 0 and "- [[麒麟 \U0001f600 위키]] — 메모" in out, out)
    write(os.path.join(src, "麒麟 \U0001f600.md"), "위키\n")
    p = subprocess.run([sys.executable, "-I", "-B", os.path.join(REPO, "scripts", "km_bulk_plan.py"), src, "--json", "--vault", vault, "--folder", "60-자료"],
                       stdout=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
    write(plan, p.stdout)
    rc, out = on_old_screen("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan, "--dry-run")
    check("plan-names-survive-an-old-korean-screen", rc == 0 and "麒麟 \U0001f600.md" in out, out)

    # 볼트 밖을 가리키는 파일 링크는 보지 않는다(볼트 안을 가리키는 것은 본다)
    write(os.path.join(tmp, "밖.md"), "위키 에이전트 wiki 밖의 글\n")
    write(os.path.join(vault, "메모", "안.md"), "위키 에이전트 wiki 안의 글\n")
    for name, to in (("밖으로", os.path.join(tmp, "밖.md")), ("안으로", os.path.join(vault, "메모", "안.md")), ("없는 데로", os.path.join(tmp, "없음.md"))):
        os.symlink(to, os.path.join(vault, "메모", name + ".md"))
    out = ask("가.md")[1]
    check("related-link-out-of-the-vault-is-skipped", "밖" not in out and "[[안으로]]" in out and "[[안]]" in out, out)

    # 폴더 이름과 본문의 줄바꿈 · 화면 제어 글자로 줄이 늘지 않는다
    write(os.path.join(vault, "메모\n- [[지은 줄]] — ㄱ", "위키 에이전트 wiki.md"), "위키\u2028- [[지은 줄]] — ㄴ\x1b[2J\x85- [[지은 줄]] — ㄷ\n")
    lines = ask("가.md")[1].splitlines()
    check("related-one-line-per-note", len(lines) == 1 + int(lines[0].split("=")[1].split(" ")[0]) and not [x for x in lines if x.startswith("- [[지은 줄]]") or "\x1b" in x]
          and any(x.startswith("- [[위키 에이전트 wiki]]") for x in lines), str(lines))

    # 맞는 노트가 여덟보다 훨씬 많아도 드문 낱말까지 맞은 노트가 여덟 안에 든다
    for i in range(80):
        write(os.path.join(vault, "20-웹정리", "AI 에이전트 정리 %02d.md" % i), "AI 에이전트를 정리한 글\n")
        write(os.path.join(vault, "잡담", "이야기 %02d.md" % i), "딴 이야기\n")
    write(os.path.join(vault, "10-논문", "KV 캐시 줄이기.md"), "KV cache 를 덜 쓰는 법\n")
    write(os.path.join(vault, "10-논문", "긴 문맥 다루기.md"), "AI 에이전트가 KV 캐시와 프롬프트를 아끼는 법을 정리\n")
    write(os.path.join(rec["run"], "words", ids["가.md"] + ".txt"), "AI\n에이전트\n정리\nKV 캐시\n프롬프트\n")
    near = [x.split("]]")[0][4:] for x in ask("가.md")[1].splitlines()[1:]]
    check("related-eight-at-most", len(near) == 8, str(near))
    check("related-nearest-first-among-many", set(near[:2]) == {"KV 캐시 줄이기", "긴 문맥 다루기"}, str(near))
    check("related-unknown-id-rc2", run("related", "--run", rec["run"], "--id", "99")[0] == 2)


def main():
    # ── 명세 ────────────────────────────────────────────────────────
    spec_mod = importlib.util.spec_from_file_location("gate", SCRIPT)
    gate = importlib.util.module_from_spec(spec_mod)
    spec_mod.loader.exec_module(gate)
    with open(SPEC, encoding="utf-8") as fh:
        spec = gate.parse_yaml(fh.read())
    bulk, setup = spec["commands"]["bulk"], spec["commands"]["setup"]
    check("spec-bulk-model-haiku", bulk["model"] == "haiku", repr(bulk["model"]))
    check("spec-bulk-agent", bulk["agent"] == "km:bulk-worker" and bulk["agent_project_install"] == "bulk-worker")
    check("spec-bulk-batch-4", bulk["batch"] == 4)
    check("spec-bulk-min-per-file", bulk["min_workers"] == "tasks" and bulk["min_workers_floor"] == 2)
    check("spec-setup-model-haiku", setup["model"] == "haiku")
    check("spec-setup-min-2", setup["min_workers"] == 2 and len(setup["tasks"]) >= 2)
    for key in ("main_does", "worker_does", "worker_must_not", "worker_leaves"):
        check("spec-lists-" + key, isinstance(bulk.get(key), list) and isinstance(setup.get(key), list) and bulk[key])
    bad = False
    try:
        gate.parse_yaml("a: [1, 2]\n")
    except gate.Unmeasurable:
        bad = True
    check("spec-parser-refuses-flow-list", bad)
    home = os.path.realpath(os.path.expanduser("~"))
    check("source-value-home-tilde", gate.source_value(os.path.join(home, "자료", "x.txt"), "/nonexistent-vault-zzqx") == "~/자료/x.txt")
    check("source-value-outside-home-root-name", gate.source_value("/mnt/zzqx/Users/누구/자료/sub/y.txt", "/nonexistent-vault-zzqx",
                                                                   "/mnt/zzqx/Users/누구/자료") == "자료/sub/y.txt")
    check("source-value-outside-home-no-root", gate.source_value("/mnt/zzqx/Users/누구/y.txt", "/nonexistent-vault-zzqx") == "y.txt")
    # 음성 미끼: 명세에 없는 모델 이름이 들어 있지 않다
    with open(SPEC, encoding="utf-8") as fh:
        spec_text = fh.read()
    check("decoy-spec-no-ZZQXMODEL", "ZZQXMODEL" not in spec_text)

    tmp = tempfile.mkdtemp(prefix="km-deleg-")
    try:
        RUN_ENV["TMPDIR"] = os.path.join(tmp, "tmpdir")
        os.makedirs(RUN_ENV["TMPDIR"])
        src, vault, plan_json, assign = bulk_fixture(tmp)
        before = sorted(os.listdir(vault))

        # ── dry-run 은 쓰지 않음 ─────────────────────────────────
        rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan_json, "--assign", assign, "--dry-run")
        check("bulk-dry-run-rc0", rc == 0, err.strip())
        check("bulk-dry-run-no-write", sorted(os.listdir(vault)) == before and "RUN=" not in out)
        check("bulk-table-head", "일꾼 3개" in out and "km:bulk-worker" in out and "model haiku" in out and "한 번에 4개" in out, out.splitlines()[0] if out else "")
        check("bulk-moc-existing", "[[논문-허브]] (있음)" in out, "")
        check("bulk-moc-prefix-on-clash", "[[web-20-웹정리-MOC]] (만들 것)" in out)
        check("bulk-moc-mocmap-planned", "[[리서치-목차]] (만들 것)" in out)

        # ── 볼트 설정이 깨져 뺀 폴더를 못 읽으면 계획 표 때 한 줄 · 멀쩡하면 조용함 ──
        config, warned = os.path.join(vault, "km-config.json"), {}
        for label, text in (("good", '{"search": {"excludeDirs": ["web"]}}'), ("broken", '{"search": {"excludeDirs": ["web"]}')):
            write(config, text)
            rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan_json, "--assign", assign, "--dry-run")
            warned[label] = (rc, err.count("KM_EXCLUDE_WARN="))
        os.remove(config)
        check("bulk-plan-says-when-the-vault-config-does-not-read", warned == {"good": (0, 0), "broken": (0, 1)}, str(warned))

        # ── 진짜 plan → 기록 ─────────────────────────────────────
        rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan_json, "--assign", assign)
        run_dir = run_dir_of(out)
        check("bulk-plan-rc0-run", rc == 0 and run_dir and os.path.isfile(os.path.join(run_dir, "run.json")), err.strip())
        rec = json.load(open(os.path.join(run_dir, "run.json"), encoding="utf-8"))
        check("bulk-run-min-workers-3", rec["min_workers"] == 3 and rec["model"] == "haiku")
        check("bulk-run-outside-vault-in-tmpdir", os.path.dirname(run_dir) == os.path.join(RUN_ENV["TMPDIR"], "km-runs")
              and not os.path.exists(os.path.join(vault, ".km-runs")))
        home_src = rec["tasks"][0]["source_value"]
        check("source-value-never-absolute", all(not t["source_value"].startswith("/") for t in rec["tasks"]),
              str([t["source_value"] for t in rec["tasks"]]))
        check("source-value-outside-home-uses-source-folder-name",
              home_src == os.path.basename(os.path.realpath(src)) + "/a.md" or home_src.startswith("~/"), home_src)
        ids = [t["id"] for t in rec["tasks"]]

        # 본 세션: 목차 노트 빈 틀 → 일꾼: 노트 + 영수증
        write(os.path.join(vault, "web", "20-웹정리", "web-20-웹정리-MOC.md"), "---\ntype: MOC\n---\n")
        write(os.path.join(vault, "30-리서치", "리서치-목차.md"), "---\ntype: MOC\n---\n")
        notes = [t["note_path"] for t in rec["tasks"][:2]]
        for tid, note in zip(ids, notes):
            write(os.path.join(vault, note), GOOD_NOTE)
            rc_r, _, err_r = run("receipt", "--run", run_dir, "--id", tid, "--status", "ok", "--note", note, "--model", "haiku")
            check("receipt-write-" + tid, rc_r == 0, err_r.strip())

        # 영수증 모자람(2/3) → 1
        rc, out, err = run("check", "--run", run_dir)
        check("check-short-receipts-rc1", rc == 1 and "영수증 2개 < 최소 일꾼 3개" in out and ids[2] in out, out)

        # 셋째 = 건너뜀 → 통과
        run("receipt", "--run", run_dir, "--id", ids[2], "--status", "skip", "--reason", "이미 있음", "--model", "haiku",
            "--source", os.path.join(vault, "00-원본", "y.txt"))
        with open(os.path.join(run_dir, "receipts", ids[2] + ".json"), encoding="utf-8") as fh:
            rsrc = json.loads(fh.read())["source"]
        want_src = [t["source_value"] for t in rec["tasks"] if t["id"] == ids[2]][0]
        check("receipt-absolute-source-replaced-by-plan-value", rsrc == want_src and not rsrc.startswith("/"), rsrc)
        rc, out, err = run("check", "--run", run_dir)
        check("check-pass-rc0", rc == 0 and "DELEGATION_CHECK=PASS" in out and "haiku×3" in out, out + err)

        # 노트 꼴: 양성(다 있음) · 음성(인용 절 없음 · 코드 블록 안의 «## 인용» 은 세지 않음 · 칸 하나 없음)
        rc, out, err = run("shape", "--run", run_dir, "--id", ids[0])
        check("shape-good-note-rc0", rc == 0 and "SHAPE=OK" in out, out + err)
        bad = GOOD_NOTE.replace("## 인용\n원본에서 그대로 옮긴 문장 없음\n", "```\n## 인용\n```\n").replace("aliases: [\"n\"]\n", "")
        write(os.path.join(vault, notes[1]), bad)
        rc, out, err = run("shape", "--run", run_dir, "--id", ids[1])
        check("shape-missing-quote-and-field-rc1", rc == 1 and "절 ## 인용" in out and "칸 aliases" in out
              and "칸 title" not in out, out + err)
        rc, out, err = run("check", "--run", run_dir)
        check("check-misshaped-note-rc1", rc == 1 and "꼴 어긋남 1개" in out and notes[1] in out, out)
        write(os.path.join(vault, notes[1]), GOOD_NOTE)
        rc, out, err = run("check", "--run", run_dir)
        check("check-pass-after-rewrite", rc == 0, out)

        # 영수증 없는 새 노트 → 1
        write(os.path.join(vault, "30-리서치", "몰래 쓴 노트.md"), "# x\n")
        rc, out, err = run("check", "--run", run_dir)
        check("check-unclaimed-note-rc1", rc == 1 and "영수증 없는 새 노트 1개" in out and "몰래 쓴 노트.md" in out, out)
        os.remove(os.path.join(vault, "30-리서치", "몰래 쓴 노트.md"))
        # 기록 파일 · 구조 문서 · _meta 는 새 노트로 세지 않음
        write(os.path.join(vault, "_meta", "_km-log.md"), "log")
        write(os.path.join(vault, "000-START-HERE", "VAULT-STRUCTURE.md"), "s")
        rc, out, err = run("check", "--run", run_dir)
        check("check-ignores-log-structure", rc == 0, out)

        # 영수증 경로가 절대 경로여도 · 한글 이름이 NFD 로 저장돼 있어도 같은 노트로 본다
        import unicodedata
        abs_note = os.path.join(os.path.realpath(vault), notes[0])
        run("receipt", "--run", run_dir, "--id", ids[0], "--status", "ok", "--note", abs_note, "--model", "haiku")
        rc, out, err = run("check", "--run", run_dir)
        check("check-absolute-note-path", rc == 0, out)
        nfd_rel = unicodedata.normalize("NFD", rec["tasks"][2]["note_path"])
        write(os.path.join(vault, nfd_rel), GOOD_NOTE)
        run("receipt", "--run", run_dir, "--id", ids[2], "--status", "ok",
            "--note", unicodedata.normalize("NFC", rec["tasks"][2]["note_path"]), "--model", "haiku")
        rc, out, err = run("check", "--run", run_dir)
        check("check-nfc-receipt-vs-nfd-file", rc == 0 and "영수증 없는 새 노트" not in out, out)
        run("receipt", "--run", run_dir, "--id", ids[2], "--status", "skip", "--reason", "이미 있음", "--model", "haiku")
        os.remove(os.path.join(vault, nfd_rel))
        # 음성 미끼: 볼트 밖 절대 경로는 볼트 노트로 치지 않는다
        outside = os.path.join(tmp, "밖.md")
        write(outside, "x")
        run("receipt", "--run", run_dir, "--id", ids[0], "--status", "ok", "--note", outside, "--model", "haiku")
        rc, out, err = run("check", "--run", run_dir)
        check("decoy-outside-absolute-note-rc1", rc == 1 and "영수증 없는 새 노트 1개" in out, out)
        run("receipt", "--run", run_dir, "--id", ids[0], "--status", "ok", "--note", notes[0], "--model", "haiku")

        # 영수증이 말한 노트가 없음 → 1
        os.remove(os.path.join(vault, notes[1]))
        rc, out, err = run("check", "--run", run_dir)
        check("check-vanished-note-rc1", rc == 1 and "영수증이 말한 노트가 없음" in out, out)

        # 측정 불가
        rc, out, err = run("receipt", "--run", run_dir, "--id", "99", "--status", "ok")
        check("receipt-unknown-id-rc2", rc == 2 and "발주에 없는 번호" in err)
        rc, out, err = run("check", "--run", os.path.join(tmp, "nope"))
        check("check-missing-run-rc2", rc == 2 and "측정 불가" in err)
        bad_assign = os.path.join(tmp, "bad.json")
        write(bad_assign, json.dumps({"a.md": "../밖"}))
        rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan_json, "--assign", bad_assign, "--dry-run")
        check("plan-folder-outside-rc2", rc == 2)
        write(bad_assign, json.dumps({"a.md": "000-START-HERE"}))
        rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan_json, "--assign", bad_assign, "--dry-run")
        check("plan-folder-start-here-rc2", rc == 2)

        # --only: 일부만
        rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan_json, "--assign", assign, "--dry-run", "--only", "1")
        check("bulk-only-one", rc == 0 and "일꾼 1개" in out and "최소 일꾼 1" in out, out)
        rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan_json, "--assign", assign, "--dry-run", "--only", "3")
        check("bulk-only-keeps-plan-number", rc == 0 and "| 03 | sub/b 논문.pdf |" in out and "| 01 |" not in out, out)

        # ── 대본이 정한 폴더를 그대로(--assign 없이) · source 값 · 이미 있는 원본 ──
        plan2 = os.path.join(tmp, "plan2.json")
        p2 = subprocess.run([sys.executable, "-I", "-B", os.path.join(REPO, "scripts", "km_bulk_plan.py"), src, "--json", "--vault", vault],
                            stdout=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
        write(plan2, p2.stdout)
        rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan2, "--dry-run", "--json")
        dj = json.loads(out) if rc == 0 else {}
        folders = {t["source_rel"]: t["folder"] for t in dj.get("tasks", [])}
        check("plan-uses-script-folder-without-assign-library-vault", rc == 0 and folders.get("sub/b 논문.pdf") == "Library/Papers" and folders.get("a.md") == "Library/Resources", str(folders) + err)
        inside_src = os.path.join(vault, "00-원본")
        write(os.path.join(inside_src, "메모.txt"), "메모")
        write(os.path.join(vault, "60-자료", "옛 노트.md"), "---\nsource: \"메모.txt\"\n---\n# 옛\n")
        plan3 = os.path.join(tmp, "plan3.json")
        p3 = subprocess.run([sys.executable, "-I", "-B", os.path.join(REPO, "scripts", "km_bulk_plan.py"), inside_src, "--json", "--vault", vault],
                            stdout=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
        write(plan3, p3.stdout)
        rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan3, "--dry-run", "--json")
        dj = json.loads(out) if rc == 0 else {}
        check("already-by-old-filename-source", rc == 0 and dj.get("tasks") == [] and dj["already"][0]["note"] == "60-자료/옛 노트.md", out + err)
        os.remove(os.path.join(vault, "60-자료", "옛 노트.md"))
        rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan3, "--dry-run", "--json")
        dj = json.loads(out) if rc == 0 else {}
        check("source-value-vault-relative", rc == 0 and dj["tasks"][0]["source_value"] == "00-원본/메모.txt", out + err)
        write(os.path.join(vault, "60-자료", "새 꼴 노트.md"), "---\nsource: 00-원본/메모.txt\n---\n")
        rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan3, "--dry-run", "--json")
        check("already-by-new-form-source", rc == 0 and json.loads(out)["tasks"] == [], out + err)
        os.remove(os.path.join(vault, "60-자료", "새 꼴 노트.md"))
        # 음성 미끼: 다른 원본의 노트는 «이미 있음» 으로 치지 않는다
        write(os.path.join(vault, "60-자료", "딴 노트.md"), "---\nsource: ZZQX-다른.txt\n---\n")
        rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan3, "--dry-run", "--json")
        check("decoy-other-source-not-already", rc == 0 and len(json.loads(out)["tasks"]) == 1, out + err)
        os.remove(os.path.join(vault, "60-자료", "딴 노트.md"))
        shutil.rmtree(inside_src)

        # ── 정리 방식(prefs): 프로필 없음 → 기본값 · 바꿀 낱말 → 그 값 · 못 읽음 → 기본값 + 한 줄 · 두 번 같은 바이트 ──
        RUN_ENV["HOME"] = os.path.join(tmp, "home-empty")
        os.makedirs(RUN_ENV["HOME"])
        def prefs_of():
            rc_p, out_p, err_p = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan2, "--dry-run", "--json")
            return (json.loads(out_p)["prefs"] if rc_p == 0 else {"err": err_p}), out_p
        pr, o1 = prefs_of()
        check("prefs-default-no-profile", pr == {"detail": "상세", "focus": "전체 균형", "link": "최대", "split": "단일 노트",
                                                 "from": "기본값(프로필 없음)"}, str(pr))
        check("prefs-plan-json-same-bytes-twice", prefs_of()[1] == o1)
        write(os.path.join(vault, "_meta", "USER-PROFILE.md"),
              "---\nschema_version: user-profile-v1\nroles:\n  - name: 코드 리뷰\ninfo_flow: {}\n---\n본문에 글쓰기 낱말이 있어도 frontmatter 만 본다\n")
        pr, _ = prefs_of()
        check("prefs-from-profile-roles", pr["focus"] == "기술/코드" and pr["from"].startswith("프로필 값"), str(pr))
        write(os.path.join(vault, "_meta", "USER-PROFILE.md"), "---\nroles:\n  - name: 강의 준비\n---\n글쓰기 리서치 코드\n")
        pr, _ = prefs_of()
        check("decoy-profile-body-words-ignored", pr["focus"] == "전체 균형" and "바꿀 낱말 없음" in pr["from"], str(pr))
        write(os.path.join(vault, "_meta", "USER-PROFILE.md"), "프로필인데 frontmatter 없음\n")
        pr, _ = prefs_of()
        check("prefs-unreadable-profile-default", pr["detail"] == "상세" and "프로필 못 읽음" in pr["from"], str(pr))
        rc, out, err = run("plan", "--command", "bulk", "--vault", vault, "--plan-json", plan2, "--dry-run")
        check("prefs-line-in-table", "정리 방식: 상세 수준 상세 · 중점 전체 균형 · 연결 수준 최대 · 노트 분할 단일 노트" in out, out)
        os.remove(os.path.join(vault, "_meta", "USER-PROFILE.md"))

        # ── 노트 이름 · 목차 노트 명령 ──
        v3, s3 = os.path.join(tmp, "v3"), os.path.join(tmp, "s3")
        write(os.path.join(s3, "x", "같은.txt"), "가나다")
        write(os.path.join(s3, "y", "같은.txt"), "라마바")
        write(os.path.join(s3, "기존.txt"), "사아자")
        write(os.path.join(s3, "a:b.txt"), "차카타")
        write(os.path.join(v3, "옛", "기존.md"), "---\nsource: 딴곳.txt\n---\n")
        p3j = os.path.join(tmp, "p3.json")
        pp = subprocess.run([sys.executable, "-I", "-B", os.path.join(REPO, "scripts", "km_bulk_plan.py"), s3, "--json", "--vault", v3],
                            stdout=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
        write(p3j, pp.stdout)
        outs = [run("plan", "--command", "bulk", "--vault", v3, "--plan-json", p3j, "--dry-run", "--json")[1] for _ in range(2)]
        names = [t["note_path"] for t in json.loads(outs[0])["tasks"]]
        check("note-names-deterministic", outs[0] == outs[1])
        check("note-names-rules", names == ["60-자료/a-b.md", "60-자료/같은.md", "60-자료/같은 (2).md", "60-자료/기존 (2).md"], str(names))
        rc, out, err = run("plan", "--command", "bulk", "--vault", v3, "--plan-json", p3j, "--dry-run")
        check("confirm-text-block", "--- 확인 창 글(제목 «확인»" in out and "노트 4개를 넣을까요?" in out
              and "- 저장 폴더: 60-자료 4" in out and "- 정리 방식: 상세 수준" in out, out)
        rc, out, err = run("plan", "--command", "bulk", "--vault", v3, "--plan-json", p3j, "--json")
        r3 = json.loads(out)
        run3 = r3["run"]
        for t in r3["tasks"][:3]:
            write(os.path.join(v3, t["note_path"]), GOOD_NOTE)
            run("receipt", "--run", run3, "--id", t["id"], "--status", "ok", "--note", t["note_path"], "--model", "haiku")
        run("receipt", "--run", run3, "--id", r3["tasks"][3]["id"], "--status", "fail", "--reason", "x", "--model", "haiku")
        moc3 = os.path.join(v3, "60-자료", "60-자료-MOC.md")
        rc1, out1, _ = run("moc", "--run", run3)
        first = open(moc3, "rb").read()
        check("moc-made-and-lines", rc1 == 0 and first == "---\ntype: MOC\n---\n- [[a-b]]\n- [[같은]]\n- [[같은 (2)]]\n".encode("utf-8"), repr(first))
        rc2, out2, _ = run("moc", "--run", run3)
        check("moc-twice-same-bytes", rc2 == 0 and open(moc3, "rb").read() == first and "이미 있어 건너뜀 3" in out2, out2)
        os.remove(moc3)   # 없는 것을 보고 만들기 전에 다른 창이 만들어 적었다
        gate, real = importlib.util.module_from_spec(importlib.util.spec_from_file_location("gate_moc", SCRIPT)), os.makedirs
        gate.__spec__.loader.exec_module(gate)

        def meanwhile(d, *a, **k):
            real(d, *a, **k)
            if d == os.path.dirname(moc3) and not os.path.exists(moc3):
                with open(moc3, "x", encoding="utf-8") as fh:
                    fh.write("다른 창의 줄\n")
        os.makedirs = meanwhile
        try:
            with contextlib.redirect_stdout(io.StringIO()) as said:
                gate.main(["moc", "--run", run3])
        finally:
            os.makedirs = real
        text = open(moc3, encoding="utf-8").read()
        check("moc-made-by-another-window-is-kept", text.startswith("다른 창의 줄\n- [[a-b]]") and "새로 만듦 0" in said.getvalue(), text + said.getvalue())
        for how in ("", "-by-link", "-linkless"):   # 파일의 이름이 보인 바로 그때 다른 창(Obsidian)이 한 줄을 붙였다 — 덮지 않는 이름 바꾸기 · 하드 링크 · 둘 다 없는 디스크
            os.remove(moc3)
            link, opened, os_open, call = os.link, open, os.open, gate.km_swap._call

            def other():
                with opened(moc3, "a", encoding="utf-8") as fh:
                    fh.write("- [[다른 창의 노트]]\n")

            def moved(a, b, *k):
                got = None if how else call(a, b, *k)
                if got:
                    other()
                return got

            def linked(a, b):
                if how == "-linkless":
                    raise OSError(95, "no")
                link(a, b)
                other()

            def by_name(p, *a, **k):
                got = opened(p, *a, **k)
                if p == moc3 and a[:1] in (("x",), ("w",)):
                    other()
                return got

            def by_fd(p, flags, *a, **k):
                got = os_open(p, flags, *a, **k)
                if p == moc3 and flags & os.O_EXCL:
                    other()
                return got
            os.link, os.open, gate.open, gate.km_swap._call = linked, by_fd, by_name, moved
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    gate.main(["moc", "--run", run3])
            finally:
                os.link, os.open, gate.km_swap._call = link, os_open, call
                del gate.open
            rows = open(moc3, encoding="utf-8").read().splitlines()
            check("moc-line-put-while-it-was-made-is-kept" + how, sorted(rows) == sorted(first.decode("utf-8").splitlines() + ["- [[다른 창의 노트]]"]) and not [x for x in os.listdir(os.path.dirname(moc3)) if x.endswith(".tmp")], repr(rows))
        with open(moc3, "wb") as fh:
            fh.write(first)
        check("decoy-moc-skips-failed-task", "기존 (2)".encode("utf-8") not in first)
        rc, out, err = run("check", "--run", run3)
        check("check-moc-run-pass", rc == 0, out)
        # 리눅스는 같은 한글 이름도 합친 꼴(NFC)과 푼 꼴(NFD)을 다른 파일로 본다 — 푼 꼴로 적힌 노트와 목차 노트도 그 노트로 찾고, 목차 노트를 하나 더 만들지 않는다
        for path, body in ((r3["tasks"][1]["note_path"], GOOD_NOTE), ("60-자료/60-자료-MOC.md", first.decode("utf-8"))):
            os.remove(os.path.join(v3, path))
            write(os.path.join(v3, "60-자료", unicodedata.normalize("NFD", os.path.basename(path))), body)
        rc, out, err = run("shape", "--run", run3, "--id", r3["tasks"][1]["id"])
        check("shape-nfd-name-rc0", rc == 0 and "SHAPE=OK" in out, out + err)
        rc, out, err = run("moc", "--run", run3)
        check("moc-nfd-names-found-not-made-again", rc == 0 and "새로 만듦 0 · 링크 줄 붙임 0 · 이미 있어 건너뜀 3" in out
              and len(os.listdir(os.path.join(v3, "60-자료"))) == 4, out + err)
        rc, out, err = run("check", "--run", run3)
        check("check-nfd-names-pass", rc == 0, out)
        os.rename(os.path.join(v3, r3["tasks"][0]["note_path"]), os.path.join(v3, "60-자료", "딴 이름.md"))
        run("receipt", "--run", run3, "--id", r3["tasks"][0]["id"], "--status", "ok", "--note", "60-자료/딴 이름.md", "--model", "haiku")
        rc, out, err = run("check", "--run", run3)
        check("check-misplaced-note-rc1", rc == 1 and "자리 어긋남 1개" in out, out)
        rc, out, err = run("shape", "--run", run3, "--id", r3["tasks"][0]["id"])
        check("shape-wrong-place-rc1", rc == 1 and "발주 표의 자리에 노트가 없음" in out, out)

        related_cases(tmp)

        # ── setup ──────────────────────────────────────────────
        empty = os.path.join(tmp, "empty-vault")
        os.makedirs(empty)
        runs = os.path.join(tmp, "runs")
        rc, out, err = run("plan", "--command", "setup", "--vault", empty, "--runs-dir", runs)
        srun = run_dir_of(out)
        check("setup-empty-vault-two-workers", rc == 0 and "일꾼 2개" in out and "최소 일꾼 2" in out, out + err)
        check("setup-runs-dir-outside-vault", srun and srun.startswith(runs) and os.listdir(empty) == [])
        run("receipt", "--run", srun, "--id", "vault-scan", "--status", "ok", "--model", "haiku")
        rc, out, err = run("check", "--run", srun)
        check("setup-check-short-rc1", rc == 1 and "env-check" in out, out)
        run("receipt", "--run", srun, "--id", "env-check", "--status", "ok", "--model", "haiku")
        rc, out, err = run("check", "--run", srun)
        check("setup-check-pass-rc0", rc == 0, out)

        big = os.path.join(tmp, "big-vault")
        for i in range(3):
            for j in range(3):
                write(os.path.join(big, "f%d" % i, "n%d.md" % j), "x")
        small_spec = os.path.join(tmp, "spec.yaml")
        write(small_spec, spec_text.replace("split_over_notes: 2000", "split_over_notes: 5").replace("max_split: 6", "max_split: 2"))
        rc, out, err = run("plan", "--command", "setup", "--vault", big, "--dry-run", "--spec", small_spec)
        check("setup-big-vault-split", rc == 0 and "일꾼 3개" in out and "vault-scan-1" in out and "vault-scan-2" in out, out + err)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("총 실패 %d" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
