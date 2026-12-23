#!/usr/bin/env python3
"""/km:reform apply 는 되돌릴 수 있을 때만 시작한다 — commands/reform.md 의 plan · «① 스냅샷» · «⑤ 리포트» · «⑥ 롤백» 블록을 적힌 그대로 친다.

- 커밋하지 않은 것(고친 노트 · 새 노트 · 스테이지만 한 것 · 볼트 밖이지만 같은 저장소인 것)이 있으면 시작하지 않고 무엇이 남았는지 말한다
- 그 가운데 토큰이 들어 있을 수 있는 설정 파일은 커밋하라고 이끌지 않는다
- 시작했으면 태그 하나로 apply 바로 전의 모습에 글자까지 돌아온다(계획서도 남는다)
- 되돌리기 전에 말하는 «사라지는 노트»가, 되돌렸을 때 정말로 내용이 사라지는 노트와 같다. 정리하는 동안 내용이 바뀐 노트는 누가 고쳤는지 모르므로 따로 보여 준다
- 옮길 자리에 같은 이름의 노트가 있으면 덮어쓰지 않는다(정리 절차 글의 옮기기 본보기를 꺼내 친다)
- 되돌려도 돌아오지 않는 노트는 정리에서 빼고, 끝나면 정리 전 노트가 있는지 내용으로 센다(scripts/km_reform_notes.py). «모두 있습니다»는 글자까지 그대로일 때만 말한다
정리 절차(이동 → 커밋)는 흉내만 낸다 · 임시 폴더의 지어낸 볼트(git) · 네트워크 0 · 모델 0.
"""
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEXT = (ROOT / "commands" / "reform.md").read_text(encoding="utf-8")
SHELLS = [s for s in ("bash", "zsh") if shutil.which(s)]


def block(head, nth=0):
    """그 제목 아래 (nth 번째) bash 블록"""
    part = re.split(r"(?m)^#{2,3} ", TEXT[re.search(r"(?m)^#+ " + re.escape(head), TEXT).end():])[0]
    return re.findall(r"^```bash\n(.*?)^```", part, re.S | re.M)[nth]


PLAN, SNAP, COUNT, REPORT, LOOK, BACK = block("1. plan"), block("① 스냅샷"), block("③-1 사라진 노트 확인"), block("⑤ 리포트"), block("⑥ 롤백"), block("⑥ 롤백", 1)
MOVE = """mkdir -p "$VAULT_PATH/나"; mv "$VAULT_PATH/가/옮길.md" "$VAULT_PATH/나/옮길.md"
git -C "$VAULT_PATH" add -A; git -C "$VAULT_PATH" commit -q -m 이동"""
NONE = "이 되돌리기로 사라지는 노트: 없음\n"
CHANGED = "정리하는 동안 내용이 바뀐 노트 %d개 — 정리가 고친 것인지 직접 고친 것인지 가리지 못합니다(앞 20개)\n"


