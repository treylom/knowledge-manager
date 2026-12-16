"""In-memory contract test only: no HTTP, real models or vault data."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import km_s2
from km_shadow_fixture.adapter import ShadowAdapter
from km_shadow_fixture.json_wire import handle


class MockShadow(unittest.TestCase):
    def test_sequential_rounds(self):
        records = {k: (k.lower()+'.md', 'sample '+k) for k in 'ZABC'}
        by_path, calls, batches = {}, [], []

        def score(q, docs):
            batches.append(len(docs))
            return [(k, 1.0) for k, _ in reversed(docs)]

        shadow = ShadowAdapter('snap', records, score)

        def search(q):
            keys = {'root': 'ZA', 'one': 'B', 'two': 'C'}[q]
            reply = shadow.annotate_search([{'source_note': records[k][0]} for k in keys])
            self.assertEqual(reply['snapshot_id'], 'snap')
            rows = reply['results']
            by_path.update((r['source_note'], r['note_id']) for r in rows)
            return [r['source_note'] for r in rows]

        def rerank(q, paths):
            req = dict(q=q, snapshot_id='snap', ids=[by_path[p] for p in paths])
            reply = json.loads(handle(shadow, json.dumps(req).encode()))
            self.assertEqual(reply['snapshot_id'], 'snap')
            self.assertEqual(reply['model'], 'KURE-Reranker-nano')
            return {records[k][0]: v for k, v in sorted(reply['scores'].items())}

        def generate(mode, prompt):
            calls.append(prompt)
            return dict(state='ok', text=['one', 'two'][len(calls)-1])

        result = km_s2.run('root', search=search, rerank=rerank, transport=generate,
                           config={'graphrag': {'deepQueryBackend': 'subscription-cli'}},
                           allow=True, consent=True, s2=True,
                           approved_excerpt=lambda paths: ' '.join(records[by_path[p]][1] for p in paths))
        self.assertEqual(len(calls), 2)
        self.assertNotIn('sample B', calls[0])
        self.assertIn('sample B', calls[1])
        self.assertEqual(batches, [3, 3, 4, 4, 4])
        self.assertEqual(result['ranked_ids'], ['z.md', 'a.md', 'b.md', 'c.md'])


if __name__ == '__main__':
    unittest.main()
