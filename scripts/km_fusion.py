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


def _rrf(local, graph, wl, wg):
    """Weighted RRF (k=60) for the deep-search rules; ties keep graph order first."""
    scores = {}
    for weight, paths in ((wg, graph), (wl, local)):
        for rank, path in enumerate(dict.fromkeys(paths), 1):
            scores[path] = scores.get(path, 0) + Fraction(weight, 60 + rank)
    return sorted(scores, key=scores.get, reverse=True)


def _graph_head_local_tail(local, graph, head, n_local=2):
    """Keep the reranked graph order for the first `head` places, then up to `n_local`
    notes only the local index found, then the rest of the graph, then the other local-only notes."""
    g = list(dict.fromkeys(graph))
    seen = set(g)
    only = [p for p in dict.fromkeys(local) if p not in seen]
    return g[:head] + only[:n_local] + g[head:] + only[n_local:]


def _graph_head_local_rescue(local, graph, head=5, n_local=2):
    """Keep the reranked graph order for the first `head` places, then the top `n_local` local notes
    that are not already in that head (found by the server further down or not at all), then the rest of
    the graph, then the other local notes. Monotone: the server finding a local note lower down never
    pushes it out of the rescue places (top5g_taill2 dropped every note the server had anywhere)."""
    g = list(dict.fromkeys(graph))
    head_part = g[:head]
    placed = set(head_part)
    rescue = [p for p in dict.fromkeys(local) if p not in placed][:n_local]
    placed.update(rescue)
    out = head_part + rescue
    for p in g[head:] + list(dict.fromkeys(local)):
        if p not in placed:
            placed.add(p)
            out.append(p)
    return out


# Deep-search rules (KM 2.0.3). A rule takes (local, graph) and returns one ranked list.
RULES = {
    'lfirst': lambda l, g: list(dict.fromkeys(l)) + [p for p in dict.fromkeys(g) if p not in set(l)],
    'gfirst': lambda l, g: _graph_head_local_tail(l, g, head=len(g), n_local=0),
    'top5g_taill2': lambda l, g: _graph_head_local_tail(l, g, head=5),
    'top6g_taill2': lambda l, g: _graph_head_local_tail(l, g, head=6),
    'top5g_top2l': lambda l, g: _graph_head_local_rescue(l, g, head=5, n_local=2),
    'rrf_1_1': lambda l, g: fuse(l, g),
    'rrf_3_2': lambda l, g: _rrf(l, g, 3, 2),
    'rrf_2_3': lambda l, g: _rrf(l, g, 2, 3),
    'rrf_1_3': lambda l, g: _rrf(l, g, 1, 3),
}


# Which rule deep search uses, by how the search went (KM 2.0.3 · chosen by the numbers below, against criteria set before counting).
# Multi: the reranked server order keeps the first 5 places, then the top 2 local notes not already in those 5
#   (wherever else the server found them), then the rest (2Wiki 1..200 product path, notes all in top 5:
#   1:1 110 -> 189 · server order alone 190). top5g_taill2 (first 2.0.3 candidate) is kept for the records.
# Small: a vault of 50 notes or fewer keeps the local order first. Not because it scored higher: on 14 practice questions (first 5
#   notes) it was level with 1:1, and server order alone got one more. It is the choice that leaves the local order alone.
# Every other state (QUICK · no server · no consent on a big vault · no reranker · hops=0 that was not a model STOP) keeps the 2.0.2 order.
DEEP_RULE_MULTI = 'top5g_top2l'    # follow-up rounds ran (hops >= 1), a later round stopped after a good one, or hops=0 by an explicit one-line model STOP
DEEP_RULE_SMALL = 'lfirst'         # small vault: first pool reranked once, no follow-up rounds


def _guard(local, graph, vault_mode):
    """2.0.3 (E1): other vault = local rank as is · no local rank but a server rank = the server rank
    (2.0.2 returned [] here and dropped every note the server found) · no server rank = local rank. None = fuse."""
    if vault_mode != 'same':
        return list(local)
    if not local:
        return list(dict.fromkeys(graph))
    if not graph:
        return list(local)
    return None


def rule_order(rule, local, graph, *, vault_mode):
    """Same guard as search_order (other vault = local · one side empty = the other side)."""
    early = _guard(local, graph, vault_mode)
    if early is not None:
        return early
    for path in list(local) + list(graph):
        if not isinstance(path, str) or not path.strip():
            raise ValueError('expected a note path')
    return RULES[rule](list(local), list(graph))


def search_order(local, graph, *, vault_mode):
    early = _guard(local, graph, vault_mode)
    if early is not None:
        return early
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
