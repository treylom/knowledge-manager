#!/usr/bin/env python3
"""명령·스킬 문서 안의 ${CLAUDE_PLUGIN_ROOT:-…} 꼴을 막는다.
Claude Code 는 문서 본문의 글자 ${CLAUDE_PLUGIN_ROOT} 만 플러그인 절대 경로로 바꾸고 `:-` 기본값 꼴은 그대로 둔다.
그런데 셸에는 CLAUDE_PLUGIN_ROOT 가 없어서 `:-` 꼴은 기본값(.claude · .)으로 풀리고, 플러그인 설치에서는 «파일 없음»이 된다
(2.0.2 /km:tofugraph 의 마법사·build·status·동사 줄 8곳).
그 경로를 읽어 할 일을 가르는 /km:km-update 블록도 여기서 친다(네트워크 0 · claude 는 부르지 않음).
사용자에게 알려 주는 명령 이름도 본다: 플러그인으로 깔면 이름 앞에 `km:` 이 붙어 `/knowledge-manager …` 는 «Unknown command» 가 된다.
"""
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BAD = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT:-")
DIRS = ("commands", "skills")


def offenders(text):
    return [i for i, ln in enumerate(text.splitlines(), 1) if BAD.search(ln)]


def scan(root):
    files = sorted(p for d in DIRS for p in (root / d).rglob("*") if p.is_file() and p.suffix in (".md", ".txt"))
    return files, {str(p.relative_to(root)): offenders(p.read_text(encoding="utf-8")) for p in files}


class PluginRootForm(unittest.TestCase):
    def test_detector_pair(self):
        self.assertEqual(offenders('bash "${CLAUDE_PLUGIN_ROOT:-.}/scripts/x.sh"'), [1])
        self.assertEqual(offenders('KM="${CLAUDE_PLUGIN_ROOT:-}/scripts/x.py"'), [1])
        self.assertEqual(offenders('case "${CLAUDE_PLUGIN_ROOT:-$KM}" in'), [1])
        self.assertEqual(offenders('KM="${CLAUDE_PLUGIN_ROOT}/scripts/x.py"\n# `:-` 꼴은 안 바뀜'), [])

    def test_commands_and_skills_use_the_plain_form(self):
        files, bad = scan(ROOT)
        self.assertGreater(len(files), 10)
        self.assertEqual({k: v for k, v in bad.items() if v}, {})


class UpdateCommand(unittest.TestCase):
    BLOCK = re.search(r"(?ms)^```bash\n(.*?)^```", (ROOT / "commands/km-update.md").read_text(encoding="utf-8")).group(1)

    def run_block(self, root, cwd):
        """Claude Code 처럼 ${CLAUDE_PLUGIN_ROOT} 를 깔린 자리로 바꿔 넣고 친다(빈 글자 = 안 바꿔 주는 자리)"""
        for shell in filter(shutil.which, ("bash", "zsh")):
            r = subprocess.run([shell, "-c", self.BLOCK.replace("${CLAUDE_PLUGIN_ROOT}", root) if root else self.BLOCK], cwd=cwd, env={"PATH": os.environ["PATH"], "HOME": cwd}, capture_output=True, text=True, timeout=30)
            yield shell, r.returncode, r.stdout + r.stderr

    def test_a_marketplace_install_is_told_its_own_command(self):
        """마켓에서 깐 사람에게는 그 마켓의 업데이트 명령 두 줄만 말하고 아무것도 바꾸지 않는다. 저장소를 클론해 쓰는 사람은 전처럼 대본이 돈다. 알 수 없으면 모두 말한다"""
        top = tempfile.mkdtemp(prefix="km-update-t-")
        self.addCleanup(shutil.rmtree, top, True)
        clone = pathlib.Path(top, "받은 저장소")
        (clone / "scripts").mkdir(parents=True)
        (clone / "scripts/km-update.sh").write_text("echo 저장소를 새로 받음\n", encoding="utf-8")
        here = lambda: sorted(str(p) for p in pathlib.Path(top).rglob("*"))
        before, says = here(), lambda out: re.findall(r"(?m)^claude plugin marketplace update ([\w-]+)\nclaude plugin update km@([\w-]+)$", out)
        for root, market in (("/집/.claude/plugins/cache/knowledge-manager/km/2.0.3", "knowledge-manager"), ("/Users/km/.claude/plugins/cache/tofukyung-plugins/km/2.0.3", "tofukyung-plugins"), ("/옮긴 설정/plugins/cache/tofukyung-plugins/km/2.0.10", "tofukyung-plugins")):
            for cwd in (top, str(clone)):                          # 저장소 안에서 쳐도 마켓에서 깐 것이면 저장소를 건드리지 않는다
                for shell, code, out in self.run_block(root, cwd):
                    with self.subTest(root=root, shell=shell, cwd=cwd):
                        self.assertEqual((code, says(out), "저장소를 새로 받음" in out), (0, [(market, market)], False), out)
        for shell, code, out in self.run_block("", str(clone)):
            self.assertEqual((code, out), (0, "저장소를 새로 받음\n"), shell)
        for root in ("", "/어딘가/knowledge-manager"):
            for shell, code, out in self.run_block(root, top):
                self.assertEqual((code, says(out)), (0, [("tofukyung-plugins",) * 2, ("knowledge-manager",) * 2]), out)
        self.assertEqual(here(), before)


