#!/usr/bin/env python3
"""/km:reform 의 되돌리기 — 이 정리가 바꿨다고 기록에 있는 노트만, 정리가 남긴 그대로일 때만 되돌린다.

- commands/reform.md 의 «⑥ 롤백» 두 블록을 적힌 그대로 친다: 정리 뒤에 쓴 글 · 정리 도중 다른 창의 고침 · git 이 관리하는 .obsidian 파일 · 되돌리는 사이에 저장한 글이 하나도 안 사라진다
- 정리가 바꾸는 순간마다, 그리고 되돌리는 순간마다 끊어 보고 저장해 본다: 잃는 글이 없고, 같은 줄을 다시 치면 이어진다
- 경로로 적은 링크 · 커밋하지 않고 이어 돌린 정리 · 기록과 남긴 파일이 노트로 안 보이는 것
임시 폴더의 지어낸 볼트(git) · 네트워크 0 · 모델 0.
"""
import contextlib
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = str(ROOT / "scripts")
sys.path.insert(0, SCRIPTS)
sys.dont_write_bytecode = True
import km_swap as sw  # noqa: E402
try:
    import km_reform_run as run  # noqa: E402
except ImportError:      # 이 대본이 없던 판에서 아래의 «블록을 치는» 시험만 돌려 볼 때
    run = None
TEXT = (ROOT / "commands" / "reform.md").read_text(encoding="utf-8")
TS = "20270101-000000"
HAS_SWAP = sys.platform == "darwin" or sys.platform.startswith("linux")


def block(head, nth=0):
    part = re.split(r"(?m)^#{2,3} ", TEXT[re.search(r"(?m)^#+ " + re.escape(head), TEXT).end():])[0]
    return re.findall(r"^```bash\n(.*?)^```", part, re.S | re.M)[nth]


LOOK, BACK = block("⑥ 롤백"), block("⑥ 롤백", 1)
SNAP = next(b for b in re.findall(r"^```bash\n(.*?)^```", TEXT, re.S | re.M) if "km_git tag" in b)
COUNT = next(b for b in re.findall(r"^```bash\n(.*?)^```", TEXT, re.S | re.M) if '" count ' in b)


