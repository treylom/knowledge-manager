#!/usr/bin/env python3
"""KM auto-routing contract (scripts/km_route_words.json · scripts/km_route_detect.py · hooks/hooks.json).

- Public case table (fixtures/route-cases-public.tsv · 252 synthetic ko/en cases) — every row gives its expected command (or NONE).
- The hook command from hooks/hooks.json really runs: one JSON line with at most one /km: command, nothing for NONE, exit 0 always.
- Off switches (KM_AUTO_ROUTE=off · km-config.json routing.auto=false), fail-open (broken table · bad stdin · no plugin root).
- Bot messages (sender_is_bot="true" or a listed bot user) never fire; human chat wrappers fire as labelled.
- Windows command pair present · latency under 50 ms · standard library only · no network or vault reads.
- Single source: command descriptions carry the table's trigger words; the table's /km:search AUTO words still appear in commands/search.md.
- The table discriminates: with the hard blocks removed, negative cases start to fire.

Usage: python3 -I -B scripts/tests/test_km_route.py [repo root]
Standard library only.
"""
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import importlib.util

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", ".."))
DET = os.path.join(ROOT, "scripts", "km_route_detect.py")
WORDS = os.path.join(ROOT, "scripts", "km_route_words.json")
HOOKS = os.path.join(ROOT, "hooks", "hooks.json")
CASES = os.path.join(ROOT, "scripts", "tests", "fixtures", "route-cases-public.tsv")
FAILS = []
COMMANDS = ["search-q", "search-d", "search-w", "knowledge-manager", "bulk", "index", "tofugraph",
            "reform", "interview", "tiro", "setup", "km-update"]
