#!/usr/bin/env python3
"""모드를 고정한 검색 명령 셋(/km:search-q · /km:search-d · /km:search-w) 계약.

- 세 명령 글이 있다.
- 셋 다 얇게 /km:search 에 위임한다: commands/search.md 를 읽어 그 절차를 돌리라는 글이고, 자기 Bash 블록이 없다.
- 모드가 고정된다: QUICK·DEEP·WIDE 하나만 KM_MODE 로 두고, 깃발 파싱·AUTO 라우팅·DEEP→WIDE 승격을 쓰지 않는다고 적는다.
- 글이 약속한 상한(3·8·20)이 search.md 의 모드 블록(case 줄)을 실제로 돌려 나온 READ_BUDGET 과 같다.
- Claude Code 가 인자 자리를 바꿔 넣은 뒤에도 고정 값이 남는다(인자에 다른 모드 깃발이 있어도).
- /km:search(search.md) 의 깃발·AUTO 줄은 그대로 있다.

쓰는 법: python3 -I -B scripts/tests/test_search_mode_commands.py [저장소 뿌리]
(뿌리를 안 주면 이 파일 기준 ../../ · 명령 셋을 더하기 전 판에 돌리면 실패해야 한다)
표준 라이브러리만.
"""
import os
import re
import shutil
import subprocess
import sys
import unittest

DEFAULT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SPEC = {"q": ("QUICK", 3), "d": ("DEEP", 8), "w": ("WIDE", 20)}
MODES = ("QUICK", "DEEP", "WIDE")


def read(rel, root=DEFAULT_ROOT):
    p = os.path.join(root, rel)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as f:
        return f.read()


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    out = {}
    for ln in m.group(1).splitlines():
        if ":" in ln:
            k, v = ln.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def fixed_mode(text):
    """명령 글이 고정한 (모드, 상한)을 돌려준다. 고정이 없거나 둘 이상이면 None."""
    modes = set(re.findall(r"KM_MODE=(QUICK|DEEP|WIDE)\b", text))
    caps = set(re.findall(r"READ_BUDGET=(QUICK|DEEP|WIDE)\(cap (\d+)\)", text))
    if len(modes) != 1 or len(caps) != 1:
        return None
    mode = modes.pop()
    cmode, cap = caps.pop()
    if cmode != mode:
        return None
    return mode, int(cap)


def delegates(text):
    """search.md 로 위임하고, 자기 Bash 블록이 없고, 인자 자리가 꼭 한 번."""
    return ("${CLAUDE_PLUGIN_ROOT}/commands/search.md" in text and "```" not in text
            and text.count("$ARGUMENTS") == 1)


def claude_code_substitute(text, args, root="/plug/km"):
    """Claude Code 가 명령 글을 모델에 싣기 전에 하는 치환(인자 자리 · 플러그인 폴더)."""
    return text.replace("$ARGUMENTS", args).replace("${CLAUDE_PLUGIN_ROOT}", root)


