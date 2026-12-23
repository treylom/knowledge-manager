#!/usr/bin/env python3
"""/km:setup 구조 문서 블록의 셸 부분이 zsh·bash 둘 다에서 같은 결과를 내는지(맥 Claude Code 기본 셸 = zsh).
2.0.2 는 처음 셋업(.md.new 없음)에서 zsh 가 `for … in "$SH_DIR"/*.md.new` 의 글로브를 «no matches found» 로 멈춰
치환 확인과 ✅ 줄이 돌지 않았다(rc 1). 블록 글은 commands/knowledge-manager-setup.md 에서 그대로 떼어 돌린다.
덧: commands/ 의 셸 블록에 «"$변수"/*.확장자» 글로브가 다시 들어오지 않게 막는다(파이썬 glob.glob 은 제외).
덮기 전에 두는 사본: 프로필(다시 셋업) · 구조 문서의 «예» 줄 — 사본을 못 만들면 있던 파일을 그대로 둔다(km-config.json 의 사본은 test_km_config.py).
"""
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SETUP = ROOT / "commands" / "knowledge-manager-setup.md"
SHELLS = [s for s in ("bash", "zsh") if shutil.which(s)]


def block():
    text = SETUP.read_text(encoding="utf-8")
    a = text.index("# 이미 있고 내용이 다른 파일")
    b = text.index("/km:interview 로 상담할 수 있어요", a)
    return text[a:text.index("\n", b) + 1]


def run(shell, sh_dir, env=None):
    e = dict(os.environ, SH_DIR=sh_dir, **(env or {}))
    return subprocess.run([shell, "-c", block()], capture_output=True, text=True, env=e, timeout=60)


class SetupBlockShells(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="km-sh-")
        for n in ("START-HERE.md", "VAULT-STRUCTURE.md", "MOC-Map.md"):
            pathlib.Path(self.d, n).write_text("# %s\n본문\n" % n, encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_shells_available(self):
        self.assertIn("bash", SHELLS)

    def test_first_setup_no_new_files(self):
        for sh in SHELLS:
            r = run(sh, self.d)
            self.assertEqual(r.returncode, 0, (sh, r.stderr))
            self.assertNotIn("no matches found", r.stderr, sh)
            self.assertIn("✅ 구조 문서 3종을 만들었어요", r.stdout, sh)
            self.assertNotIn("❓", r.stdout, sh)

    def test_changed_file_asks(self):
        pathlib.Path(self.d, "MOC-Map.md.new").write_text("# MOC-Map.md\n새 본문\n", encoding="utf-8")
        for sh in SHELLS:
            r = run(sh, self.d)
            self.assertEqual(r.returncode, 0, (sh, r.stderr))
            self.assertIn("MOC-Map.md 달라진 곳", r.stdout, sh)
            self.assertIn("❓ 위 파일을 새 내용으로 갱신할까요?", r.stdout, sh)
            self.assertTrue(pathlib.Path(self.d, "MOC-Map.md.new").exists(), sh)   # 묻기 전에는 안 바꿈

    def test_leftover_placeholder_stops(self):
        pathlib.Path(self.d, "START-HERE.md").write_text("# {{VAULT_NAME}}\n", encoding="utf-8")
        for sh in SHELLS:
            r = run(sh, self.d)
            self.assertEqual(r.returncode, 1, sh)
            self.assertIn("❌ 치환 누락 1건", r.stdout, sh)
            self.assertNotIn("✅", r.stdout, sh)

    def test_path_with_spaces(self):
        d = os.path.join(self.d, "내 볼트 이름")
        os.makedirs(d)
        for n in ("START-HERE.md", "MOC-Map.md"):
            pathlib.Path(d, n).write_text("x\n", encoding="utf-8")
        pathlib.Path(d, "MOC-Map.md.new").write_text("y\n", encoding="utf-8")
        for sh in SHELLS:
            r = run(sh, d, {"KM_STRUCT_OVERWRITE": "1"})
            self.assertEqual(r.returncode, 0, (sh, r.stderr))
            self.assertIn("갱신했어요", r.stdout, sh)
            self.assertEqual(pathlib.Path(d, "MOC-Map.md").read_text(encoding="utf-8"), "y\n")
            pathlib.Path(d, "MOC-Map.md.new").write_text("y\n", encoding="utf-8")   # 다음 셸도 같은 조건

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

    def test_structure_documents_after_yes(self):
        yes = re.search(r"\*\*「예」\*\* 라고 답하면: `(find .*?done)`", SETUP.read_text(encoding="utf-8")).group(1)
        for shell in SHELLS:
            for n in ("MOC-Map.md", "START-HERE.md"):
                (self.v / n).write_text("내가 고친 %s\n" % n, encoding="utf-8")
                (self.v / (n + ".new")).write_text("새 %s\n" % n, encoding="utf-8")
            if os.geteuid():
                (self.v / "START-HERE.md").chmod(0)  # 사본을 만들 수 없는 문서
            out = self.sh(shell, yes, SH_DIR=str(self.v))
            (self.v / "START-HERE.md").chmod(0o644)
            copies = [pathlib.Path(l.split(": ", 1)[1]) for l in out.splitlines() if l.startswith("사본: ")]
            self.assertIn("내가 고친 MOC-Map.md\n", [c.read_text(encoding="utf-8") for c in copies], shell)
            self.assertEqual((self.v / "MOC-Map.md").read_text(encoding="utf-8"), "새 MOC-Map.md\n", shell)
            if os.geteuid():
                self.assertEqual((len(copies), (self.v / "START-HERE.md").read_text(encoding="utf-8")), (1, "내가 고친 START-HERE.md\n"), shell)
                self.assertIn("그대로 둠: %s\n" % (self.v / "START-HERE.md"), out)
            for f in self.v.iterdir():
                if f.is_file():
                    f.unlink()


if __name__ == "__main__":
    unittest.main()
