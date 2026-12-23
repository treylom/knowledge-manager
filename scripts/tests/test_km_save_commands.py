#!/usr/bin/env python3
"""test_km_save_commands.py — /km:knowledge-manager 와 그 곁 문서, Codex 가 싣는 사본(.agent/skills)에 적힌 명령 줄을 꺼내 글자 그대로 친다(bash · zsh).

  python3 -I -B scripts/tests/test_km_save_commands.py

합격은 셋이다.
  빈칸      명령 줄의 빈칸은 우리 자리(<KM_DIR> · <KM_SAVE> · <VAULT_PATH> …)뿐이다 — 받은 글을 끼울 자리가 없다
  그대로    파일에 적어 둔 주소 · 파일 이름 · 제목 · 낱말이 글자 그대로 도착하고, 그 안에 든 명령은 하나도 돌지 않는다
  되던 일   관련 노트 · 이미 저장한 원본 · 같은 제목 · 역링크를 옛 찾기(grep)만큼 찾고, 저장 · 비교 · 검사가 된다
이름은 bulk_name_cases.py 의 58개. npx · curl · 브라우저는 받은 글자를 적는 대역. 모델 0 · 밖으로 나가지 않음 · 임시 폴더만 만들고 지운다."""
import importlib.util
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SCRIPTS = os.path.join(ROOT, "scripts")
SHELLS = [s for s in (["bash"], ["zsh", "-f"]) if shutil.which(s[0])]
STUB = "#!/bin/sh\n{ printf '%s\\0' \"${0##*/}\" \"$@\"; } > \"$SEEN\"\n"

_spec = importlib.util.spec_from_file_location("bulk_name_cases", os.path.join(HERE, "bulk_name_cases.py"))
cases = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cases)


