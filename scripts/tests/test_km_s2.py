import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import km_s2


class S2Tests(unittest.TestCase):
    def run_s2(self, response=None, **options):
        calls, searches, ranks = [], [], []
        def transport(mode, prompt):
            calls.append((mode, prompt))
            reply = response[len(calls)-1] if isinstance(response, list) else response
            if isinstance(reply, Exception):
                raise reply
            return reply
        def search(query):
            searches.append(query)
            return {'root question': ['z.md', 'a.md'], 'first': ['b.md'], 'second': ['c.md'], 'root again': ['a.md', 'b.md']}[query]
        def rank(query, ids):
            ranks.append(query)
            return {item: (2 if item == 'b.md' and query == 'first' else 1) for item in ids}
        args = dict(config={'graphrag': {'deepQueryBackend': 'api-sdk'}}, allow=True, consent=True, s2=True, approved_excerpt=lambda ids: 'bridge clue' if 'b.md' in ids else 'initial clue')
        args.update(options)
        result = km_s2.run('root question', search=search, rerank=rank, transport=transport, **args)
        return result, calls, searches, ranks

    def test_s0_never_calls_transport(self):
        result, calls, searches, ranks = self.run_s2(s2=False)
        self.assertEqual(result['ranked_ids'], ['z.md', 'a.md'])
        self.assertEqual((calls, searches, ranks), ([], ['root question'], []))

    def test_default_s0_creates_no_files_and_calls_no_transport(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            previous = os.getcwd()
            try:
                os.chdir(directory)
                called = []
                result = km_s2.run('q', search=lambda _: ['x.md'], rerank=None,
                                   config={'graphrag': {'deepQueryBackend': 'api-sdk'}},
                                   allow=True, consent=True,
                                   transport=lambda *args: called.append(args))
                self.assertEqual(result['ranked_ids'], ['x.md'])
                self.assertEqual(called, [])
                self.assertEqual(list(Path(directory).iterdir()), [])
            finally:
                os.chdir(previous)

    def test_gates_require_explicit_permission_consent_and_valid_mode(self):
        for options in ({'allow': False}, {'consent': False}, {'config': {}}, {'allow': 1}, {'config': {'graphrag': {'deepQueryBackend': 'bad'}}}):
            with self.subTest(options=options):
                result, calls, searches, ranks = self.run_s2(**options)
                self.assertEqual(result['ranked_ids'], ['z.md', 'a.md'])
                self.assertEqual(calls, [])

    def test_round_without_new_notes_is_not_a_hop(self):
        # 보충 검색이 풀에 없는 노트를 하나도 못 더하면 그 라운드는 hop 이 아니다(전에는 1 로 셌다).
        def search(query):
            return {'root question': ['z.md', 'a.md'], 'again': ['a.md', 'z.md']}[query]
        res = km_s2.run('root question', search=search, rerank=lambda q, ids: {i: 1 for i in ids},
                        transport=lambda m, p: {'state': 'ok', 'text': 'again'},
                        config={'graphrag': {'deepQueryBackend': 'api-sdk'}}, allow=True, consent=True, s2=True,
                        approved_excerpt=lambda ids: 'clue')
        self.assertEqual(res['actual_hops'], 0)
        self.assertEqual(res['queries'], ['root question'])
        self.assertEqual(res['ranked_ids'], ['z.md', 'a.md'])

    def test_second_round_without_new_notes_keeps_one_hop(self):
        # 짝: 첫 라운드는 새 노트를 더해 hop 1 · 둘째 라운드는 새 노트 0 → hop 그대로 1
        result, calls, searches, ranks = self.run_s2([{'state': 'ok', 'text': 'first'}, {'state': 'ok', 'text': 'root again'}])
        self.assertEqual(result['actual_hops'], 1)
        self.assertEqual(result['queries'], ['root question', 'first'])

    def test_two_sequential_hops_and_per_query_reranking(self):
        result, calls, searches, ranks = self.run_s2([{'state': 'ok', 'text': 'first'}, {'state': 'ok', 'text': 'second'}])
        self.assertEqual(len(calls), 2)
        self.assertNotIn('bridge clue', calls[0][1])
        self.assertIn('bridge clue', calls[1][1])
        self.assertIn('first', calls[1][1])
        self.assertEqual(result['actual_hops'], 2)
        self.assertEqual(searches, ['root question', 'first', 'second'])
        self.assertEqual(ranks, searches[:2] + searches)
        self.assertEqual(result['queries'], searches)
        self.assertEqual(set(result['ranked_ids']), {'z.md', 'a.md', 'b.md', 'c.md'})
        self.assertEqual(result['ranked_ids'][0:2], ['z.md', 'b.md'])

    def test_stop_after_no_new_candidates(self):
        calls, searches = [], []
        def search(q):
            searches.append(q)
            return ['x.md']
        result = km_s2.run('q', search=search, rerank=lambda q, ids: dict.fromkeys(ids, 1),
                           config={'graphrag': {'deepQueryBackend': 'api-sdk'}}, allow=True, consent=True, s2=True, approved_excerpt=lambda ids: 'bridge clue' if 'b.md' in ids else 'initial clue',
                           transport=lambda *a: calls.append(a) or {'state': 'ok', 'text': 'first'})
        self.assertEqual(searches, ['q', 'first'])
        self.assertEqual(len(calls), 1)
        self.assertEqual(result['ranked_ids'], ['x.md'])

    def test_bad_responses_keep_initial_and_no_retry(self):
        for response in (RuntimeError(), {'state': 'error'}, {'state': 'ok', 'text': 'STOP'},
                         {'state': 'ok', 'text': '1. first\nsecond'}, {'state': 'ok', 'text': 'first\nSTOP'},
                         {'state': 'ok', 'text': 'first\n\nsecond'},
                         {'state': 'ok', 'text': 'first\nsecond\nthird'}, None):
            with self.subTest(response=response):
                result, calls, searches, ranks = self.run_s2(response)
                self.assertEqual(result['ranked_ids'], ['z.md', 'a.md'])
                self.assertEqual(len(calls), 1)
                self.assertEqual(searches, ['root question'])
                self.assertEqual(ranks, [])

    def test_stop_reason_separates_model_stop_from_every_other_zero_hop_end(self):
        """2.0.3: 0홉으로 끝난 까닭을 가른다 — model_stop 은 한 줄 STOP 뿐(양성) · 나머지는 다른 까닭(음성)."""
        cases = [
            ({'state': 'ok', 'text': 'STOP'}, 'model_stop'),
            ({'state': 'ok', 'text': '  stop \n'}, 'model_stop'),
            ({'state': 'ok', 'text': ''}, 'bad_format'),
            ({'state': 'ok', 'text': '1. first'}, 'bad_format'),
            ({'state': 'ok', 'text': '{"q": "first"}'}, 'bad_format'),
            ({'state': 'ok', 'text': 'first\nSTOP'}, 'bad_format'),
            ({'state': 'ok', 'text': 'first\nsecond\nthird'}, 'bad_format'),
            ({'state': 'ok', 'text': None}, 'bad_format'),
            ({'state': 'ok', 'text': 'root question'}, 'dup_only'),
            ({'state': 'ok', 'text': 'ROOT  question\nroot question'}, 'dup_only'),
            ({'state': 'error'}, 'transport'),
            (None, 'transport'),
            (RuntimeError('boom'), 'transport'),
        ]
        for reply, want in cases:
            with self.subTest(reply=reply):
                result, calls, searches, ranks = self.run_s2(reply)
                self.assertEqual((result['actual_hops'], result['stop_reason']), (0, want))
                self.assertEqual((len(calls), searches, ranks), (1, ['root question'], []))

    def test_stop_reason_no_new_disabled_no_excerpt_and_rounds(self):
        # no_new: 보충 질의는 꼴이 맞고 서버도 찾았지만 풀에 없는 새 노트가 0
        result = km_s2.run('q', search=lambda q: ['x.md'], rerank=lambda q, ids: dict.fromkeys(ids, 1),
                           config={'graphrag': {'deepQueryBackend': 'api-sdk'}}, allow=True, consent=True, s2=True,
                           approved_excerpt=lambda ids: 'clue', transport=lambda *a: {'state': 'ok', 'text': 'first'})
        self.assertEqual((result['actual_hops'], result['stop_reason']), (0, 'no_new'))
        result, calls, _, _ = self.run_s2({'state': 'ok', 'text': 'STOP'}, s2=False)
        self.assertEqual((result['stop_reason'], calls), ('disabled', []))
        for source in (None, lambda ids: '', lambda ids: 'x' * 12001):
            result, calls, _, _ = self.run_s2(approved_excerpt=source)
            self.assertEqual((result['stop_reason'], calls),
                             ('disabled' if source is None else 'no_excerpt', []))
        result, calls, _, _ = self.run_s2([{'state': 'ok', 'text': 'first'}, {'state': 'ok', 'text': 'second'}])
        self.assertEqual((result['actual_hops'], result['stop_reason']), (2, 'rounds'))
        result, calls, _, _ = self.run_s2([{'state': 'ok', 'text': 'first'}, {'state': 'ok', 'text': 'STOP'}])
        self.assertEqual((result['actual_hops'], result['stop_reason']), (1, 'model_stop'))

    def test_canonical_paths_and_invalid_paths(self):
        result = km_s2.run(chr(113), search=lambda q: [chr(100)+chr(105)+chr(114)+chr(92)+chr(101)+chr(769)+chr(46)+chr(109)+chr(100), chr(100)+chr(105)+chr(114)+chr(47)+chr(233)+chr(46)+chr(109)+chr(100)], rerank=None, s2=False)
        self.assertEqual(result['ranked_ids'], ['dir/é.md'])
        for bad in ('../x.md', '/x.md', 'C:/x.md', 'x'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                km_s2.run('q', search=lambda q: [bad], rerank=None, s2=False)

    def test_second_failure_keeps_first_ranking(self):
        for reply in (RuntimeError(), {'state': 'timeout'}, {'state': 'refused'},
                      {'state': 'ok', 'text': 'STOP'}, {'state': 'ok', 'text': 'FIRST'},
                      {'state': 'ok', 'text': 'a\nb\nc'}, None):
            with self.subTest(reply=reply):
                result, calls, searches, ranks = self.run_s2([{'state': 'ok', 'text': 'first'}, reply])
                self.assertEqual((len(calls), result['actual_hops']), (2, 1))
                self.assertEqual(result['ranked_ids'], ['z.md', 'b.md', 'a.md'])
                self.assertEqual(searches, ['root question', 'first'])
                self.assertEqual(ranks, searches)

    def test_no_changed_evidence_no_second_request(self):
        result, calls, searches, _ = self.run_s2({'state': 'ok', 'text': 'first'},
                                                 approved_excerpt=lambda ids: 'same evidence')
        self.assertEqual(len(calls), 1)
        self.assertEqual(result['actual_hops'], 1)
        self.assertEqual(searches, ['root question', 'first'])

    def test_missing_excerpt(self):
        for source in (None, lambda ids: '', lambda ids: 'x' * 12001):
            result, calls, _, _ = self.run_s2(approved_excerpt=source)
            self.assertEqual((calls, result['actual_hops']), ([], 0))

    def test_default_transport_seam(self):
        from unittest.mock import patch
        with patch('km_llm_transport.call', return_value={'state': 'timeout'}) as call:
            result = km_s2.run('question', search=lambda q: ['source.md'], rerank=None,
                               config={'graphrag': {'deepQueryBackend': 'subscription-cli'}},
                               allow=True, consent=True, s2=True, approved_excerpt=lambda ids: 'approved sample')
            call.assert_called_once()
            mode, prompt = call.call_args[0]
            self.assertEqual(mode, 'subscription-cli')
            self.assertIn('approved sample', prompt)
            self.assertNotIn('source.md', prompt)
            self.assertEqual(result['ranked_ids'], ['source.md'])

    def test_no_decision_router(self):
        import builtins
        from unittest.mock import patch
        with patch.object(builtins, '__import__', wraps=builtins.__import__) as imports:
            self.run_s2(s2=False)
            self.run_s2([{'state': 'ok', 'text': 'first'}, {'state': 'ok', 'text': 'second'}])
        self.assertFalse(any('decision_router' in c.args[0] for c in imports.call_args_list))

    def test_equal_scores_keep_original_candidate_order(self):
        result, _, _, _ = self.run_s2([{'state': 'ok', 'text': 'first'}, {'state': 'ok', 'text': 'second'}])
        self.assertLess(result['ranked_ids'].index('z.md'), result['ranked_ids'].index('a.md'))

    # ── 라운드당 검색어 1~2개(기본 1 · 서로 다른 두 대상일 때만 2) ──
    def run_pairs(self, replies, hits, **options):
        calls, searches, ranks = [], [], []
        def transport(mode, prompt):
            calls.append(prompt)
            return {'state': 'ok', 'text': replies[len(calls) - 1]}
        def search(query):
            searches.append(query)
            return hits[query]
        def rank(query, ids):
            ranks.append((query, len(ids)))
            return dict.fromkeys(ids, 1)
        args = dict(config={'graphrag': {'deepQueryBackend': 'api-sdk'}}, allow=True, consent=True, s2=True,
                    approved_excerpt=lambda ids: 'clue ' + str(len(ids)))
        args.update(options)
        result = km_s2.run('root question', search=search, rerank=rank, transport=transport, **args)
        return result, calls, searches, ranks

    def test_prompt_says_one_query_by_default_two_only_for_two_targets(self):
        _, calls, _, _ = self.run_s2({'state': 'ok', 'text': 'STOP'})
        prompt = calls[0][1]
        self.assertIn('one search query by default', prompt)
        self.assertIn('second query only when two different targets', prompt)
        self.assertIn('Do not write two queries for the same target', prompt)
        self.assertNotIn('exactly one', prompt)

    def test_prompt_keeps_question_language_and_evidence_spelling(self):
        # 2.0.2: the benchmark step-search prompt's language rule (an English question over a Korean vault)
        _, calls, _, _ = self.run_s2({'state': 'ok', 'text': 'STOP'})
        prompt = calls[0][1]
        self.assertIn('in the language of the question and the evidence', prompt)
        self.assertIn('exactly as written in the evidence (no translation)', prompt)

    def test_one_round_two_queries_two_searches_and_cap_25_new(self):
        hits = {'root question': ['r%d.md' % i for i in range(3)],
                'left': ['l%d.md' % i for i in range(40)], 'right': ['x%d.md' % i for i in range(40)]}
        result, calls, searches, ranks = self.run_pairs(['left\nright', 'STOP'], hits)
        self.assertEqual(searches, ['root question', 'left', 'right'])
        self.assertEqual(len(calls), 2)  # 라운드당 생성 1번
        self.assertEqual(result['queries'], ['root question', 'left', 'right'])
        self.assertEqual(result['actual_hops'], 2)
        added = [p for p in result['ranked_ids'] if not p.startswith('r')]
        self.assertEqual(len(added), 25)
        self.assertEqual(len(result['ranked_ids']), 28)
        # 번갈아 합침: 두 질의의 앞 순위가 먼저 들어옴(왼쪽 13 · 오른쪽 12)
        self.assertEqual(sum(p.startswith('l') for p in added), 13)
        self.assertEqual(sum(p.startswith('x') for p in added), 12)
        self.assertEqual([q for q, _ in ranks], ['root question', 'left', 'right'])
        self.assertTrue(all(n == 28 for _, n in ranks))

    def test_two_lines_with_the_same_query_search_once(self):
        hits = {'root question': ['r.md'], 'same': ['s.md']}
        for text in ('same\nsame', 'same\n  SAME  '):
            result, calls, searches, ranks = self.run_pairs([text, 'STOP'], hits)
            self.assertEqual(searches, ['root question', 'same'], text)
            self.assertEqual(result['queries'], ['root question', 'same'])
            self.assertEqual(len(calls), 2)

    def test_line_equal_to_earlier_query_is_dropped_not_fatal(self):
        hits = {'root question': ['r.md'], 'a': ['a.md'], 'b': ['b.md']}
        result, _, searches, _ = self.run_pairs(['a', 'a\nb'], hits)
        self.assertEqual(searches, ['root question', 'a', 'b'])
        self.assertEqual(result['queries'], ['root question', 'a', 'b'])

    def test_three_or_more_lines_stop_the_round_without_any_search(self):
        hits = {'root question': ['r.md'], 'a': ['a.md'], 'b': ['b.md'], 'c': ['c.md']}
        for text in ('a\nb\nc', 'a\nb\nc\nd', 'a\nb\n'):
            result, calls, searches, ranks = self.run_pairs([text, 'STOP'], hits)
            if text == 'a\nb\n':  # 끝 빈 줄은 줄 수에 안 셈 → 두 줄
                self.assertEqual(searches, ['root question', 'a', 'b'])
                continue
            self.assertEqual((len(calls), searches, ranks, result['actual_hops']), (1, ['root question'], [], 0), text)
            self.assertEqual(result['ranked_ids'], ['r.md'])

    def test_second_round_adds_up_to_two_more_and_counts_calls(self):
        hits = {'root question': ['r.md'], 'a': ['a.md'], 'b': ['b.md'], 'c': ['c.md'], 'd': ['d.md']}
        result, calls, searches, ranks = self.run_pairs(['a\nb', 'c\nd'], hits)
        self.assertEqual(len(calls), 2)
        self.assertEqual(searches, ['root question', 'a', 'b', 'c', 'd'])  # 검색 1 + 2 × 2 = 5
        self.assertEqual(len(ranks), 3 + 5)                                 # 라운드 끝마다 누적 질의 수
        self.assertEqual(result['actual_hops'], 4)

    def test_no_consent_means_no_generation_even_for_two_line_replies(self):
        hits = {'root question': ['r.md'], 'a': ['a.md'], 'b': ['b.md']}
        for options in ({'consent': False}, {'allow': False}, {'s2': False}):
            result, calls, searches, ranks = self.run_pairs(['a\nb'], hits, **options)
            self.assertEqual((calls, searches, ranks, result['actual_hops']), ([], ['root question'], [], 0), options)


if __name__ == '__main__':
    unittest.main()