class Snapshot(unittest.TestCase):
    def setUp(self):
        self.top = pathlib.Path(tempfile.mkdtemp(prefix="km-reform-t-")).resolve()
        self.addCleanup(shutil.rmtree, self.top, True)
        who = {k % w: v for w in ("AUTHOR", "COMMITTER") for k, v in (("GIT_%s_NAME", "t"), ("GIT_%s_EMAIL", "t@example.invalid"))}
        self.env = dict(who, PATH=os.environ["PATH"], HOME=str(self.top), LANG="en_US.UTF-8", GIT_CONFIG_NOSYSTEM="1", CLAUDE_PLUGIN_ROOT=str(ROOT))

    def sh(self, shell, code, v, root=ROOT, cwd=None, **extra):
        """root = Claude Code 가 ${CLAUDE_PLUGIN_ROOT} 자리에 넣는 플러그인 폴더(빈 글자 = 안 넣어 주는 자리)"""
        r = subprocess.run([shell, "-c", code.replace("${CLAUDE_PLUGIN_ROOT}", str(root))], env=dict(dict(self.env, VAULT_PATH=str(v)), **extra), cwd=str(cwd or self.top), capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def vault(self, name, sub="", files=()):
        """커밋해 둔 볼트 → 볼트 폴더. sub = 저장소 안의 하위 폴더를 볼트로 쓸 때"""
        repo = self.top / name
        v = repo / sub if sub else repo
        for rel, text in (("가/옮길.md", "옮길 글"), ("가/고칠.md", "처음 글"), *files):
            self.put(v / rel, text)
        code, out = self.sh("bash", 'git -C "$VAULT_PATH" init -q; git -C "$VAULT_PATH" add -A; git -C "$VAULT_PATH" commit -q -m 처음', repo)
        self.assertEqual(code, 0, out)
        return v

    @staticmethod
    def put(p, text):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    @staticmethod
    def files(v):
        return {str(p.relative_to(v)): p.read_text(encoding="utf-8") for p in sorted(v.rglob("*")) if p.is_file() and ".git" not in p.relative_to(v).parts}

    def marks(self, v):
        """남은 태그 · 치워 둔 것 · 커밋 수"""
        return self.sh("bash", 'git -C "$VAULT_PATH" tag -l; git -C "$VAULT_PATH" stash list; git -C "$VAULT_PATH" rev-list --count HEAD', v)[1]

    def test_stops_while_anything_is_uncommitted(self):
        def edited(v): self.put(v / "가/고칠.md", "커밋 안 한 고침")
        def new(v): self.put(v / "가/새 노트.md", "커밋 안 한 새 노트")
        def staged(v):
            new(v)
            self.sh("bash", 'git -C "$VAULT_PATH" add -A -- 가', v)
        def outside(v): self.put(v.parent / "볼트 밖.txt", "같은 저장소의 다른 폴더 — 되돌리기는 저장소 전체를 되돌린다")
        for n, (sub, change, names) in enumerate((("", edited, "가/고칠.md"), ("", new, "가/새 노트.md"), ("", staged, "가/새 노트.md"), ("볼트", outside, "볼트 밖.txt"))):
            for shell in SHELLS:
                with self.subTest(change.__name__, shell=shell):
                    v = self.vault("stop-%d-%s" % (n, shell), sub)
                    change(v)
                    code, out = self.sh(shell, PLAN, v)          # 계획서도 커밋 안 된 파일이지만 그것 때문에 멈추지는 않는다(아래 시험)
                    self.assertEqual(code, 0, out)
                    before, marks = self.files(v.parent if sub else v), self.marks(v)
                    code, out = self.sh(shell, SNAP, v)
                    self.assertNotEqual(code, 0, out)
                    self.assertIn("커밋하지 않은 것이 1개 있어 멈춥니다", out)
                    self.assertIn(names, out)
                    self.assertNotIn("REFORM-PLAN", out)
                    self.assertEqual((self.files(v.parent if sub else v), self.marks(v)), (before, marks))   # 글자 하나 · 태그 하나 안 바뀜

    def test_one_tag_brings_everything_back(self):
        for sub in ("", "볼트"):
            for shell in SHELLS:
                with self.subTest(sub=sub, shell=shell):
                    v = self.vault("back-%s-%s" % (bool(sub), shell), sub, files=((".obsidian/workspace.json", "{}"), ("_meta/REFORM-REPORT-1.md", "지난번 리포트")))
                    self.put(v / ".obsidian/workspace.json", '{"창": 1}')      # Obsidian 이 늘 고쳐 쓰는 파일 — 이것 때문에 멈추지 않는다
                    self.assertEqual(self.sh(shell, PLAN, v)[0], 0)
                    before = self.files(v)
                    code, out = self.sh(shell, SNAP, v)
                    self.assertEqual(code, 0, out)
                    ts = re.search(r"(?m)^스냅샷: km-reform-pre-(\S+)$", out).group(1)
                    self.assertEqual(self.files(v), before)
                    code, out = self.sh(shell, MOVE, v)
                    self.assertEqual(code, 0, out)
                    self.assertNotEqual(self.files(v), before)
                    code, out = self.sh(shell, BACK, v, TS=ts)
                    self.assertEqual(code, 0, out)
                    after = self.files(v)
                    after.pop(".obsidian/workspace.json"), before.pop(".obsidian/workspace.json")
                    self.assertEqual(after, before)
                    self.assertTrue([p for p in after if "REFORM-PLAN" in p], after)

    def start(self, shell, v):
        """계획서 → 스냅샷 → 태그에 붙은 때"""
        self.assertEqual(self.sh(shell, PLAN, v)[0], 0)
        code, out = self.sh(shell, SNAP, v)
        self.assertEqual(code, 0, out)
        return re.search(r"(?m)^스냅샷: km-reform-pre-(\S+)$", out).group(1)

    def test_says_what_a_rollback_would_lose(self):
        keep = 'git -C "$VAULT_PATH" add -A && git -C "$VAULT_PATH" commit -q -m "vault backup"'
        for sub in ("", "내 볼트"):
            for shell in SHELLS:
                with self.subTest(sub=sub, shell=shell):
                    v = self.vault("lose-%s-%s" % (bool(sub), shell), sub, files=(("가/무제.md", "무제 글"), ("가/짧은.md", "짧음"), ("가/또.md", "또 다른 글")))
                    ts = self.start(shell, v)
                    (v / "나").mkdir()
                    for name in ("옮길.md", "무제.md", "짧은.md", "또.md"):
                        (v / "가" / name).rename(v / "나" / name)
                    tail = "짧음" + "\n정리가 붙인 꼬리말" * 40           # 옮기면서 크게 고친 짧은 노트 — 옛 글과 거의 안 닮아도 옮긴 노트다
                    self.put(v / "나/짧은.md", tail)
                    self.assertEqual(self.sh(shell, keep, v)[0], 0)
                    code, out = self.sh(shell, REPORT, v, TS=ts, GATE_EXIT="0")
                    self.assertEqual(code, 0, out)
                    code, out = self.sh(shell, LOOK, v, TS=ts)
                    self.assertEqual((code, out), (0, CHANGED % 1 + (sub + "/" if sub else "") + "나/짧은.md\n"))

                    later = {"나/나중 새 글.md": "정리 뒤에 쓴 글", "나/옮길.md": "정리 뒤에 고쳐 커밋한 글", "나/그림.png": "그림", '나/따옴표".md': "이름에 큰따옴표"}
                    for rel, text in later.items():
                        self.put(v / rel, text)
                    (v / "다").mkdir()
                    (v / "나/또.md").rename(v / "다/또.md")             # 사용자가 또 옮긴 노트 — 내용은 옛 자리로 돌아온다
                    self.assertEqual(self.sh(shell, keep, v)[0], 0)
                    now = {"가/고칠.md": "커밋 안 한 고침", "나/담기만 한 글.md": "스테이지만 한 새 노트", "가/무제.md": "옮기고 빈 자리에 새로 쓴 글"}
                    for rel, text in now.items():
                        self.put(v / rel, text)
                    self.assertEqual(self.sh(shell, 'git -C "$VAULT_PATH" add -- "나/담기만 한 글.md"', v)[0], 0)
                    self.put(v / "나/안 담은 글.md", "커밋하지 않은 새 노트")
                    code, out = self.sh(shell, LOOK, v, TS=ts)
                    lost, changed = out.split(CHANGED % 1)
                    self.assertEqual(changed, (sub + "/" if sub else "") + "나/짧은.md\n")
                    head, *names = lost.strip().split("\n")
                    names = {n.strip('"').replace('\\"', '"') for n in names}
                    self.assertIn("이 되돌리기로 사라지는 노트 7개", head)
                    before = self.files(v)
                    self.assertEqual(self.sh(shell, BACK, v, TS=ts)[0], 0)
                    after = self.files(v)
                    gone = {p for p, text in before.items() if text not in after.values() and "REFORM" not in p and text != tail}   # 되돌리고 나서 볼트 어디에도 없는 글
                    self.assertEqual(names, {(sub + "/" if sub else "") + p for p in gone})
                    self.assertEqual(gone, set(later) | set(now))
                    self.assertEqual(after["나/안 담은 글.md"], "커밋하지 않은 새 노트")

    def test_says_what_changed_while_the_reform_ran(self):
        """정리하는 동안 고친 노트는 묶음 커밋에 함께 담겨, 되돌리면 사라진다 — «없음»이라 하지 않고 이름을 보여 준다. 옮기기만 한 정리에서는 아무 이름도 안 나온다"""
        some = {"가/고칠.md": "정리하는 동안 고친 글", "나/옮길.md": "정리가 옮긴 것을 바로 고친 글", "가/무제.md": "옮기고 빈 자리에 새로 쓴 글", "../밖.md": "볼트 밖이지만 같은 저장소인 글"}
        many = {"다/%02d.md" % n: "고침 %d" % n for n in range(25)}
        for sub in ("", "내 볼트"):
            for shell in SHELLS:
                for n, edits in enumerate(({}, some, many)):
                    with self.subTest(sub=sub, shell=shell, edits=len(edits)):
                        edits = {p: t for p, t in edits.items() if sub or not p.startswith("..")}
                        v = self.vault("during-%s-%s-%d" % (bool(sub), shell, n), sub, files=(("가/무제.md", "무제 글"), *((p, "처음 " + p) for p in (*many, *edits) if p[:2] in ("다/", ".."))))
                        repo = v.parent if sub else v
                        self.assertEqual(self.sh(shell, PLAN, v)[0], 0)
                        code, began = self.sh(shell, SNAP, v)
                        self.assertEqual(code, 0, began)
                        ts = re.search(r"(?m)^스냅샷: km-reform-pre-(\S+)$", began).group(1)
                        (v / "나").mkdir()
                        for name in ("옮길.md", "무제.md"):
                            (v / "가" / name).rename(v / "나" / name)
                        for rel, text in edits.items():
                            self.put(v / rel, text)
                        self.assertEqual(self.sh(shell, 'cd "$VAULT_PATH" && git add -A ":/" && git commit -q -m "묶음 1"', v)[0], 0)
                        self.assertEqual(self.sh(shell, REPORT, v, TS=ts, GATE_EXIT="0")[0], 0)
                        code, out = self.sh(shell, LOOK, v, TS=ts)
                        self.assertEqual(code, 0, out)
                        before = self.files(repo)
                        self.assertEqual(self.sh(shell, BACK, v, TS=ts)[0], 0)
                        after = self.files(repo).values()
                        gone = {p for p, text in before.items() if text not in after and "REFORM" not in p}      # 되돌리고 나서 저장소 어디에도 없는 글
                        self.assertEqual(len(gone), len(edits))
                        named = gone & set(out.split("\n"))
                        if not edits:
                            self.assertEqual(out, NONE)
                        elif len(edits) > 20:
                            self.assertEqual((out.startswith(CHANGED % 25), len(named)), (True, 20), out)
                        else:
                            self.assertEqual((NONE in out, named), (False, gone), out)
                        self.assertIn("\n정리하는 동안에는 노트를 고치지 마세요", began)

    def test_asking_again_after_the_rollback(self):
        """되돌린 뒤 같은 태그로 한 번 더 물어도 «없음» — 커밋하지 않은 리포트는 되돌려도 남아서, 지금 기록에 없는 커밋을 가리킨다"""
        for shell in SHELLS:
            with self.subTest(shell=shell):
                v = self.vault("again-" + shell)
                ts = self.start(shell, v)
                code, out = self.sh(shell, MOVE + '\nprintf 꼬리말 >> "$VAULT_PATH/나/옮길.md"; git -C "$VAULT_PATH" commit -q -a -m 고침', v)
                self.assertEqual(code, 0, out)
                self.assertEqual(self.sh(shell, REPORT, v, TS=ts, GATE_EXIT="1")[0], 0)
                for want in (CHANGED % 1 + "나/옮길.md\n", NONE):
                    self.assertEqual(self.sh(shell, LOOK, v, TS=ts), (0, want))
                    self.assertEqual(self.sh(shell, BACK, v, TS=ts)[0], 0)
                self.assertTrue((v / "_meta" / ("REFORM-REPORT-%s.md" % ts)).exists())

    def test_says_what_a_rollback_would_lose_without_a_report(self):
        """정리가 도중에 멈춰 리포트가 없을 때 · 태그 이름이 틀렸을 때 — 정리한 뒤에 고쳐 커밋한 노트도 이름이 나오고, 모르는 것을 «없음»이라고 하지 않는다"""
        for shell in SHELLS:
            with self.subTest(shell=shell):
                v = self.vault("half-" + shell)
                ts = self.start(shell, v)
                self.assertEqual(self.sh(shell, LOOK, v, TS=ts), (0, NONE))
                self.put(v / "가/고칠.md", "고쳐 커밋한 글")
                for n in range(25):
                    self.put(v / ("나/정리 도중 쓴 글 %02d.md" % n), "글 %d" % n)
                self.assertEqual(self.sh(shell, MOVE, v)[0], 0)          # 묶음 커밋에 함께 들어간다
                code, out = self.sh(shell, LOOK, v, TS=ts)
                lost, rest = out.split("정리가 끝난 때를 알 수 없어")
                self.assertEqual(code, 0, out)
                self.assertIn("사라지는 노트 25개", lost)
                self.assertIn(CHANGED % 1 + "가/고칠.md\n", lost)
                self.assertEqual((lost.count("정리 도중 쓴 글"), "옮길.md" in lost), (20, False), lost)
                self.assertIn("이동", rest)
                code, out = self.sh(shell, LOOK, v, TS="20990101-000000")
                self.assertNotEqual(code, 0, out)
                self.assertIn("태그가 없습니다", out)
                self.assertIn("km-reform-pre-" + ts, out)
                self.assertNotIn("사라지는 노트", out)

    def test_never_leads_to_committing_a_token(self):
        """새 노트와 토큰 든 설정 파일이 함께 남은 볼트 — 목록이 잘려도 따로 말하고, 말한 대로 하면 그 파일 없이 커밋된다. 설정이 볼트보다 위 폴더(프로젝트 폴더)에 있어도 같다"""
        config, backup = "km-config.json", "km-config.backup.2026-12-23T10-10-10.json"
        fake = json.dumps({"storage": {"notion": {"token": "ntn_FAKE"}}})
        for sub, above in (("", False), ("내 볼트", False), ("내 볼트", True)):
            for shell in SHELLS:
                with self.subTest(sub=sub, above=above, shell=shell):
                    v = self.vault("token-%s-%s-%s" % (bool(sub), above, shell), sub)
                    place = v.parent if above else v
                    for n in range(25):
                        self.put(v / ("a%02d.md" % n), "새 노트")
                    code, out = self.sh(shell, SNAP, v)
                    self.assertNotEqual(code, 0, out)
                    self.assertNotIn("토큰", out)                        # 새 노트만 남았으면 이 말은 안 한다
                    for name in (config, backup, ".mcp.json", ".mcp.backup.1.json"):
                        self.put(place / name, fake)
                    code, out = self.sh(shell, SNAP, v)
                    self.assertNotEqual(code, 0, out)
                    listed, said = out.split("커밋하면 안 되는 파일")
                    if not above:
                        self.assertNotIn(backup, listed)                 # 앞 20개에는 없어도
                    for name in (config, backup, ".mcp.json", ".mcp.backup.1.json"):
                        self.assertIn(name, said)
                    self.assertNotIn("ntn_FAKE", out)
                    self.assertEqual(len(said.strip().splitlines()), 3, said)
                    where, *lines = re.search(r"(볼트|그 파일이 있는 폴더)의 \.gitignore 에 (\S+) 과 (\S+) 을 한 줄씩", said).groups()
                    self.put((v if where == "볼트" else place) / ".gitignore", "\n".join(lines) + "\n")   # 말한 폴더에 적는다
                    code, out = self.sh(shell, 'git -C "$VAULT_PATH" add -A -- ":/*.md" && git -C "$VAULT_PATH" commit -q -m 노트', v)
                    self.assertEqual(code, 0, out)
                    code, out = self.sh(shell, SNAP, v)                  # .gitignore 도 커밋해야 지나간다
                    self.assertIn(".gitignore", out.split("\n")[1])
                    self.assertNotEqual(code, 0, out)
                    code, out = self.sh(shell, 'git -C "$VAULT_PATH" add -A && git -C "$VAULT_PATH" commit -q -m 노트 && git -C "$VAULT_PATH" ls-files --full-name -- ":/"', v)
                    self.assertEqual((code, ".json" in out, ".gitignore" in out, "a24.md" in out), (0, False, True, True), out)
                    code, out = self.sh(shell, SNAP, v)
                    self.assertEqual(code, 0, out)

    def test_a_token_file_already_in_git(self):
        """docs/guide.ko.md 의 «토큰이 든 파일은 커밋하지 않기»대로 — 뺀 뒤의 태그로 되돌리면 설정 파일은 그대로, 빼기 전의 태그로 되돌리면 옛 내용으로 바뀐다"""
        guide = (ROOT / "docs/guide.ko.md").read_text(encoding="utf-8")
        part = guide[guide.index("**토큰이 든 파일은 커밋하지 않기**"):].split("\n\n")[0]
        ways = re.findall(r"`([^`]+\.json)`", next(x for x in part.splitlines() if x.startswith("1. ")))
        self.assertEqual(len(ways), 2, ways)
        out_of_git = re.search(r"`(git rm --cached km-config\.json)`", part).group(1)
        for sub in ("", "내 볼트"):
            for shell in SHELLS:
                with self.subTest(sub=sub, shell=shell):
                    v = self.vault("known-%s-%s" % (bool(sub), shell), sub, files=(("km-config.json", '{"a": 0}'),))
                    self.assertEqual(self.sh(shell, 'git -C "$VAULT_PATH" tag km-reform-pre-old', v)[0], 0)
                    self.put(v / "km-config.json", '{"a": 1}')
                    code, out = self.sh(shell, SNAP, v)
                    self.assertNotEqual(code, 0, out)
                    self.assertIn("이미 git 에 들어 있는 파일이면", out)
                    self.put(v / ".gitignore", "\n".join(ways) + "\n")
                    self.assertEqual(self.sh(shell, 'cd "$VAULT_PATH" && %s' % out_of_git, v)[0], 0)
                    code, out = self.sh(shell, SNAP, v)                  # 빼는 중 — 커밋하라고는 해도, 이것을 커밋하면 안 된다고는 하지 않는다
                    self.assertNotEqual(code, 0, out)
                    self.assertNotIn("커밋하면 안 되는 파일", out)
                    code, out = self.sh(shell, 'cd "$VAULT_PATH" && git add -A && git commit -q -m 뺌 && git ls-files', v)
                    self.assertEqual((code, "가/고칠.md" in out or "\\" in out, "\nkm-config.json" in out), (0, True, False), out)
                    code, out = self.sh(shell, SNAP, v)
                    self.assertEqual(code, 0, out)
                    ts = re.search(r"(?m)^스냅샷: km-reform-pre-(\S+)$", out).group(1)
                    self.assertEqual(self.sh(shell, MOVE, v)[0], 0)
                    self.assertEqual(self.sh(shell, BACK, v, TS=ts)[0], 0)
                    self.assertEqual(self.files(v)["km-config.json"], '{"a": 1}')
                    self.assertEqual(self.sh(shell, BACK, v, TS="old")[0], 0)
                    self.assertEqual(self.files(v)["km-config.json"], '{"a": 0}')

    def test_moving_never_overwrites_a_note(self):
        """같은 이름(대소문자나 한글 자모 꼴만 다른 것도)의 노트를 한 폴더로 모아도 글이 하나도 안 사라지고, 미리 보기와 실행이 같은 이름을 말한다"""
        code = next(b for b in re.findall(r"(?ms)^```python\n(.*?)^```", (ROOT / "skills/km-batch-python.md").read_text(encoding="utf-8")) if "def restructure(" in b)
        one, two = (unicodedata.normalize(form, "회의.md") for form in ("NFC", "NFD"))
        notes = {"가/A.md": "1", "나/a.md": "2", "가/" + one: "3", "나/" + two: "4", "다/메모.md": "5", "정리/메모.md": "6", "정리/그대로.md": "7", "정리/비킬.md": "8", "다/비킬.md": "9"}
        plan = dict.fromkeys(notes, "정리")
        plan.pop("정리/메모.md")
        plan["정리/비킬.md"] = "보관"                                    # 먼저 비켜 주는 자리에는 들어갈 수 있다
        v = self.vault("same-name", files=tuple(notes.items()))
        before = sorted(self.files(v).values())
        for dry in (True, False):
            r = subprocess.run([sys.executable, "-I", "-c", "%s\nrestructure(%r, dry_run=%r)" % (code, plan, dry)], cwd=str(v), env=self.env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(re.findall(r"(?m)^  \[같은 이름이 있어 안 옮김\] (.*) → ", r.stdout), ["나/a.md", "나/" + two, "다/메모.md"], (dry, r.stdout))
            self.assertEqual(sorted(self.files(v).values()), before)
        now = {unicodedata.normalize("NFC", p): text for p, text in self.files(v).items()}
        self.assertEqual({p: now[p] for p in now if p.startswith(("정리/", "보관/"))}, {"정리/A.md": "1", "정리/회의.md": "3", "정리/메모.md": "6", "정리/그대로.md": "7", "정리/비킬.md": "9", "보관/비킬.md": "8"})
        # 대소문자를 가리는 파일 시스템에서 Notes/x.md 와 notes/x.md 가 서로 다른 파일일 때도 덮어쓰지 않는다
        cs_probe = "import io, types, contextlib\n" + code + """
real_lstat = os.lstat
os.lstat = lambda p: types.SimpleNamespace(st_dev=1, st_ino=1 if p.startswith("Notes") else 2) if p in ("Notes/x.md", "notes/x.md") else real_lstat(p)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    restructure({"Notes/x.md": "notes"}, dry_run=True)
print(buf.getvalue(), end="")
"""
        r_cs = subprocess.run([sys.executable, "-I", "-c", cs_probe], cwd=str(v), env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(r_cs.returncode, 0, r_cs.stderr)
        self.assertIn("[같은 이름이 있어 안 옮김] Notes/x.md → notes/x.md", r_cs.stdout)
        cs_dir = self.top / "case-dir"
        (cs_dir / "Notes").mkdir(parents=True)
        try:
            (cs_dir / "notes").mkdir()
        except FileExistsError:
            pass
        else:
            self.put(cs_dir / "Notes/x.md", "대문자 폴더")
            self.put(cs_dir / "notes/x.md", "소문자 폴더")
            for dry in (True, False):
                r_fs = subprocess.run([sys.executable, "-I", "-c", "%s\nrestructure({'Notes/x.md': 'notes'}, dry_run=%r)" % (code, dry)], cwd=str(cs_dir), env=self.env, capture_output=True, text=True, timeout=30)
                self.assertEqual(r_fs.returncode, 0, r_fs.stderr)
                self.assertIn("[같은 이름이 있어 안 옮김] Notes/x.md → notes/x.md", r_fs.stdout)
            self.assertEqual(((cs_dir / "Notes/x.md").read_text(encoding="utf-8"), (cs_dir / "notes/x.md").read_text(encoding="utf-8")), ("대문자 폴더", "소문자 폴더"))
        # 파일 번호를 주지 않는 디스크에서도(번호가 모두 0) 덮지 않는다 · 하드링크로 이어진 짝의 자리도 덮지 않는다
        for name, files, link, moves, stopped in (
                ("번호가 모두 0", {"A/x.md": "가", "B/x.md": "나"}, None, {"A/x.md": "B"}, "A/x.md → B/x.md"),
                ("하드링크 자리", {"A/x.md": "가"}, ("A/x.md", "B/x.md"), {"A/x.md": "B"}, "A/x.md → B/x.md"),
                ("비운 노트의 하드링크 짝", {"A/x.md": "가", "C/x.md": "다"}, ("A/x.md", "B/x.md"), {"A/x.md": "Z", "C/x.md": "B"}, "C/x.md → B/x.md"),
                ("같은 폴더를 전체 경로로", {"A/x.md": "가", "C/x.md": "다"}, None, {"A/x.md": "나", "C/x.md": "{여기}/나"}, "C/x.md → {여기}/나/x.md"),
                ("같은 폴더를 링크로", {"A/x.md": "가", "C/x.md": "다", "나/그대로.md": "라"}, "나", {"A/x.md": "나", "C/x.md": "이음"}, "C/x.md → 이음/x.md")):
            for dry in (True, False):
                with self.subTest(name, dry=dry):
                    d = pathlib.Path(tempfile.mkdtemp(dir=str(self.top)))
                    for p, t in files.items():
                        self.put(d / p, t)
                    moves_here = {k: x.replace("{여기}", str(d)) for k, x in moves.items()}
                    if link == "나":
                        os.symlink("나", str(d / "이음"))
                    elif link:
                        (d / link[1]).parent.mkdir(parents=True)
                        os.link(str(d / link[0]), str(d / link[1]))
                    zero = "" if name != "번호가 모두 0" else "import types\nreal = os.lstat\nos.lstat = lambda p, **k: types.SimpleNamespace(st_mode=real(p, **k).st_mode, st_dev=0, st_ino=0)\n"
                    r0 = subprocess.run([sys.executable, "-I", "-c", "%s\n%srestructure(%r, dry_run=%r)" % (code, zero, moves_here, dry)], cwd=str(d), env=self.env, capture_output=True, text=True, timeout=30)
                    self.assertEqual(r0.returncode, 0, r0.stderr)
                    self.assertIn("[같은 이름이 있어 안 옮김] " + stopped.replace("{여기}", str(d)), r0.stdout)
                    self.assertEqual(r0.stdout.count("안 옮김"), 1)
                    left = [(pathlib.Path(w) / f).read_text(encoding="utf-8") for w, _, fs in os.walk(str(d)) for f in fs]
                    self.assertEqual(sorted(left), sorted(list(files.values()) + (["가"] if isinstance(link, tuple) else [])))
        # 몇 개만 옮길 때의 셸 줄
        line = re.search(r'(?m)^A="/path/to/your/vault/.*$', (ROOT / "skills/km-archive-reorganization.md").read_text(encoding="utf-8")).group(0)
        old, new = re.findall(r'[AB]="([^"]+)"', line)
        for shell in SHELLS:
            for a, b in (("나/a.md", "정리/a.md"), ("나/" + two, "정리/" + two), ("다/메모.md", "정리/메모.md"), ("나/a.md", "보관/%s.md" % shell), ("보관/%s.md" % shell, "나/a.md")):
                with self.subTest(shell=shell, to=b):
                    taken = (v / b).exists()
                    out = self.sh(shell, line.replace(old, str(v / a)).replace(new, str(v / b)), v)[1]
                    self.assertEqual(("같은 이름이 있어 안 옮김" in out, (v / a).exists()), (taken, taken), out)
                    self.assertEqual(sorted(self.files(v).values()), before)
                    if not taken and b.startswith("정리/"):               # 리눅스는 a.md 와 A.md 를 다른 파일로 봐서 옮겨진다 — 다음 셸도 같은 모습에서 시작하게 되돌린다
                        os.rename(v / b, v / a)

    A = "# 회의\n\n가 폴더의 회의. 예산은 다음 주에 정하고 담당은 민지가 맡는다.\n- [[예산]]\n"
    B = "# 회의\n\n나 폴더의 회의. 장소는 부산이고 숙소는 지훈이 찾는다.\n- [[부산]]\n"
    LONG = "# 긴 글\n\n" + "".join("%d번째 문단에는 낱말%d 과 이야기%d 가 있다.\n\n" % (i, i * 7, i * 13) for i in range(80))
    NOTES = (("가/회의 '26.md", A), ("정리/회의 '26.md", B), ("가/긴 글.md", LONG), ("가/제목만.md", "# 제목만\n"), ("가/빈 노트.md", ""), ("사람/민지.md", "---\ntype: person\nteam: 기획\n---\n"),
             ("가/짧은 글.md", "---\ntype: memo\ntags: [잡담, 임시, 옛분류]\ncreated: 2025-01-02\n---\n우유 사기\n- [가게](https://old.example.com/a/b/c?d=1)\n"),
             ("목차-MOC.md", "# 목차\n" + "".join("- [[노트%d]]\n" % i for i in range(20))))

    def tidy(self, v):
        """보통 정리: 모든 노트의 앞머리를 새 분류로 고치고, 링크를 새 자리로 바꾸고, 머리말과 꼬리말을 달고, 새 목차를 만든다"""
        for p in sorted(v.rglob("*.md")):
            if "_meta" not in p.parts:
                front, body = re.match(r"(?s)(?:---\n(.*?)---\n)?(.*)", p.read_text(encoding="utf-8")).groups()
                self.put(p, "---\nstatus: 정리됨\n%s---\n← [[정리-MOC|정리]]\n\n%s\n\n## 관련 노트\n- [[메인-MOC|전체 목록]]\n" % (re.sub(r"(?m)^(tags|created):.*", r"\1: 새분류", front or "type: note\n"), body.replace("[[", "[[정리/")))
        self.put(v / "정리/정리-MOC.md", "# 정리\n" + "".join("- [[%s]]\n" % p.stem for p in sorted(v.rglob("*.md"))))

    def after(self, shell, v, *steps):
        """스냅샷 → steps → 묶음 커밋 → 셈이 찍은 글"""
        ts = self.start(shell, v)
        for step in steps:
            step(v)
        self.assertEqual(self.sh(shell, 'git -C "$VAULT_PATH" add -A; git -C "$VAULT_PATH" commit -q --allow-empty -m "묶음 1"', v)[0], 0)
        code, out = self.sh(shell, COUNT, v, TS=ts)
        self.assertEqual(code, 0, out)
        return ts, out

    @staticmethod
    def moved(a, b):
        def go(v):
            (v / b).parent.mkdir(parents=True, exist_ok=True)
            os.replace(v / a, v / b)
        return go

    BLANK = "확인하지 못한 노트 2개 — 남아 있는지 사라졌는지 말할 수 없습니다. 열어서 확인해 주세요. (앞 20개)\n가/빈 노트.md — 본문에 견줄 글이 없음\n사람/민지.md — 본문에 견줄 글이 없음\n"

    def test_counting_is_quiet_after_an_ordinary_reform(self):
        """옮기기만 하면 빈 노트와 앞머리뿐인 노트까지 «모두 있습니다» · 모두 고치면 고친 수를 말하고, 견줄 글이 없는 둘만 이름을 말한다(앞머리뿐인 노트를 옮기고 고치면 옛 자리와 이어 볼 글이 없어, 새 자리는 새 목차와 함께 «새로 생긴 것»이 된다)"""
        for shell in SHELLS:
            for sub in ("", "내 볼트"):
                with self.subTest(shell=shell, sub=sub):
                    v = self.vault("quiet-%s-%s" % (shell, bool(sub)), sub, files=self.NOTES)
                    self.assertEqual(self.after(shell, v, self.moved("가/긴 글.md", "나/긴 글.md"), self.moved("사람/민지.md", "나/민지.md"))[1], "정리 전 노트 10개가 모두 있습니다. 새로 생긴 것은 없습니다.\n")
                    self.sh(shell, 'git -C "$VAULT_PATH" tag -d $(git -C "$VAULT_PATH" tag -l)', v)        # 같은 초에 태그를 또 만들 수 있게
                    out = self.after(shell, v, self.moved("나/민지.md", "사람/민지.md"), *(self.moved("가/" + n, "모음/" + n) for n in ("회의 '26.md", "제목만.md")), self.tidy)[1]
                    self.assertEqual(out, "정리 전 노트 10개 가운데 8개는 내용이 바뀌었습니다. 2개는 확인하지 못했습니다. 새로 생긴 것은 2개입니다.\n노트끼리의 링크가 빠진 것은 세지 않습니다. 볼트 안 그림과 프론트매터가 바뀐 것도 세지 않습니다.\n" + self.BLANK.replace("사람/민지", "나/민지"))

    def test_counting_names_the_note_that_is_gone(self):
        """덮어써진 노트는 이름이 남아 있으므로 내용으로 가린다 — 옮긴 것(가)이 아니라 덮인 것(정리)의 이름이 나오고, 찍힌 명령으로 글자까지 돌아온다. 덮인 것이 옮긴 것과 거의 같거나 그 옛 판이어도 같다"""
        name = "정리/회의 '26.md"
        for shell in SHELLS:
            for n, (under, more) in enumerate(((self.B, ()), (self.B, (self.tidy,)), (self.A.replace("민지", "지훈"), (self.tidy,)), (self.A[:self.A.index(" 담당은")] + "\n", (self.tidy,)))):
                with self.subTest(shell=shell, scene=n):
                    v = self.vault("gone-%s-%d" % (shell, n), files=[(p, under if p == name else text) for p, text in self.NOTES])
                    ts, out = self.after(shell, v, self.moved("가/회의 '26.md", name), *more)
                    self.assertRegex(out, r"^정리 전 노트 10개 가운데 .*1개는 글이 사라졌습니다\.")
                    self.assertRegex(out, r"(?m)^글이 사라진 노트 1개 — .*\n%s$" % re.escape(name))
                    self.assertEqual((self.BLANK in out, "모두 있습니다" in out), (bool(more), False), out)
                    back = next(x for x in out.split("\n") if x.startswith("(set -C;"))
                    here = self.files(v)
                    self.assertEqual(self.sh(shell, back, v)[0], 0)
                    found = {p: text for p, text in self.files(v).items() if p not in here}
                    self.assertEqual(found, {"되찾은 회의 '26.md": under})
                    self.put(v / "되찾은 회의 '26.md", "그 사이 고친 글")
                    self.assertNotEqual(self.sh(shell, back, v)[0], 0)                             # 있는 파일은 덮지 않는다
                    self.assertEqual(self.files(v), dict(here, **{"되찾은 회의 '26.md": "그 사이 고친 글"}))

    def test_counting_names_the_note_that_was_cut_short(self):
        cut = lambda part: lambda v: self.put(v / "가/긴 글.md", self.LONG[:int(len(self.LONG) * part)])
        gone, short = "\n가/긴 글.md\n하나만 되찾으려면", "\n가/긴 글.md — 글이 많이 줄어듦\n"
        twin, less = lambda v: (v / "다/긴 글.md").unlink(), "\n다/긴 글.md — 똑같은 글이던 노트가 줄었음 · 남은 노트도 내용이 바뀌었음\n"      # 남은 하나도 잘렸으면 «같은 글이 남아 있다»고 하지 않는다
        for shell in SHELLS:
            for n, (steps, said) in enumerate((((cut(0),), gone), ((cut(.3),), gone), ((cut(.7),), short), ((cut(.7), self.tidy), short), ((lambda v: (v / "가/긴 글.md").unlink(), self.tidy), gone), ((twin, cut(.7)), less))):
                with self.subTest(shell=shell, scene=n):
                    out = self.after(shell, self.vault("cut-%s-%d" % (shell, n), files=self.NOTES + ((("다/긴 글.md", self.LONG),) if twin in steps else ())), *steps)[1]
                    self.assertIn(said, out)
                    self.assertNotIn("모두 있습니다", out)

    def tally(self, name, notes, *steps):
        """셈만 친다 → (그대로 · 바뀜 · 사라짐 · 확인 못 함) · {이름이 나온 노트: 그 줄의 까닭} · 찍힌 글 · 종료"""
        v = self.vault(name, files=notes)
        self.assertEqual(self.sh("bash", 'git -C "$VAULT_PATH" tag t', v)[0], 0)
        for step in steps:
            step(v)
        r = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "scripts/km_reform_notes.py"), "count", "--vault", str(v), "--tag", "t"], env=self.env, capture_output=True, text=True, timeout=60)
        out, total = r.stdout + r.stderr, len(notes) + 2
        bins = tuple(int((re.search(r"(\d+)개는 " + w, out.split("\n")[0]) or "00")[1]) for w in ("그대로 있습니다", "내용이 바뀌었습니다", "글이 사라졌습니다", "확인하지 못했습니다"))
        if out.startswith("정리 전 노트 %d개가 모두 있습니다." % total):
            bins = (total, 0, 0, 0)
        self.assertEqual((sum(bins), "모두 있습니다" in out), (total, bins[0] == total), out)      # 넷을 더하면 정리 전 노트 · «모두»는 전부 그대로일 때만
        return bins, dict((x.split(" — ") + [""])[:2] for x in out.split("\n") if x.split(" — ")[0].endswith(".md")), out, r.returncode

    SITES = "".join("- https://%s.example.com/%d\n" % ("{0}", i) for i in range(8))
    MARKS = "# 읽을 것\n" + "".join("- [글 %d 제목](https://a.example.com/%d?q=1#t)\n" % (i, i) for i in range(12))
    PERSON = "---\ntype: person\nname: %s\nteam: 기획\n---\n"
    ODD = {"주소/지움.md": SITES.format("one"), "주소/덮임.md": SITES.format("two"), "주소/덮음.md": SITES.format("three"), "주소/고침.md": SITES.format("four"), "주소/제목 하나.md": "# 북마크\n" + SITES.format("five"),
           "북마크/모두 뗌.md": MARKS, "북마크/하나 뗌.md": "# 하나\n" + MARKS, "북마크/꼴만 바꿈.md": "# 꼴\n" + MARKS + "출처: https://a.example.com/원문.\n",
           "빈/그대로.md": "", "빈/지움.md": "", "빈/고침.md": " \n", "기호.md": "★ ★\n\n- [ ] \n", "그림.md": "![](그림/a.png)\n", "사람/민지.md": PERSON % "민지", "둘/하나.md": "글자까지 똑같은 두 노트", "둘/둘.md": "글자까지 똑같은 두 노트", "밖/링크.md": "링크로 바뀔 노트", "밖/폴더.md": "폴더로 바뀔 노트"}

    def test_counting_puts_every_note_in_one_of_four(self):
        """주소만 든 노트 · 기호만 든 노트 · 빈 노트가 없어지거나 덮여도, 바깥 주소가 빠져도 이름이 나온다. 글자까지 그대로면 아무 이름도 안 나온다"""
        self.assertEqual(self.tally("same", tuple(self.ODD.items()), *(self.moved(p, "모음/" + p) for p in self.ODD))[::3], ((20, 0, 0, 0), 0))

        def mess(v):
            for p in ("주소/지움.md", "주소/제목 하나.md", "빈/지움.md", "기호.md", "사람/민지.md", "밖/링크.md", "밖/폴더.md"):
                (v / p).unlink()
            self.put(v / "정리/제목 하나.md", "# 북마크\n\n새로 쓴 안내")                       # 제목 낱말이 같을 뿐인 새 노트
            self.put(v / "사람/지훈.md", self.PERSON % "지훈")                                     # 틀이 같을 뿐인 새 노트
            self.moved("주소/덮음.md", "주소/덮임.md")(v), self.moved("가/옮길.md", "그림.md")(v), self.moved("둘/둘.md", "둘/하나.md")(v)
            self.put(v / "주소/고침.md", "---\ntype: note\n---\n" + self.SITES.format("four") + "\n## 관련 노트\n")
            self.put(v / "북마크/모두 뗌.md", re.sub(r"\]\(.*\)", "]", self.MARKS))
            self.put(v / "북마크/하나 뗌.md", "# 하나\n" + self.MARKS.replace("(https://a.example.com/7?q=1#t)", ""))
            self.put(v / "북마크/꼴만 바꿈.md", "---\nsource: 'https://a.example.com/원문'\n---\n# 꼴\n" + re.sub(r"\[(.*)\]\((.*)\)", r"\1 <\2>", self.MARKS))
            self.put(v / "빈/고침.md", "---\ntype: note\n---\n")
            self.put(v.parent / "밖의 글.md", "볼트 밖의 글")
            os.symlink(v.parent / "밖의 글.md", v / "밖/링크.md")
            self.put(v / "밖/폴더.md/안.md", "폴더 안의 다른 글")
        bins, names, out, code = self.tally("odd", tuple(self.ODD.items()), mess)
        lost = "바깥 주소 %d개가 빠짐"
        self.assertEqual(names, dict(dict.fromkeys(("주소/지움.md", "주소/덮임.md", "주소/제목 하나.md", "밖/링크.md", "밖/폴더.md"), ""), **{"북마크/모두 뗌.md": lost % 12, "북마크/하나 뗌.md": lost % 1,
                                 "둘/둘.md": "똑같은 글이던 노트가 줄었음 · 같은 글은 다른 노트에 남아 있음", **dict.fromkeys(("빈/지움.md", "빈/고침.md", "기호.md", "그림.md", "사람/민지.md"), "본문에 견줄 글이 없음")}), out)
        self.assertEqual((bins, code), ((5, 4, 5, 6), 3), out)
        self.assertIn("새로 생긴 것은 3개입니다.", out)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root 는 권한 없는 파일도 읽는다")
    def test_counting_does_not_guess_what_it_cannot_read(self):
        """읽지 못한 노트가 있으면 — 그 노트도, 거기 있을지 모르는 다른 노트도 «사라졌다»고 하지 않는다. 다른 노트는 그대로 센다"""
        lock = lambda p: lambda v: (os.chmod(v / p, 0), self.addCleanup(os.chmod, v / p, 0o755))
        gone = lambda v: (v / "가/고칠.md").unlink()
        why = "읽지 못한 노트가 있어 모름(%s)"
        for n, (steps, names) in enumerate((((lock("가/고칠.md"),), {"가/고칠.md": "읽지 못함"}), ((self.moved("가/고칠.md", "나/고칠.md"), lock("나/고칠.md")), {"가/고칠.md": why % "나/고칠.md"}),
                                           ((lock("다"), gone), {"다/속.md": "읽지 못함", "가/고칠.md": why % "다/속.md"}))):
            with self.subTest(scene=n):
                bins, got, out, code = self.tally("dark-%d" % n, (("다/속.md", "다른 폴더의 글"),), *steps)
                self.assertEqual((got, bins, code), (names, (3 - len(names), 0, 0, len(names)), 3), out)

    def test_counting_stops_when_the_four_do_not_add_up(self):
        """나눈 것이 정리 전 노트와 맞지 않으면(대본의 잘못) 센 것으로 치지 않는다"""
        spec = importlib.util.spec_from_file_location("km_reform_notes", ROOT / "scripts/km_reform_notes.py")
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        v = self.vault("sum")
        self.assertEqual(self.sh("bash", 'git -C "$VAULT_PATH" tag t; printf 꼬리말 >> "$VAULT_PATH/가/고칠.md"', v)[0], 0)
        self.assertEqual(tool.count(str(v), "t")["edited"], 1)
        pair = tool.pair
        for name, broken in (("잃어버림", lambda *a: pair(*a) and {}), ("두 번 셈", lambda *a: dict(pair(*a), **{"가/고칠.md": "나/옮길.md"}))):
            with self.subTest(name):
                tool.pair = broken
                with self.assertRaises(tool.Unmeasured):
                    tool.count(str(v), "t")

    def test_never_says_all_there_when_it_could_not_count(self):
        """대본이나 python3 이 없거나 도중에 죽으면 — 정리는 시작하지 않고(태그도 안 만듦), 셈은 «모두 있다»고 하지 않는다. 플러그인으로도 프로젝트에만 깔아도 대본을 찾는다"""
        tool = (ROOT / "scripts/km_reform_notes.py").read_text(encoding="utf-8")
        for shell in SHELLS:
            v = self.vault("where-" + shell)
            place, home = self.top / ("프로젝트-" + shell), self.top / ("집-" + shell)
            place.mkdir(), home.mkdir()
            cases = [("대본 없음", lambda: None, False)]
            cases += [("프로젝트", lambda: self.put(place / ".claude/scripts/km_reform_notes.py", tool), True), ("캐시", lambda: (shutil.rmtree(place / ".claude"), self.put(home / ".claude/plugins/cache/m/km/2.0.9/scripts/km_reform_notes.py", "raise SystemExit(9)"), self.put(home / ".claude/plugins/cache/m/km/2.0.10/scripts/km_reform_notes.py", tool)), True)]
            cases += [("설정 자리를 옮긴 컴퓨터", lambda: (shutil.rmtree(home / ".claude"), self.put(home / "옮긴 설정/plugins/cache/m/km/2.0.3/scripts/km_reform_notes.py", tool), {"CLAUDE_CONFIG_DIR": str(home / "옮긴 설정")})[-1], True)]
            for n, end in enumerate(("exit 127", "exit 1", "kill -9 $$", "echo 정리 전 노트 9개가; exit 9")):
                def fake(n=n, end=end):
                    self.put(home / ("bin%d" % n) / "python3", "#!/bin/sh\n%s\n" % end)
                    os.chmod(home / ("bin%d" % n) / "python3", 0o755)
                    return {"PATH": "%s:%s" % (home / ("bin%d" % n), self.env["PATH"])}
                cases.append((end, fake, False))
            for name, make, works in cases:
                with self.subTest(shell=shell, case=name):
                    extra = make()
                    extra = extra if isinstance(extra, dict) else {}
                    run = lambda code, **more: self.sh(shell, code, v, root="", cwd=place, HOME=str(home), **dict(extra, **more))
                    marks = self.marks(v)
                    code, out = run(SNAP)
                    if works:
                        self.assertEqual(code, 0, out)
                        self.assertIn("정리 전 노트 2개가 모두 있습니다", run(COUNT, TS=re.search(r"(?m)^스냅샷: km-reform-pre-(\S+)$", out).group(1))[1])
                        self.sh(shell, 'git -C "$VAULT_PATH" tag -d $(git -C "$VAULT_PATH" tag -l)', v)
                    else:
                        self.assertNotEqual(code, 0, out)
                        self.assertIn("확인하지 못해 멈춥니다", out)
                        self.assertEqual(self.marks(v), marks)
                        out = run(COUNT, TS="1")[1]
                        self.assertIn("노트를 세지 못했습니다", out)
                        self.assertNotIn("모두 있습니다", out)
            out = self.sh(shell, COUNT, v, TS="없는-때")[1]
            self.assertIn("노트를 세지 못했습니다", out)
            self.assertNotIn("모두 있습니다", out)

    def test_leaves_out_every_note_a_rollback_cannot_bring_back(self):
        """git 이 무시하는 것 · 안쪽의 다른 저장소(하위 모듈) · 링크 · 고침을 안 보게 한 것(skip-worktree) — 뺀다고 한 노트만 두고 모두 고치고 옮긴 뒤 되돌리면, 볼트 안팎의 노트가 글자까지 돌아온다"""
        make = """cd "$VAULT_PATH" && printf '비공개/\n.obsidian/\n' > .gitignore && mkdir -p 비공개 .obsidian/plugins/a 표시 && echo 일기 > 비공개/일기.md && echo 아님 > .obsidian/plugins/a/README.md
echo 숨긴 > 표시/숨긴.md && echo 옛 > 표시/고친.md
for D in 안쪽 "$VAULT_PATH-원본"; do mkdir -p "$D" && echo 안쪽 글 > "$D/안쪽.md" && git -C "$D" init -q && git -C "$D" add -A && git -C "$D" commit -q -m 안; done
git -c protocol.file.allow=always submodule --quiet add "$VAULT_PATH-원본" 모듈
mkdir -p "$VAULT_PATH-밖" && echo 밖의 글 > "$VAULT_PATH-밖/밖.md" && ln -s "$VAULT_PATH-밖" 이은폴더 && ln -s "$VAULT_PATH-밖/밖.md" 이은노트.md && ln -s 가 바로가기
git add -A 2>/dev/null; git commit -q -m 갈래; git update-index --skip-worktree 표시/숨긴.md 표시/고친.md && echo 새로 고친 > 표시/고친.md"""
        first = {"비공개/일기.md"}
        other = {"안쪽/안쪽.md", "모듈/안쪽.md", "이은폴더/밖.md", "이은노트.md", "표시/숨긴.md", "표시/고친.md"}
        for shell in SHELLS:
            with self.subTest(shell=shell):
                v = self.vault("kinds-" + shell, files=[("더/%02d.md" % n, "노트 %d" % n) for n in range(3)])
                code, out = self.sh("bash", make, v)
                self.assertEqual(code, 0, out)
                whole = lambda: {str(p.relative_to(self.top)): p.read_text(encoding="utf-8") for d in (v, *self.top.glob(v.name + "-*")) for p in sorted(d.rglob("*.md")) if p.is_file() and ".git" not in p.parts}
                before = whole()
                code, out = self.sh(shell, SNAP, v)
                self.assertEqual(code, 0, out)
                one, two = out.split("git 이 무시하는 노트 1개는 이번 정리에서 뺍니다")[1].split("되돌려도 돌아오지 않는 노트 6개도 이번 정리에서 뺍니다")
                self.assertEqual((set(one.strip().split("\n")[1:]), set(two.strip().split("\n")[1:])), (first, other), out)
                ts = re.search(r"(?m)^스냅샷: km-reform-pre-(\S+)$", out).group(1)
                spared = {os.path.realpath(v / p) for p in first | other}
                for n, p in enumerate(p for p in sorted(v.rglob("*.md")) if ".obsidian" not in p.parts and "_meta" not in p.parts and os.path.realpath(p) not in spared):
                    self.put(p, p.read_text(encoding="utf-8") + "꼬리말")
                    self.moved(p, "새 폴더/%d.md" % n)(v)
                self.assertEqual(self.sh(shell, 'git -C "$VAULT_PATH" add -A; git -C "$VAULT_PATH" commit -q -m 묶음', v)[0], 0)
                self.assertNotEqual(whole(), before)
                self.assertEqual(self.sh(shell, BACK, v, TS=ts)[0], 0)
                self.assertEqual(whole(), before)

    def test_stops_at_files_git_was_told_not_to_watch(self):
        """assume-unchanged 로 둔 파일은 «커밋하지 않은 것»에 안 나오는데 되돌리면 커밋한 내용으로 바뀐다 — 고쳤든 안 고쳤든 시작하지 않고, 말한 대로 하면 고친 것이 남는다"""
        for sub in ("", "내 볼트"):
            for shell in SHELLS:
                with self.subTest(sub=sub, shell=shell):
                    v = self.vault("watch-%s-%s" % (bool(sub), shell), sub)
                    self.assertEqual(self.sh(shell, 'cd "$VAULT_PATH" && git update-index --assume-unchanged 가/고칠.md 가/옮길.md', v)[0], 0)
                    self.put(v / "가/고칠.md", "커밋 안 한 고침")
                    before, marks = self.files(v), self.marks(v)
                    code, out = self.sh(shell, SNAP, v)
                    self.assertNotEqual(code, 0, out)
                    self.assertIn("(assume-unchanged)이 2개 있어 멈춥니다", out)
                    self.assertIn("\n가/고칠.md\n가/옮길.md\n", out)
                    self.assertEqual((self.files(v), self.marks(v)), (before, marks))
                    undo = re.search(r"(git update-index --no-assume-unchanged -- )'<파일>'", out).group(1)
                    self.assertEqual(self.sh(shell, 'cd "$VAULT_PATH" && %s가/고칠.md && %s가/옮길.md' % (undo, undo), v)[0], 0)
                    self.assertIn("커밋하지 않은 것이 1개 있어 멈춥니다", self.sh(shell, SNAP, v)[1])
                    self.assertEqual(self.sh(shell, 'git -C "$VAULT_PATH" commit -q -a -m 고침', v)[0], 0)
                    ts = self.start(shell, v)
                    self.assertEqual(self.sh(shell, MOVE, v)[0], 0)
                    self.assertEqual(self.sh(shell, BACK, v, TS=ts)[0], 0)
                    after = self.files(v)
                    self.assertEqual({p: after[p] for p in before}, before)
                    # Obsidian 창 배치 파일에 붙은 표시로는 멈추지 않고, 토큰이 들어 있을 수 있는 파일이면 커밋하라고만 하지 않는다
                    v = self.vault("window-%s-%s" % (bool(sub), shell), sub, files=((".obsidian/workspace.json", "{}"), ("km-config.json", "{}")))
                    self.assertEqual(self.sh(shell, 'cd "$VAULT_PATH" && git update-index --assume-unchanged .obsidian/workspace.json', v)[0], 0)
                    self.put(v / ".obsidian/workspace.json", '{"창": 1}')
                    self.start(shell, v)
                    self.assertEqual(self.sh(shell, 'cd "$VAULT_PATH" && git update-index --assume-unchanged km-config.json', v)[0], 0)
                    self.put(v / "km-config.json", '{"token": "ntn_FAKE"}')
                    code, out = self.sh(shell, SNAP, v)
                    self.assertNotEqual(code, 0, out)
                    self.assertIn("(assume-unchanged)이 1개 있어 멈춥니다", out)
                    self.assertIn("커밋하면 안 되는 파일(토큰이 들어 있을 수 있음): km-config.json", out)
                    self.assertNotIn("ntn_FAKE", out)

    def test_the_whole_list_of_left_out_notes(self):
        """스무 개가 넘으면 전부 보는 명령이 함께 찍히고, 묶음을 커밋한 뒤에 쳐도 같은 목록이 나온다"""
        for shell in SHELLS:
            with self.subTest(shell=shell):
                v = self.vault("many-" + shell, files=((".gitignore", "비공개/\n"),))
                names = ["비공개/%02d 일기.md" % n for n in range(25)]
                for p in names:
                    self.put(v / p, "git 이 모르는 노트")
                code, out = self.sh(shell, SNAP, v)
                self.assertEqual((code, out.count("일기.md")), (0, 20), out)
                self.assertIn("git 이 무시하는 노트 25개는 이번 정리에서 뺍니다", out)
                every = re.search(r"(?m)^빼는 노트 전부 보기: (.*)$", out).group(1)
                self.assertEqual(self.sh(shell, MOVE, v)[0], 0)
                self.assertEqual(self.sh(shell, every, v), (0, "\n".join(names) + "\n"))

    def test_the_whole_list_of_gone_notes(self):
        """덮인 노트가 스무 개를 넘으면 전부 보는 명령이 함께 찍히고, 치면 이름이 모두 나온다"""
        names = ["정리/%02d 회의's.md" % n for n in range(25)]
        for shell in SHELLS:
            with self.subTest(shell=shell):
                v = self.vault("much-" + shell, files=[x for n, p in enumerate(names) for x in ((p, "부산 숙소 %d" % n), (p.replace("정리/", "가/"), "예산 담당 %d" % (n + 100)))])
                ts, out = self.after(shell, v, *(self.moved(p.replace("정리/", "가/"), p) for p in names))
                self.assertIn("정리 전 노트 52개 가운데 27개는 그대로 있습니다. 25개는 글이 사라졌습니다.", out)
                self.assertEqual([x for x in out.split("\n") if x in names], names[:20])
                every = re.search(r"(?m)^이름 전부 보기: (.*)$", out).group(1)
                code, out = self.sh(shell, every, v)
                self.assertEqual((code, [x for x in out.split("\n") if x in names]), (3, names), out)
                self.assertNotIn("이름 전부 보기", out)

    def test_a_big_tidy_by_talk_takes_the_same_snapshot(self):
        """대화로 부탁한 큰 정리(/km:knowledge-manager)도 ① 부터 하고, 멈추면 시작하지 않고, 끝나면 세고, 되돌리기는 ⑥ 으로 — 글이 그렇게 적혀 있는지만 본다"""
        for rel, first in (("commands/knowledge-manager.md", "Phase R0-R5 실행"), ("skills/km-archive-reorganization.md", "## Phase R0")):
            text = (ROOT / rel).read_text(encoding="utf-8")
            line = next(x for x in text.splitlines() if "«① 스냅샷» 블록" in x)
            self.assertLess(text.index("«① 스냅샷» 블록"), text.index(first), rel)
            for word in ("commands/reform.md", "멈추면", "스냅샷 없이 시작하지 않", "«③-1 사라진 노트 확인»", "«⑥ 롤백»"):
                self.assertIn(word, line, rel)
        self.assertRegex(text, r"(?m)^\| `restructure\.py` .*같은 이름이 있으면 옮기지 않")
        for part in (text, (ROOT / "skills/km-batch-python.md").read_text(encoding="utf-8")):
            self.assertRegex(part, "«이번 정리에서 뺍니다»라고 한 노트.*대상에서")

    def test_every_way_to_save_says_not_to_overwrite(self):
        """저장하는 길의 글마다 «있는 노트를 덮지 않는다»가 적혀 있는지만 본다"""
        for rel, words in (("agents/knowledge-manager.md", "**있는 노트를 덮지 않는다**"), ("skills/km-workflow.md", "**있는 노트를 덮지 않는다**"), ("skills/km-export-formats.md", "**있는 노트를 덮지 않는다**"),
                           ("commands/knowledge-manager.md", "«이미 있음»이 나온 것은 여기로 오지 않는다"), (".agent/skills/km-workflow/SKILL.md", "같은 이름의 노트가 있는데 그대로 저장 = 잘못된 동작"),
                           (".agent/skills/km-workflow/SKILL.md", "고쳐 달라고 한 때는 예외"), (".agent/skills/km-social-media/SKILL.md", "**있는 노트를 덮지 않는다**")):
            with self.subTest(rel):
                self.assertIn(words, (ROOT / rel).read_text(encoding="utf-8"))

    def test_never_takes_the_snapshot_of_another_folder(self):
        """볼트 자리를 안 적거나 틀리게 적고 치면, 지금 있는 폴더의 저장소에 태그를 남기고 지나가지 않는다"""
        for shell in SHELLS:
            here = self.vault("elsewhere-" + shell)
            marks = self.marks(here)
            for place in ("", self.top / "없는 볼트"):
                with self.subTest(shell=shell, place=str(place)):
                    code, out = self.sh(shell, SNAP, place, cwd=here)
                    self.assertNotEqual(code, 0, out)
                    self.assertIn("볼트 폴더를 모릅니다", out)
                    self.assertEqual(self.marks(here), marks)

    def test_later_blocks_stop_without_the_vault(self):
        """뒤 블록에 TS 만 적고 볼트 자리를 빠뜨리거나 틀리면, 지금 있는 폴더를 볼트로 보지 않고 멈춘다 — 노트가 사라졌는데 «모두 있습니다»라고 하지 않는다"""
        for shell in SHELLS:
            v = self.vault("no-place-" + shell, files=(("나/그대로.md", "그대로 둔 글"),))
            ts = self.after(shell, v, lambda v: (v / "가/고칠.md").unlink())[0]
            before = self.files(v), self.marks(v)
            for place in ("", self.top / "없는 볼트"):
                for head, nth in (("③-1 사라진 노트 확인", 0), ("④ 링크 게이트", 0), ("⑤ 리포트", 0), ("⑥ 롤백", 0), ("⑥ 롤백", 1), ("3. check", 0), ("3. check", 1)):
                    with self.subTest(shell=shell, place=str(place), block=head, nth=nth):
                        code, out = self.sh(shell, block(head, nth), place, cwd=v / "나", TS=ts)
                        self.assertEqual((code != 0, out), (True, "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요.\n"))
                self.assertEqual((self.files(v), self.marks(v)), before)

    def test_not_a_git_vault(self):
        v = self.top / "plain"
        self.put(v / "가.md", "글")
        for shell in SHELLS:
            code, out = self.sh(shell, SNAP, v)
            self.assertNotEqual(code, 0, out)
            self.assertIn("git 이 아닙니다", out)
            self.assertIn("커밋하면 안 되는 파일(토큰이 들어 있을 수 있음): km-config.json .mcp.json", out)
            self.assertEqual(self.files(v), {"가.md": "글"})

    def test_the_plan_can_name_left_out_folders(self):
        """계획서에 뺀 폴더를 따로 적게 하는 줄이 가리키는 명령 — 폴더 이름은 나오고 설정의 다른 값은 안 나온다"""
        way = re.search(r"`(python3 -I -B \"\$KM_INDEX\" exclude list [^`]*)`", TEXT).group(1)
        first = "\n".join(block("⑦ 로컬 본문 색인 자동 갱신").splitlines()[:3])
        v = self.vault("left-out", files=(("90-정답/답.md", "답"),))
        self.put(v / "km-config.json", json.dumps({"storage": {"notion": {"token": "ntn_FAKE"}}, "search": {"excludeDirs": ["90-정답"]}}, ensure_ascii=False))
        for shell in SHELLS:
            code, out = self.sh(shell, first + "\n" + way, v)
            self.assertEqual(code, 0, out)
            self.assertIn("90-정답", out)
            self.assertNotIn("ntn_FAKE", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
