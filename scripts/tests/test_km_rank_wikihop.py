"""위키링크 한 걸음 순위 보강(--rank-wikihop · KM_RANK_WIKIHOP · 기본 꺼짐) — 볼트 없는 가짜 L 로 규칙만 본다."""
import importlib.util
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("km_cli_stage_wh", HERE / "km_cli_stage.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)


class FakeL:
    def __init__(self, out, back):
        self.out, self.back = out, back

    def outlinks(self, rel):
        return self.out.get(rel, [])

    def backlinks(self, rel):
        return self.back.get(rel, [])


class RankWikihop(unittest.TestCase):
    def test_default_off(self):
        old = os.environ.pop("KM_RANK_WIKIHOP", None)
        try:
            a, _ = S.parse_args(["--query", "q"])
            self.assertFalse(S.switch_on(a["rank_wikihop"], "KM_RANK_WIKIHOP"))
            a, _ = S.parse_args(["--query", "q", "--rank-wikihop", "on"])
            self.assertTrue(S.switch_on(a["rank_wikihop"], "KM_RANK_WIKIHOP"))
        finally:
            if old is not None:
                os.environ["KM_RANK_WIKIHOP"] = old

    def test_two_seed_neighbours_join_by_equal_rrf(self):
        L = FakeL({"a.md": ["x.md", "b.md"], "b.md": ["x.md"], "c.md": ["y.md"]},
                  {"a.md": ["z.md"], "c.md": ["z.md"]})
        rank, state = S.rank_wikihop(["a.md", "b.md", "c.md"], L)
        # x: a·b 가 가리킴(2) · z: a·c 로 링크(2) · y: 1 이라 빠짐 · b 는 이미 순위에 있어 이웃 아님
        self.assertEqual(state, "on(2)")
        self.assertEqual(rank, ["a.md", "x.md", "b.md", "z.md", "c.md"])

    def test_single_seed_neighbour_does_not_enter(self):
        rank, state = S.rank_wikihop(["a.md", "b.md"], FakeL({"a.md": ["x.md"]}, {}))
        self.assertEqual((rank, state), (["a.md", "b.md"], "none(0)"))

    def test_cap_five(self):
        seeds = ["s%d.md" % i for i in range(3)]
        out = {s: ["n%d.md" % j for j in range(8)] for s in seeds}
        rank, state = S.rank_wikihop(seeds, FakeL(out, {}))
        self.assertEqual(state, "on(5)")
        self.assertEqual(len(rank), 8)

    def test_no_vault_keeps_rank(self):
        self.assertEqual(S.rank_wikihop(["a.md"], None), (["a.md"], "skip(no-vault)"))


if __name__ == "__main__":
    unittest.main()
