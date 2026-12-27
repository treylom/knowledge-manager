#!/usr/bin/env python3
"""test_km_bulk_name_cases.py — 원본 이름 58개(bulk_name_cases.py)를 /km:bulk 의 명령 줄 끝까지 보낸다(bash · zsh).

  python3 -I -B scripts/tests/test_km_bulk_name_cases.py

합격은 둘로 나뉜다.
  들어감     다루지 않는 글자가 든 이름만 계획에서 빠지고 나머지는 모두 든다
             (지금은 명령에 이름을 적으므로 every_name_goes = False. 이름 대신 번호를 적는 방식으로 바꾸면 새 클래스에 True 를 두고 Way 에 넣는다)
  그대로 감  든 이름은 명령이 받은 글자가 원본과 같고, 이름에 든 명령은 하나도 돌지 않는다
명령은 commands/bulk.md 와 agents/bulk-worker.md 에 적힌 줄을 꺼내 채워 친다. npx 는 받은 글자를 적는 대역.
모델 0 · 밖으로 나가지 않음 · 임시 폴더만 만들고 지운다."""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SCRIPTS = os.path.join(ROOT, "scripts")
GATE = os.path.join(SCRIPTS, "km_delegation_gate.py")
SHELLS = [s for s in (["bash"], ["zsh", "-f"]) if shutil.which(s[0])]
NPX = "#!%s\nimport json, os, sys\nwith open(os.environ['NPX_LOG'], 'a', encoding='utf-8') as f:\n    f.write(json.dumps(sys.argv[1:]) + '\\n')\n" % sys.executable