class FindingTheScript(unittest.TestCase):
    """플러그인 자리를 바꿔 넣어 주지 않는 곳(따로 Read 한 참조 글 · 다른 하네스)에서는 두 마켓의 사본 가운데 가장 새 버전을 찾는다."""
    BLOCK = re.compile(r"""(?m)^ *(KM_\w+)="\$\{CLAUDE_PLUGIN_ROOT\}/scripts/(\S+)".*\n(?: *\[ -f .*\n)*? *\[ -f "\$\1" \] \|\| \1="\$\(find "\$HOME/\.claude/plugins/cache" -path .*\n""")
    WHERE = {"commands/search.md": 2, "commands/search-references/tier2-cli.txt": 1, "commands/tofugraph.md": 6}

    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp(prefix="km find "))   # 이름에 빈칸
        self.addCleanup(shutil.rmtree, self.top, True)
        self.cache = os.path.join(self.top, "home", ".claude", "plugins", "cache")
        self.blocks = [(rel, m[1], m[2], m[0]) for rel in self.WHERE for m in self.BLOCK.finditer((ROOT / rel).read_text(encoding="utf-8"))]

    def put(self, *places):
        shutil.rmtree(self.cache, True)
        for place in places:
            for name in {b[2] for b in self.blocks}:
                p = pathlib.Path(self.cache, place, "scripts", name)
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("", encoding="utf-8")

    def check(self, want, root=""):
        here = os.path.join(self.top, "일")
        os.makedirs(here, exist_ok=True)
        for shell in filter(shutil.which, ("bash", "zsh")):
            for rel, var, name, block in self.blocks:
                with self.subTest(shell=shell, rel=rel, name=name, want=want, root=root):
                    if root:
                        block = block.replace("${CLAUDE_PLUGIN_ROOT}", os.path.join(self.cache, root))
                    r = subprocess.run([shell, "-c", block + 'printf %%s "$%s"' % var], cwd=here, env={"PATH": os.environ["PATH"], "HOME": os.path.join(self.top, "home"), "LANG": "en_US.UTF-8"}, capture_output=True, text=True, timeout=30)
                    self.assertEqual((r.stdout, r.stderr), (want and os.path.join(self.cache, want, "scripts", name), ""))

    def test_the_newest_copy_of_either_marketplace(self):
        self.assertEqual({rel: sum(b[0] == rel for b in self.blocks) for rel in self.WHERE}, self.WHERE)
        for places, want in ((("knowledge-manager/km/2.0.10", "knowledge-manager/km/2.0.9"), "knowledge-manager/km/2.0.10"),
                             (("tofukyung-plugins/km/2.0.10", "tofukyung-plugins/km/2.0.9"), "tofukyung-plugins/km/2.0.10"),
                             (("knowledge-manager/km/2.0.9", "tofukyung-plugins/km/2.0.10"), "tofukyung-plugins/km/2.0.10"),
                             (("knowledge-manager/km/2.0.10", "tofukyung-plugins/km/2.0.9"), "knowledge-manager/km/2.0.10"),
                             (("tofukyung-plugins/km/2.0.9", "tofukyung-plugins/other-km/9.9.9"), "tofukyung-plugins/km/2.0.9"),
                             ((), "")):
            self.put(*places)
            self.check(want)

    def test_the_one_that_is_on_wins(self):
        """Claude Code 가 자리를 바꿔 넣은 명령 글에서는 다른 마켓에 더 새 사본이 있어도 켜진 것을 쓴다"""
        for on, other in (("knowledge-manager/km/2.0.9", "tofukyung-plugins/km/2.0.10"), ("tofukyung-plugins/km/2.0.9", "knowledge-manager/km/2.0.10")):
            self.put(on, other)
            self.check(on, root=on)

    def test_no_document_looks_in_one_marketplace_only(self):
        files = [p for d in ("commands", "skills", "docs", ".agent") for p in (ROOT / d).rglob("*") if p.suffix in (".md", ".txt")] + [ROOT / "README.md", ROOT / "README.en.md"]
        self.assertGreater(len(files), 40)
        one = re.compile(r"plugins/cache/(?:knowledge-manager|tofukyung-plugins)|\*(?:knowledge-manager|tofukyung-plugins)/km")
        self.assertTrue(one.search('find "$HOME/.claude/plugins/cache/knowledge-manager" -name x') and one.search("-path '*knowledge-manager/km/*'"))
        self.assertEqual([str(p.relative_to(ROOT)) for p in files if one.search(p.read_text(encoding="utf-8"))], [])


