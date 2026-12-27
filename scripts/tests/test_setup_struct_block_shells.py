#!/usr/bin/env python3
"""/km:setup 구조 문서 블록의 셸 부분이 zsh·bash 둘 다에서 같은 결과를 내는지(맥 Claude Code 기본 셸 = zsh).
2.0.2 는 처음 셋업(초안 없음)에서 zsh 가 `for … in "$SH_DIR"/*.md.new` 의 글로브를 «no matches found» 로 멈춰
치환 확인과 ✅ 줄이 돌지 않았다(rc 1). 블록 글은 commands/knowledge-manager-setup.md 에서 그대로 떼어 돌린다.
덧: commands/ 의 셸 블록에 «"$변수"/*.확장자» 글로브가 다시 들어오지 않게 막는다(파이썬 glob.glob 은 제외).
앞 글을 남기기: 프로필(다시 셋업)은 사본 · 구조 문서와 상담 설계는 그 파일을 .km-kept 로(km_swap) — 못 바꾸면 있던 파일을 그대로 둔다(km-config.json 은 test_km_config.py).
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SETUP = ROOT / "commands" / "knowledge-manager-setup.md"
SHELLS = [s for s in ("bash", "zsh") if shutil.which(s)]


KEYS = ("VAULT_NAME", "NORTH_STAR", "TREE", "PREFIX_TABLE", "OWNER_ROWS", "MOC_TABLE")


def block():
    return piece(SETUP, "python3 - <<'PY'")


def values(sh_dir, day, **env):
    return dict(os.environ, SH_DIR=str(sh_dir), VAULT_PATH=str(pathlib.Path(sh_dir).parent), PLUGIN_ROOT=str(ROOT), TPL=str(ROOT / "templates" / "start-here"), DATE=day, **{k: k for k in KEYS}, **env)


def run(shell, sh_dir, day="2026-01-01", code="", **env):
    return subprocess.run([shell, "-c", block() + code], capture_output=True, text=True, env=values(sh_dir, day, **env), timeout=60)


def answer(word, out, sh_dir):
    """«예» · «아니오»를 받은 뒤 칠 줄 — 방금 찍힌 글로 자리를 채운다."""
    yes, no = (re.search(r"\*\*「%s」\*\* 라고 답하면: (.*)" % w, SETUP.read_text(encoding="utf-8")).group(1) for w in ("예", "아니오"))
    line = re.search("`(.*)`", yes)[1]
    line = line if word == "예" else re.sub("--yes.*", re.search("끝을 `--yes` 부터 `(.*?)`", no)[1], line)
    q = lambda x: str(x).replace("\\", "\\\\").replace("$", "\\$").replace("`", "\\`").replace('"', '\\"')
    line = line.replace("<PLUGIN_ROOT>", q(ROOT)).replace("<VAULT_PATH>/000-START-HERE", q(sh_dir)).replace("<VAULT_PATH>", q(pathlib.Path(sh_dir).parent)).replace("<초안 번호>", re.search("(?m)^초안 번호: (.*)$", out)[1])
    return line.replace("<지문>", re.findall("(?m)^지문: (.*)$", out)[-1]) if "<지문>" in line else line


def drafts(d):
    return sorted(f.name for f in pathlib.Path(d).iterdir() if f.name.endswith(".new"))


class SetupBlockShells(unittest.TestCase):
    def setUp(self):
        self.top = pathlib.Path(tempfile.mkdtemp(prefix="km-sh-"))
        self.d = self.top / "내 볼트 \"둘\" $HOME `x`" / "000-START-HERE"
        self.d.mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.top, ignore_errors=True)

    def doc(self, name="MOC-Map.md"):
        return (self.d / name).read_text(encoding="utf-8")

    def test_shells_available(self):
        self.assertIn("bash", SHELLS)

    def test_first_setup_then_a_changed_file_asks(self):
        for sh in SHELLS:
            shutil.rmtree(self.d.parent)
            self.d.mkdir(parents=True)
            r = run(sh, self.d)
            self.assertEqual((r.returncode, r.stderr), (0, ""), sh)
            self.assertIn("✅ 구조 문서 3종을 만들었어요", r.stdout, sh)
            self.assertNotIn("❓", r.stdout, sh)
            first = self.doc()
            r = run(sh, self.d)      # 달라진 것이 없으면 초안도 안 만든다
            self.assertEqual((r.returncode, r.stdout.count("그대로 둠(내용 같음)"), drafts(self.d)), (0, 3, []), sh)
            r = run(sh, self.d, "2026-02-02")
            self.assertEqual((r.returncode, r.stderr), (0, ""), sh)
            self.assertIn("MOC-Map.md 달라진 곳", r.stdout, sh)
            self.assertIn("❓ 위 파일을 새 내용으로 갱신할까요?", r.stdout, sh)
            self.assertEqual((self.doc(), len(drafts(self.d))), (first, 3), sh)   # 묻기 전에는 안 바꿈
            r = run(sh, self.d, "2026-03-03", KM_STRUCT_OVERWRITE="1")      # 사람 없이 돌림 — 앞에서 묻고 만 초안은 그대로 둔다
            self.assertEqual((r.returncode, "갱신했어요" in r.stdout, "2026-03-03" in self.doc(), len(drafts(self.d))), (0, True, True, 3), r.stdout + r.stderr)
            self.assertIn(first, [f.read_text(encoding="utf-8") for f in (self.d.parent / ".km-kept").rglob("*.kept")])

    def test_leftover_placeholder_stops(self):
        (self.d / "START-HERE.md").write_text("# {{VAULT_NAME}}\n", encoding="utf-8")
        for sh in SHELLS:
            r = run(sh, self.d)
            self.assertEqual(r.returncode, 1, sh)
            self.assertIn("❌ 치환 누락 1건", r.stdout, sh)
            self.assertNotIn("✅", r.stdout, sh)

    def test_two_windows_with_different_drafts(self):
        """«예»는 그 창이 방금 보여 준 초안에만 닿는다. 다른 창의 초안 · 전부터 있던 .new 파일은 그대로다."""
        for sh in SHELLS:
            for word in ("예", "아니오"):
                shutil.rmtree(self.d.parent)
                self.d.mkdir(parents=True)
                run(sh, self.d)
                first = self.doc()
                (self.d / "내 초안.md.new").write_text("내가 만든 파일", encoding="utf-8")
                a, b = run(sh, self.d, "2026-02-02").stdout, run(sh, self.d, "2026-03-03").stdout
                inode = (self.d / "MOC-Map.md").stat().st_ino
                r = subprocess.run([sh, "-c", answer(word, a, self.d)], capture_output=True, text=True, timeout=60)
                with self.subTest(sh=sh, word=word):
                    self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
                    self.assertEqual(("2026-02-02" in self.doc(), "2026-03-03" in self.doc(), self.doc() == first), (word == "예", False, word != "예"), r.stdout)
                    left = drafts(self.d)
                    run_b = re.search("(?m)^초안 번호: (.*)$", b)[1]
                    self.assertEqual((len(left), [x for x in left if x != "내 초안.md.new" and run_b not in x]), (4, []), left)
                    if word == "예":      # 앞 문서는 같은 파일로 남고 자리를 말한다
                        self.assertIn(inode, [os.stat(x).st_ino for x in re.findall("(?m)^사본: (.*)$", r.stdout)])

    def test_a_draft_or_a_document_that_cannot_be_used(self):
        """초안을 못 쓰거나 문서를 읽을 수 없으면 멈추고, 있던 문서는 그대로다. 묻는 사이에 못 읽게 된 문서가 있으면 하나도 안 바꾸고, 그것을 알린 뒤 다시 «예»면 나머지만 바꾼다."""
        if not os.geteuid():
            self.skipTest("root")
        for sh in SHELLS:
            run(sh, self.d)
            before = {f.name: f.read_bytes() for f in self.d.iterdir()}
            self.d.chmod(0o555)
            r = run(sh, self.d, "2026-02-02")
            self.d.chmod(0o755)
            self.assertEqual((r.returncode, "멈췄어요" in r.stdout, {f.name: f.read_bytes() for f in self.d.iterdir()}), (1, True, before), r.stdout)
            out = run(sh, self.d, "2026-02-02").stdout
            (self.d / "MOC-Map.md").chmod(0)
            r = subprocess.run([sh, "-c", answer("예", out, self.d)], capture_output=True, text=True, timeout=60)
            self.assertEqual((r.returncode, "읽지 못함: " in r.stdout, self.doc("START-HERE.md").encode()), (1, True, before["START-HERE.md"]), r.stdout)
            r = subprocess.run([sh, "-c", answer("예", re.search("(?m)^초안 번호: .*$", out)[0] + "\n" + r.stdout, self.d)], capture_output=True, text=True, timeout=60)
            (self.d / "MOC-Map.md").chmod(0o644)
            self.assertEqual((r.returncode, self.doc().encode(), "그대로 둠: %s" % (self.d / "MOC-Map.md") in r.stdout), (1, before["MOC-Map.md"], True), r.stdout)
            self.assertIn("2026-02-02", self.doc("START-HERE.md"))
            shutil.rmtree(self.d.parent)
            self.d.mkdir(parents=True)

    def test_yes_is_for_what_was_shown(self):
        """«예»는 화면에 보여 준 그 글에 대한 답이다: 묻는 사이에 문서나 초안이 달라졌으면 하나도 안 바꾸고, 지금 다른 곳과 새 지문을 보여 준다. 그 지문으로 다시 «예»면 바꾼다."""
        for sh in SHELLS:
            for what in ("문서", "초안", "문서를 지움"):
                shutil.rmtree(self.d.parent)
                self.d.mkdir(parents=True)
                run(sh, self.d)
                out = run(sh, self.d, "2026-02-02").stdout
                at = next(self.d.glob("MOC-Map.md.*.new")) if what == "초안" else self.d / "MOC-Map.md"
                if what == "문서를 지움":
                    at.unlink()
                else:
                    at.write_text(at.read_text(encoding="utf-8") + "묻는 사이에 적은 줄\n", encoding="utf-8")
                before = {f.name: f.read_bytes() for f in self.d.iterdir()}
                r = subprocess.run([sh, "-c", answer("예", out, self.d)], capture_output=True, text=True, timeout=60)
                with self.subTest(sh=sh, what=what):
                    self.assertEqual((r.returncode, {f.name: f.read_bytes() for f in self.d.iterdir()}), (1, before), r.stdout)
                    self.assertIn("아무것도 바꾸지 않았습니다", r.stdout)
                    self.assertIn("MOC-Map.md 달라진 곳", r.stdout)
                    if what != "문서를 지움":
                        self.assertIn("묻는 사이에 적은 줄", r.stdout)
                    again = re.search("(?m)^초안 번호: .*$", out)[0] + "\n" + r.stdout
                    r = subprocess.run([sh, "-c", answer("예", again, self.d)], capture_output=True, text=True, timeout=60)
                    self.assertEqual((r.returncode, r.stderr, drafts(self.d), "2026-02-02" in self.doc()), (0, "", [], True), r.stdout)
                    self.assertEqual("묻는 사이에 적은 줄" in self.doc(), what == "초안")
                    if what == "문서":
                        self.assertTrue(any("묻는 사이에 적은 줄" in f.read_text(encoding="utf-8") for f in (self.d.parent / ".km-kept").rglob("*.kept")))

    def test_no_shell_glob_over_a_variable_in_commands(self):
        bad = []
        for p in sorted((ROOT / "commands").rglob("*")):
            if p.suffix not in (".md", ".txt"):
                continue
            for i, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if re.search(r'"\$\{?[A-Za-z_]+\}?"/\*\.[A-Za-z.]+', ln) and "glob.glob" not in ln:
                    bad.append("%s:%d" % (p.relative_to(ROOT), i))
        self.assertEqual(bad, [])


def piece(path, word):
    """그 낱말이 든 셸 블록 하나"""
    got = [b for b in re.findall(r"```bash\n(.*?)```", path.read_text(encoding="utf-8"), re.S) if word in b]
    assert len(got) == 1, (path, word, len(got))
    return got[0]


class KeepACopyFirst(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp(prefix="km-copy-"))
        self.v = self.d / "내 볼트 \"둘\" $HOME `x` 's"
        self.p = self.v / "_meta" / "USER-PROFILE.md"
        self.p.parent.mkdir(parents=True)

    def tearDown(self):
        for f in [self.d, *self.d.rglob("*")]:
            if f.is_dir() and not f.is_symlink():
                f.chmod(0o755)
        shutil.rmtree(self.d, ignore_errors=True)

    def sh(self, shell, code, cwd=None, **env):
        r = subprocess.run([shell, "-c", code], capture_output=True, text=True, cwd=cwd or self.d, env=dict(os.environ, **env), timeout=60)
        self.assertEqual(r.returncode, 0, (shell, r.stderr))
        return r.stdout

    def profile(self, shell, **env):
        out = self.sh(shell, piece(SETUP, "PROFILE_BACKUP="), **dict({"VAULT_PATH": str(self.v)}, **env))
        self.assertEqual(len(out.splitlines()), 1, out)
        return out.strip().split("=", 1)[1]

    def test_profile(self):
        for shell in SHELLS:
            for f in self.p.parent.iterdir():
                f.unlink()
            self.assertEqual((self.profile(shell), list(self.p.parent.iterdir())), ("none", []), shell)
            kept = {}
            for text in ("내가 고친 글\n", "또 고친 글\n"):  # 곧바로 두 번 해도 먼저 둔 사본을 덮지 않는다
                self.p.write_text(text, encoding="utf-8")
                self.p.chmod(0o600)
                where = pathlib.Path(self.profile(shell))
                self.assertRegex(where.name, r"^USER-PROFILE\.md\.backup\.\d{8}-\d{6}(-\d+)?$")
                self.assertEqual((where.parent, where.stat().st_mode & 0o777), (self.p.parent, 0o600))
                self.assertEqual(self.p.read_text(encoding="utf-8"), text)
                kept[where] = text
            self.assertEqual({w: w.read_text(encoding="utf-8") for w in kept}, kept)
            self.assertEqual(len(kept), 2, shell)
            self.assertEqual([f.name for f in self.v.rglob("*.md")], ["USER-PROFILE.md"])  # 노트 수와 검색에 안 잡힌다
            other = self.d / "home" / ".claude" / "USER-PROFILE.md"  # 통합 설치의 자리
            other.parent.mkdir(parents=True, exist_ok=True)
            other.write_text("x\n", encoding="utf-8")
            self.assertEqual(pathlib.Path(self.profile(shell, KM_PROFILE=str(other))).parent, other.parent)

    def test_profile_of_a_folder_written_with_a_tilde(self):
        self.p.write_text("내가 고친 글\n", encoding="utf-8")
        for shell in SHELLS:
            where = pathlib.Path(self.profile(shell, VAULT_PATH="~/" + self.v.name, HOME=str(self.d)))  # 따옴표 안의 ~ 는 셸이 풀지 않는다 — 안 풀면 «프로필 없음»이 되고 덮어쓴다
            self.assertEqual((where.parent, where.read_text(encoding="utf-8")), (self.p.parent, "내가 고친 글\n"), shell)
            for gone in (str(self.d / "없는 폴더"), "~/없는 폴더", "~someone/" + self.v.name):  # 폴더가 없으면 «없음»이 아니라 «못 함»이다
                self.assertTrue(self.profile(shell, VAULT_PATH=gone, HOME=str(self.d)).startswith("failed — 노트 폴더가 없음: "), (shell, gone))
            self.assertEqual(self.profile(shell, VAULT_PATH="~", HOME=str(self.d)), "none", shell)

    def test_structure_documents_of_a_folder_written_with_a_tilde(self):
        first = piece(SETUP, 'TREE="$(')
        for shell in SHELLS:
            out = self.sh(shell, first + "\nprintf 'AT=%s\\n' \"$SH_DIR\"\n", VAULT_PATH="~/" + self.v.name, HOME=str(self.d), PLUGIN_ROOT=str(ROOT), KM_BODY_FTS_CACHE_DIR=str(self.d / "cache"))
            self.assertIn("AT=%s\n" % (self.v / "000-START-HERE"), out, shell)
            self.assertFalse((self.d / "~").exists(), shell)  # «~» 라는 이름의 폴더를 만들지 않는다

    def test_profile_that_cannot_be_copied(self):
        for shell in SHELLS:
            r = subprocess.run([shell, "-c", piece(SETUP, "PROFILE_BACKUP=")], capture_output=True, text=True, errors="replace", env={"PATH": os.environ["PATH"], "PROFILE": "default"}, timeout=60)
            self.assertEqual((r.returncode != 0, r.stdout), (True, ""), shell)  # 노트 폴더를 안 적었으면 «없음»이라고 하지 않고 멈춘다
            self.p.symlink_to(self.d / "없음.md")
            self.assertEqual((self.profile(shell), sorted(f.name for f in self.p.parent.iterdir())), ("failed", ["USER-PROFILE.md"]), shell)
            self.p.unlink()
            if os.geteuid():
                self.p.write_text("내 글\n", encoding="utf-8")
                self.p.parent.chmod(0o555)  # 사본을 쓸 수 없는 폴더
                self.assertEqual(self.profile(shell), "failed", shell)
                self.p.parent.chmod(0o755)
                self.assertEqual({f.name: f.read_text(encoding="utf-8") for f in self.p.parent.iterdir()}, {"USER-PROFILE.md": "내 글\n"})
                self.p.unlink()

    def test_what_the_setup_says(self):
        text = SETUP.read_text(encoding="utf-8")
        self.assertLess(text.index("PROFILE_BACKUP=none"), text.index("새 프로필을 쓰고, 완료 화면에 그 자리를 적는다"))
        self.assertIn("**프로필을 쓰지 않고** 있던 것을 그대로 두며", text)
        self.assertIn("PROFILE_BACKUP", text[text.index("축하해요! 설정이 완료됐어요!"):text.index("## 에러 처리")])

    def test_the_design_document(self):
        """상담 설계: 처음이면 만들고, 있으면 앞 설계를 같은 파일로 남긴다. 다 쓰지 못했거나 놓지 못하면 앞 설계는 제자리 · 끝 코드는 0 이 아니다."""
        code = piece(ROOT / "commands" / "interview.md", "DESIGN=").replace("${CLAUDE_PLUGIN_ROOT}", str(ROOT))
        at = self.v / "_meta" / "KM-DESIGN.md"
        mark = lambda: subprocess.run([sys.executable, "-I", "-B", str(ROOT / "scripts/km_swap.py"), "state", "--of", str(at)], capture_output=True, encoding="utf-8").stdout.split()[-1]
        go = lambda shell, text=code, was=None: subprocess.run([shell, "-c", text.replace("<설계 지문>", was or mark())], capture_output=True, text=True, cwd=self.d, env=dict(os.environ, VAULT_PATH=str(self.v)), timeout=60)
        for shell in SHELLS:
            r = go(shell)
            self.assertEqual((r.returncode, r.stderr, "## G 3문서 개정안" in at.read_text(encoding="utf-8")), (0, "", True), shell)
            at.write_text("내가 고친 설계\n", encoding="utf-8")
            inode, held = at.stat().st_ino, open(at, "a", encoding="utf-8")
            r = go(shell)
            self.assertEqual((r.returncode, r.stderr), (0, ""), shell)
            held.write("연 채로 있다가 나중에 저장함\n")
            held.close()
            [kept] = re.findall("(?m)^사본: (.*)$", r.stdout)
            self.assertEqual((os.stat(kept).st_ino, pathlib.Path(kept).read_text(encoding="utf-8")), (inode, "내가 고친 설계\n연 채로 있다가 나중에 저장함\n"), shell)
            before = at.read_bytes()
            for was in ("없음", "0" * 16):      # 상담하는 동안 달라졌으면 그대로 둔다
                r = go(shell, was=was)
                self.assertEqual((r.returncode != 0, at.read_bytes(), "찍어 둔 때와 달라졌습니다" in r.stdout), (True, before, True), r.stdout)
            for why, broken in (("쓰다 멈춤", code.replace('cat > "$NEW"', '(cat | head -c 40; exit 1) > "$NEW"')), ("끝 절이 없음", code.replace("\n${SECG}\n", "\n")),
                                ("놓지 못함", code.replace('KM_SWAP="%s' % ROOT, 'KM_SWAP="/없는 자리').replace('".claude/', '"/없는 자리/').replace('"$HOME"/.claude', "/없는-자리"))):
                self.assertNotEqual(broken, code, why)
                r = go(shell, broken)
                self.assertEqual((r.returncode != 0, at.read_bytes(), [f.name for f in at.parent.iterdir()], "앞 설계는 그대로" in r.stdout), (True, before, ["KM-DESIGN.md"], True), (shell, why, r.stdout))
            was = mark()
            at.unlink()
            self.assertEqual((go(shell, was=was).returncode != 0, at.exists()), (True, False), shell)      # 지운 설계를 다시 만들지 않는다


if __name__ == "__main__":
    unittest.main()
