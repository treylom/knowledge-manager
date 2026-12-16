import re
import unicodedata


def norm_key(text):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFC', text or '')).strip().lower()


def shared_types(*values):
    return sorted({value for value in values if value})


class Resolver:
    def __init__(self, rows, held_rows, held_names, core, demoted_canons):
        # Headerless TSV lines. Review rows are counts, never a key source.
        self.active = {}
        self.disabled = 0
        for line in rows:
            key, canon, source, allowed, _, enabled, _ = line.rstrip('\r\n').split('\t')
            if enabled == 'true':
                self.active[key] = canon, source, frozenset(allowed.split('|'))
            else:
                self.disabled += 1
        self.review_count = sum(1 for _ in held_rows)
        demoted = set(demoted_canons)
        self.demoted = {key for key, value in core.items() if value[0] in demoted}
        self.isolated = {norm_key(name) for name in held_names if name} | self.demoted

    @property
    def counts(self):
        return len(self.active), self.disabled, self.review_count, len(self.isolated)

    def resolve_ep_v31(self, occurrence, raw, types, confirmed=None):
        # Caller supplies the four-part occurrence and an already validated target.
        if confirmed:
            return ('TARGET', confirmed), 'confirmed_target_id', False
        isolated = ('ISOLATED', *occurrence)
        key = norm_key(raw)
        if len(types) > 1:
            return isolated, 'held_cross_pass_type_disagree', False
        kind = types[0] if types else ''
        if key in self.isolated:
            reason = 'isolated_v3_demoted' if key in self.demoted else 'isolated_homonym_bot'
            return isolated, reason, False
        if key not in self.active:
            return ('ENTITY', raw, kind), 'ordinary', False
        canon, source, allowed = self.active[key]
        if kind not in allowed:
            return isolated, 'isolated_type_rejected', False
        changed = raw != canon
        return ('ENTITY', canon, kind), 'mapped:' + source if changed else 'canonical_match', changed
