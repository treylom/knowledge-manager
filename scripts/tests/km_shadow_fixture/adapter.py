"""Synthetic shadow adapter only: no HTTP, model loading, storage, or IO."""
import math
import unicodedata
from collections.abc import Mapping


class ShadowAdapter:
    MODEL = 'KURE-Reranker-nano'

    def __init__(self, snapshot_id, records, score):
        if not isinstance(snapshot_id, str) or not snapshot_id.strip() or not isinstance(records, Mapping) or not callable(score):
            raise ValueError('invalid snapshot')
        self.snapshot_id = snapshot_id
        self._records = {}
        self._by_path = {}
        self._score = score
        for note_id, record in records.items():
            if not isinstance(note_id, str) or not note_id or not isinstance(record, (tuple, list)) or len(record) != 2:
                raise ValueError('invalid record')
            path, excerpt = record
            if (not isinstance(path, str) or not path.endswith('.md') or path != unicodedata.normalize('NFC', path)
                    or '\\' in path or any(p in ('', '.', '..') for p in path.split('/'))
                    or (len(path) > 1 and path[1] == ':') or not isinstance(excerpt, str)
                    or path in self._by_path):
                raise ValueError('invalid or duplicate path')
            self._records[note_id] = (path, excerpt)
            self._by_path[path] = note_id

    def annotate_search(self, results):
        out = []
        seen = set()
        for row in results:
            if not isinstance(row, dict) or row.get('source_note') not in self._by_path:
                raise ValueError('unknown search result')
            note_id = self._by_path[row['source_note']]
            if note_id in seen or ('note_id' in row and row['note_id'] != note_id):
                raise ValueError('conflicting search result')
            seen.add(note_id)
            out.append(dict(row, note_id=note_id))
        return {'snapshot_id': self.snapshot_id, 'results': out}

    def rerank(self, request):
        if not isinstance(request, dict) or set(request) != {'q', 'snapshot_id', 'ids'}:
            raise ValueError('invalid request')
        q, snapshot_id, ids = request['q'], request['snapshot_id'], request['ids']
        if (snapshot_id != self.snapshot_id or not isinstance(q, str) or not q.strip()
                or not isinstance(ids, list) or not ids
                or any(not isinstance(i, str) or i not in self._records for i in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError('invalid request')
        rows = [(i, self._records[i][1]) for i in ids]
        scored = self._score(q, rows)
        pairs = list(scored.items()) if isinstance(scored, Mapping) else list(scored)
        if any(not isinstance(p, (tuple, list)) or len(p) != 2 or not isinstance(p[0], str) for p in pairs):
            raise ValueError('invalid scores')
        values = {}
        for key, value in pairs:
            if key in values or type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError('duplicate or nonfinite score')
            values[key] = value
        if set(values) != set(ids):
            raise ValueError('missing or extra score')
        return {'snapshot_id': self.snapshot_id, 'model': self.MODEL,
                'scores': {i: values[i] for i in ids}}
