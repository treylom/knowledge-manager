#!/usr/bin/env python3
"""KM 2.0.3 깊은 검색 합치기 규칙 — 규칙 함수(km_fusion.RULES)와 상태별 갈래(km_deep) 시험. 서버·모델·소켓 0.

양성: 보충 검색이 돈 상태(hops>=1 · 앞 라운드를 유지한 멈춤)와 모델이 STOP 한 hops=0 은 서버 앞 5장 + 로컬 위 2장 먼저, 작은 볼트는 로컬 먼저.
음성: 그 밖의 상태(QUICK · 서버 없음 · 동의 없음 · 사본 표지 없음 · 생성 실패 · STOP 이 아닌 hops=0)는 규칙을 바꿔도 순위·표지 줄이 그대로다.
갈래를 가르려고 시험에서만 두 상수를 서로 다른 규칙으로 바꾼다(MULTI=gfirst · SMALL=lfirst) · hops=0 은 모델이 한 줄 STOP 으로 멈춘 경우만 양성 · 나머지 hops=0 은 음성.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_km_deep_mock as base  # noqa: E402

KD, FUSION = base.KD, base.FUSION


def patched(multi="gfirst", small="lfirst"):
    orig = KD._load

    def load(name):
        mod = orig(name)
        if name == "km_fusion":
            mod.DEEP_RULE_MULTI, mod.DEEP_RULE_SMALL = multi, small
        return mod
    return orig, load


class Rules(unittest.TestCase):
    L = ["a", "b", "c", "x"]
    G = ["x", "g1", "g2", "g3", "g4", "g5", "g6"]

    def order(self, rule, local=None, graph=None, vmode="same"):
        return FUSION.rule_order(rule, self.L if local is None else local, self.G if graph is None else graph, vault_mode=vmode)

    def test_each_rule_on_one_example(self):
        want = {
            "lfirst": ["a", "b", "c", "x", "g1", "g2", "g3", "g4", "g5", "g6"],
            "gfirst": ["x", "g1", "g2", "g3", "g4", "g5", "g6", "a", "b", "c"],
            "top5g_taill2": ["x", "g1", "g2", "g3", "g4", "a", "b", "g5", "g6", "c"],
            "top6g_taill2": ["x", "g1", "g2", "g3", "g4", "g5", "a", "b", "g6", "c"],
            "rrf_1_1": ["x", "a", "b", "g1", "c", "g2", "g3", "g4", "g5", "g6"],
        }
        for rule, w in want.items():
            self.assertEqual(self.order(rule), w, rule)

    def test_rrf_1_1_rule_is_the_2_0_2_fuse(self):
        self.assertEqual(self.order("rrf_1_1"), FUSION.fuse(self.L, self.G))

    def test_graph_first_rules_keep_the_reranked_head(self):
        g = ["g%d" % i for i in range(100)]
        local = ["l%d" % i for i in range(10)]
        self.assertEqual(self.order("gfirst", local, g)[:100], g)
        self.assertEqual(self.order("top5g_taill2", local, g)[:8], g[:5] + ["l0", "l1"] + g[5:6])
        self.assertEqual(self.order("top6g_taill2", local, g)[:8], g[:6] + ["l0", "l1"])
        # 가중 RRF: 서버 쪽 무게가 크면 로컬만 나온 1위는 서버 31위(2:3) · 120위 밖(1:3) 뒤로
        self.assertEqual(self.order("rrf_2_3", local, g).index("l0"), 31)
        self.assertEqual(self.order("rrf_1_3", local, g)[:100], g)

    def test_top5g_top2l_rescues_local_notes_wherever_the_server_found_them(self):
        """2.0.3: 서버 앞 5 + 그 5 에 없는 로컬 상위 2. 서버가 같은 노트를 6~100위 어디서 찾아도 6·7 자리 · 중복 0.
        top5g_taill2(2.0.3 첫 판)는 서버가 그 노트를 어디서든 찾으면 구제 자리를 뺏었다(B1-ext-87 부검)."""
        local = ["L1", "L2", "L3"]
        for k in range(5, 100):
            g = ["g%d" % i for i in range(100)]
            g[k] = "L1"                                                       # 로컬 1위를 서버 k+1위에도 둠
            out = self.order("top5g_top2l", local, g)
            self.assertEqual(out[:7], g[:5] + ["L1", "L2"], k)                  # 양성: 단조 — 늘 6번째
            self.assertEqual(len(out), len(set(out)), k)                         # 중복 0
            self.assertEqual(set(out), set(g) | set(local), k)
            old = self.order("top5g_taill2", local, g)
            self.assertEqual(old.index("L1"), k + 2, k)                          # 음성: 옛 규칙은 L1 을 서버 자리 뒤로(k>=6 이면 8 장 밖)
        g = ["g%d" % i for i in range(10)]
        self.assertEqual(self.order("top5g_top2l", ["g2", "x"], g)[:7], g[:5] + ["x", "g5"])  # 로컬 1위가 서버 앞 5 안이면 다음 로컬

    def test_top5g_top2l_locked_examples(self):
        """규칙을 정할 때 손으로 맞춘 고정 예."""
        o = lambda l, g: self.order("top5g_top2l", list(l), list(g))  # noqa: E731
        self.assertEqual("".join(o("XYGZ", "ABCDEFG")), "ABCDEXYFGZ")
        self.assertEqual("".join(o("H", "ABCDEFGH")), "ABCDEHFG")
        out = o(["a", "b", "g5"], ["g%d" % i for i in range(6)])
        self.assertEqual((len(out), len(set(out))), (8, 8))
        self.assertEqual(out, ["g0", "g1", "g2", "g3", "g4", "a", "b", "g5"])

    def test_every_rule_returns_each_note_once(self):
        local = ["a", "a", "b", "x"]
        for rule in FUSION.RULES:
            out = self.order(rule, local, self.G + ["b"])
            self.assertEqual(len(out), len(set(out)), rule)
            self.assertEqual(set(out), set(local) | set(self.G) | {"b"}, rule)

    def test_guard_same_as_search_order(self):
        for rule in FUSION.RULES:
            self.assertEqual(self.order(rule, vmode="other"), self.L, rule)
            self.assertEqual(self.order(rule, graph=[]), self.L, rule)
            self.assertEqual(self.order(rule, local=[]), self.G, rule)               # 2.0.3 E1: 로컬 0 + 서버 N = 서버 순위
            self.assertEqual(self.order(rule, local=[], graph=[]), [], rule)          # 둘 다 0 = 빈 목록
            self.assertEqual(self.order(rule, local=[], vmode="other"), [], rule)     # 다른 볼트 = 로컬 그대로(서버 섞임 0)
            with self.assertRaises(ValueError):
                self.order(rule, local=["a", " "])

    def test_shipped_constants_are_known_rules(self):
        for c in (FUSION.DEEP_RULE_MULTI, FUSION.DEEP_RULE_SMALL):
            self.assertIn(c, FUSION.RULES)

    def test_shipped_constants_are_the_decided_rules(self):
        """2.0.3 결정: 보충 라운드 = top5g_top2l · 작은 볼트 = lfirst. 2.0.2 의 1 대 1 이 아님."""
        self.assertEqual((FUSION.DEEP_RULE_MULTI, FUSION.DEEP_RULE_SMALL), ("top5g_top2l", "lfirst"))
        self.assertNotEqual(FUSION.DEEP_RULE_MULTI, "rrf_1_1")
        g = ["g%d" % i for i in range(30)]
        local = ["l%d" % i for i in range(10)]
        top8 = self.order(FUSION.DEEP_RULE_MULTI, local, g)[:8]
        self.assertEqual(top8, g[:5] + ["l0", "l1", "g5"])           # 양성: 서버 앞 5 + 로컬만 2 가 읽는 8 장 안
        self.assertNotEqual(self.order("rrf_1_1", local, g)[:8], top8)  # 음성: 2.0.2 1 대 1 이면 로컬이 번갈아 끼어듦


class States(base.DeepMock):
    def deep(self, server, mode="", transport=None, api=base.API):
        return KD.deep("질문", local=self.local, vault_path=self.vault, vault_mode="same", api=api, config=self.cfg(),
                       http=server, transport=transport or self.transport, mode=mode)

    def both(self, make_server, **kw):
        """같은 입력을 기본 상수와 바꾼 상수로 한 번씩 → (기본, 바꿈)."""
        self.prompts = []
        a = self.deep(make_server(), **kw)
        orig, load = patched()
        KD._load = load
        try:
            self.prompts = []
            b = self.deep(make_server(), **kw)
        finally:
            KD._load = orig
        return a, b

    # ── 양성 ──
    def test_hops_ge_1_uses_multi_rule(self):
        self.agree()
        a, b = self.both(lambda: base.FakeServer(self.records))
        self.assertEqual(b["s2"], "ran(hops=2)")
        self.assertEqual(b["rank"], FUSION.RULES["gfirst"](self.local, b["graph"]))
        self.assertEqual(b["fused"], "gfirst")
        self.assertRegex(KD.format_lines(b)[1], r"^KM_DEEP fused=gfirst s2=ran\(hops=2\) ")
        self.assertEqual(a["graph"], b["graph"])                      # 서버 순위는 같고 합치기만 다름
        self.assertNotEqual(a["rank"], b["rank"])

    def test_small_vault_uses_small_rule(self):
        self.agree()
        a, b = self.both(lambda: base.FakeServer(self.records, note_count=16))
        self.assertEqual(b["s2"], "skip(small-vault)")
        self.assertEqual(b["rank"], FUSION.RULES["lfirst"](self.local, b["graph"]))
        self.assertEqual(b["fused"], "lfirst")

    def test_the_line_between_small_and_big_is_50(self):
        """등록 노트 49 · 50 = 작은 볼트(로컬 먼저 · 모델 0 · 재순위 1) · 51 = 보충 검색(서버 먼저)."""
        self.agree()
        for count, s2, fused in ((49, "skip(small-vault)", "lfirst"), (50, "skip(small-vault)", "lfirst"), (51, "ran(hops=2)", "top5g_top2l")):
            self.prompts = []
            res = self.deep(base.FakeServer(self.records, note_count=count))
            self.assertEqual((res["s2"], res["fused"]), (s2, fused), count)
            self.assertEqual(res["rank"], FUSION.RULES[fused](self.local, res["graph"]), count)
            if count <= 50:
                self.assertEqual((res["calls"]["generate"], res["calls"]["rerank"]), (0, 1), count)

    def test_stopped_after_a_good_round_uses_multi_rule(self):
        self.agree()

        def make():
            srv = base.FakeServer(self.records)

            def http(method, url, body=None, timeout=None):
                if method == "POST" and len(json.loads(body)["ids"]) > 13:
                    raise OSError("mock: ids over server cap")
                return srv(method, url, body, timeout)
            return http
        a, b = self.both(make)
        self.assertEqual(b["s2"], "stopped(rerank-invalid)")
        self.assertEqual(b["fused"], "gfirst")
        self.assertEqual(b["rank"], FUSION.RULES["gfirst"](self.local, b["graph"]))

    # ── E1(2.0.3): 로컬 순위가 비면 서버 순위를 버리지 않는다 ──
    def test_empty_local_keeps_the_server_rank(self):
        self.agree()
        self.local = []
        res = self.deep(base.FakeServer(self.records))
        self.assertTrue(res["graph"])
        self.assertEqual(res["rank"], res["graph"])                     # 양성: 서버 순위 그대로
        self.assertEqual(res["fused"], "graph-only")
        self.assertRegex(KD.format_lines(res)[1], r"^KM_DEEP fused=graph-only ")

    def test_empty_local_and_no_server_rank_is_empty(self):
        self.agree()
        self.local = []
        res = self.deep(base.FakeServer(self.records), api="")
        self.assertEqual((res["rank"], res["fused"], res["s2"]), ([], "local-only", "skip(no-api)"))  # 음성: 둘 다 0

    def test_other_vault_never_mixes_the_server_rank(self):
        self.agree()
        self.local = []
        res = KD.deep("질문", local=[], vault_path=self.vault, vault_mode="other", api=base.API, config=self.cfg(),
                      http=base.FakeServer(self.records), transport=self.transport, mode="")
        self.assertEqual((res["rank"], res["fused"], res["s2"]), ([], "local-only", "skip(other-vault)"))  # 음성: 다른 볼트

    # ── 음성: 재순위가 안 돈 상태는 규칙을 바꿔도 그대로 ──
    def assert_same(self, a, b, s2, fused):
        self.assertEqual((a["s2"], a["fused"]), (s2, fused))
        self.assertEqual(a["rank"], b["rank"])
        self.assertEqual(KD.format_lines(a), KD.format_lines(b))

    def test_quick_unchanged(self):
        self.agree()
        a, b = self.both(lambda: base.FakeServer(self.records), mode="QUICK")
        self.assert_same(a, b, "skip(quick)", "append")

    def test_no_consent_unchanged(self):
        a, b = self.both(lambda: base.FakeServer(self.records))
        self.assert_same(a, b, "skip(consent:no_record)", "yes")

    def test_no_snapshot_unchanged(self):
        self.agree()
        a, b = self.both(lambda: base.FakeServer(self.records, strip_snapshot=True))
        self.assert_same(a, b, "skip(no-snapshot)", "yes")

    def test_no_api_unchanged(self):
        self.agree()
        a, b = self.both(lambda: base.FakeServer(self.records), api="")
        self.assert_same(a, b, "skip(no-api)", "local-only")

    def test_generate_error_unchanged(self):
        self.agree()
        err = lambda m, p: {"state": "error", "text": "", "detail": "usage_limit_reached"}  # noqa: E731
        a, b = self.both(lambda: base.FakeServer(self.records), transport=err)
        self.assert_same(a, b, "stopped(generate-error)", "yes")

    # ── 2.0.3: 보충 라운드 0(hops=0) 다섯 짝 — 모델이 한 줄 STOP 으로 멈춘 경우만 MULTI 규칙 ──
    def test_hops_0_model_stop_uses_multi_rule(self):
        """① 양성: {"state":"ok","text":"STOP"} = ran(hops=0) · 재순위 0 · 합치기만 MULTI 규칙."""
        self.agree()
        stop = lambda m, p: {"state": "ok", "text": "STOP"}  # noqa: E731
        a, b = self.both(lambda: base.FakeServer(self.records), transport=stop)
        self.assertEqual((a["s2"], a["fused"], a["stop_reason"]), ("ran(hops=0)", "top5g_top2l", "model_stop"))
        self.assertEqual(a["rank"], FUSION.RULES["top5g_top2l"](self.local, a["graph"]))
        self.assertEqual((b["fused"], b["rank"]), ("gfirst", FUSION.RULES["gfirst"](self.local, b["graph"])))
        self.assertEqual((a["calls"]["generate"], a["calls"]["rerank"]), (1, 0))
        self.assertRegex(KD.format_lines(a)[1], r"^KM_DEEP fused=top5g_top2l s2=ran\(hops=0\) ")

    def assert_hops0_one_to_one(self, transport, why, server=None, s2="ran(hops=0)"):
        self.agree()
        a, b = self.both(server or (lambda: base.FakeServer(self.records)), transport=transport)
        self.assert_same(a, b, s2, "yes")                                       # 규칙 상수를 바꿔도 그대로
        self.assertEqual(a["rank"], FUSION.search_order(self.local, a["graph"], vault_mode="same"))  # 2.0.2 의 1 대 1
        self.assertNotIn("top5g_top2l", KD.format_lines(a)[1])
        self.assertEqual(a.get("stop_reason"), why)
        return a

    def test_hops_0_bad_format_stays_one_to_one(self):
        """② 음성: 빈 글 · 번호 · 3줄 · STOP 섞인 두 줄 = 꼴 틀림 → 1 대 1."""
        for text in ("", "1. 보충하나", "가\n나\n다", "보충하나\nSTOP", '{"q": "보충하나"}'):
            with self.subTest(text=text):
                self.assert_hops0_one_to_one(lambda m, p, t=text: {"state": "ok", "text": t}, "bad_format")

    def test_hops_0_dup_only_stays_one_to_one(self):
        """③ 음성: 원 질문을 그대로 되풀이 → 1 대 1."""
        self.assert_hops0_one_to_one(lambda m, p: {"state": "ok", "text": "질문"}, "dup_only")

    def test_hops_0_no_new_stays_one_to_one(self):
        """④ 음성: 꼴 맞는 보충 질의로 서버를 찾았지만 새 노트 0 → 1 대 1 · 검색 2번."""
        srv = lambda: base.FakeServer(self.records, search=dict(base.SEARCH, 보충셋="ABC"))  # noqa: E731
        a = self.assert_hops0_one_to_one(lambda m, p: {"state": "ok", "text": "보충셋"}, "no_new", server=srv)
        self.assertEqual((a["calls"]["search"], a["calls"]["generate"], a["calls"]["rerank"]), (2, 1, 0))

    def test_hops_0_transport_error_and_no_generation_stay_one_to_one(self):
        """⑤ 음성: 보내다 예외(생성 1 센 뒤) = stopped(generate-error) · 생성 0·발췌 0 = 1 대 1 · MULTI 누수 0."""
        def boom(m, p):
            raise RuntimeError("mock: relay down")
        self.agree()
        a, b = self.both(lambda: base.FakeServer(self.records), transport=boom)
        self.assert_same(a, b, "stopped(generate-error)", "yes")
        self.assertEqual((a["calls"]["generate"], a["generate_detail"]), (1, "exception:RuntimeError"))
        err = lambda m, p: {"state": "error", "text": "", "detail": "usage_limit_reached"}  # noqa: E731
        a, b = self.both(lambda: base.FakeServer(self.records), transport=err)
        self.assert_same(a, b, "stopped(generate-error)", "yes")
        for k in "ABCDEF":                                                    # 첫 검색 노트 본문을 모두 비움 → 발췌 0
            base.write(os.path.join(self.vault, self.path[k]), "---\ntitle: 빈\n---\n\n")
        never = lambda m, p: self.fail("model must not be called")  # noqa: E731
        a = self.assert_hops0_one_to_one(never, None, s2="skip(no-excerpt)")   # 2.0.2 와 같은 상태 이름 · 1 대 1
        self.assertEqual(a["calls"]["generate"], 0)

    def test_first_round_rerank_failure_unchanged(self):
        self.agree()

        def make():
            srv = base.FakeServer(self.records)

            def http(method, url, body=None, timeout=None):
                if method == "POST" and len(json.loads(body)["ids"]) > 6:
                    raise OSError("mock: ids over server cap")
                return srv(method, url, body, timeout)
            return http
        a, b = self.both(make)
        self.assert_same(a, b, "stopped(rerank-invalid)", "yes")


if __name__ == "__main__":
    unittest.main()