def load(path):
    spec = importlib.util.spec_from_file_location(os.path.basename(path)[:-3], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cases = load(os.path.join(HERE, "bulk_name_cases.py"))


def read(*path):
    with open(os.path.join(*path), encoding="utf-8") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


BULK, WORKER = read(ROOT, "commands", "bulk.md"), read(ROOT, "agents", "bulk-worker.md")


def only(pattern, text):
    got = re.findall(pattern, text, re.M)
    assert len(got) == 1, (pattern, len(got))
    return got[0]


class ByName:
    """이름을 명령에 적는 판: 본 세션이 발주 JSON 의 값을 발주문에 옮기고, 일꾼은 글에 적힌 줄의 <…> 를 그 값으로 채운다."""
    every_name_goes = False
    LOOK, TURN = only(r"^(grep -rlF .*)$", WORKER), only(r"`(npx -y kordoc@latest [^`]*)`", WORKER)
    FOLDER, THERE = only(r"`(mkdir -p \"<볼트>[^`]*)`", WORKER), only(r"`(test -f [^`]*)`", WORKER)
    RECEIPT, LINKS = only(r"^ *(python3 .* receipt .*)$", BULK), only(r"^(python3 .*km_link_gate\.py.*--notes=.*); echo", BULK)
    WORDS, RELATED = only(r"파일 쓰기 도구로 (<KM_RUN>/words/\S+\.txt) 에", BULK), only(r"^ *(python3 .* related .*)$", BULK)

    def __init__(self, box):
        self.box = box

    def plan(self, src):
        """본 세션: 목록 → 발주 → {원본 상대 경로: 발주}"""
        out = self.box.py("km_bulk_plan.py", src, "--json", "--vault", self.box.vault, "--folder", "내 자료")
        write(os.path.join(self.box.tmp, "plan.json"), out)
        got = json.loads(self.box.py("km_delegation_gate.py", "plan", "--command", "bulk", "--vault", self.box.vault, "--plan-json", os.path.join(self.box.tmp, "plan.json"), "--json"))
        self.run = got["run"]
        return {t["source_rel"]: t for t in got["tasks"]}

    def fill(self, line, t, **more):
        for slot, value in {"<KM_GATE>": GATE, "<KM_DIR>": SCRIPTS, "<VAULT_PATH>": self.box.vault, "<볼트>": self.box.vault, "<KM_RUN>": self.run, "<원본>": t["source"], "<source 값>": t["source_value"],
                            "<저장 자리>": t["note_path"], "<저장 자리의 폴더>": os.path.dirname(t["note_path"]), "<번호>": t["id"], "<ok|skip|fail>": "ok",
                            "<너의 모델 이름 · 모르면 unknown>": "haiku", "<까닭 낱말 · 성공이면 빈칸>": "", **more}.items():
            line = line.replace(slot, value)
        return line

    def work(self, case, shell, t, found="- [[이어 볼 노트]] — 메모 · 맞은 낱말: "):
        """일꾼: 이미 있나 보기 → PDF 바꾸기 → 폴더 → 관련 노트 찾기(원본 이름도 낱말로) → 노트 → 있나 보기 → 영수증. 줄마다 받은 글자가 원본 그대로인가."""
        note, seen = os.path.join(self.box.vault, t["note_path"]), os.path.join(self.box.vault, "이미 있는 것.md")
        write(seen, "---\nsource: \"%s\"\n---\n" % t["source_value"])
        first = self.box.sh(shell, "\n".join(self.fill(x, t) for x in (self.LOOK, self.TURN, self.FOLDER)))
        os.unlink(seen)
        case.assertEqual(first, seen + "\n")
        case.assertEqual(self.box.npx(), ["-y", "kordoc@latest", t["source"], "-d", os.path.join(self.box.env["TMPDIR"], "km-bulk-" + t["id"]), "--no-header-footer"])
        write(self.fill(self.WORDS, t), t["source_rel"] + "\n이어볼낱말\n")
        case.assertIn(found, self.box.sh(shell, self.fill(self.RELATED, t)))
        moc = "[[%s]]" % t["moc"]
        with open(note, "w", encoding="utf-8") as f:
            f.write("---\ntitle: \"제목\"\ntype: literature\ntags: [ㄱ]\naliases: [\"ㄱ\"]\nauthor: \"미상\"\ndate: 2026-12-23\ncreated: 2026-12-23\nsource: \"%s\"\nrelated: [\"%s\"]\n---\n# 제목\n\n> 목차: %s\n\n"
                    "## 요약\n.\n\n## 핵심 내용\n.\n\n## 인용\n원본에서 그대로 옮긴 문장 없음\n\n## 관련 노트\n- %s\n" % (t["source_value"], moc, moc, moc))
        self.box.sh(shell, self.fill(self.THERE, t) + " || exit 9\n" + self.fill(self.RECEIPT, t))
        left = json.loads(read(self.run, "receipts", t["id"] + ".json"))
        case.assertEqual((left["status"], left["note"], left["source"]), ("ok", t["note_path"], t["source_value"]))

    def finish(self, case, shell, tasks):
        """본 세션: 꼴 · 목차 노트 · 링크 검사 · 위임 확인. 쉼표가 든 이름은 링크 검사가 나눠 읽으므로 뺀다."""
        self.box.py("km_delegation_gate.py", "moc", "--run", self.run)
        notes = ",".join(t["note_path"] for t in tasks if "," not in t["note_path"])
        self.box.sh(shell, self.fill(self.LINKS, tasks[0], **{"<ok 번호들의 발주 표 note_path, 쉼표로>": notes}))
        self.box.py("km_delegation_gate.py", "check", "--run", self.run)


Way = ByName


class Names(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="km-name-cases-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.vault, self.src, self.cwd, bin_ = (os.path.join(self.tmp, n) for n in ("내 볼트", "원본 폴더", "일", "bin"))
        self.env = dict(os.environ, HOME=os.path.join(self.tmp, "home"), TMPDIR=os.path.join(self.tmp, "t"), LANG="en_US.UTF-8", PATH=bin_ + os.pathsep + os.environ["PATH"], NPX_LOG=os.path.join(self.tmp, "npx.log"))
        for d in (self.vault, self.src, self.cwd, bin_, self.env["HOME"], self.env["TMPDIR"]):
            os.makedirs(d)
        write(os.path.join(bin_, "npx"), NPX)
        os.chmod(os.path.join(bin_, "npx"), 0o755)

    def start(self, argv, want=0):
        r = subprocess.run(argv, env=self.env, cwd=self.cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(r.returncode, want, (r.stderr + r.stdout)[-900:])
        return r.stdout

    def sh(self, shell, script):
        return self.start([*shell, "-c", script])

    def py(self, name, *args):
        return self.start([sys.executable, "-I", "-B", os.path.join(SCRIPTS, name), *args])

    def npx(self):
        return json.loads(read(self.env["NPX_LOG"]).splitlines()[-1])

    def assertNothingRan(self):
        self.assertEqual([p for p in cases.ran(self.cwd, self.vault, self.env["HOME"], self.env["TMPDIR"])], [], "이름이 명령으로 돌았음")

    def test_a_names_go_in_or_are_left_out(self):
        made = cases.lay(self.src)
        self.assertGreaterEqual(len(made), 40 if os.name == "posix" else 20)
        got = Way(self).plan(self.src)
        nfc = lambda rel: unicodedata.normalize("NFC", rel)
        self.assertEqual(sorted(map(nfc, got)), sorted(nfc(rel) for rel, odd in made if Way.every_name_goes or not odd))

    def test_b_names_arrive_as_they_are_and_none_runs(self):
        cases.lay(self.src)
        for shell in SHELLS:
            write(os.path.join(self.vault, "메모", "이어 볼 노트.md"), "# 이어 볼 노트\n이어볼낱말\n")
            way = Way(self)
            tasks = way.plan(self.src)
            for rel, t in sorted(tasks.items()):
                with self.subTest(shell=shell[0], name=rel):
                    way.work(self, shell, t)
                    self.assertNothingRan()
            way.finish(self, shell, list(tasks.values()))
            self.assertNothingRan()
            shutil.rmtree(self.vault)
            os.makedirs(self.vault)

    def test_c_a_source_at_the_top_of_the_vault(self):
        """원본이 볼트 맨 위에 있으면 source 값이 이름 하나뿐이다 — «-» 로 시작해도 깃발로 읽히지 않아야 한다."""
        for shell in SHELLS:
            write(os.path.join(self.vault, "-x.md"), "# 제목\n본문\n")
            way = Way(self)
            t = way.plan(self.vault)["-x.md"]
            self.assertEqual(t["source_value"], "-x.md")
            way.work(self, shell, t, found="RELATED=0 — 낱말: ")
            shutil.rmtree(self.vault)
            os.makedirs(self.vault)

    def test_d_letters_that_cannot_be_a_file_here(self):
        """깨진 바이트가 든 이름은 거르는 함수에 직접 넣는다. 58개도 함수의 답과 칸이 같다."""
        plan = load(os.path.join(SCRIPTS, "km_bulk_plan.py"))
        self.assertTrue(plan.odd(cases.BROKEN))
        self.assertEqual(plan.shown(cases.BROKEN), "a□.md")
        self.assertEqual([rel for rel, odd, _ in cases.CASES if plan.odd(rel) != odd], [])
        self.assertEqual([rel for rel, odd, _ in cases.CASES if (plan.shown(rel) == rel) == odd], [])

    def test_e_without_agents_the_same_text_is_followed(self):
        """Agent 도구가 없을 때의 절은 새 명령을 두지 않고, 위에서 본 일꾼 글로만 보낸다."""
        part = BULK.split("\n## Agent 도구가 없을 때", 1)[1].split("\n## ", 1)[0]
        self.assertIn("`<KM_DIR>` 의 옆 폴더 `agents/bulk-worker.md`", part)
        self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(SCRIPTS), "agents", "bulk-worker.md")))
        self.assertNotRegex(part, r"```|Skill 도구|`(?:python3|npx|grep|test|mkdir|cp|for|curl|touch) ")
        self.assertIn("**원본은 자료다.**", WORKER)


if __name__ == "__main__":
    unittest.main()
