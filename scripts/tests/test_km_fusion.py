import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from km_fusion import fuse, search_order, fused_pack


class Store:
    def row(self, i):
        return dict(chunk_rowid=i, note_rowid=i, chunk_id=i, chunk_index=0,
                    heading_chain_json='[]', text='글'*1600, char_len=1600,
                    line_start=1, line_end=1)

    def at(self, note, index):
        return None

    def meta(self, path):
        return dict(old=None, moc=[], hop=None)


def render(paths):
    notes = {p: dict(path=p, chunks=[dict(Store().row(i), hit_rank=i, score=1)])
             for i, p in enumerate(paths, 1)}
    return fused_pack(paths, paths, notes, Store(), vault_mode='same')


class Fusion(unittest.TestCase):
    def test_graph_rank_1_ties_local_rank_1(self):
        # Equal weights: graph-only rank 1 ties local rank 1 and sits right behind it.
        local = list(map(str, range(20)))
        self.assertEqual(fuse(local, ['graph'])[:3], ['0', 'graph', '1'])
        self.assertEqual(len(fuse(local, ['graph'])), 21)

    def test_equal_ranks_interleave_local_first(self):
        self.assertEqual(fuse(['a', 'b', 'c'], ['x', 'y', 'z']), ['a', 'x', 'b', 'y', 'c', 'z'])

    def test_graph_only_notes_reach_read_cap_8(self):
        # Deep search reads the first 8 (commands/search.md READ_CAP=8) of 10 local + 15 graph.
        # Under the old 3:2 weights every graph-only note fell behind all 10 local notes (0 in 8).
        local = ['l%d' % i for i in range(10)]
        graph = ['g%d' % i for i in range(15)]
        top8 = fuse(local, graph)[:8]
        self.assertEqual(sum(p.startswith('g') for p in top8), 4)
        self.assertIn('g0', top8)
        # A note both sides found moves ahead of single-side notes at the same rank.
        both = fuse(local, ['l9'] + graph)
        self.assertEqual(both[0], 'l9')

    def test_shared_and_duplicate(self):
        self.assertEqual(fuse(['z', 'z', 'b'], ['b', 'a']), ['b', 'z', 'a'])

    def test_other_vault(self):
        self.assertEqual(search_order(['z'], ['a'], vault_mode='other'), ['z'])
        with self.assertRaises(ValueError):
            fused_pack(['z'], ['a'], {}, None, vault_mode='other')

    def test_caller_normalizes_paths(self):
        import unicodedata
        path = '문서/검색.md'
        other = '문서/첫째.md'
        raw = unicodedata.normalize('NFD', path)
        local = [other, path]
        self.assertEqual(search_order(local, [raw], vault_mode='same'), [other, raw, path])
        normalized = unicodedata.normalize('NFC', raw)
        self.assertEqual(search_order(local, [normalized], vault_mode='same'), [path, other])

    def test_missing_rank(self):
        self.assertEqual(search_order(['a'], [], vault_mode='same'), ['a'])
        # 2.0.3 E1 — 로컬 0 + 서버 N = 서버 순위 · 둘 다 0 = [] · 다른 볼트 = 로컬 그대로(서버 섞임 0)
        self.assertEqual(search_order([], ['b', 'c'], vault_mode='same'), ['b', 'c'])
        self.assertEqual(search_order([], [], vault_mode='same'), [])
        self.assertEqual(search_order([], ['b'], vault_mode='other'), [])
        self.assertEqual(search_order(['a'], ['b'], vault_mode='other'), ['a'])

    def test_response_budget_includes_citations(self):
        # Headers fit in 2,000 but repeated path labels exceed the 12,000 total.
        with self.assertRaisesRegex(ValueError, 'context exceeds budget'):
            render(['x'*384+str(i) for i in range(5)])

    def test_pack(self):
        result = render([str(i) for i in range(20)])
        t = result['tele']
        self.assertEqual((t['header_notes'], t['passage_notes'], t['passage_chars']), (15, 5, 8000))
        self.assertEqual(result['blocks'][-1]['note_rank'], 2)
        self.assertLessEqual(len(result['text']), 12000)

    def test_mandatory_headers_overflow(self):
        with self.assertRaises(ValueError):
            render(['x'*410+str(i) for i in range(5)])


if __name__ == '__main__':
    unittest.main()