def read(*path):
    with open(os.path.join(*path), encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


SAVE = read(ROOT, "commands", "knowledge-manager.md")
DOCS = {"commands/knowledge-manager.md": SAVE, **{r: read(ROOT, r) for r in ["agents/knowledge-manager.md"] + ["skills/%s.md" % n for n in (
    "km-content-extraction", "km-image-pipeline", "km-workflow", "km-export-formats", "km-link-strengthening", "km-social-media", "km-browser-abstraction", "pdf")]}}
# Codex 쪽은 저장이 지나는 글 전부. 안 보는 셋 = km-search(묻는 말로 찾는 검색 글) · km-setup(설치) · baoyu-slide-deck(덱)
CODEX = {n: read(ROOT, ".agent", "skills", n, "SKILL.md") for n in sorted(os.listdir(os.path.join(ROOT, ".agent", "skills"))) if n not in ("km-search", "km-setup", "baoyu-slide-deck")}


def only(pattern, text=SAVE, flags=re.M):
    got = re.findall(pattern, text, flags)
    assert len(got) == 1, (pattern, len(got))
    return got[0]


# ── 글에 적힌 명령 줄 ──
SETUP = only(r"### 0-2\..*?```bash\n(.*?)```", flags=re.S)
PDF = only(r"^(cp -- .*input\.pdf.*)$")
ASIDE = only(r'^ *("<bin>" exec .*)$')
EGO = only(r'^( *"<bin>" nodejs -e .*?\n  \')$', flags=re.M | re.S)
FIND = {how: sorted(set(re.findall(r"^ *(python3 .*km_vault_find\.py\" %s .*?)(?: →.*)?$" % how, SAVE, re.M))) for how in ("word", "title", "link", "source", "graph")}
FIND["folder"] = [only(r"^(python3 .*km_vault_find\.py\" folder .*)$", DOCS["skills/km-content-extraction.md"])]
GRAPH_API = only(r"^ *(python3 .* drop-excluded --check .* \{ curl -s .*--data-urlencode.*)$")
DIFF = only(r"^ *(cp -- .*old\.txt.*)$")
GATE, OFM, OFM_FROM = only(r"^(python3 .*km_link_gate\.py.*?); GATE_RC"), only(r"^(python3 .*km_ofm_lint\.py.*--notes .*?); OFM_RC"), only(r"^ *(python3 .*km_ofm_lint\.py.*--notes-from .*)$")
MOVE = only(r"^(P=.*)$")
IMAGES = only(r"^ *(python3 .*km_get_images\.py.*)$")
SCORE, LINT = only(r"^ *(python3 .* score-links .*)$"), only(r"^(python3 .*km-tools\.py lint .*)$")
TOUCH = only(r"^(while .*made\.txt\")$")
PICK = r"^(KM_BD=.*?\nif \[ -f \"\$KM_BD\" \].*?; fi)$"
CODEX_SETUP = only(r"### STEP 0:.*?```bash\n(.*?)```", CODEX["km-workflow"], re.S)
CODEX_ASIDE = [only(r'^ *("<bin>" exec .*)$', CODEX[n]) for n in ("km-browser-abstraction", "km-social-media")]
CODEX_EGO = only(r'^( *"<bin>" nodejs -e .*?\n  \')$', CODEX["km-browser-abstraction"], re.M | re.S)
CODEX_WORD, CODEX_HEAD = only(r"^(python3 .*km_vault_find\.py\" word .*)$", CODEX["km-workflow"]), only(r"^ *(while .*made\.txt\")$", CODEX["km-workflow"])

OURS = {"<KM_DIR>", "<KM_SAVE>", "<VAULT_PATH>", "<target_root>", "<bin>", "<임시 폴더>", "{X}", "{Y}", "{Z}"}
COMMAND = re.compile(r"""^[\s>*#\d.)-]*("<bin>"|"\$OBSIDIAN_CLI"|"[^"]*Obsidian\.com"|(?:python3|npx(?= -y)|curl|cp|mv|mkdir|touch|grep|rg|find|ls|cat|head|aside|sqlite3|for \w+ in)(?= ))(.*)$""")


def holes(line):
    """한 줄에 적힌 명령들에서 받은 글이 들어갈 자리 — 우리 것이 아닌 빈칸, 문서 이름을 바로 적은 변환 줄, 글을 넘기는 Obsidian CLI 줄, 주소를 바로 적은 브라우저 줄."""
    bad = ["주소"] if re.search(r"goto\([\"'`]|\bexec [\"'`].*\$\{\w", line) else []
    for cmd in [line, *re.findall(r"`([^`]+)`", line), *re.findall(r"Bash\(\"(.*)\"\)", line), *re.findall(r"(?=(?:→|:|&&|;|\)|—|·) (.*))", line)]:
        m = COMMAND.match(cmd)
        if not m:
            continue
        word, rest = m.group(1), re.sub(r"(?: +#| +→).*$", "", m.group(2))
        bad += [x for x in re.findall(r"<[^<>]{1,30}>|\{\{?[^{}]{1,30}\}\}?|\[[^\[\]]*[A-Z가-힣][^\[\]]*\]", rest) if x not in OURS]
        if word == "npx" and re.search(r"@\S+ (?!\"<(?:KM_SAVE|임시 폴더)>/)", rest):
            bad.append("변환할 파일 이름")
        if word.endswith(("OBSIDIAN_CLI\"", "Obsidian.com\"")) and not re.match(r" (?:…$|version|orphans|deadends|tags counts)", rest):
            bad.append("Obsidian CLI 에 넘기는 글")
    return bad


class Box(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="km-save-commands-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.vault, self.src, self.cwd, self.save, bin_ = (os.path.join(self.tmp, n) for n in ("내 볼트", "받은 폴더", "일", "저장 자리", "bin"))
        for d in (self.vault, self.src, self.cwd, self.save, bin_, os.path.join(self.tmp, "home"), os.path.join(self.tmp, "t")):
            os.makedirs(d)
        for name in ("npx", "curl", "browser"):
            write(os.path.join(bin_, name), STUB)
            os.chmod(os.path.join(bin_, name), 0o755)
        os.symlink(os.path.join(ROOT, "agent-office"), os.path.join(self.cwd, "agent-office"))
        self.browser = os.path.join(bin_, "browser")
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "KM_", "GRAPHRAG"))}, "HOME": os.path.join(self.tmp, "home"), "TMPDIR": os.path.join(self.tmp, "t"),
                    "LANG": "en_US.UTF-8", "PYTHONDONTWRITEBYTECODE": "1", "PATH": bin_ + os.pathsep + os.environ["PATH"], "SEEN": os.path.join(self.tmp, "seen")}

    def sh(self, shell, line, want=0, **env):
        for slot, value in {"<KM_DIR>": SCRIPTS, "<KM_SAVE>": self.save, "<VAULT_PATH>": self.vault, "<target_root>": self.vault, "<bin>": self.browser, "{X}": "0.9", "{Y}": "0.9", "{Z}": "0.9"}.items():
            line = line.replace(slot, value)
        r = subprocess.run([*shell, "-c", line], env={**self.env, **env}, cwd=self.cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
        out, err = r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
        self.assertEqual(r.returncode, want, (line, (err + out)[-900:]))
        return out

    def put(self, name, text):
        write(os.path.join(self.save, name), text)

    def seen(self):
        with open(self.env["SEEN"], "rb") as f:
            return [x.decode("utf-8", "surrogateescape") for x in f.read().split(b"\0")[:-1]]

    def assertNothingRan(self):
        self.assertEqual(cases.ran(self.tmp), [], "받은 글이 명령으로 돌았음")
        self.assertEqual(sorted(os.listdir(self.cwd)), ["agent-office"])


class Text(unittest.TestCase):
    def test_a_no_place_for_received_text_in_a_command(self):
        self.assertEqual(["%s:%d %s ← %s" % (rel, i, line.strip()[:120], holes(line)) for rel, text in {**DOCS, **CODEX}.items() for i, line in enumerate(text.splitlines(), 1) if holes(line)], [])
        for old in ("   웹 이미지: Bash(\"curl -sLo '{경로}' '{url}'\")", "npx -y kordoc@latest \"파일.pdf\" -d <임시 폴더>", '# provider=aside → "<bin>" exec "[URL] 페이지를 열고"',
                    '"$OBSIDIAN_CLI" create path="적절한/경로/파일명.md" content="노트 내용"', '1. Bash: npx -y kordoc@latest "doc1.pdf" -d "x"', "1. mkdir -p Resources/images/{topic-folder}/",
                    '| PDF | `npx -y kordoc@latest <files> -d <outdir>` |', "   - CLI: `\"$OBSIDIAN_CLI\" search query=\"AI 에이전트\"`", '  grep -rl "[키워드]" "<VAULT_PATH>"',
                    '   b) 제목 매칭: CLI: "$OBSIDIAN_CLI" search query="{소스 제목}"', "for f in {새로 생성한 파일 경로들}; do",
                    '  "<bin>" exec "Open [URL] and return the page body text verbatim, without summarizing."', '  await page.goto("[URL]");', '    case "aside":    return Bash(`"${d.bin}" exec "Open ${url} and return the page body"`)',
                    '| Word (DOCX) | 1순위 `npx -y @firecrawl/anydoc@0.2.4 "[파일]"` → 2순위 `Read` |', "4. 저장 후 검증: 파일 첫 3바이트가 `---` 인지 확인(예: `head -c 3 <파일>`). 아니면 재저장."):
            self.assertTrue(holes(old), old)  # 옛 글의 꼴은 잡는다
        for rel, text in DOCS.items():  # 이 판의 Claude Code 에 늘 있지는 않은 도구를 부르게 하지 않는다
            self.assertEqual(re.findall(r"\b(?:Grep|Glob)\(.*", text), [], rel)

    def test_b_the_same_block_in_both_documents(self):
        cut = lambda text: only(r"^(- 열 주소는 .*?)^- \*\*`provider=fallback`", text, re.M | re.S)
        self.assertEqual(cut(SAVE), cut(DOCS["skills/km-browser-abstraction.md"]))
        for rel in ("skills/km-content-extraction.md", "agents/knowledge-manager.md"):
            self.assertIn(ASIDE, DOCS[rel], rel)
        for rel in ("skills/km-content-extraction.md", "agents/knowledge-manager.md"):
            self.assertIn(PDF.split("   #")[0], DOCS[rel], rel)
        self.assertIn(IMAGES, DOCS["skills/km-image-pipeline.md"])
        self.assertIn('cp -- "$(cat "<KM_SAVE>/file.txt")" "<KM_SAVE>/input.pdf"', PDF)
        for name in ("km-content-extraction", "km-workflow"):   # both open the copy, so both say how to make it
            self.assertIn('`cp -- "$(cat "<KM_SAVE>/file.txt")" "<KM_SAVE>/input.pdf"`', CODEX[name])
        self.assertEqual(CODEX_EGO, EGO)
        self.assertEqual(only(PICK, flags=re.M | re.S), only(PICK, DOCS["skills/km-browser-abstraction.md"], re.M | re.S))
        for rel in ("commands/knowledge-manager.md", "commands/bulk.md"):  # 설정을 못 읽었다는 한 줄은 사용자에게 전한다
            self.assertIn("`KM_EXCLUDE_WARN=…` 줄이", read(ROOT, rel), rel)


class Lines(Box):
    def test_c_where_the_scripts_are(self):
        home, cwd = self.env["HOME"], os.path.join(self.tmp, "프로젝트")
        cache = os.path.join(home, ".claude", "plugins", "cache", "some-market", "km")
        for shell in SHELLS:
            def got(script, where=self.cwd):
                r = subprocess.run([*shell, "-c", script], env=self.env, cwd=where, capture_output=True, text=True, encoding="utf-8", timeout=60)
                self.assertEqual(r.returncode, 0, r.stderr)
                return dict(x.split("=", 1) for x in r.stdout.splitlines())
            one = got(SETUP.replace("${CLAUDE_PLUGIN_ROOT}", ROOT))
            self.assertEqual(one["KM_DIR"], SCRIPTS)
            self.assertTrue(os.path.isdir(one["KM_SAVE"]) and one["KM_SAVE"].startswith(self.env["TMPDIR"]), one)
            self.assertEqual(got(SETUP)["KM_DIR"], "없음")
            for ver in ("2.0.9", "2.0.10"):
                write(os.path.join(cache, ver, "scripts", "km_vault_find.py"), "")
            self.assertEqual(got(SETUP)["KM_DIR"], os.path.join(cache, "2.0.10", "scripts"))
            write(os.path.join(cwd, ".claude", "scripts", "km_vault_find.py"), "")
            self.assertEqual(got(SETUP, cwd)["KM_DIR"], os.path.join(cwd, ".claude", "scripts"))
            # Codex — ~/.codex/plugins/cache/<마켓>/km/<판> 이 Claude Code 쪽보다 먼저고, 가장 높은 판
            self.assertEqual(got(CODEX_SETUP)["KM_DIR"], os.path.join(cache, "2.0.10", "scripts"))
            codex = os.path.join(home, ".codex", "plugins", "cache", "knowledge-manager", "km")
            for ver in ("2.0.9", "2.0.10"):
                write(os.path.join(codex, ver, "scripts", "km_vault_find.py"), "")
            one = got(CODEX_SETUP)
            self.assertEqual(one["KM_DIR"], os.path.join(codex, "2.0.10", "scripts"))
            self.assertTrue(os.path.isdir(one["KM_SAVE"]) and one["KM_SAVE"].startswith(self.env["TMPDIR"]), one)
            for d in (cwd, cache, codex):
                shutil.rmtree(d)
            self.assertEqual(got(CODEX_SETUP)["KM_DIR"], ".")

    def test_c_both_ways_of_installing(self):
        """플러그인(저장소째)과 프로젝트에 복사(install-to-project.sh) — 글이 부르는 대본이 두 자리에 다 있고 켜진다."""
        project = os.path.join(self.tmp, "프로젝트")
        os.makedirs(project)
        r = subprocess.run(["bash", os.path.join(SCRIPTS, "install-to-project.sh"), project], env=self.env, cwd=project, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        used = sorted({n for text in [*DOCS.values(), *CODEX.values()] for n in re.findall(r"<KM_DIR>/(\w+\.\w+)", text)} | {"km_browser_detect.py"})
        self.assertGreaterEqual(set(used), {"km_vault_find.py", "km_get_images.py", "km_link_gate.py", "km_ofm_lint.py"})
        tools = os.path.join(self.tmp, "python 만")  # 이 컴퓨터에 깔린 브라우저를 부르지 않는 자리
        os.makedirs(tools)
        os.symlink(sys.executable, os.path.join(tools, "python3"))
        for shell in SHELLS:
            for where, said in ((project, "no Aside / ego lite answered"), (self.cwd, "detector missing")):
                r = subprocess.run([*shell, "-c", only(PICK, flags=re.M | re.S)], env={**self.env, "PATH": tools + ":/usr/bin:/bin"}, cwd=where, capture_output=True, text=True, encoding="utf-8", timeout=60)
                self.assertIn(said, r.stdout, r.stderr)
        for place in (SCRIPTS, os.path.join(project, ".claude", "scripts")):
            for name in used:
                r = subprocess.run([sys.executable, "-I", "-B", os.path.join(place, name), "--help"], env=self.env, cwd=self.cwd, capture_output=True, text=True, encoding="utf-8", timeout=60)
                self.assertEqual(r.returncode, 0, (place, name, r.stderr[-300:]))

    def test_d_received_file_names(self):
        made = [rel for rel, _ in cases.lay(self.src)]
        self.assertGreaterEqual(len(made), 40 if os.name == "posix" else 20)
        for rel in made:
            with open(os.path.join(self.src, *rel.split("/")), "a", encoding="utf-8") as f:
                f.write(rel)
        for shell in SHELLS:
            for rel in made:
                with self.subTest(shell=shell[0], name=rel):
                    whole = os.path.join(self.src, *rel.split("/"))
                    self.put("file.txt", whole + "\n")
                    self.sh(shell, PDF)
                    self.assertEqual(self.seen(), ["npx", "-y", "kordoc@latest", self.save + "/input.pdf", "-d", self.save + "/doc"])
                    self.assertEqual(read(self.save, "input.pdf"), read(whole))
                    # 그 이름의 노트로 옮기고, 같은 이름이 또 오면 덮어쓰지 않는다
                    place = "새 폴더/" + rel
                    self.put("place.txt", place + "\n")
                    write(os.path.join(self.vault, "_meta", "drafts", "draft-1.md"), "본문 " + rel)
                    self.assertEqual(self.sh(shell, MOVE), "저장함\n")
                    write(os.path.join(self.vault, "_meta", "drafts", "draft-1.md"), "다른 본문")
                    self.assertEqual(self.sh(shell, MOVE), "이미 있음 — 다른 이름으로\n")
                    self.assertEqual(read(self.vault, *place.split("/")), "본문 " + rel)
                    os.unlink(os.path.join(self.vault, "_meta", "drafts", "draft-1.md"))
            one_line = [rel for rel in made if "\n" not in rel]
            notes = [os.path.join(self.vault, "새 폴더", *rel.split("/")) for rel in one_line]
            for p in notes:
                os.utime(p, (1, 1))
            self.put("made.txt", "\n".join(notes))
            self.sh(shell, TOUCH)
            self.assertEqual([p for p in notes if os.stat(p).st_mtime < 2], [])
            for p in notes[::2]:
                write(p, "---\n글\n")
            self.assertEqual(self.sh(shell, CODEX_HEAD), "".join("맨 앞이 --- 가 아님: %s\n" % p for p in notes[1::2]))
            keep = [rel for rel in one_line if not re.search("[\r\x85\u2028\x0b\x0c\x1c-\x1e]", rel) and rel == rel.strip()]
            self.put("notes.txt", "\n".join("새 폴더/" + rel for rel in keep))
            self.assertIn("checked=%d " % len(keep), self.sh(shell, OFM_FROM))
            self.assertNothingRan()
            shutil.rmtree(self.vault)
            os.makedirs(self.vault)

    def test_e_received_addresses_titles_and_words(self):
        texts = ["https://ex.com/" + rel for rel, _, _ in cases.CASES if not re.search("[\n\r\x85\u2028]", rel)]
        write(os.path.join(self.vault, "메모", "가.md"), "---\ntitle: 가\n---\n# 가\n[[나]] 낱말\n")
        db = os.path.join(self.cwd, ".team-os", "graphrag", "index")
        for shell in SHELLS:
            for i, text in enumerate(texts):
                with self.subTest(shell=shell[0], text=text):
                    self.put("url.txt", text + "\n")
                    self.sh(shell, ASIDE)
                    self.assertEqual(self.seen()[1:3], ["exec", text.strip() + " 페이지를 열고 본문 텍스트를 요약 없이 그대로 돌려줘. 제목·작성자·날짜·이미지 설명 포함."] if text == text.rstrip()
                                     else ["exec", text + " 페이지를 열고 본문 텍스트를 요약 없이 그대로 돌려줘. 제목·작성자·날짜·이미지 설명 포함."])
                    self.sh(shell, EGO)
                    seen = self.seen()
                    self.assertEqual(seen[1:3] + seen[4:], ["nodejs", "-e"])
                    self.assertEqual(json.loads(re.match(r"const url = (.*);$", seen[3].splitlines()[0]).group(1)), text.strip())
                    self.assertIn('await page.goto(url);', seen[3])
                    if i % 6:
                        continue
                    for line in CODEX_ASIDE:
                        self.sh(shell, line)
                        before, after = re.fullmatch(r'"<bin>" exec "(.*)\$\(cat "<KM_SAVE>/url\.txt"\)(.*)"', line).groups()
                        self.assertEqual(self.seen()[1:], ["exec", before + text + after])
                    self.put("word.txt", text + "\n낱말\n")
                    self.put("title.txt", text + "\n")
                    self.sh(shell, GRAPH_API)
                    self.assertIn("q=%s 낱말" % text, self.seen())
                    for how, lines in {**FIND, "codex": [CODEX_WORD]}.items():
                        for line in lines:
                            self.assertRegex(self.sh(shell, line), "FIND=")
            self.assertEqual(sorted(os.listdir(self.cwd)), ["agent-office"], db)
            self.assertNothingRan()


class StillWorks(Box):
    """옛 줄이 찾던 것을 새 줄이 빠뜨리지 않는가 — 옛 찾기는 여기서 grep 으로 다시 돌린다."""

    def setUp(self):
        super().setUp()
        for i in range(12):
            write(os.path.join(self.vault, "20-웹정리", "그래프 메모 %d.md" % i), "---\ntitle: \"그래프 메모 %d\"\ntags: [graph]\nsource: https://ex.com/a?id=%d\n---\n# 그래프 메모 %d\nGraphRAG 와 벡터. [[그래프-MOC]] · [[그래프 메모 %d|앞]]\n" % (i, i, i, max(i - 1, 0)))
        write(os.path.join(self.vault, "20-웹정리", "그래프-MOC.md"), "---\ntype: MOC\n---\n# 그래프-MOC\n" + "".join("- [[그래프 메모 %d]]\n" % i for i in range(12)))
        write(os.path.join(self.vault, "60-자료", "받은 보고서.md"), "---\ntitle: 받은 보고서\nsource:\n  - \"[[원본/보고서 (최종).pdf]]\"\nurls: [\"https://ex.com/b\", 'https://ex.com/c/']\n---\n# 받은 보고서\n")

    def grep(self, *args):
        r = subprocess.run(["grep", "-rl", "--include=*.md", *args, self.vault], capture_output=True, text=True, encoding="utf-8")
        return {os.path.relpath(p, self.vault) for p in r.stdout.splitlines()}

    def rows(self, out):
        return {re.split(r" — | → ", x[2:])[0] for x in out.splitlines() if x.startswith("- ")}

    def test_f_finds_what_the_old_lines_found(self):
        for shell in SHELLS:
            for word in ("그래프", "GraphRAG", "벡터", "graph", "보고서"):
                self.put("word.txt", word + "\n")
                self.assertGreaterEqual(self.rows(self.sh(shell, FIND["word"][0])), self.grep(word), word)
                self.assertGreaterEqual(self.rows(self.sh(shell, only(r"^ *(python3 .* link .*word\.txt.*)$"))), self.grep(r"\[\[.*%s.*\]\]" % word), word)
            self.put("word.txt", "그래프\n")
            self.assertIn("FIND=13 — 낱말: 그래프\n", self.sh(shell, FIND["word"][0]))
            self.assertIn("FIND=5 — 낱말: 그래프 · 더 있음\n", self.sh(shell, FIND["word"][0] + " --limit 5"))
            for title in ("그래프 메모 1", "그래프-MOC", "받은 보고서"):
                self.put("title.txt", title + "\n")
                out = self.sh(shell, FIND["title"][0])
                self.assertGreaterEqual(self.rows(out), self.grep("^# " + title), title)
                self.assertEqual(out.count("똑같음"), 1, out)
                back = self.sh(shell, only(r"^ *(python3 .* link .*title\.txt\")"))
                self.assertGreaterEqual(self.rows(back), self.grep(r"\[\[%s\]\]" % title), title)
            self.put("title.txt", "그래프-MOC\n그래프 메모 1\n")
            back = self.sh(shell, only(r"^ *(python3 .* link .*title\.txt\")"))
            self.assertIn("많이 이어진 노트: [[그래프-MOC]] 12곳\n", back)
            self.assertIn("[[그래프 메모 1]] 2곳", back)  # 별칭을 붙인 링크도 같은 노트로 센다
            self.put("title.txt", "웹정리\n")
            self.assertIn("20-웹정리/ — 폴더", self.sh(shell, FIND["title"][0]))

    def test_f_every_note_of_a_folder(self):
        for i, rel in enumerate(("업무/20-웹정리/속.md", "20-웹정리 옛것/메모.md", "_meta/_km-log.md", "맨 위.md")):
            write(os.path.join(self.vault, *rel.split("/")), "글\n")
        everything = {os.path.relpath(os.path.join(d, n), self.vault) for d, _, files in os.walk(self.vault) for n in files if n.endswith(".md")} - {"_meta/_km-log.md"}
        os.utime(os.path.join(self.vault, "20-웹정리", "그래프 메모 7.md"), (4e9, 4e9))
        for shell in SHELLS:
            for name, want in [("20-웹정리", {r for r in everything if "20-웹정리/" in r}), ("업무/20-웹정리/", {"업무/20-웹정리/속.md"}), ("업무", {"업무/20-웹정리/속.md"}), ("웹정리", set()), ("없는 폴더", set()), (".", everything)]:
                self.put("title.txt", name + "\n")
                out = self.sh(shell, FIND["folder"][0])
                self.assertEqual(self.rows(out), want, name)
                self.assertIn("FIND=%d — 폴더 «%s» 의 노트\n" % (len(want), name), out)
            self.assertIn("\n- 20-웹정리/그래프 메모 7.md — 2096-", out)  # 가장 최근에 고친 것이 맨 앞
            self.assertEqual(out.splitlines()[1].split(" — ")[0], "- 20-웹정리/그래프 메모 7.md")

    def test_f_folders_left_out_of_the_index(self):
        """`/km:index exclude` 로 뺀 폴더 — 이을 노트로 권하지 않고, 두 번 저장하지 않게 보는 찾기에는 그대로 나온다."""
        write(os.path.join(self.vault, "60-자료", "뺀 메모.md"), "---\nsource: https://ex.com/z\n---\n# 뺀 메모\n그래프 [[그래프-MOC]]\n")
        self.put("word.txt", "그래프\n")
        self.put("title.txt", "뺀 메모\n")
        self.put("url.txt", "https://ex.com/z\n")
        seen = lambda shell, line: "60-자료/뺀 메모.md" in self.rows(self.sh(shell, line))
        link = only(r"^ *(python3 .* link .*word\.txt.*)$")
        for shell in SHELLS:
            for dirs, near in ([], True), (["60-자료"], False):
                write(os.path.join(self.vault, "km-config.json"), json.dumps({"search": {"excludeDirs": dirs}}))
                self.assertEqual([seen(shell, x) for x in (FIND["word"][0], link, FIND["title"][0], FIND["source"][0])], [near, near, True, True], (shell, dirs))
                said = [self.sh(shell, FIND[how][0]) for how in ("title", "source")]
                self.assertEqual(["이름과 자리만 — 열지 않음" in x for x in said], [not near] * 2, said)  # 뺀 폴더의 노트라는 것을 그 줄에서 말한다
                self.assertEqual([x.startswith("뺀 폴더가 있는 볼트 — 찾기는 이 대본으로만 한다") for x in said], [not near] * 2, said)
            self.assertGreaterEqual(self.rows(self.sh(shell, FIND["word"][0])), {"20-웹정리/그래프-MOC.md"})
            self.assertNotIn("KM_EXCLUDE_WARN=", self.sh(shell, FIND["word"][0] + " 2>&1"))
            write(os.path.join(self.vault, "km-config.json"), '{"search": {"excludeDirs": ["60-자료"],}}')  # 읽지 못하는 설정 — 뺀 폴더를 모르니 그렇다고 한 줄
            self.assertIn("KM_EXCLUDE_WARN=", self.sh(shell, FIND["word"][0] + " 2>&1"))
            self.assertEqual([self.rows(self.sh(shell, x)) for x in (FIND["word"][0], link)], [set(), set()])  # 색인도 없으니 무엇을 빼야 하는지 모른다 — 이을 노트를 하나도 권하지 않는다

    def test_g_the_same_source_letter_for_letter(self):
        for shell in SHELLS:
            for url, notes in [("https://ex.com/a?id=1", ["20-웹정리/그래프 메모 1.md"]), ("https://ex.com/a?id=11", ["20-웹정리/그래프 메모 11.md"]), ("https://ex.com/a", []), ("https://ex.com/a?id=", []),
                               ("https://ex.com/A?id=1", []), ("https://ex.com/b", ["60-자료/받은 보고서.md"]), ("https://ex.com/c", ["60-자료/받은 보고서.md"]), ("https://ex.com/c/", ["60-자료/받은 보고서.md"])]:
                self.put("url.txt", url + "\n")
                self.assertEqual(sorted(self.rows(self.sh(shell, FIND["source"][0]))), notes, url)
            for name, notes in [("/어딘가/보고서 (최종).pdf", ["60-자료/받은 보고서.md"]), ("C:\\Users\\나\\보고서 (최종).pdf", ["60-자료/받은 보고서.md"]), ("/어딘가/(최종).pdf", []), ("/어딘가/보고서.pdf", [])]:
                self.put("file.txt", name + "\n")
                self.assertEqual(sorted(self.rows(self.sh(shell, FIND["source"][0].replace("url.txt", "file.txt")))), notes, name)

    def test_h_graph_images_checks_and_compare(self):
        os.makedirs(os.path.join(self.tmp, "db"))
        path = os.path.join(self.tmp, "db", "g.db")
        con = sqlite3.connect(path)
        con.executescript("""CREATE TABLE entities(id INTEGER, name TEXT, name_ko TEXT, type TEXT, description TEXT, source_note TEXT, community_id INTEGER);
            CREATE TABLE relationships(source_id INTEGER, target_id INTEGER, type TEXT);
            INSERT INTO entities VALUES (1,'GraphRAG','그래프','tech','설명','가.md',7),(2,'Memory','기억','tech','설명','나.md',7),(3,'O''Reilly','다른','tech','설명','다.md',8),(4,'정답','','tech','설명','뺀 폴더/라.md',7);
            INSERT INTO relationships VALUES (1,3,'uses'),(1,4,'links');""")
        # 뺀 폴더의 개체 40개가 앞에 와도 그 뒤의 노트가 나온다
        con.executemany("INSERT INTO entities VALUES (?,?,'','tech','설명',?,9)", [(100 + i, "많은 개체 %02d" % i, "뺀 폴더/%d.md" % i) for i in range(40)] + [(200, "많은 개체 끝", "마.md"), (201, "모임", "바.md")])
        con.executemany("INSERT INTO relationships VALUES (201,?,'uses')", [(100 + i,) for i in range(40)] + [(200,)])
        con.commit()
        con.close()
        write(os.path.join(self.vault, "km-config.json"), json.dumps({"search": {"excludeDirs": ["뺀 폴더"]}}))
        write(os.path.join(self.save, "images.json"), json.dumps({"folder": "그래프", "images": [{"from": "doc/images/input/image_001.png", "name": "그림 하나"}]}))
        os.makedirs(os.path.join(self.save, "doc", "images", "input"))
        with open(os.path.join(self.save, "doc", "images", "input", "image_001.png"), "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + b"\0" * 20)
        for shell in SHELLS:
            self.put("word.txt", "그래프\nO'Reilly\n")
            out = self.sh(shell, FIND["graph"][0].replace(".team-os/graphrag/index/vault_graph.db", path))
            self.assertEqual(re.findall(r"^- .*", out, re.M), ["- GraphRAG | tech | 설명 | 가.md", "- O'Reilly | tech | 설명 | 다.md"], out)
            self.put("word.txt", "Graph\n")
            out = self.sh(shell, FIND["graph"][0].replace(".team-os/graphrag/index/vault_graph.db", path))
            self.assertEqual(re.findall(r"^- .*", out, re.M), ["- GraphRAG | tech | 설명 | 가.md", "- uses | O'Reilly | 다.md", "- Memory | 나.md"], out)
            for word, found in (("많은 개체", ["- 많은 개체 끝 | tech | 설명 | 마.md", "- 많은 개체 끝 | 마.md", "- 모임 | 바.md"]), ("모임", ["- 모임 | tech | 설명 | 바.md", "- uses | 많은 개체 끝 | 마.md", "- 많은 개체 끝 | 마.md"])):
                self.put("word.txt", word + "\n")
                out = self.sh(shell, FIND["graph"][0].replace(".team-os/graphrag/index/vault_graph.db", path))
                self.assertEqual(re.findall(r"^- .*", out, re.M), found, out)
            self.assertIn("그래프 DB 가 없음", self.sh(shell, FIND["graph"][0]))
            self.assertIn("1. ![[Resources/images/그래프/01-그림-하나", self.sh(shell, IMAGES))
            draft = "---\ntitle: 새 노트\ntags: [graph]\nsource: https://ex.com/z\ntype: note\ndate: 2026-12-23\nrelated: [\"[[그래프 메모 1]]\"]\n---\n# 새 노트\n[[그래프-MOC]] · [[그래프 메모 1]]\n\n## 절\n본문\n"
            write(os.path.join(self.vault, "_meta", "drafts", "draft-1.md"), draft)
            self.sh(shell, GATE.split("   #")[0])
            self.assertIn("checked=1 ", self.sh(shell, OFM))
            self.assertIn("lint_score", self.sh(shell, LINT))
            self.put("old.txt", os.path.join(self.vault, "20-웹정리", "그래프 메모 1.md") + "\n")
            self.put("new.md", "# 그래프 메모 1\n\n## 새 절\n새 글\n")
            self.assertIn("NEW", self.sh(shell, DIFF))
            self.put("payload.json", json.dumps({"target": {"title": "새 노트", "tags": ["graph"]}, "candidates": [{"title": "그래프 메모 1", "tags": ["graph"]}], "linking": {}}))
            self.assertIn("그래프 메모 1", json.dumps(json.loads(self.sh(shell, SCORE)), ensure_ascii=False))
            for place, said in (("../밖.md", "볼트 밖이나 숨은 자리"), ("20-웹정리/../../밖.md", "볼트 밖이나 숨은 자리"), (".obsidian/가.md", "볼트 밖이나 숨은 자리"), ("20-웹정리/가.js", "이름 끝이 .md 가 아님"),
                                ("20-웹정리/그래프-MOC.md", "이미 있음")):
                self.put("place.txt", place + "\n")
                self.assertIn(said, self.sh(shell, MOVE), place)
            self.assertEqual(sorted(os.listdir(self.tmp)), sorted({"내 볼트", "받은 폴더", "일", "저장 자리", "bin", "home", "t", "db"}))
            self.put("place.txt", "20-웹정리/새 노트.md\n")
            self.assertEqual(self.sh(shell, MOVE), "저장함\n")
            self.assertEqual(read(self.vault, "20-웹정리", "새 노트.md"), draft)
            self.assertEqual(os.listdir(os.path.join(self.vault, "_meta", "drafts")), [])
            os.unlink(os.path.join(self.vault, "20-웹정리", "새 노트.md"))


if __name__ == "__main__":
    unittest.main()
