import runpy
from pathlib import Path

api = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'km_alias_v31.py'))
Resolver, norm, shared = (api[k] for k in ('Resolver', 'norm_key', 'shared_types'))

def key(i):
    return chr(97) + str(i)

def row(i):
    return '\t'.join((key(i), key(i), 's', 'x|y', '', str(i < 188).lower(), ''))

r = Resolver(map(row, range(193)), range(84), map(key, range(200, 280)),
             {key(i): (i,) for i in range(279, 282)}, {279, 280})
assert r.counts == (188, 5, 84, 81)
assert norm('  É\t A ') == 'é a'
assert shared('', 'y', 'x', 'x') == ['x', 'y']
site = tuple(object() for _ in range(4))
def resolve(i, *types):
    return r.resolve_ep_v31(site, key(i), shared(*types))
assert resolve(0, 'x', 'x')[1:] == ('canonical_match', False)
assert r.resolve_ep_v31(site, key(1).upper(), ['y']) == (('ENTITY', key(1), 'y'), 'mapped:s', True)
assert resolve(1)[1] == resolve(1, 'z')[1] == 'isolated_type_rejected'
assert resolve(188, 'x')[1] == 'ordinary'
assert resolve(200)[1] == 'isolated_homonym_bot'
assert resolve(279)[1] == resolve(280)[1] == 'isolated_v3_demoted'
assert resolve(281)[1] == 'ordinary'
assert resolve(279, 'x', 'y')[1] == 'held_cross_pass_type_disagree'
assert resolve(200)[0] != r.resolve_ep_v31((*site[:3], object()), key(200), [])[0]
target = object()
assert r.resolve_ep_v31(site, key(279), ['x', 'y'], target)[0] == ('TARGET', target)
assert r.resolve_ep_v31(site, '  ', [])[0] == ('ENTITY', '  ', '')
assert Resolver([row(0)], [], [key(0)], {}, []).resolve_ep_v31(site, key(0), ['x'])[0][0] == 'ISOLATED'
