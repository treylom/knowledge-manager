"""Fuse already filtered note ranks. No network, filesystem or model calls."""
from fractions import Fraction

from km_pack import DEFAULTS, pack


# Equal-weight RRF (k=60). The old 3:2 local:graph weights let local rank r beat
# graph-only rank 1 whenever r < 31.5, so with at most 10 local notes a
# graph-only note never reached the deep-search READ_CAP (8). 1:1 interleaves
# both ranks and lifts notes both sides found (2026-12-16 · candidate c2).
WEIGHTS = ((1, 'local'), (1, 'graph'))


def fuse(local, graph):
    """Rank unique paths by equal-weight RRF; ties retain first encounter (local first)."""
    scores = {}
    for (weight, _side), paths in zip(WEIGHTS, (local, graph)):
        for rank, path in enumerate(dict.fromkeys(paths), 1):
            if not isinstance(path, str) or not path.strip():
                raise ValueError('expected a note path')
            scores[path] = scores.get(path, 0) + Fraction(weight, 60 + rank)
    return sorted(scores, key=scores.get, reverse=True)


def search_order(local, graph, *, vault_mode):
    if vault_mode != 'same' or not local or not graph:
        return list(local)
    return fuse(local, graph)


def fused_pack(local, graph, notes, store, *, vault_mode):
    """Supply one chunk-bearing note per path from the same authorized snapshot."""
    ranked = []
    if vault_mode != 'same' or not local or not graph:
        raise ValueError('fusion requires both ranks from the same vault')
    for i, path in enumerate(fuse(local, graph), 1):
        note = notes[path]
        if note['path'] != path or not note['chunks']:
            raise ValueError('missing or inconsistent note metadata')
        ranked.append(dict(note, note_rank=i))
    params = DEFAULTS['top_front_back_5notes']
    result = pack({'notes': ranked}, store, params, mode='fused')
    # Mandatory headers and repeated citation labels can exceed nominal budgets.
    if result['tele']['header_chars'] > params['head_cap'] or len(result['text']) > 12000:
        raise ValueError('context exceeds budget; refusing partial citations')
    return result