CMD_FILE = {c: "commands/%s.md" % c for c in COMMANDS}


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" — " + detail if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def timed(name, ok):
    """A time limit says something about the code only on a machine that is not shared: on GitHub the number is printed, not judged."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print("INFO %s — %s" % (name, "within" if ok else "over, not counted here"))
    else:
        check(name, ok)


def load_module(path):
    spec = importlib.util.spec_from_file_location("km_route_detect_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cases():
    with open(CASES, encoding="utf-8") as f:
        rows = [l.rstrip("\n").split("\t") for l in f if l.strip()]
    hdr = rows[0]
    return [dict(zip(hdr, r)) for r in rows[1:]]


def clean_env(**extra):
    env = {k: v for k, v in os.environ.items() if k not in ("KM_AUTO_ROUTE", "KM_CONFIG", "CLAUDE_PROJECT_DIR", "KM_ROUTE_BOT_USERS")}
    env.update(extra)
    return env


def hook_command():
    with open(HOOKS, encoding="utf-8") as f:
        h = json.load(f)
    return h["hooks"]["UserPromptSubmit"][0]["hooks"][0]


def run_hook(prompt, env=None, raw=False, cwd=None):
    payload = prompt if raw else json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": prompt}, ensure_ascii=False)
    p = subprocess.run(["sh", "-c", hook_command()["command"]], input=payload, capture_output=True, text=True,
                       env=env if env is not None else clean_env(CLAUDE_PLUGIN_ROOT=ROOT), cwd=cwd or tempfile.gettempdir(), timeout=20)
    return p


def suggested(stdout):
    if not stdout.strip():
        return None
    d = json.loads(stdout)
    ctx = d["hookSpecificOutput"]["additionalContext"]
    found = re.findall(r"/km:[a-z][a-z-]*", ctx)
    return found


def main():
    for p in (DET, WORDS, HOOKS, CASES):
        check("exists " + os.path.relpath(p, ROOT), os.path.isfile(p))
    if FAILS:
        return
    mod = load_module(DET)
    words = mod.load_words(WORDS)
    rows = cases()

    # 1. public case table — in process
    bad = []
    for r in rows:
        cmd, _ = mod.route(words, r["input"], env={})
        got = "/km:" + cmd if cmd else "NONE"
        if got != r["expected"]:
            bad.append("%s(%s→%s)" % (r["id"], r["expected"], got))
    pos = sum(1 for r in rows if r["expected"] != "NONE")
    check("public table: %d cases (%d positive · %d NONE) all as expected" % (len(rows), pos, len(rows) - pos),
          not bad and len(rows) >= 250, " ".join(bad[:20]))
    exp_cmds = {r["expected"][4:] for r in rows if r["expected"] != "NONE"}
    check("public table covers all 12 commands", exp_cmds == set(COMMANDS), str(sorted(exp_cmds ^ set(COMMANDS))))
    check("table lists the 12 commands", set(words["commands"]) == set(COMMANDS))
    check("detector PREFILTER = table prefilter_any", list(mod.PREFILTER) == words.get("prefilter_any"))
    skipped = [r["id"] for r in rows if r["expected"] != "NONE" and not mod.prefilter_pass(r["input"])]
    check("pre-check never drops a positive case", not skipped, " ".join(skipped))
    p = subprocess.run([sys.executable, "-S", DET], input=json.dumps({"prompt": "볼트에서 여행 계획 노트 전부 보여줘"}), capture_output=True,
                       text=True, env=clean_env(), timeout=20)
    check("JSON with \\u escapes (ensure_ascii) still routes", suggested(p.stdout) == ["/km:search-w"], p.stdout[:200])
    multi = []
    for r in rows:
        cmd, label = mod.route(words, r["input"], env={})
        if cmd and len(re.findall(r"/km:", mod.context_line(words, cmd, label, r["input"]))) != 1:
            multi.append(r["id"])
    check("every suggestion names exactly one /km: command", not multi, " ".join(multi[:10]))

    # 2. the real hook command (sh) — sample of positives and negatives, plus every explicit/slash row
    sample = [r for r in rows if r["expected"] == "NONE"][:25] + [r for r in rows if r["expected"] != "NONE"][::6]
    wrong = []
    for r in sample:
        p = run_hook(r["input"])
        s = suggested(p.stdout) if p.returncode == 0 else ["rc=%d" % p.returncode]
        if r["expected"] == "NONE":
            if s:
                wrong.append(r["id"] + ":fired")
        elif s != [r["expected"]]:
            wrong.append("%s:%s" % (r["id"], s))
        if p.returncode != 0:
            wrong.append(r["id"] + ":rc")
    check("hook command (sh): %d sampled cases · one /km: per suggestion · nothing for NONE · exit 0" % len(sample), not wrong, " ".join(wrong[:10]))
    p = run_hook("볼트에서 여행 계획 노트 전부 보여줘")
    try:
        d = json.loads(p.stdout)
        ok = d["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit" and "MATCHED KM COMMAND: /km:search-w" in d["hookSpecificOutput"]["additionalContext"]
    except Exception:
        ok = False
    check("hook output = hookSpecificOutput.additionalContext with MATCHED KM COMMAND", ok, p.stdout[:200])
    p = run_hook("볼트에서 여행 계획 노트 전부 보여줘", raw=True)
    check("raw text stdin (no JSON) also works", suggested(p.stdout) == ["/km:search-w"], p.stdout[:200])
    p = run_hook("km reform apply 바로 적용해줘")
    ctx = json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"] if p.stdout.strip() else ""
    check("reform suggestion says plan/check only and never names an apply step", "/km:reform" in ctx and "never suggest apply" in ctx
          and not re.search(r"/km:reform\s+apply", ctx), ctx[:200])
    p = run_hook("km bulk ./notes")
    ctx = json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"] if p.stdout.strip() else ""
    check("bulk suggestion stops at the plan table", "--plan" in ctx and "confirmation" in ctx, ctx[:200])

    # 3. no plugin root / no python script → skipped, exit 0
    p = run_hook("km q x", env=clean_env())
    check("no plugin root → exit 0 · no output", p.returncode == 0 and not p.stdout.strip(), p.stderr[:200])

    # 4. off switches
    p = run_hook("km q 머신러닝", env=clean_env(CLAUDE_PLUGIN_ROOT=ROOT, KM_AUTO_ROUTE="off"))
    check("KM_AUTO_ROUTE=off → no output", p.returncode == 0 and not p.stdout.strip())
    with tempfile.TemporaryDirectory() as proj:
        with open(os.path.join(proj, "km-config.json"), "w", encoding="utf-8") as f:
            json.dump({"routing": {"auto": False}}, f)
        p = run_hook("km q 머신러닝", env=clean_env(CLAUDE_PLUGIN_ROOT=ROOT, CLAUDE_PROJECT_DIR=proj))
        check("km-config.json routing.auto=false (project dir) → no output", p.returncode == 0 and not p.stdout.strip())
        p = run_hook("km q 머신러닝", env=clean_env(CLAUDE_PLUGIN_ROOT=ROOT), cwd=proj)
        check("km-config.json routing.auto=false (current folder) → no output", p.returncode == 0 and not p.stdout.strip())
        with open(os.path.join(proj, "km-config.json"), "w", encoding="utf-8") as f:
            json.dump({"routing": {"auto": True}}, f)
        p = run_hook("km q 머신러닝", env=clean_env(CLAUDE_PLUGIN_ROOT=ROOT, CLAUDE_PROJECT_DIR=proj))
        check("routing.auto=true → fires (control)", suggested(p.stdout) == ["/km:search-q"], p.stdout[:200])
    with open(os.path.join(ROOT, "km-config.example.json"), encoding="utf-8") as f:
        ex = json.load(f)
    check("km-config.example.json documents routing.auto", isinstance(ex.get("routing"), dict) and ex["routing"].get("auto") is True)

    # 5. fail-open
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "scripts"))
        shutil.copy(DET, os.path.join(tmp, "scripts", "km_route_detect.py"))
        with open(os.path.join(tmp, "scripts", "km_route_words.json"), "w", encoding="utf-8") as f:
            f.write("{ broken")
        p = run_hook("km q 머신러닝", env=clean_env(CLAUDE_PLUGIN_ROOT=tmp))
        check("broken word table → exit 0 · no output", p.returncode == 0 and not p.stdout.strip(), p.stdout[:100] + p.stderr[:100])
        p = subprocess.run([sys.executable, "-S", os.path.join(tmp, "scripts", "km_route_detect.py")], input='{"prompt": "km q x"}',
                           capture_output=True, text=True, env=clean_env(), timeout=20)
        check("broken word table, detector itself (no shell wrapper) → exit 0 · no output · no traceback",
              p.returncode == 0 and not p.stdout.strip() and not p.stderr.strip(), p.stderr[:200])
        os.remove(os.path.join(tmp, "scripts", "km_route_words.json"))
        p = run_hook("km q 머신러닝", env=clean_env(CLAUDE_PLUGIN_ROOT=tmp))
        check("missing word table → exit 0 · no output", p.returncode == 0 and not p.stdout.strip())
    for name, payload in (("empty stdin", ""), ("JSON without prompt", '{"hook_event_name":"UserPromptSubmit"}'),
                          ("prompt not a string", '{"prompt": 5}'), ("invalid JSON", '{"prompt": "km q'), ("huge input", "볼트 " * 50000)):
        p = run_hook(payload, raw=True)
        check("fail-open: %s → exit 0" % name, p.returncode == 0, p.stderr[:200])

    for name, payload in (("invalid JSON", '{"prompt": "km q'), ("huge input", json.dumps({"prompt": "볼트 찾아줘 " * 50000}, ensure_ascii=False)),
                          ("binary-ish", "\x00\x01\xff km q")):
        p = subprocess.run([sys.executable, "-S", DET], input=payload, capture_output=True, text=True, env=clean_env(), timeout=20)
        check("detector itself (no shell wrapper): %s → exit 0" % name, p.returncode == 0 and not p.stderr.strip(), p.stderr[:200])

    # explicit prefix followed by a question or narration does not fire
    for text in ("km update 됐어?", "km update already landed?", "Km search 이제 안 써?", "km search is slower than before"):
        check("prefix + question/narration → NONE: %s" % text, mod.route(words, text, env={})[0] is None)
    check("control: km update → km-update", mod.route(words, "km update", env={})[0] == "km-update")
    for text, want in (("이 PDF 노트로 만들어줘", "knowledge-manager"), ("km 써서 회의 기록 찾아줘", "search-q"),
                       ("옵시디언 그래프 그려줘", None), ("노트북 추천해줘", None), ("km 검색 결과가 이상해", None)):
        check("extra phrase: %s → %s" % (text, want or "NONE"), mod.route(words, text, env={})[0] == want)
    # save only when the verb sits right after the target, or the object is a URL / attachment / «이 글»;
    # search only when the vault is a place to search in, not the thing to look at (synthetic pairs)
    for text, want in (("이 메모 볼트에 넣어줘", "knowledge-manager"), ("옵시디언에 바로 저장해줘 https://example.com/x", "knowledge-manager"),
                       ("오늘 회고는 노트로 남겨줘", "knowledge-manager"), ("볼트에서 회의 기록 찾아줘", "search-q"),
                       ("볼트에 운동 기록 노트 있어?", "search-q"),
                       ("옵시디언에 어울리는 단축키 중 쓸 만한 게 있으면 같이 넣어주세요", None),
                       ("볼트에 맞는 테마가 있으면 설정에 넣어줘", None),
                       ("노트 연결 화면도 볼 수 있어요?", None), ("예시 볼트를 열어 볼 수 있어?", None),
                       ("can I see a sample vault?", None)):
        check("save/search shape: %s → %s" % (text, want or "NONE"), mod.route(words, text, env={})[0] == want)

    # 6. bot messages vs human wrappers
    bot = '<channel source="chat" channel="C1" user="U9" ts="1" sender_is_bot="true">\nkm save https://example.com/a\n</channel>'
    human = '<channel source="chat" channel="C1" user="U1" ts="1">\nkm save https://example.com/a\n</channel>'
    check("sender_is_bot=\"true\" wrapper → NONE even with an explicit prefix", mod.route(words, bot, env={})[0] is None)
    check("human chat wrapper → fires as labelled", mod.route(words, human, env={})[0] == "knowledge-manager")
    check("listed bot user (KM_ROUTE_BOT_USERS) → NONE", mod.route(words, human, env={"KM_ROUTE_BOT_USERS": "U7,U1"})[0] is None)

    # 7. Windows pair
    h = hook_command()
    win = h.get("commandWindows", "")
    check("hooks.json: UserPromptSubmit has command + commandWindows for scripts/km_route_detect.py",
          "scripts/km_route_detect.py" in h["command"] and "scripts/km_route_detect.py" in win)
    check("hooks.json: both commands fail open (exit 0) and use -S", "exit 0" in h["command"] and "exit 0" in win
          and '-S "$SCRIPT"' in h["command"] and "-S $script" in win)
    check("hooks.json: timeout ≤ 10 s", 0 < h.get("timeout", 99) <= 10)

    # 8. latency (in process, regex cache cleared per case = a fresh process) and real process time
    lat = []
    for r in rows:  # best of 5 per case: the code's own cost, not other processes taking the CPU
        one = []
        for _ in range(5):
            re.purge()
            t0 = time.perf_counter()
            mod.route(mod.load_words(WORDS), r["input"], env={})
            one.append((time.perf_counter() - t0) * 1000)
        lat.append(min(one))
    timed("latency in process (cold regex · best of 5 per case): median %.1f ms · max %.1f ms < 50" % (statistics.median(lat), max(lat)),
          statistics.median(lat) < 50 and max(lat) < 50)
    def best_of_3(argv, payload):
        one = []
        for _ in range(3):
            t0 = time.perf_counter()
            subprocess.run(argv, input=payload, capture_output=True, text=True, env=clean_env())
            one.append((time.perf_counter() - t0) * 1000)
        return min(one)
    bare = statistics.median(best_of_3([sys.executable, "-S", "-c", "pass"], "") for _ in range(5))
    proc = [best_of_3([sys.executable, "-S", DET], json.dumps({"prompt": r["input"]}, ensure_ascii=False)) for r in rows[::10]]
    print("INFO process time incl. interpreter start (best of 3 per case): median %.1f ms · max %.1f ms (%d cases) · bare interpreter %.1f ms"
          % (statistics.median(proc), max(proc), len(proc), bare))
    timed("latency per process (best of 3 per case): median %.1f ms < 50" % statistics.median(proc), statistics.median(proc) < 50)

    # 9. standard library only · no network · no vault reads
    with open(DET, encoding="utf-8") as f:
        src = f.read()
    imports = set(re.findall(r"^\s*(?:import|from)\s+([a-zA-Z_][\w]*)", src, re.M))
    check("detector imports only json · os · re · sys · unicodedata · its neighbour km_where", imports <= {"json", "os", "re", "sys", "unicodedata", "km_where"}, str(imports))
    with open(os.path.join(os.path.dirname(DET), "km_where.py"), encoding="utf-8") as f:
        near = f.read()
    imports = set(re.findall(r"^(?:import|from)\s+([a-zA-Z_][\w]*)", near, re.M))   # 함수 안에서 부르는 것 = 적을 때만(잠금)
    check("km_where loads only json · os · re · sys and never walks folders", imports <= {"json", "os", "re", "sys"} and not re.search(r"os\.walk|scandir|glob", near), str(imports))
    check("detector has no network or vault access", not re.search(r"\b(?:socket|urllib|requests|subprocess|vaultPath|listdir|scandir|glob)\b|http\.client|os\.walk", src, re.I))

    # 10. single source — descriptions and /km:search AUTO words
    for c in COMMANDS:
        with open(os.path.join(ROOT, CMD_FILE[c]), encoding="utf-8") as f:
            head = f.read().split("---")[1]
        desc = re.search(r"^description:(.*)$", head, re.M).group(1)
        trig = words["commands"][c]["description_triggers"]
        missing = [t for t in trig["ko"] + trig["en"] if t not in desc]
        check("%s description carries the table's ko·en triggers" % CMD_FILE[c], not missing, str(missing))
    with open(os.path.join(ROOT, "commands", "search.md"), encoding="utf-8") as f:
        sm = f.read()
    auto = sm[sm.index("### AUTO 라우팅"):sm.index("판정 직후")]
    sa = words["search"]["search_auto_words"]
    missing = [w for w in sa["wide"] + sa["deep"] if w not in auto]
    check("table search_auto_words all appear in commands/search.md AUTO lines", not missing, str(missing))

    # 11. the table discriminates: remove hard blocks → negatives fire
    weak = json.loads(json.dumps(words))
    weak["blocks"] = {}
    weak["strip"] = []
    weak["mask"] = []
    fired = sum(1 for r in rows if r["expected"] == "NONE" and mod.route(weak, r["input"], env={})[0])
    check("bait: without hard blocks/strips/masks, NONE cases fire (%d)" % fired, fired >= 5)


if __name__ == "__main__":
    main()
    print("FAILED %d" % len(FAILS) if FAILS else "ALL PASS")
    sys.exit(1 if FAILS else 0)