class CommandNames(unittest.TestCase):
    """글에는 플러그인으로 깐 분의 이름(`/km:…`)을 적고, 프로젝트에만 깐 분의 이름(`km:` 을 뺀 것)은 그렇다고 밝힌 줄에만 적는다."""
    NAMES = sorted((p.stem for p in (ROOT / "commands").glob("*.md")), key=len, reverse=True)
    BARE = re.compile(r"(?<![\w:.\-/}])/(?:%s)(?![\w./-])" % "|".join(map(re.escape, NAMES)))
    SAID = re.compile(r"프로젝트에만 (?:깐|깔|설치)")
    SHOWN = ("commands/knowledge-manager-setup.md", "commands/km-update.md", "commands/tofugraph.md", "commands/search.md", "commands/knowledge-manager.md", "agents/knowledge-manager.md")

    def bare(self, text):
        return [(i, x.strip()[:90]) for i, x in enumerate(text.splitlines(), 1) if self.BARE.search(x) and not self.SAID.search(x)]

    def test_detector_pair(self):
        for bad in ("    /knowledge-manager https://example.com/article", "`/knowledge-manager-setup` 먼저 실행", "최신 버전을 받으려면: /km-update", "«이 볼트에서 `/tofugraph build` 를 실행하면»"):
            self.assertEqual(len(self.bare(bad)), 1, bad)
        for good in ("    /km:knowledge-manager https://example.com/article", "`commands/knowledge-manager.md` 참조", "https://github.com/treylom/knowledge-manager", '"${KM}/api/search?q="', "/km:tofugraph build(프로젝트에만 깔았으면 /tofugraph build)"):
            self.assertEqual(self.bare(good), [], good)

    def test_a_plugin_user_can_type_what_the_documents_show(self):
        files = sorted([*(ROOT / "commands").rglob("*.md"), *(ROOT / "commands").rglob("*.txt"), *(ROOT / "agents").glob("*.md"), *(ROOT / "skills").rglob("*.md"), *(ROOT / ".agent/skills").glob("*/SKILL.md")])
        self.assertGreater(len(files), 40)
        self.assertEqual({str(p.relative_to(ROOT)): self.bare(p.read_text(encoding="utf-8")) for p in files if self.bare(p.read_text(encoding="utf-8"))}, {})

    def test_a_project_user_is_told_to_drop_the_prefix(self):
        for rel in self.SHOWN:
            said = [x for x in (ROOT / rel).read_text(encoding="utf-8").splitlines() if self.SAID.search(x)]
            self.assertTrue([x for x in said if "`km:` 을 " in x or self.BARE.search(x)], rel)


if __name__ == "__main__":
    unittest.main()