def run_checks(root=DEFAULT_ROOT, quiet=False):
    root = os.path.abspath(root)
    fails = []

    def check(name, ok, detail=""):
        if not quiet or not ok:
            print(("PASS " if ok else "FAIL ") + name + (" — " + detail if detail and not ok else ""))
        if not ok:
            fails.append(name)

    # 0. 미끼 짝 — 검사 함수가 틀린 글은 잡고 맞는 글은 놓아주는지
    check("bait: 고정 없는 글 = None", fixed_mode("`/km:search` 를 부릅니다. $ARGUMENTS") is None)
    check("bait: 모드 둘 = None", fixed_mode("KM_MODE=QUICK … KM_MODE=DEEP … READ_BUDGET=QUICK(cap 3)") is None)
    check("bait: 모드와 상한 줄의 모드가 다름 = None", fixed_mode("KM_MODE=QUICK READ_BUDGET=DEEP(cap 8)") is None)
    check("bait: 맞는 글 = (QUICK,3)", fixed_mode("KM_MODE=QUICK … READ_BUDGET=QUICK(cap 3)") == ("QUICK", 3))
    check("bait: 위임 없는 글 ≠ delegates", not delegates("KM_MODE=QUICK $ARGUMENTS"))
    check("bait: Bash 블록 있는 글 ≠ delegates", not delegates("${CLAUDE_PLUGIN_ROOT}/commands/search.md $ARGUMENTS\n```bash\ncurl x\n```"))

    # 1. search.md 의 모드 블록을 실제로 돌려 모드별 상한을 잰다
    S = read("commands/search.md", root) or ""
    block = re.search(r'(case "\$\{KM_MODE\}" in .*?\necho "READ_BUDGET=\$\{KM_MODE\}\(cap \$\{READ_CAP\}\)")', S, re.S)
    check("search.md: 모드 블록(case … READ_BUDGET) 찾음", bool(block))
    measured = {}
    sh = shutil.which("bash") or shutil.which("sh")
    if block and sh:
        for mode in MODES:
            out = subprocess.run([sh, "-c", block.group(1)], capture_output=True, text=True,
                                 env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "KM_MODE": mode, "KM_NOTES": ""}).stdout
            m = re.search(r"READ_BUDGET=(\w+)\(cap (\d+)\)", out)
            measured[mode] = int(m.group(2)) if m and m.group(1) == mode else None
    check("search.md 모드 블록 실행: QUICK 3 · DEEP 8 · WIDE 20", measured == {"QUICK": 3, "DEEP": 8, "WIDE": 20}, repr(measured))

    # 2. /km:search 의 깃발·AUTO 는 그대로(명령 셋은 search.md 를 고치지 않는다)
    for needle in ("- `--quick` 또는 `-q` → **QUICK**", "- `--deep` 또는 `-d` → **DEEP**", "- `--wide` 또는 `-w` → **WIDE**",
                   "- `--notes N` → **WIDE**", "- 플래그 없음 → **AUTO**", "### AUTO 라우팅", "**DEEP 에서 승격**"):
        check("search.md 그대로: " + needle[:40], needle in S)

    search_tools = frontmatter(S).get("allowedTools")

    # 3. 세 명령 글
    for k, (mode, cap) in SPEC.items():
        rel = "commands/search-%s.md" % k
        T = read(rel, root)
        check(rel + ": 있음", T is not None)
        if T is None:
            continue
        fm = frontmatter(T)
        check(rel + ": 머리말 description 에 모드·상한", mode in fm.get("description", "") and str(cap) in fm.get("description", ""))
        check(rel + ": allowedTools = search.md 와 같음", fm.get("allowedTools") == search_tools and bool(search_tools),
              "%r vs %r" % (fm.get("allowedTools"), search_tools))
        check(rel + ": search.md 로 위임(자기 Bash 블록 0 · 인자 자리 1)", delegates(T))
        check(rel + ": 얇음(40줄 이하)", len(T.splitlines()) <= 40, str(len(T.splitlines())))
        check(rel + ": 고정 모드·상한 = (%s,%d)" % (mode, cap), fixed_mode(T) == (mode, cap), repr(fixed_mode(T)))
        check(rel + ": 약속한 상한 = search.md 모드 블록 실행값", measured.get(mode) == cap, repr(measured.get(mode)))
        check(rel + ": 깃발 파싱·AUTO 라우팅 건너뜀", "깃발 파싱과 AUTO 라우팅은 건너뛰고" in T)
        check(rel + ": 승격 안 씀", "«DEEP 에서 승격» 줄은 이 명령에서는 쓰지 않습니다" in T)
        check(rel + ": 다른 모드 깃발이 있어도 그대로", "다른 모드 깃발이 있어도" in T)
        check(rel + ": reads= 끝 줄", 'READ_BUDGET=%s(cap %d) reads=' % (mode, cap) in T)
        check(rel + ": 빈 질문 사용법 줄", "사용법: `/km:search-%s <질문>`" % k in T)
        other = [m for m in MODES if m != mode]
        for args in ("--%s 무엇이든 비교해 전부 목록" % other[0].lower(), "-%s --notes 20 질문" % other[1].lower()[0], ""):
            sub = claude_code_substitute(T, args)
            check(rel + ": 치환 뒤에도 고정(인자=%r)" % args,
                  fixed_mode(sub) == (mode, cap) and "$ARGUMENTS" not in sub and "${CLAUDE_PLUGIN_ROOT}" not in sub
                  and "/plug/km/commands/search.md" in sub and ("받은 인자: " + args) in sub)

    # 4. 다른 명령 글이 search.md 를 대신하지 않는다 — 세 글 모두 서로 다른 모드
    got = [fixed_mode(read("commands/search-%s.md" % k, root) or "") for k in SPEC]
    check("세 명령의 모드가 서로 다름", len({g for g in got if g}) == 3, repr(got))

    if not quiet:
        print("OK" if not fails else "FAILED %d" % len(fails))
    return fails


class SearchModeCommands(unittest.TestCase):
    def test_search_mode_commands(self):
        self.assertEqual(run_checks(DEFAULT_ROOT, quiet=True), [])


if __name__ == "__main__":
    fails = run_checks(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_ROOT)
    sys.exit(1 if fails else 0)