class Base(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp(prefix="km run ")).resolve()
        self.addCleanup(shutil.rmtree, self.d, True)
        who = {k % w: v for w in ("AUTHOR", "COMMITTER") for k, v in (("GIT_%s_NAME", "t"), ("GIT_%s_EMAIL", "t@example.invalid"))}
        self.env = dict(who, PATH=os.environ["PATH"], HOME=str(self.d), LANG="en_US.UTF-8", GIT_CONFIG_NOSYSTEM="1", TMPDIR=tempfile.gettempdir())
        on = mock.patch.dict(os.environ, self.env)
        on.start()
        self.addCleanup(on.stop)
        self.repo, self.shell = self.d / "볼트", "bash"
        self.v = self.repo

    def git(self, *a, ok=True):
        r = subprocess.run(["git", "-C", str(self.v), "-c", "core.quotepath=off", *a], capture_output=True, text=True)
        self.assertTrue(r.returncode == 0 or not ok, r.stderr)
        return r.stdout

    def put(self, rel, text):
        p = self.v / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text if isinstance(text, bytes) else text.encode())

    def files(self, kept=False):
        """볼트의 글 → {자리: 글}. kept = .km-kept 에 남긴 것도"""
        return {str(p.relative_to(self.v)): p.read_bytes().decode() for p in sorted(self.v.rglob("*"))
                if p.is_file() and ".git" not in p.relative_to(self.v).parts and (p.suffix == ".kept" if sw.KEEP in p.parts else True) and (kept or sw.KEEP not in p.parts)}

    def start(self, notes, sub=""):
        shutil.rmtree(self.repo, True)
        self.v = self.repo / sub if sub else self.repo
        self.v.mkdir(parents=True)
        for rel, text in notes.items():
            self.put(rel, text)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.git("add", "-A", ":/")
        self.git("commit", "-q", "-m", "처음")
        self.git("tag", "km-reform-pre-" + TS)
        if run:
            self.assertEqual(self.do("begin")[0], 0)

    def edit(self, rel, new):
        raw = (self.v / rel).read_bytes()
        a = (str(self.v / rel), raw, new.encode(), str(self.v))
        self.assertEqual(sw.edit(*a, TS) if run else sw.edit(*a), "")

    def move(self, a, b):
        x = (str(self.v), str(self.v / a), str(self.v / b))
        self.assertEqual(sw.move(*x, TS) if run else sw.move(*x), (0, "저장함"))

    def make(self, rel, text):
        a = (str(self.v / rel), text.encode())
        if not run:
            (self.v / rel).parent.mkdir(parents=True, exist_ok=True)
        self.assertTrue(sw.make(*a, str(self.v), TS) if run else sw.place(*a))

    def held(self):
        """스테이지와 HEAD 를 글자까지"""
        return self.git("ls-files", "-s", "-z"), self.git("rev-parse", "HEAD")

    def commit(self, say="묶음"):
        self.git("add", "-A", ":/")
        self.git("commit", "-q", "-m", say)

    def do(self, *a):
        return self.quiet([a[0], "--vault", str(self.v), "--ts", TS, *a[1:]])

    def quiet(self, argv):
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with contextlib.redirect_stdout(out):
            rc = run.main(argv)
        out.flush()
        return rc, out.buffer.getvalue().decode()

    def sh(self, code, **extra):
        r = subprocess.run([self.shell, "-c", code.replace("${CLAUDE_PLUGIN_ROOT}", str(ROOT))], env=dict(self.env, VAULT_PATH=str(self.v), TS=TS, **extra), cwd=str(self.d), capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def back(self, **extra):
        """보여 주고, 찍힌 지문으로 되돌린다 → (보여 준 글, 끝 코드, 되돌리며 한 말)"""
        code, shown = self.sh(LOOK)
        self.assertEqual(code, 0, shown)
        mark = re.search("(?m)^지문: (.*)$", shown)
        return (shown, *self.sh(BACK, MARK=mark[1] if mark else "없음", **extra))

    def undone(self):
        code, shown = self.do("show")
        self.assertEqual(code, 0, shown)
        mark = re.search("(?m)^지문: (.*)$", shown)
        return (shown, *(self.do("undo", "--yes", mark[1]) if mark else (0, "")))


class Blocks(Base):
    """명령 글의 블록 그대로 — 이 고침 앞의 판에서도 돌려 볼 수 있다"""

    def test_what_the_user_wrote_stays(self):
        """정리한 뒤 고친 글 · 새 노트 · 옛 자리에 새로 만든 노트 · 정리 도중 다른 창의 고침 · git 이 관리하는 .obsidian 의 CSS — 커밋했든 안 했든 되돌린 뒤에도 볼트에 있다. 정리가 바꾼 나머지는 돌아온다."""
        first = {"가/%s.md" % n: "처음 %s" % n for n in ("옮김", "옮기고 고침", "옛 자리", "고침", "고치고 고침", "도중", "그대로")}
        for sub in ("", "내 볼트"):
            for saved in (False, True):
                self.shell = "zsh" if saved and shutil.which("zsh") else "bash"
                with self.subTest(sub=sub, saved=saved):
                    self.start({**first, ".obsidian/snippets/내 것.css": "a{}"}, sub)
                    for n in ("옮김", "옮기고 고침", "옛 자리"):
                        self.move("가/%s.md" % n, "나/%s.md" % n)
                    self.edit("가/고침.md", "정리가 고침")
                    self.edit("가/고치고 고침.md", "정리가 고침")
                    self.make("나/목차.md", "정리가 만든 목차")
                    self.put("가/도중.md", "정리하는 동안 다른 창에서 고친 글")
                    self.commit()
                    mine = {"나/옮기고 고침.md": "정리 뒤에 고친 글 1", "가/고치고 고침.md": "정리 뒤에 고친 글 2", "나/새 노트.md": "정리 뒤에 쓴 글", "가/옛 자리.md": "빈 옛 자리에 쓴 글", ".obsidian/snippets/내 것.css": "b{정리 뒤에 고침}"}
                    for rel, text in mine.items():
                        self.put(rel, text)
                    if saved:
                        self.commit("vault backup")
                    shown, code, said = self.back()
                    got = self.files()
                    mine["가/도중.md"] = "정리하는 동안 다른 창에서 고친 글"
                    self.assertEqual({k: v for k, v in got.items() if k in mine}, mine, shown + said)
                    self.assertEqual(code, 0, said)
                    self.assertEqual({k: v for k, v in got.items() if k not in mine}, {"가/옮김.md": "처음 옮김", "가/고침.md": "처음 고침", "가/그대로.md": "처음 그대로", "나/옛 자리.md": "처음 옛 자리"}, said)
                    for name, why in (("나/옮기고 고침.md", "정리한 뒤에 고친 글"), ("가/고치고 고침.md", "정리한 뒤에 고친 글"), ("나/옛 자리.md", "옛 자리에 다른 노트가 있음")):
                        self.assertIn("  %s — %s\n" % (name, why), shown)
                    strange = shown.split("정리의 기록에 없어 손대지 않는 변경 ")[1]
                    self.assertTrue({"  가/도중.md", "  .obsidian/snippets/내 것.css"} <= set(strange.split("\n")), strange)

    def test_saved_while_rolling_back(self):
        """되돌리는 블록이 git 을 부를 때마다 그 바로 앞에 노트를 저장한다 — 어느 때 저장해도 그 글이 볼트에 남는다."""
        real, tool = shutil.which("git"), self.d / "bin"
        tool.mkdir()
        (tool / "git").write_text("#!/bin/bash\nN=$(( $(cat '%s/n') + 1 )); echo $N > '%s/n'\n[ $N != \"$AT\" ] || printf '내가 저장' > \"$SAVE\"\nexec '%s' \"$@\"\n" % (self.d, self.d, real))
        (tool / "git").chmod(0o755)
        for name in ("가/고침.md", "가/옮김.md"):      # 정리가 고친 노트 · 옮기고 빈 옛 자리
            at, last = 0, 1      # 0 = 저장하지 않고 몇 번 부르는지 센다
            while at <= last:
                self.start({"가/고침.md": "처음 1", "가/옮김.md": "처음 2"})
                self.edit("가/고침.md", "정리가 고침")
                self.move("가/옮김.md", "나/옮김.md")
                self.commit()
                (self.d / "n").write_text("-99")
                code, shown = self.sh(LOOK)
                (self.d / "n").write_text("0")
                code, said = self.sh(BACK, MARK=re.search("(?m)^지문: (.*)$", shown)[1], PATH="%s:%s" % (tool, self.env["PATH"]), AT=str(at), SAVE=str(self.v / name))
                last = last if at else int((self.d / "n").read_text())
                with self.subTest(name, at=at):
                    if not at:
                        self.assertEqual((code, self.files()), (0, {"가/고침.md": "처음 1", "가/옮김.md": "처음 2"}), said)
                        at += 1
                        continue
                    self.assertIn("내가 저장", self.files(kept=True).values(), said)
                at += 1
            self.assertGreater(last, 0)

    def test_a_reform_without_a_record(self):
        """기록이 없는 옛 정리: 보여 주기만 한다. 되돌리는 블록을 쳐도 한 글자도 안 바뀐다."""
        self.start({"가/고칠 글.md": "처음"})
        shutil.rmtree(self.v / sw.KEEP, True)
        self.put("가/고칠 글.md", "옛 판의 정리가 고침")
        self.commit()
        before, head = self.files(), self.git("rev-parse", "HEAD")
        shown, code, said = self.back()
        self.assertEqual((self.files(), self.git("rev-parse", "HEAD")), (before, head), said)
        self.assertNotEqual(code, 0)
        self.assertIn("  가/고칠 글.md\n", shown)
        self.assertNotIn("지문:", shown)
        see = re.search("(?m)하나만 보기.*: (git .*)$", shown)[1].replace("<노트 경로>", "가/고칠 글.md")
        self.assertEqual(self.sh(see), (0, "처음"))


@unittest.skipUnless(run and HAS_SWAP, "서로 바꾸는 기능이 없는 컴퓨터")
class Run(Base):
    def test_everything_comes_back(self):
        """여러 번 고치고 여러 번 옮긴 것 · 서로 자리를 물려준 것 · 대소문자만 바꾼 것 · 글이 똑같은 두 노트 · CRLF. 정리가 만든 빈 폴더는 없어지고, 한 번 더 물으면 되돌릴 것이 없다. 글과 남긴 앞 파일은 하나도 안 사라진다."""
        first = {"가.md": "가 글", "나.md": "나 글", "다.md": "같은 글", "라.md": "같은 글", "폴더/case.md": "대소문자", "폴더/여러 번.md": b"line\r\nline\r\n", "폴더/제 글로.md": "제 글"}
        self.start(first)
        first = self.files()
        self.move("나.md", "새/깊은/나.md")
        self.move("가.md", "나.md")                       # 빈 자리를 물려받음
        self.move("다.md", "가.md")
        self.move("라.md", "다.md")                       # 글이 같은 노트가 옛 자리에 와 있다
        self.move("폴더/case.md", "폴더/Case.md")
        for text in ("고침 1\n", "고침 2\n"):
            self.edit("폴더/여러 번.md", text)
            self.edit("폴더/제 글로.md", text)
        self.edit("폴더/제 글로.md", "제 글")
        self.move("폴더/여러 번.md", "새/여러 번.md")
        self.edit("새/여러 번.md", "고침 3\n")
        self.make("새/목차/목차.md", "목차")
        self.commit()
        shown, code, said = self.undone()
        self.assertEqual((code, self.files()), (0, first), shown + said)
        self.assertEqual((self.v / "폴더/여러 번.md").read_bytes(), b"line\r\nline\r\n")
        self.assertEqual((sorted(os.listdir(self.v / "폴더")), (self.v / "새").exists()), (["case.md", "여러 번.md", "제 글로.md"], False))
        self.assertTrue({"목차", "고침 3\n"} <= set(self.files(kept=True).values()))
        self.assertIn("커밋은 직접 하세요", said)
        code, stop = self.sh(SNAP)                        # 커밋하지 않은 채 다음 정리를 부르면 멈추고 무엇을 하라고 말한다
        self.assertEqual((code, "직접 커밋해 주세요" in stop, self.files()), (1, True, first), stop)
        self.commit()
        self.assertEqual(self.sh(SNAP)[0], 0)
        self.assertEqual((self.git("diff", "--name-only", "km-reform-pre-" + TS, "HEAD"), self.git("status", "--porcelain")), ("", ""), said)
        shown, *_ = self.undone()
        self.assertIn("되돌릴 노트가 없습니다", shown)
        self.assertEqual(sw.changed(str(self.v)), [])

    def test_two_notes_that_traded_places(self):
        """서로 자리를 바꾼 두 노트는 한 번에 못 돌린다 — 그대로 두고 이름을 말한다."""
        self.start({"가.md": "가", "나.md": "나", "다.md": "처음"})
        for a, b in (("가.md", "잠깐.md"), ("나.md", "가.md"), ("잠깐.md", "나.md")):
            self.move(a, b)
        self.edit("다.md", "고침")
        shown, code, said = self.undone()
        self.assertEqual((code, self.files()), (0, {"가.md": "나", "나.md": "가", "다.md": "처음"}), said)
        self.assertEqual(shown.count("자리가 서로 엇갈림") + shown.count("옛 자리에 다른 노트가 있음"), 2, shown)

    def test_another_window_edits_the_same_note(self):
        """정리 도중 다른 창이 고친 노트(번호 없음)는 되돌려도 그대로다 — 정리도 고친 노트든 아니든. 정리가 처음 고치기 앞에 사용자가 고친 것은 그 글로 돌아온다."""
        self.start({"가.md": "처음 가", "나.md": "처음 나", "다.md": "처음 다"})
        self.edit("가.md", "정리 1")
        self.put("가.md", "정리 1 + 내가 고침")
        self.edit("가.md", "정리 1 + 내가 고침 + 정리 2")
        self.assertEqual(sw.edit(str(self.v / "나.md"), "처음 나".encode(), "다른 창의 KM 이 고침".encode(), str(self.v)), "")
        self.put("다.md", "정리 앞에 내가 고침")
        self.edit("다.md", "정리 앞에 내가 고침 + 정리")
        shown, code, said = self.undone()
        self.assertEqual((code, self.files()), (0, {"가.md": "정리 1 + 내가 고침 + 정리 2", "나.md": "다른 창의 KM 이 고침", "다.md": "정리 앞에 내가 고침"}), shown + said)
        self.assertIn("  가.md — 정리하는 동안 다른 곳에서도 고침\n", shown)
        self.assertIn("손대지 않는 변경 1개\n  나.md\n", shown)

    def test_the_yes_is_for_what_was_shown(self):
        """보여 준 뒤에 목록의 노트가 하나라도 달라지면(고침 · 지움) 아무것도 안 바꾼다. 목록에 없는 노트가 달라진 것은 상관없다. 틀린 지문도 안 바꾼다."""
        def edited(): self.put("가.md", "보여 준 뒤에 고침")
        def gone(): (self.v / "나/옮김.md").unlink()
        def other(): self.put("다.md", "상관없는 노트")
        for change, want in ((edited, 1), (gone, 1), (other, 0)):
            self.start({"가.md": "처음", "옮김.md": "옮길 글", "다.md": "다"})
            self.edit("가.md", "정리")
            self.move("옮김.md", "나/옮김.md")
            mark = re.search("지문: (.*)", self.do("show")[1])[1]
            change()
            before = self.files()
            for wrong in ("", "0" * 16, "../x"):
                self.assertEqual((self.do("undo", "--yes", wrong)[0], self.files()), (1, before))
            code, said = self.do("undo", "--yes", mark)
            with self.subTest(change.__name__):
                self.assertEqual((code, self.files() == before, "아무것도 되돌리지 않았습니다" in said), (want, bool(want), bool(want)), said)

    def test_a_rollback_writes_nothing_to_git(self):
        """되돌리는 모든 순간에 다른 창이 같은 노트를 스테이지에 올려도 스테이지와 HEAD 는 글자까지 그 창이 둔 그대로다. 합치는 중이어도 노트는 되돌린다."""
        real = subprocess.run
        for rel in ("가.md", "나.md", "새/나.md"):
            at, last = 0, 1
            while at <= last:
                self.start({"가.md": "처음 가", "나.md": "처음 나", "다.md": "다"})
                self.edit("가.md", "정리 가")
                self.move("나.md", "새/나.md")
                self.commit()
                self.put("다.md", "올려 둔 고침")
                self.git("add", "다.md")
                if rel == "나.md":
                    (self.v / ".git/MERGE_HEAD").write_text(self.git("rev-parse", "HEAD"))
                mark, count, want = re.search("지문: (.*)", self.do("show")[1])[1], 0, self.held()

                def go(args, *a, **k):
                    nonlocal count, want
                    if args[0] == "git":
                        count += 1
                        if count == at:
                            sha = real(["git", "-C", str(self.v), "hash-object", "-w", "--stdin"], input="다른 창이 올림".encode(), capture_output=True).stdout.decode().strip()
                            real(["git", "-C", str(self.v), "update-index", "--add", "--cacheinfo", "100644,%s,%s" % (sha, rel)], check=True)
                            want = (real(["git", "-C", str(self.v), "-c", "core.quotepath=off", "ls-files", "-s", "-z"], capture_output=True, text=True).stdout, want[1])
                    return real(args, *a, **k)
                with mock.patch.object(run.subprocess, "run", go):
                    code, said = self.do("undo", "--yes", mark)
                with self.subTest(rel=rel, at=at):
                    self.assertEqual((code, self.files()["가.md"], self.files()["나.md"], self.held()), (0, "처음 가", "처음 나", want), said)
                last = last if at else count
                at += 1
            self.assertGreater(last, 0)

    def test_a_reform_that_is_never_committed(self):
        """여러 묶음(고치기 · 옮기기 · 또 옮기기 · 새로 만들기 · 링크)을 커밋 없이 이어 돌려도 정리 앞으로 돌아온다. 도중에 사용자가 직접 커밋해도 같다.
        KM 의 어느 명령도 스테이지와 커밋을 건드리지 않는다. 바뀐 자리와 «정리가 바꾸지 않은 것»의 이름을 말하고, 커밋하기 전에는 다음 정리가 시작하지 않는다."""
        first = {"가.md": "[[나/둘]] 처음 가", "나/둘.md": "처음 둘", "나/셋.md": "처음 셋", "다.md": "처음 다", "빈.md": ""}
        for sub in ("", "내 볼트"):
            for when in (None, 1, 2, 3, 4):
                with self.subTest(sub=sub, when=when):
                    self.start(first, sub)
                    self.put("올려 둠.md", "내가 올려 둔 글")
                    self.git("add", "올려 둠.md")
                    held = self.held()
                    steps = [lambda: self.edit("다.md", "처음 다\n정리 1"),
                             lambda: (self.move("나/둘.md", "라/둘.md"), self.move("빈.md", "라/빈.md")),
                             lambda: (self.move("라/둘.md", "마/이름 바꿈.md"), self.edit("다.md", "처음 다\n정리 2"), self.make("마/목차.md", "목차")),
                             lambda: self.assertEqual(self.do("relink")[0], 0)]
                    for n, step in enumerate(steps, 1):
                        step()
                        if n == when:                     # 사용자가 다른 창에서 직접 커밋했다
                            self.commit("내가 커밋")
                            held = self.held()
                    self.put("쓰는 중.md", "다른 창의 새 노트")
                    self.assertEqual(self.files()["가.md"], "[[마/이름 바꿈]] 처음 가")
                    code, said = self.do("changed")
                    self.assertEqual((code, self.held()), (0, held), said)
                    listed, other = said.split("정리의 기록에 없는 변경")
                    self.assertEqual({x for x in listed.split("\n") if x.startswith("  ")}, {"  가.md", "  다.md", "  나/둘.md → 마/이름 바꿈.md", "  빈.md → 라/빈.md", "  마/목차.md (새로 만듦)"})
                    self.assertTrue({"  쓰는 중.md", "  올려 둠.md"} <= set(other.split("\n")) and "커밋은 직접 하세요" in other, said)
                    code, counted = self.sh(COUNT)            # 사라진 노트 세기도 커밋 없이 맞다
                    self.assertEqual((code, "글이 사라" in counted), (0, False), counted)
                    code, stop = self.sh(SNAP)
                    self.assertEqual((code, "직접 커밋해 주세요" in stop), (1, True), stop)
                    shown, code, said = self.undone()
                    self.assertIn("  쓰는 중.md\n", shown)
                    self.assertEqual((code, self.files(), self.held()), (0, {**first, "올려 둠.md": "내가 올려 둔 글", "쓰는 중.md": "다른 창의 새 노트"}, held), shown + said)
                    self.assertIn("커밋은 직접 하세요", said)
                    self.assertIn("되돌리기를 시작한 정리입니다", self.do("changed")[1])
                    self.commit("내가 커밋")
                    self.assertEqual(self.sh(SNAP)[0], 0)

    def test_no_guide_commits_for_the_user(self):
        """정리의 명령 글과 두 스킬에 KM 이 스테이지에 올리거나 커밋하는 줄이 없다. 대본도 git 의 읽는 명령만 부른다."""
        for name in ("commands/reform.md", "skills/km-batch-python.md", "skills/km-archive-reorganization.md", "commands/knowledge-manager.md"):
            code = "\n".join(re.findall(r"(?ms)^```\w*\n(.*?)^```", (ROOT / name).read_text(encoding="utf-8")))
            self.assertEqual(re.findall(r"(?m)^(?!\s*(?:#|echo|LEFT=)).*\bgit\b[^\n|]*\s(?:add|commit|stash|reset|checkout|push)\b(?! 한).*$", re.sub(r"echo \"[^\n]*", "", code)), [], name)
        self.assertEqual({m for f in ("km_reform_run.py", "km_reform_notes.py") for m in re.findall(r"""\bgit\((?:vault|root|folder), "([\w-]+)\"""", (ROOT / "scripts" / f).read_text(encoding="utf-8"))} - {"rev-parse", "cat-file", "diff", "ls-files", "tag", "ls-tree", "hash-object", "config", "check-ignore", "status"}, set())
        self.assertIn('git(vault, "tag", "-l"', (ROOT / "scripts/km_reform_run.py").read_text(encoding="utf-8"))

    def test_a_disk_that_cannot_do_it_in_one_step(self):
        """서로 바꾸기도 덮지 않는 옮기기도 없는 디스크: 하드 링크로 두 번에 나눠 옮기지 않는다. 아무것도 안 바꾸고 이름과 보는 명령만 말한다."""
        self.start({"가.md": "처음 가", "나.md": "나"})
        self.edit("가.md", "정리 가")
        self.move("나.md", "새/나.md")
        before = self.files(kept=True)
        with mock.patch.object(sw, "_call", lambda *a: None):
            shown, *_ = self.undone()
        self.assertEqual(self.files(kept=True), before)
        self.assertIn("  가.md — 이 디스크에서는 안전하게 바꿀 수 없음\n", shown)
        self.assertIn("  새/나.md — 이 디스크에서는 안전하게 옮길 수 없음\n", shown)
        self.assertNotIn("지문:", shown)

    def test_says_so_before_it_starts(self):
        """되돌릴 수 없는 디스크(하드 링크로만 옮길 수 있는 WSL 의 윈도우 폴더 따위)면 정리하기 앞에 말하고, 사용자가 하겠다고 하기 전에는 태그도 안 만든다. 보통 디스크에서는 말이 없다."""
        self.start({"가.md": "가"})
        self.git("tag", "-d", "km-reform-pre-" + TS)
        go = lambda *a: self.quiet(["ready", "--vault", str(self.v), *a])
        self.assertEqual(go(), (0, ""))
        with mock.patch.object(sw, "_call", lambda *a: None):
            rc, said = go()
            self.assertEqual((rc, go("--yes")), (3, (0, "")))
        self.assertIn("이 폴더에서는 KM 이 되돌리지 못합니다(글은 정리 전 태그에 남습니다)", said)
        poor = """python3() { case " $* " in *" ready "*" --yes "*) ;; *" ready "*) echo 되돌리지 못합니다; return 3 ;; *) command python3 "$@" ;; esac; }\n"""
        rc, said = self.sh(poor + SNAP)
        self.assertEqual((rc, "되돌리지 못합니다" in said, "기록을 만들지 못해" in said, self.git("tag")), (1, True, False, ""), said)
        rc, said = self.sh("NO_UNDO=1\n" + poor + SNAP)
        self.assertEqual((rc, self.git("tag").count("km-reform-pre-")), (0, 1), said)

    def test_a_late_save_is_told_by_every_step(self):
        """앞 파일을 열어 둔 창이 나중에 저장한 글(남긴 파일에 들어간다)의 자리를 시작 · 바뀐 자리 · 되돌리기가 한 번씩 말한다."""
        for step in ("begin", "changed", "undo"):
            self.start({"가.md": "처음", "나.md": "나"})
            self.edit("가.md", "정리")
            self.move("나.md", "다/나.md")
            kept = next((self.v / sw.KEEP).glob("*/가.md.kept"))
            _, shown = self.do("show")
            kept.write_text("늦게 저장한 글", encoding="utf-8")
            if step == "begin":
                self.git("tag", "km-reform-pre-next")
            ask = {"begin": lambda: self.quiet(["begin", "--vault", str(self.v), "--ts", "next"]), "changed": lambda: self.do("changed"), "undo": lambda: self.do("undo", "--yes", re.search("(?m)^지문: (.*)$", shown)[1])}[step]
            with self.subTest(step):
                said = ask()[1]
                self.assertEqual(said.count("바꾼 뒤에 앞 파일에 저장된 글이 있습니다: %s" % kept), 1, said)
                self.assertNotIn("저장된 글이 있습니다", self.do("changed")[1])
                self.assertEqual(kept.read_text(encoding="utf-8"), "늦게 저장한 글")

    def test_git_never_sees_what_is_kept(self):
        """남기는 폴더의 .gitignore 가 비었거나(디스크가 찼을 때) 다른 글이면 다시 쓴다 — 앞 설정 파일에 토큰이 있을 수 있다."""
        self.start({"가.md": "처음"})
        rule = self.v / sw.KEEP / ".gitignore"
        for n, was in enumerate((b"", b"!*\n", b"*\n!*.kept\n", b"*\r\n", None)):
            rule.unlink() if was is None else rule.write_bytes(was)
            self.edit("가.md", "글 %d" % n)
            with self.subTest(was):
                self.assertEqual((self.git("status", "--porcelain", "--untracked-files=all"), rule.read_bytes().strip()), (" M 가.md\n", b"*"))
                self.assertEqual(sorted(p.name for p in rule.parent.glob(".git*")), [".gitignore"])

    def test_nothing_changes_without_the_record(self):
        """번호를 받고도 기록이 없거나 못 쓰거나 이미 되돌리기 시작했으면 노트를 안 바꾼다. 볼트 밖도."""
        self.start({"가.md": "처음", "나.md": "나"})
        go = lambda ts, at="가.md": sw.edit(str(self.v / at), b"\xec\xb2\x98\xec\x9d\x8c", b"x", str(self.v), ts)
        (self.d / "밖.md").write_text("처음", encoding="utf-8")
        for ts, at in (("없는-때", "가.md"), ("../x", "가.md"), (TS, "../밖.md")):
            with self.assertRaises(OSError):
                go(ts, at)
        self.assertEqual(sw.move(str(self.v), str(self.v / "나.md"), str(self.v / "다.md"), "없는-때")[0], 1)
        with self.assertRaises(OSError):
            sw.make(str(self.v / "새.md"), b"x", str(self.v), "없는-때")
        with mock.patch.object(sw.os, "fsync", side_effect=OSError(28, "no space")), self.assertRaises(OSError):
            go(TS)
        self.assertEqual((self.files(), (self.d / "밖.md").read_text(encoding="utf-8")), ({"가.md": "처음", "나.md": "나"}, "처음"))
        self.assertEqual(go(TS), "")
        self.undone()
        with self.assertRaises(OSError):
            go(TS)
        self.assertEqual(self.files()["가.md"], "처음")
        self.assertEqual(self.do("begin")[0], 1)          # 같은 때의 기록을 덮지 않는다

    def moments(self, go):
        """go(step) 을 순간마다 하나씩 끊거나 끼워 넣으며 부른다. go 는 (count, fired) 를 돌려준다"""
        n, fired = 0, True
        while fired:
            fired = go(n)
            n += 1
        self.assertGreater(n, 8)

    def wrapped(self, n, act):
        """km_swap 의 순간(부르기 앞과 뒤)을 세어 n 번째에 act 를 부른다"""
        state = {"n": 0, "fired": False, "dead": False}

        def step():
            if state["dead"]:
                raise KeyboardInterrupt
            if state["n"] == n:
                state["fired"] = True
                state["n"] += 1
                if act() == "끊김":
                    state["dead"] = True
                    raise KeyboardInterrupt
                return
            state["n"] += 1

        def wrap(fn):
            def go(*a, **k):
                step()
                out = fn(*a, **k)
                step()
                return out
            return go
        on = contextlib.ExitStack()
        for name in ("read", "_call", "_write", "_note_info", "_side", "_log"):
            on.enter_context(mock.patch.object(sw, name, wrap(getattr(sw, name))))
        on.enter_context(mock.patch.object(os, "rename", wrap(os.rename)))
        return on, state

    def test_a_reform_cut_off_at_any_moment(self):
        """정리를 순간마다 끊어도(그대로 꺼짐) 되돌리면 정리 앞의 글과 자리로 돌아온다."""
        first = {"가.md": "처음 가", "나.md": "처음 나"}

        def go(n):
            self.start(first)
            on, state = self.wrapped(n, lambda: "끊김")
            with on, contextlib.suppress(KeyboardInterrupt):
                self.edit("가.md", "정리 가")
                self.move("나.md", "새/나.md")
                self.edit("새/나.md", "정리 나")
                self.make("새/목차.md", "목차")
            shown, code, said = self.undone()
            with self.subTest(n=n):
                self.assertEqual((code, self.files()), (0, first), shown + said)
            return state["fired"]
        self.moments(go)

    def test_a_rollback_cut_off_or_saved_into_at_any_moment(self):
        """되돌리는 순간마다: 끊으면 같은 줄을 다시 쳐서 끝나고, 그 순간에 저장한 글은 남고 «되돌림»으로 세지 않는다."""
        first = {"가.md": "처음 가", "나.md": "처음 나"}

        def ready():
            self.start(first)
            self.edit("가.md", "정리 가")
            self.move("나.md", "새/나.md")
            self.edit("새/나.md", "정리 나")
            self.make("새/목차.md", "목차")
            return re.search("지문: (.*)", self.do("show")[1])[1]

        def cut(n):
            mark = ready()
            on, state = self.wrapped(n, lambda: "끊김")
            with on, contextlib.suppress(KeyboardInterrupt):
                self.do("undo", "--yes", mark)
            code, said = self.do("undo", "--yes", mark)
            with self.subTest("끊김", n=n):
                self.assertEqual((code, self.files(), self.git("status", "--porcelain")), (0, first, ""), said)
            return state["fired"]

        def save(n, rel):
            mark, code, said = ready(), None, ""
            on, state = self.wrapped(n, lambda: (self.v / rel).parent.is_dir() and self.put(rel, "내가 저장"))
            with on:
                code, said = self.do("undo", "--yes", mark)
            wrote = state["fired"] and "내가 저장" in self.files(kept=True).values()
            with self.subTest("저장", rel=rel, n=n):
                texts = self.files(kept=True).values()
                if state["fired"] and (self.v / rel).parent.is_dir():
                    self.assertTrue(wrote, said)
                if wrote and "내가 저장" not in self.files().values():      # 노트 자리에 없으면 어디 있는지 말했다
                    at = [k for k, t in self.files(kept=True).items() if t == "내가 저장"]
                    self.assertTrue(any(k in said + "".join(t for t, _ in sw.changed(str(self.v))) for k in at), said)
                self.assertTrue({"정리 가", "정리 나"} & set(texts) or "내가 저장" in texts)
                if rel == "새/나.md":      # 저장한 그 자리에 있다 — 옛 이름으로 딸려 가지 않는다
                    self.assertNotEqual(self.files().get("나.md"), "내가 저장", said)
            return state["fired"]
        self.moments(cut)
        for rel in ("가.md", "나.md", "새/나.md", "새/목차.md"):
            self.moments(lambda n: save(n, rel))

    def test_a_torn_line_in_the_record(self):
        self.start({"가.md": "처음"})
        self.assertNotIn("읽지 못한 줄", self.do("changed")[1])
        with open(sw.log_of(str(self.v), TS), "ab") as f:
            f.write(b'\n{"id": "x", "do": "ed')
        self.edit("가.md", "정리")
        self.assertIn("읽지 못한 줄이 1개", self.do("changed")[1])      # 빠진 노트가 있을 수 있다고 말한다
        shown, code, said = self.undone()
        self.assertIn("읽지 못한 줄이 1개", shown)
        self.assertEqual((code, self.files()), (0, {"가.md": "처음"}))

    def test_links_written_with_a_path(self):
        """옮긴 노트를 폴더까지 적어 가리키던 링크가 새 자리로 고쳐지고, 되돌리면 앞의 글로 돌아온다. 안 옮긴 노트 · 바깥 주소는 그대로다."""
        text = "\n".join(("[[가/옮길 글]] ![[가/옮길 글#머리|보임]] [[가/옮길 글.md]] [[옮길 글]]", "| [[가/옮길 글\\|표 안]] |", "[글](가/옮길%20글.md) [글](<가/옮길 글.md>) [밖](https://example.invalid/가/옮길%20글.md) [[가/그대로]]", "[[깊은/가/옮길 글]]\r"))
        first = {"목록.md": text, "가/옮길 글.md": "[그대로](그대로.md) [[./그대로]] [[가/그대로]] [나](옮길%20글.md)", "가/그대로.md": "[옮긴](./옮길%20글.md) [[../가/옮길 글]]", "위/깊은/v2.0 글.md": "x", "점.md": "[[깊은/v2.0 글]] [[위/깊은/v2.0 글]]"}
        self.start(first)
        first = self.files()
        self.move("가/옮길 글.md", "나/새 폴더/옮긴 글.md")
        self.move("위/깊은/v2.0 글.md", "나/v2.0 글.md")
        self.put("다른 창.md", "[[가/옮길 글]]")           # 정리 도중 다른 창에서 쓴 노트
        before = self.files()
        code, said = self.do("relink", "--dry-run")
        self.assertEqual((code, self.files(), said.count("[DRY-RUN]")), (3, before, 4), said)
        self.assertEqual(self.do("relink")[0], 3)
        got = self.files()
        self.assertEqual(got["목록.md"], "\n".join(("[[나/새 폴더/옮긴 글]] ![[나/새 폴더/옮긴 글#머리|보임]] [[나/새 폴더/옮긴 글.md]] [[옮긴 글]]", "| [[나/새 폴더/옮긴 글\\|표 안]] |",
                                                "[글](%EB%82%98/%EC%83%88%20%ED%8F%B4%EB%8D%94/%EC%98%AE%EA%B8%B4%20%EA%B8%80.md) [글](<나/새 폴더/옮긴 글.md>) [밖](https://example.invalid/가/옮길%20글.md) [[가/그대로]]", "[[깊은/가/옮길 글]]\r")))
        self.assertEqual(got["나/새 폴더/옮긴 글.md"], "[그대로](그대로.md) [[./그대로]] [[가/그대로]] [나](%EC%98%AE%EA%B8%B4%20%EA%B8%80.md)")      # 옮기지 않은 노트로 가는 상대 경로는 두고 말한다
        self.assertEqual(got["가/그대로.md"], "[옮긴](%s) [[../나/새 폴더/옮긴 글]]" % "../%EB%82%98/%EC%83%88%20%ED%8F%B4%EB%8D%94/%EC%98%AE%EA%B8%B4%20%EA%B8%80.md")
        self.assertEqual((got["점.md"], got["다른 창.md"]), ("[[나/v2.0 글]] [[나/v2.0 글]]", "[[가/옮길 글]]"))
        self.assertEqual((self.do("relink"), self.files()), ((3, "링크가 옛 자리를 가리키지만 정리 대상이 아니라 안 고친 노트 1개\n  다른 창.md\n고치지 않고 그대로 둔 링크 1개\n  나/새 폴더/옮긴 글.md:1 — [[./그대로]] — 옮긴 노트 안의 상대 경로\n링크를 고친 노트: 0개\n남긴 것이 있습니다(위의 목록)\n"), got))
        shown, code, said = self.undone()
        self.assertEqual((code, self.files()), (0, {**first, "다른 창.md": "[[가/옮길 글]]"}), shown + said)

    def test_links_with_brackets_and_titles(self):
        """이름에 괄호가 든 링크와 제목이 붙은 링크도 고친다. 그래도 못 읽는 꼴에 옮긴 노트의 이름이 있으면 «남긴 것 없음»이라 하지 않고 자리를 말한다."""
        rows = (("[ㄱ](가/회의록(3차).md)", "[ㄱ](나/회의록%283차%29.md)"), ("[ㄱ](가/계획.md \"올해 계획\")", "[ㄱ](나/새%20계획.md \"올해 계획\")"), ("[ㄱ](가/계획.md '올해 (3차)')", "[ㄱ](나/새%20계획.md '올해 (3차)')"),
                ("[ㄱ](가/계획.md (올해)) 뒤", "[ㄱ](나/새%20계획.md (올해)) 뒤"), ("[ㄱ](<가/회의록(3차).md> \"제목\")", "[ㄱ](<나/회의록(3차).md> \"제목\")"), ("[ㄱ](가/회의록\\(3차\\).md)", "[ㄱ](나/회의록%283차%29.md)"),
                ("![ㄱ](가/%EA%B3%84%ED%9A%8D.md#머리(1) \"ㄴ\") [ㄷ](가/계획.md)", "![ㄱ](%EB%82%98/%EC%83%88%20%EA%B3%84%ED%9A%8D.md#머리(1) \"ㄴ\") [ㄷ](나/새%20계획.md)"), ("([ㄱ](가/계획.md)) (가/계획.md)", "([ㄱ](나/새%20계획.md)) (가/계획.md)"),
                ("[ㄱ](https://example.invalid/가/계획.md \"계획\") [ㄴ](그대로(1).md) [ㄷ](없는 것.md)",) * 2)
        blind = ("[ㄱ](가/계획.md \"닫지 않은 제목)", "[ㄱ](가/회의록(3차.md)", "<a class=\"x\" href=\"가/계획.md\">ㄱ</a>", "[ㄱ](가/계획.md", "글 [ㄱ](다음 줄 계획) 끝")
        first = {"목록.md": "\n".join(a for a, _ in rows), "남김.md": "\n".join(blind), "가/회의록(3차).md": "x", "가/계획.md": "y", "그대로(1).md": "z"}
        self.start(first)
        self.move("가/회의록(3차).md", "나/회의록(3차).md")
        self.move("가/계획.md", "나/새 계획.md")
        code, said = self.do("relink", "--all")
        got = self.files()
        self.assertEqual(got["목록.md"].split("\n"), [b for _, b in rows], said)
        self.assertEqual((code, got["남김.md"]), (3, first["남김.md"]), said)
        self.assertEqual(re.findall(r"(?m)^  (\S+?:\d+) — .* — KM 이 읽지 못하는 꼴의 링크$", said), ["남김.md:%d" % n for n in (1, 3, 4, 5)] , said)      # 2번 줄의 «회의록(3차» 는 옮긴 노트의 이름이 아니다
        shown, code, said = self.undone()
        self.assertEqual((code, {k: v for k, v in self.files().items()}), (0, first), said)

    def test_a_long_line_of_brackets_ends_soon(self):
        """괄호 · 따옴표 · 빈칸이 끝없이 이어진 줄에서도 링크 찾기가 곧 끝난다."""
        links = run.Relink({"가/계획.md"}, {"나/계획.md"}, {"가/계획.md": "나/계획.md"})
        for bit in ("](", "](a(", "](a (", "](a \"", "](a \"b\" ", "](a '", "a ", "](a#(", "](a#b c", "](\\", "](<a", "<a href=", "<a ", "(", ")", "](a  "):
            for text in (bit * 20000, "](" + bit * 20000, "](a#" + bit * 20000):
                begun = time.process_time()
                links.note(text, "", "")
                self.assertLess(time.process_time() - begun, 3, repr(bit))

    def test_the_new_place_holds_something_else(self):
        """옮긴 자리에 정리가 남긴 그 글이 아닌 것이 있으면(다른 노트로 바뀜 · 뒤에 고침 · 없음 · 링크) 그 노트로 가는 링크도, 거기 있는 노트의 링크도 고치지 않고 까닭을 말한다. 링크를 고친 노트는 기록에 남아 다시 쳐도 이어진다."""
        def other(): self.put("다/글.md", "[[../가/끝]] 남이 쓴 글")
        def gone(): (self.v / "다/글.md").unlink()
        def link(): gone(); (self.v / "다/글.md").symlink_to(self.v / "가/끝.md")
        for change in (None, other, gone, link):
            with self.subTest(change and change.__name__):
                self.start({"목록.md": "[[가/글]] [[나/둘]]", "가/글.md": "[[가/둘]] 처음", "가/둘.md": "둘", "가/끝.md": "끝"})
                self.move("가/글.md", "다/글.md")
                self.move("가/둘.md", "나/둘.md")
                self.move("가/끝.md", "나/끝.md")
                if change:
                    change()
                before = self.files()
                code, said = self.do("relink")
                self.assertEqual(self.files(), before if change else {**before, "목록.md": "[[다/글]] [[나/둘]]", "다/글.md": "[[나/둘]] 처음"}, said)
                self.assertEqual((code, "  목록.md:1 — [[가/글]] — 옮긴 자리에 있는 것이 그 노트인지 모름" in said), (3, True) if change else (0, False), said)
                if not change:
                    self.edit("목록.md", "[[가/글]]")             # 링크를 고친 노트도 옮긴 그 노트로 알아본다
                    self.assertEqual((self.do("relink")[0], self.files()["목록.md"]), (0, "[[다/글]]"))
        self.start({"가.md": "가", "나.md": "나", "라/글.md": "글"})      # 다른 노트가 있던 자리로 옮겼는데, 거기에 남이 쓴 글이 있다
        for x, y in (("나.md", "다.md"), ("가.md", "나.md"), ("라/글.md", "마/글.md")):
            self.move(x, y)
        self.put("나.md", "[[라/글]] 남이 쓴 글")
        code, said = self.do("relink")
        self.assertEqual((code, self.files()["나.md"], "안 고친 노트 1개\n  나.md\n" in said), (3, "[[라/글]] 남이 쓴 글", True), said)
        self.start({"목록.md": "[[가/글]]", "가/글.md": "x"})
        self.make("새 목차.md", "[[가/글]] 목차")
        self.move("가/글.md", "나/바뀐 글.md")
        self.put("새 목차.md", "[[가/글]] 내가 새로 쓴 글")
        code, said = self.do("relink")
        self.assertEqual((code, self.files()["새 목차.md"], self.files()["목록.md"], "안 고친 노트 1개\n  새 목차.md\n" in said), (3, "[[가/글]] 내가 새로 쓴 글", "[[나/바뀐 글]]", True), said)

    def test_what_could_not_be_read_is_said(self):
        """링크를 고칠 때 다 보지 못한 것을 «남긴 것 없음»이라고 하지 않는다: 글자를 못 읽는 노트 · 링크로 이어진 폴더는 이름을 말하고, 못 여는 폴더가 있으면 하나도 안 고친다."""
        self.start({"목록.md": "[[가/글]]", "가/글.md": "x", "옛 글자.md": "[[가/글]] 한글".encode("cp949")})
        self.move("가/글.md", "나/글.md")
        out = self.d / "밖"
        out.mkdir()
        (self.v / "이어짐").symlink_to(out)
        code, said = self.do("relink")
        self.assertEqual((code, (self.v / "목록.md").read_text(encoding="utf-8")), (3, "[[나/글]]"), said)
        self.assertIn("보지 못한 노트 1개\n  옛 글자.md\n", said)
        self.assertIn("1개\n  이어짐\n", said)
        if os.geteuid():
            self.start({"목록.md": "[[가/글]]", "가/글.md": "x", "닫힘/글 2.md": "y"})
            self.move("가/글.md", "나/글.md")
            (self.v / "닫힘").chmod(0)
            self.addCleanup(lambda: (self.v / "닫힘").exists() and (self.v / "닫힘").chmod(0o700))
            code, said = self.do("relink")
            (self.v / "닫힘").chmod(0o700)
            self.assertEqual((code, self.files()["목록.md"], "읽지 못하는 폴더" in said and "닫힘" in said), (1, "[[가/글]]", True), said)

    def test_links_by_name_when_the_name_changes(self):
        """이름까지 바꿔 옮기면 이름만 적은 링크도 새 이름으로(보이는 글은 그대로) · 이름이 그대로면 손대지 않는다 · 어느 노트인지 모르면 두고 말한다. 되돌리면 모두 돌아온다."""
        first = {"목록.md": "[[옛 이름]] ![[옛 이름#머리]] [[옛 이름|보이는 글]] [[옛 이름.md]] [글](옛%20이름.md) [[그대로]] [[옛 이름들]] `옛 이름`\n",
                 "가/옛 이름.md": "나를 [[옛 이름#아래]]", "가/그대로.md": "x", "가/둘.md": "하나", "나/둘.md": "또 하나", "여럿.md": "[[둘]] [[가/둘]]",
                 "가/흔한.md": "1", "나/새 흔한.md": "2", "흔함.md": "[[흔한]] [[새 흔한]]", "가/앞.md": "앞", "가/뒤.md": "뒤", "차례.md": "[[앞]] [[뒤]]"}
        self.start(first)
        first = self.files()
        for a, b in (("가/옛 이름.md", "다/새 이름.md"), ("가/그대로.md", "다/그대로.md"), ("가/둘.md", "다/셋.md"), ("가/흔한.md", "다/새 흔한.md"), ("가/뒤.md", "다/맨 뒤.md"), ("가/앞.md", "다/뒤.md")):
            self.move(a, b)
        code, said = self.do("relink")
        got = self.files()
        self.assertEqual((code, got["목록.md"], got["다/새 이름.md"]), (3, "[[새 이름]] ![[새 이름#머리]] [[새 이름|보이는 글]] [[새 이름.md]] [글](%EC%83%88%20%EC%9D%B4%EB%A6%84.md) [[그대로]] [[옛 이름들]] `옛 이름`\n", "나를 [[새 이름#아래]]"), said)
        self.assertEqual((got["여럿.md"], got["흔함.md"], got["차례.md"]), ("[[둘]] [[다/셋]]", "[[다/새 흔한]] [[새 흔한]]", "[[뒤]] [[뒤]]"))      # 정리하고 나니 같은 이름이 둘이면 폴더까지 적는다
        self.assertIn("그대로 둔 링크 3개\n  여럿.md:1 — [[둘]] — 이름이 같은 파일이 여럿이라 어느 것인지 모름\n  차례.md:1 — [[뒤]] — 옛 자리나 옛 이름에 지금 다른 파일이 있음\n  흔함.md:1 — [[새 흔한]] — 정리한 뒤에 이름이 같은 파일이 더 생김\n", said)
        self.assertEqual((self.do("relink")[0], self.files()), (3, got))      # 다시 쳐도 고친 링크를 또 옮기지 않는다
        shown, code, said = self.undone()
        self.assertEqual((code, self.files()), (0, first), shown + said)

    def test_canvas_base_and_bookmarks(self):
        """캔버스의 파일 카드는 새 자리로 고치고 되돌리면 돌아온다(나머지 글자는 그대로 · 글 카드의 링크는 두고 말한다) · 고치는 법을 모르는 .base · 북마크 · 깨진 캔버스는 이름을 말한다."""
        board = '{\n\t"nodes":[\n\t\t{"id":"1","type":"file","file":"가/옛 \\"이름\\".md","subpath":"#머리","x":-1.50},\n\t\t{"id":"2","type":"text","text":"[[가/글]] 와 \\"file\\":\\"가/글.md\\"\\n[[글]]"},\n\t\t{"id":"3","type":"file","file":"가/남음.md"}\n\t],\n\t"edges":[]\n}'
        first = {"판/지도.canvas": board, "안 닿음.canvas": '{"nodes":[{"type":"file","file":"가/남음.md"}]}', "깨짐.canvas": '{"nodes":[{"type":"file","file":"가/글.md"}', "가/옛 \"이름\".md": "ㄱ", "가/글.md": "ㄴ", "가/남음.md": "ㄷ", "빈다/노트.md": "ㄹ",
                 "글.base": 'filters: file.hasLink("가/글")\n', "폴더.base": 'filters: file.inFolder("빈다")\n', "이름.base": 'filters: file.name == "글"\n', "상관없음.base": 'filters: file.inFolder("가") # 글감\n',
                 ".obsidian/bookmarks.json": '{"items":[{"type":"file","path":"가/글.md"}]}'}
        self.start(first)
        first = self.files()
        for a, b in (("가/옛 \"이름\".md", "나/새 \"이름\".md"), ("가/글.md", "나/바뀐 글.md"), ("빈다/노트.md", "나/노트.md")):
            self.move(a, b)
        code, said = self.do("relink", "--dry-run")
        self.assertEqual((code, said.count("[DRY-RUN]"), self.files()["판/지도.canvas"]), (3, 1, board), said)
        code, said = self.do("relink")
        got = self.files()
        self.assertEqual((code, got["판/지도.canvas"]), (3, board.replace("가/옛 ", "나/새 ")), said)
        self.assertIn("판/지도.canvas — ", said)
        self.assertEqual({k: v for k, v in got.items() if k.endswith((".base", ".json")) or k in ("깨짐.canvas", "안 닿음.canvas")}, {k: v for k, v in first.items() if k.endswith((".base", ".json")) or k in ("깨짐.canvas", "안 닿음.canvas")})
        self.assertIn("고치지 못하는 파일(직접 보세요) 5개\n" + "".join("  %s\n" % x for x in [*sorted(("글.base", "깨짐.canvas", "이름.base", "폴더.base")), ".obsidian/bookmarks.json"]), said)
        shown, code, said = self.undone()
        self.assertEqual((code, self.files()), (0, first), shown + said)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_links_that_are_left_as_they_are(self):
        """옮긴 노트 하나로만 읽히던 링크가 아니면 파일이 글자까지 그대로고 자리와 까닭을 말한다: 첨부(PDF) · 이름이 같은 것이 여럿 · 코드와 주석 안의 예 · 머리말 · 캔버스의 다른 칸. 같은 볼트의 고쳐야 할 링크는 고쳐진다."""
        code = "\n".join(("앞 `[[가/글]]` 뒤", "```md", "[[가/글]] [ㄱ](가/글.md)", "```", "- 목록", "  ````", "  ```", "  [[가/글]]", "  ````", "> ~~~", "> [[가/글]]", "> ~~~", "", "    [[가/글]]", "", "``한 줄을 넘는", "[[가/글]] 코드``", "", "<!-- [[가/글]] --> %% [[가/글]] %%", "<pre>[[가/글]]</pre>", "\\[[가/글]]"))
        still = {"첨부.md": "[[가/자료.pdf]] ![[자료.pdf#page=2]] [ㄱ](가/자료.pdf)", "코드.md": code, "머리말.md": "---\nup: \"[[가/글]]\"\n---\n글", "같은 이름.md": "[[겹침]] [[겹침.md]] [ㄱ](겹침.md)", "나/같은 이름 2.md": "[[겹침]] [ㄱ](겹침.md)", "주소.md": "[ㄱ][1]\n\n[1]: 가/글.md",
                 "다른 칸.canvas": '{"nodes":[{"id":"1","type":"text","text":"x","metadata":{"file":"가/글.md"}},{"id":"2","type":"link","file":"가/글.md"},{"id":"3","type":"file","file":"가/자료.pdf"}],"metadata":{"file":"가/글.md"},"edges":[]}'}
        fixed = {"고칠 것.md": ("[[가/글]] `코드` [[글]]\n\n- 목록\n    - [[가/글]]\n\n        [[가/글]]\n\n```\nx\n```\n[ㄱ](가/글.md)", "[[다/새 글]] `코드` [[새 글]]\n\n- 목록\n    - [[다/새 글]]\n\n        [[다/새 글]]\n\n```\nx\n```\n[ㄱ](다/새%20글.md)"),
                 "맞는 카드.canvas": ('{"nodes":[{"id":"1","type":"file","file":"가/글.md","metadata":{"file":"가/글.md"}}]}', '{"nodes":[{"id":"1","type":"file","file":"다/새 글.md","metadata":{"file":"가/글.md"}}]}')}
        self.start({**still, **{k: a for k, (a, _) in fixed.items()}, "가/글.md": "x", "가/자료.pdf": "pdf", "겹침.md": "루트", "가/겹침.md": "하위"})
        for a, b in (("가/글.md", "다/새 글.md"), ("가/자료.pdf", "다/새 자료.pdf"), ("가/겹침.md", "다/안 겹침.md")):
            self.move(a, b)
        rc, said = self.do("relink", "--all")
        got = self.files()
        self.assertEqual((rc, {k: got[k] for k in still}, {k: got[k] for k in fixed}), (3, still, {k: b for k, (_, b) in fixed.items()}), said)
        for row in ("첨부.md:1 — [[가/자료.pdf]] — 노트가 아닌 첨부 파일", "같은 이름.md:1 — [[겹침]] — 이름이 같은 파일이 여럿이라 어느 것인지 모름", "머리말.md:2 — [[가/글]] — 머리말", "주소.md:3 — [1]: 가/글.md — 아래에 따로 적은 링크 주소",
                    "다른 칸.canvas:1 — 가/글.md — 파일 카드의 자리가 아닌 칸", "다른 칸.canvas:1 — 가/자료.pdf — 노트가 아닌 첨부 파일", "맞는 카드.canvas:1 — 가/글.md — 파일 카드의 자리가 아닌 칸"):
            self.assertIn("  %s\n" % row, said)
        self.assertEqual([said.count("  코드.md:%d — " % n) for n in (1, 3, 8, 11, 14, 17, 19, 20, 21)], [1, 2, 1, 1, 1, 1, 2, 1, 0], said)
        self.start({"목록.md": "[[가/글]]", "가/글.md": "x"})      # 남긴 것이 없으면 0
        self.move("가/글.md", "다/글.md")
        rc, said = self.do("relink")
        self.assertEqual((rc, self.files()["목록.md"], "남긴 것 없음" in said), (0, "[[다/글]]", True), said)

    def test_the_record_is_not_a_note(self):
        """기록과 남긴 파일이 git · 본문 색인 · 이름과 글 찾기 · 노트 목록에 안 나온다."""
        import km_delegation_gate as gate
        import km_fts5_ws as fts
        word = "옛날회의낱말"
        self.start({"가/%s.md" % word: word + " 글", "가/회의.md": word})
        self.edit("가/회의.md", "지금 글")
        self.move("가/%s.md" % word, "나/회의록.md")
        self.edit("나/회의록.md", "새 글")
        self.do("show")
        self.assertIn(word, pathlib.Path(sw.log_of(str(self.v), TS)).read_text(encoding="utf-8"))
        notes = ["가/회의.md", "나/회의록.md"]
        self.assertEqual((sorted(map(str, gate.scan_notes(str(self.v)))), sorted(str(p.relative_to(self.v)) for p in self.v.rglob("*.md"))), (notes, notes))
        self.commit()
        self.assertEqual((sorted(self.git("ls-files", "-z").strip("\0").split("\0")), self.git("status", "--porcelain", "--untracked-files=all")), (notes, ""))
        env = dict(os.environ, KM_BODY_FTS_CACHE_DIR=str(self.d / "cache"), KM_BODY_FTS_DB="")
        ask = self.d / "word.txt"
        ask.write_text(word + "\n", encoding="utf-8")
        tool = lambda *a: subprocess.run([sys.executable, "-I", "-B", *map(str, a)], capture_output=True, encoding="utf-8", env=env, cwd=self.d)
        p = tool(ROOT / "scripts/km_index.py", "rebuild", "--vault", self.v)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        with mock.patch.dict(os.environ, env):
            db = __import__("km_index").db_for(fts, str(self.v))
            self.addCleanup(fts.close_cached_searchers)
            self.assertEqual((fts.search_ws_uni(db, word, top_k=5), [h[0] for h in fts.search_ws_uni(db, "지금 글", top_k=1)]), ([], ["가/회의.md"]))
        for verb in ("word", "title", "link", "source"):
            self.assertNotIn(sw.KEEP, tool(ROOT / "scripts/km_vault_find.py", verb, "--vault", self.v, "--from", ask).stdout, verb)


if __name__ == "__main__":
    unittest.main()
