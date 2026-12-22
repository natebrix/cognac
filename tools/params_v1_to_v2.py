#!/usr/bin/env python3
"""Params files, version 1 (positional levels) to version 2 (named sections), and the check that they agree
(docs/params_v2_design.md, Dec 2026).

    python3 tools/params_v1_to_v2.py translate V1.par [OUT.par]   # OUT default: stdout
    python3 tools/params_v1_to_v2.py check V1.par [V2.par]        # V2 default: V1's translation
    python3 tools/params_v1_to_v2.py resolve V2.par               # the blocks as the solver resolves them
    python3 tools/params_v1_to_v2.py all [--write]                # every tracked version-1 file: translate and check

This file is the definition of equivalence between the two versions. It holds three models:

  - version 1: a port of the reader (latest/util.C qap_read_params, settings.C settings_read_par) and of the block
    choice (bnb.C pick_param), with the keys that varied by depth (dnn.depths, cut.maxdepth, cut.giveup_depth,
    sb.depths, sb.all, sb.power, sb.gap, sb.exp);
  - version 2: a parser and the first-match rule, as latest/params.C implements them;
  - the translation from the first to the second.

Both models resolve a node, given its depth and its gap, to the same canonical form: the block's rule and QPB values
(those that act), its branching keys, its DNN keys (or no DNN), its strong-branching keys (or none), and the
run-wide keys. `check` compares the two on every depth from 0 past the deepest threshold and on a grid of gaps that
includes every threshold and the next double above it. A child of a DNN miss below the deepest DNN depth keeps the
bound for dnn.ext levels; in version 2 it takes [settings]' DNN keys, which `check` compares with version 1's at
those depths.

Values act or not by kind and rule (latest/branch.C, bnb.C):
  - qpb.fw, qpb.fw_giveup: qp, qp-param, qp-glb (pb runs one Frank-Wolfe step from J/n, which is PB, thesis Lemma
    2.5.1; glb none);
  - qpb.param_step: qp-param, qp-glb (the parametric bound);
  - lookahead_fw: rules 3, 4 and 7-12 under a QPB kind (the children of candidate lines are bounded by QPB; under
    glb and pb by GLB);
  - candidates: rules 3, 4 and 7-12 (rules 1, 2 and 6 read neither).
"""
import math
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------- the registry (latest/settings.C)

KINDS = {0: 'qp', 1: 'qp-param', 2: 'qp-glb', 4: 'glb', 5: 'pb'}
FW_KINDS = {'qp', 'qp-param', 'qp-glb'}
STEP_KINDS = {'qp-param', 'qp-glb'}
LA_RULES = {3, 4, 7, 8, 9, 10, 11, 12}   # rules that read lookahead_fw and candidates

# the version-1 keys that version 2 expresses by blocks
V1_ONLY = {'dnn.depths', 'sb.depths', 'cut.maxdepth', 'cut.giveup_depth'}
# run-wide keys: a node's value reaches another node's computation beyond the bound it hands down
RUN_WIDE = {'ship.bits', 'dnn.warm', 'dnn.ext', 'pool.on', 'dnn.amx', 'cut.grid', 'cut.side', 'cut.regions',
            'cut.regions.hash', 'cut.clusters', 'cut.clusters.hash', 'dnn.warm_y', 'est.xbar', 'est.xbar_mix', 'par.hash'}
# version 1's entries for the keys version 2 retired (V1_ONLY) or changed (one value per [sb] section,
# not a list by depth): latest/settings.C at git tag params-v1. REG is the registry as it is now.
V1_REG = {'dnn.depths': ('s', ''), 'sb.depths': ('s', ''), 'cut.maxdepth': ('i', '1073741824'),
          'cut.giveup_depth': ('i', '0'), 'sb.all': ('i', '-1'), 'sb.power': ('s', '0:8,1:1'),
          'sb.gap': ('s', ''), 'sb.exp': ('s', '')}


def registry():
    """{key: (type, default)} for the policy keys of latest/settings.C"""
    text = open(os.path.join(ROOT, 'latest', 'settings.C')).read()
    out = {}
    for m in re.finditer(r'POLICY\(\s*"([^"]+)",\s*(?:NULL|"[^"]*"),\s*\'(.)\',\s*"([^"]*)"', text):
        out[m.group(1)] = (m.group(2), m.group(3))
    return out


REG = registry()
REG1 = {**REG, **V1_REG}


def retired():
    """the names latest/settings.C retired (RETIRED): a file that sets one fails in both versions, with its note"""
    text = open(os.path.join(ROOT, 'latest', 'settings.C')).read()
    body = text[text.index('static const Retired RETIRED[]'):]
    body = body[:body.index('};')]
    return set(re.findall(r'\{"([a-z][a-z0-9_.]*)",', body))


RETIRED = retired()


def scope(key):
    if key in RUN_WIDE:
        return 'run'
    if key.startswith('branch.'):
        return 'branch'
    if key.startswith('sb.'):
        return 'sb'
    if key.startswith('dnn.') or key.startswith('cut.'):
        return 'dnn'
    return 'run'


def typed(key, text, v2=False):
    t = (REG if v2 else REG1)[key][0]
    if t == 'i':
        return int(text)
    if t == 'd':
        return float(text)
    return text


def keys_of(sc):
    return sorted(k for k in REG if scope(k) == sc and k not in V1_ONLY)


# ---------------------------------------------------------------- version 1

class V1Error(Exception):
    pass


def _lead(tok, conv):
    """the value istream >> reads from the start of tok (an int or a double prefix), or V1Error"""
    pat = r'[+-]?\d+' if conv is int else r'[+-]?(\d+\.?\d*([eE][+-]?\d+)?|\.\d+([eE][+-]?\d+)?)'
    m = re.match(pat, tok)
    if not m:
        raise V1Error(f'expected a number, got {tok!r}')
    return conv(m.group(0))


def read_v1(path):
    """(levels, sym_file, max_depth, settings: {key: text}, settings_lines) as the version-1 reader reads them"""
    lines = open(path).read().split('\n')
    pos = [0]

    def value(conv):
        while pos[0] < len(lines) and not lines[pos[0]].split():
            pos[0] += 1
        if pos[0] >= len(lines):
            raise V1Error('the file ends early')
        v = _lead(lines[pos[0]].split()[0], conv)
        pos[0] += 1   # skip_line: the rest of the line
        return v

    sym = value(int)
    sym_file = None
    if sym:
        sym_file = lines[pos[0]].strip()
        pos[0] += 1
    max_depth = value(int)
    nlevel = value(int)
    if nlevel < 1 or nlevel > 100:
        raise V1Error('bad number of levels')
    levels = []
    for i in range(nlevel):
        lv = {}
        if i < nlevel - 1:
            lv['gap'] = value(float)
            lv['depth'] = value(int)
        else:
            lv['gap'], lv['depth'] = -1.0, 1000
        for k in ('rule', 'fw', 'fw_giveup', 'lookahead_fw', 'bound', 'param_step', 'candidates'):
            lv[k] = value(int)
        if lv['bound'] == 5:
            lv['fw'] = lv['fw_giveup'] = 1
        levels.append(lv)
    for i, q in enumerate(levels):
        if (q['rule'] < 1 or q['rule'] > 12 or q['rule'] == 5 or q['bound'] not in KINDS or q['fw'] < 0 or
                q['fw_giveup'] < 0 or q['lookahead_fw'] < 0 or q['candidates'] < 0 or
                (q['bound'] == 1 and q['param_step'] < 1)):
            raise V1Error(f'level {i + 1} is not valid')
    rest = '\n'.join(lines[pos[0]:]).split()
    if rest and not rest[0].startswith('['):
        raise V1Error('more data than its levels')
    settings, slines = read_settings(lines)
    return levels, sym_file, max_depth, settings, slines


def read_settings(lines):
    """the [settings] section as settings_read_par reads it: {key: text} (the last of a repeated key), and the
    section's lines from its header on"""
    out, start = {}, None
    for n, line in enumerate(lines):
        t = line.strip()
        if start is None:
            if t == '[settings]':
                start = n
            continue
        if not t or t.startswith('#'):
            continue
        if t.startswith('['):
            raise V1Error(f'unknown section {t}')
        if '=' not in t:
            raise V1Error(f'expected key = value, got {t!r}')
        k, v = t.split('=', 1)
        k, v = k.strip(), v.strip()
        if ' #' in v:
            v = v[:v.index(' #')].strip()
        out[k] = v   # a key not in the registry fails at load in both versions; the models leave it out
    return out, ([] if start is None else lines[start:])


def v1_value(settings, key):
    return typed(key, settings.get(key, REG1[key][1]))


def depth_list(text):
    """sb.gap, sb.power: 'D:V,...' (or a bare V for sb.power) as [(D, V)]"""
    if not text:
        return []
    if ':' not in text:
        return [(0, float(text))]
    return [(int(a), float(b)) for a, b in (p.split(':', 1) for p in text.split(','))]


def exp_list(text):
    """sb.exp: a bare V or 'D:V,...' (V = L, auto, auto:eps) as [(D, V text)]"""
    if not text:
        return []
    if ',' not in text and (text.startswith('auto') or ':' not in text):
        return [(0, text)]
    out = []
    for p in text.split(','):
        d, v = p.split(':', 1)
        out.append((int(d), v))
    return out


def at_depth(lst, d):
    v = None
    for D, x in lst:
        if d >= D:
            v = x
    return v


def exp_canon(v):
    """an sb.exp value in a form that compares: ('L', float) or ('auto', eps); None for the power"""
    if v is None or v == '':
        return None
    if v.startswith('auto'):
        return ('auto', float(v[5:]) if v.startswith('auto:') else 0.10)
    L = float(v)
    return None if L == 0 else ('L', L)


class V1Model:
    """a version-1 file's choice of values at a node (depth, gap)"""

    def __init__(self, path):
        self.levels, self.sym_file, self.max_depth, self.settings, self.slines = read_v1(path)
        s = self.settings
        dd = s.get('dnn.depths', '')
        self.dnn = tuple(int(x) for x in dd.split(':')) if dd else None
        sd = s.get('sb.depths', '')
        self.sb = tuple(int(x) for x in sd.split(':')) if sd else None
        self.cut_maxdepth = v1_value(s, 'cut.maxdepth')
        self.giveup_depth = v1_value(s, 'cut.giveup_depth')
        self.sb_all = v1_value(s, 'sb.all')
        self.sb_power = depth_list(s.get('sb.power', REG1['sb.power'][1]))
        self.sb_gap = depth_list(s.get('sb.gap', ''))
        self.sb_exp = exp_list(s.get('sb.exp', ''))

    def level(self, d, g):
        """bnb.C pick_param"""
        L = self.levels
        i = 0
        while i < len(L) - 1 and g <= L[i]['gap']:
            i += 1
        while i < len(L) - 1 and d > L[i]['depth']:
            i += 1
        return 0 if d == 0 else i

    def dnn_keys(self, d):
        out = {k: v1_value(self.settings, k) for k in keys_of('dnn')}
        if d > self.cut_maxdepth:
            out['cut.zone'] = 0.0
        if d < self.giveup_depth:
            out['cut.giveup'] = ''
        return out

    def sb_keys(self, d):
        out = {k: v1_value(self.settings, k) for k in keys_of('sb') if k not in ('sb.all', 'sb.power', 'sb.gap', 'sb.exp')}
        out['sb.all'] = 1 if d <= self.sb_all else 0
        out['sb.power'] = at_depth(self.sb_power, d)
        g = at_depth(self.sb_gap, d)
        out['sb.gap'] = 0.0 if g is None else g
        out['sb.exp'] = exp_canon(at_depth(self.sb_exp, d))
        return out

    def node(self, d, g):
        lv = self.levels[self.level(d, g)]
        dnn_on = self.dnn is not None and self.dnn[0] <= d <= self.dnn[1]
        sb_on = self.sb is not None and self.sb[0] <= d <= self.sb[1]
        return canon(lv['rule'], KINDS[lv['bound']], lv, {k: v1_value(self.settings, k) for k in keys_of('branch')},
                     self.dnn_keys(d) if dnn_on else None, self.sb_keys(d) if sb_on else None)

    def run_wide(self):
        return {k: v1_value(self.settings, k) for k in keys_of('run') if k != 'par.hash'}

    def dnn_anchor(self):
        return self.dnn[1] if self.dnn else None


def canon(rule, kind, q, branch, dnn, sb):
    """a node's values in the form both models produce: only the values that act"""
    out = {'rule': rule, 'qpb.kind': kind}
    if kind in FW_KINDS:
        out['qpb.fw'], out['qpb.fw_giveup'] = q['fw'], q['fw_giveup']
    if kind in STEP_KINDS:
        out['qpb.param_step'] = q['param_step']
    if rule in LA_RULES:
        out['candidates'] = q['candidates']
        if kind in FW_KINDS:
            out['lookahead_fw'] = q['lookahead_fw']
    out['branch'] = branch
    out['dnn'] = dnn
    out['sb'] = sb
    return out


# ---------------------------------------------------------------- version 2

class V2Error(Exception):
    pass


NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._+-]*$')
SECTION_TYPES = ('block', 'branch', 'sb', 'qpb', 'dnn')
QPB_KEYS = ('qpb.kind', 'qpb.fw', 'qpb.fw_giveup', 'qpb.param_step')
BRANCH_OWN = ('rule', 'lookahead_fw', 'candidates')
BLOCK_KEYS = ('when', 'branch', 'bounds', 'strong')
INF = float('inf')


def parse_v2(path_or_text, is_text=False):
    """[(type, name, {key: value}, line)] in file order; [settings] has type 'settings' and name None"""
    text = path_or_text if is_text else open(path_or_text).read()
    where = '<text>' if is_text else path_or_text
    sections, cur, seen = [], None, set()
    for n, line in enumerate(text.split('\n'), 1):
        t = line.strip()
        if not t or t.startswith('#'):
            continue
        if t.startswith('['):
            m = re.match(r'\[\s*(\w+)(?:\s+(\S+))?\s*\]$', t)
            if not m:
                raise V2Error(f'{where}:{n}: a section header is [type NAME] or [settings], not {t}')
            typ, name = m.group(1), m.group(2)
            if typ == 'settings':
                if name is not None:
                    raise V2Error(f'{where}:{n}: [settings] has no name')
                if 'settings' in seen:
                    raise V2Error(f'{where}:{n}: a second [settings]')
                seen.add('settings')
            elif typ in SECTION_TYPES:
                if not name or not NAME.match(name):
                    raise V2Error(f'{where}:{n}: [{typ} NAME] needs a name of letters, digits and . _ + -')
                if name in seen or name == 'dnn':
                    raise V2Error(f'{where}:{n}: the name {name} is taken')
                seen.add(name)
            else:
                raise V2Error(f'{where}:{n}: unknown section type {typ}')
            cur = [typ, name, {}, n]
            sections.append(cur)
            continue
        if cur is None:
            raise V2Error(f'{where}:{n}: a version-2 file starts with a section; this line is outside one'
                          ' (a version-1 file? tools/params_v1_to_v2.py translates it; git tag params-v1)')
        if '=' not in t:
            raise V2Error(f'{where}:{n}: expected key = value, got {t!r}')
        k, v = t.split('=', 1)
        k, v = k.strip(), v.strip()
        if ' #' in v:
            v = v[:v.index(' #')].strip()
        if k in cur[2]:
            raise V2Error(f'{where}:{n}: {k} is set twice in this section')
        cur[2][k] = (v, n)
    return [(typ, name, {k: v for k, (v, _) in kv.items()}, n) for typ, name, kv, n in sections], where


def parse_when(text, where):
    """'depth A', 'depth A:B', 'depth A:' then optionally ', gap > G' and/or ', gap <= H' -> (a, b, lo, hi)"""
    parts = [p.strip() for p in text.split(',')]
    m = re.match(r'depth\s+(\d+)(?:\s*(:)\s*(\d+)?)?$', parts[0])
    if not m:
        raise V2Error(f'{where}: when needs depth A, depth A:B or depth A: first, not {text!r}')
    a = int(m.group(1))
    b = a if not m.group(2) else (int(m.group(3)) if m.group(3) else INF)
    if b < a:
        raise V2Error(f'{where}: when: depth {a}:{b} is empty')
    lo, hi = -INF, INF
    for p in parts[1:]:
        g = re.match(r'gap\s*(>|<=)\s*([-+0-9.eE]+)$', p)
        if not g:
            raise V2Error(f'{where}: when: expected gap > G or gap <= H, not {p!r}')
        v = float(g.group(2))
        if g.group(1) == '>':
            if lo != -INF:
                raise V2Error(f'{where}: when: gap > is given twice')
            lo = v
        else:
            if hi != INF:
                raise V2Error(f'{where}: when: gap <= is given twice')
            hi = v
    if not lo < hi:
        raise V2Error(f'{where}: when: no gap is above {lo} and at most {hi}')
    return a, b, lo, hi


def _check_value(key, v, where, v2=True):
    try:
        x = typed(key, v, v2=v2)
    except ValueError:
        raise V2Error(f'{where}: {key} = {v} does not parse')
    return x


class V2Model:
    """a version-2 file resolved: its blocks in order, each with its condition and canonical values"""

    def __init__(self, path_or_text, is_text=False, strict=False):
        sections, where = parse_v2(path_or_text, is_text)
        self.where = where
        by = {}
        settings = {}
        for typ, name, kv, n in sections:
            if typ == 'settings':
                settings = kv
            else:
                by[name] = (typ, kv, n)
        self.settings = {}
        self.retired = set()
        for k, v in settings.items():
            if k in V1_ONLY:
                raise V2Error(f'{where}: [settings] {k} is a version-1 key: blocks say where the DNN bound, its '
                              'cut phase and strong branching run (docs/params_v2_design.md)')
            if k not in REG:
                if strict:
                    raise V2Error(f'{where}: [settings] unknown key {k}'
                                  + (' (retired: latest/settings.C RETIRED)' if k in RETIRED else ''))
                self.retired.add(k)
                continue
            self.settings[k] = _check_value(k, v, f'{where}: [settings]')

        def default(k):
            return self.settings[k] if k in self.settings else typed(k, REG[k][1], v2=True)

        def own(typ, name, kv, allowed_scope, extra=()):
            out = {}
            for k, v in kv.items():
                if k in extra:
                    continue
                if k in V1_ONLY:
                    raise V2Error(f'{where}: [{typ} {name}] {k} is a version-1 key')
                if k not in REG:
                    raise V2Error(f'{where}: [{typ} {name}] unknown key {k}')
                if scope(k) != allowed_scope:
                    raise V2Error(f'{where}: [{typ} {name}] {k} is a {scope(k)} key: it belongs in '
                                  + ('[settings]' if scope(k) == 'run' else f'[{scope(k)}] or [settings]'))
                out[k] = _check_value(k, v, f'{where}: [{typ} {name}]')
            return out

        def ref(name, typ, blk):
            if name not in by or by[name][0] != typ:
                raise V2Error(f'{where}: [block {blk}] names {typ} {name}, which the file does not define')
            return by[name]

        self.blocks = []
        used = set()
        for typ, name, kv, n in sections:
            if typ != 'block':
                continue
            for k in kv:
                if k not in BLOCK_KEYS:
                    raise V2Error(f'{where}: [block {name}] unknown key {k} (when, branch, bounds, strong)')
            for k in ('branch', 'bounds'):
                if k not in kv:
                    raise V2Error(f'{where}: [block {name}] needs {k}')
            cond = parse_when(kv['when'], f'{where}: [block {name}]') if 'when' in kv else None
            # bounds = QPB[, DNN]
            names = [x.strip() for x in kv['bounds'].split(',')]
            if not 1 <= len(names) <= 2 or not all(names):
                raise V2Error(f'{where}: [block {name}] bounds = QPBNAME[, DNNNAME]')
            _, qkv, _ = ref(names[0], 'qpb', name)
            used.add(names[0])
            q = self.qpb(names[0], qkv)
            dnn = None
            if len(names) == 2:
                if names[1] == 'dnn':
                    dnn = {k: default(k) for k in keys_of('dnn')}
                else:
                    _, dkv, _ = ref(names[1], 'dnn', name)
                    used.add(names[1])
                    dnn = {k: default(k) for k in keys_of('dnn')}
                    dnn.update(own('dnn', names[1], dkv, 'dnn'))
            _, bkv, _ = ref(kv['branch'], 'branch', name)
            used.add(kv['branch'])
            if 'rule' not in bkv:
                raise V2Error(f'{where}: [branch {kv["branch"]}] needs rule')
            rule = _int(bkv['rule'], f'{where}: [branch {kv["branch"]}] rule')
            if rule not in range(1, 13) or rule == 5:
                raise V2Error(f'{where}: [branch {kv["branch"]}] rule {rule} does not exist (1-4, 6-12)')
            br = {k: default(k) for k in keys_of('branch')}
            br.update(own('branch', kv['branch'], bkv, 'branch', BRANCH_OWN))
            la = {}
            for k in ('lookahead_fw', 'candidates'):
                if k in bkv:
                    if rule not in LA_RULES:
                        raise V2Error(f'{where}: [branch {kv["branch"]}] rule {rule} does not read {k}')
                    la[k] = _int(bkv[k], f'{where}: [branch {kv["branch"]}] {k}',
                                 allow_all=(k == 'candidates'))
                elif rule in LA_RULES and (k == 'candidates' or q['qpb.kind'] in FW_KINDS):
                    raise V2Error(f'{where}: [block {name}] rule {rule} needs {k} in [branch {kv["branch"]}]')
            if rule in (10, 11) and not br['branch.la_exp'] > 0:
                raise V2Error(f'{where}: [block {name}] rule {rule} needs branch.la_exp')
            sb = None
            if 'strong' in kv:
                if dnn is None:
                    raise V2Error(f'{where}: [block {name}] strong branching needs a DNN state: its bounds list '
                                  'no DNN')
                _, skv, _ = ref(kv['strong'], 'sb', name)
                used.add(kv['strong'])
                sb = {k: default(k) for k in keys_of('sb')}
                sb.update(own('sb', kv['strong'], skv, 'sb'))
                sb['sb.exp'] = exp_canon(sb['sb.exp'])
            vals = canon(rule, q['qpb.kind'], {'fw': q.get('qpb.fw'), 'fw_giveup': q.get('qpb.fw_giveup'),
                                                'param_step': q.get('qpb.param_step'),
                                                'lookahead_fw': la.get('lookahead_fw'),
                                                'candidates': la.get('candidates')}, br, dnn, sb)
            self.blocks.append((name, cond, vals))
        if not self.blocks:
            raise V2Error(f'{where}: no [block] sections')
        for name, (typ, _, _) in by.items():
            if typ != 'block' and name not in used:
                raise V2Error(f'{where}: [{typ} {name}] is not used by any block')
        catch = [b for b in self.blocks if b[1] is None]
        if len(catch) != 1 or self.blocks[-1][1] is not None:
            raise V2Error(f'{where}: exactly one block has no when, and it is the last')
        if any(v['sb'] is not None for _, _, v in self.blocks) and not default('dnn.warm'):
            raise V2Error(f'{where}: strong branching needs dnn.warm = 1')
        self.ext_dnn = {k: default(k) for k in keys_of('dnn')}
        if not (default('dnn.warm') and default('pool.on')) and (self.ext_dnn['dnn.packet_geo'] or any(
                v['dnn'] and v['dnn']['dnn.packet_geo'] for _, _, v in self.blocks)):
            raise V2Error(f'{where}: dnn.packet_geo needs dnn.warm = 1 and pool.on = 1')
        self.run = {k: default(k) for k in keys_of('run') if k != 'par.hash'}
        self._unreachable()

    @staticmethod
    def qpb(name, kv):
        for k in kv:
            if k not in QPB_KEYS:
                raise V2Error(f'[qpb {name}] unknown key {k} ({", ".join(QPB_KEYS)})')
        kind = kv.get('qpb.kind')
        if kind not in KINDS.values():
            raise V2Error(f'[qpb {name}] qpb.kind is one of {", ".join(KINDS.values())}')
        out = {'qpb.kind': kind}
        for k, kinds in (('qpb.fw', FW_KINDS), ('qpb.fw_giveup', FW_KINDS), ('qpb.param_step', STEP_KINDS)):
            if kind in kinds:
                if k not in kv:
                    raise V2Error(f'[qpb {name}] qpb.kind {kind} needs {k}')
                out[k] = _int(kv[k], f'[qpb {name}] {k}')
                if out[k] < (1 if k == 'qpb.param_step' else 0):
                    raise V2Error(f'[qpb {name}] {k} = {out[k]} is out of range')
            elif k in kv:
                raise V2Error(f'[qpb {name}] qpb.kind {kind} does not use {k}'
                              + (' (pb is the first Frank-Wolfe bound from J/n: no budgets)' if kind == 'pb' else ''))
        return out

    def _unreachable(self):
        """a block every node of which an earlier block takes is an error"""
        ds = sorted({0} | {x for _, c, _ in self.blocks if c for x in (c[0], c[1] + 1) if x != INF})
        gs = sorted({x for _, c, _ in self.blocks if c for x in (c[2], c[3]) if abs(x) != INF})
        cells_g = [(-INF if i == 0 else gs[i - 1], gs[i] if i < len(gs) else INF) for i in range(len(gs) + 1)]
        cells_d = [(ds[i], ds[i + 1] - 1 if i + 1 < len(ds) else INF) for i in range(len(ds))]
        taken = set()
        for name, c, _ in self.blocks:
            mine = {(i, j) for i, (da, db) in enumerate(cells_d) for j, (ga, gb) in enumerate(cells_g)
                    if c is None or (c[0] <= da and db <= c[1] and c[2] <= ga and gb <= c[3])}
            if not mine - taken:
                raise V2Error(f'{self.where}: [block {name}] is unreachable: earlier blocks take every node it '
                              'describes')
            taken |= mine

    def block_index(self, d, g):
        for i, (_, c, _) in enumerate(self.blocks):
            if c is None or (c[0] <= d <= c[1] and c[2] < g <= c[3]):
                return i
        raise AssertionError('the catch-all block')

    def node(self, d, g):
        return self.blocks[self.block_index(d, g)][2]

    def dnn_anchor(self):
        """the deepest depth at which a block lists DNN (dnn.ext counts from it); None for none"""
        deep = None
        for _, c, v in self.blocks:
            if v['dnn'] is not None:
                b = INF if c is None else c[1]
                deep = b if deep is None else max(deep, b)
        return deep


def _int(v, where, allow_all=False):
    if allow_all and v == 'all':
        return 1 << 30
    try:
        return int(v)
    except ValueError:
        raise V2Error(f'{where} = {v} is not an integer')


# ---------------------------------------------------------------- the translation

def fmt(x):
    if isinstance(x, float):
        return str(int(x)) if x.is_integer() and abs(x) < 1e15 else repr(x)
    return str(x)


def _gap_text(v1, g):
    """a gap threshold as the version-1 file wrote it (the same double)"""
    for lv in v1.levels[:-1]:
        if lv['gap'] == g:
            return lv.get('gap_text', fmt(g))
    return fmt(g)


def translate(path):
    v1 = V1Model(path)
    raw = open(path).read().split('\n')
    gap_texts = _gap_texts(raw, len(v1.levels))
    for lv, t in zip(v1.levels, gap_texts):
        lv['gap_text'] = t
    dnn_on = v1.dnn is not None
    # [settings]: the file's lines, less the keys blocks now express; cut.zone and cut.giveup as they act below the
    # deepest DNN depth (a child of a miss there keeps [settings]' DNN keys for dnn.ext levels)
    ext = v1.dnn_keys(v1.dnn[1]) if dnn_on else None
    base = {k: v1_value(v1.settings, k) for k in keys_of('dnn')}
    settings_out = []
    seen = {}
    for line in v1.slines[1:]:
        t = line.strip()
        if t and not t.startswith('#') and '=' in t:
            seen[t.split('=', 1)[0].strip()] = seen.get(t.split('=', 1)[0].strip(), 0) + 1
    count = {}
    for line in v1.slines[1:]:
        t = line.strip()
        if t and not t.startswith('#') and '=' in t:
            k = t.split('=', 1)[0].strip()
            count[k] = count.get(k, 0) + 1
            if count[k] < seen[k]:
                continue   # a repeated key: version 1 kept the last
            if k in V1_ONLY or k in ('sb.all', 'sb.power', 'sb.gap', 'sb.exp'):
                continue
            if ext is not None and k in ('cut.zone', 'cut.giveup') and ext[k] != base[k]:
                was = t.split('=', 1)[1].strip()
                where = (f'through depth {v1.cut_maxdepth}' if k == 'cut.zone' else f'from depth {v1.giveup_depth}')
                if ext[k] == '':
                    settings_out.append(f'# {k} unset: version 1 set {was} {where}: the blocks there list a [dnn] section with it')
                else:
                    settings_out.append(f'{k} = {fmt(ext[k])}   # version 1 set {was} {where}: the blocks there list a [dnn] section with it')
                continue
        settings_out.append(line)
    while settings_out and not settings_out[-1].strip():
        settings_out.pop()

    # the depth classes: every depth from 0 past the deepest threshold, by its profile over the gap intervals.
    # A node's gap is positive (its bound is at most the incumbent less DELTA > 0), or +inf before there is an
    # incumbent (the gap is then NaN, which version 1 took as above every threshold): the pieces cover (0, inf].
    thresholds = sorted({lv['gap'] for lv in v1.levels[:-1] if lv['gap'] > 0})
    cells = [(None if i == 0 else thresholds[i - 1], thresholds[i] if i < len(thresholds) else INF)
             for i in range(len(thresholds) + 1)]
    dmax = deepest(v1) + 1
    qpbs, branches, dnns, sbs = {}, {}, {}, {}

    def qpb_vals(lv):
        kind = KINDS[lv['bound']]
        vals = {'qpb.kind': kind}
        if kind in FW_KINDS:
            vals['qpb.fw'], vals['qpb.fw_giveup'] = lv['fw'], lv['fw_giveup']
        if kind in STEP_KINDS:
            vals['qpb.param_step'] = lv['param_step']
        return vals

    def branch_vals(lv):
        vals = {'rule': lv['rule']}
        if lv['rule'] in LA_RULES:
            if KINDS[lv['bound']] in FW_KINDS:
                vals['lookahead_fw'] = lv['lookahead_fw']
            vals['candidates'] = lv['candidates']
        return vals

    def at(d, cell):
        g = cell[1] if cell[1] != INF else (cell[0] + 1.0 if cell[0] is not None else 1.0)
        lvi = v1.level(d, g)
        lv = v1.levels[lvi]
        dk = v1.dnn_keys(d) if dnn_on and v1.dnn[0] <= d <= v1.dnn[1] else None
        sk = v1.sb_keys(d) if v1.sb and v1.sb[0] <= d <= v1.sb[1] else None
        return (_freeze(qpb_vals(lv)), _freeze(branch_vals(lv)), _freeze(dk), _freeze(sk)), lvi

    profiles, levels_at = [], []
    for d in range(dmax + 1):
        merged, lvls = [], []   # (lower bound of the piece, values), from the lowest gap up; its levels
        for c in cells:
            k, lvi = at(d, c)
            if merged and merged[-1][1] == k:
                lvls[-1].add(lvi)
                continue
            merged.append((c[0], k))
            lvls.append({lvi})
        profiles.append(tuple(merged))
        levels_at.append(lvls)
    ranges = []   # [a, b, profile, levels per piece]
    for d, p in enumerate(profiles):
        if ranges and ranges[-1][2] == p:
            ranges[-1][1] = d
            for acc, new in zip(ranges[-1][3], levels_at[d]):
                acc |= new
        else:
            ranges.append([d, d, p, [set(x) for x in levels_at[d]]])
    ranges[-1][1] = INF

    blocks = []
    for a, b, prof, lvls in ranges:
        for (lo, (qk, bk, dk, sk)), lv_set in reversed(list(zip(prof, lvls))):   # highest gap first
            q = qpbs.setdefault(qk, {k: dict(qk)[k] for k in QPB_KEYS if k in dict(qk)})
            br = branches.setdefault(bk, {k: dict(bk)[k] for k in BRANCH_OWN if k in dict(bk)})
            dsec = None
            if dk is not None:
                diff = {k: v for k, v in dict(dk).items() if v != ext[k]}
                dsec = dnns.setdefault(_freeze(diff), (diff, set()))[0] if diff else 'dnn'
            ssec = None
            if sk is not None:
                sd = dict(sk)
                ssec = sbs.setdefault(_freeze(sd), (sd, set()))[0]
                sbs[_freeze(sd)][1].update(range(a, (b if b != INF else dmax) + 1))
            blocks.append({'a': a, 'b': b, 'lo': lo, 'levels': sorted(lv_set), 'qpb': q, 'branch': br,
                           'dnn': dsec, 'sb': ssec})

    # names
    qnames = _names([(_freeze(v), _qpb_label(v)) for v in qpbs.values()], [_qpb_label(v, full=True) for v in qpbs.values()])
    bnames = _names([(_freeze(v), _branch_label(v)) for v in branches.values()],
                    [_branch_label(v, full=True) for v in branches.values()])
    dnames = {}
    for k, (diff, depths) in dnns.items():
        parts = []
        if 'cut.zone' in diff:
            parts.append('cut' if diff['cut.zone'] > 0 else 'nocut')
        if 'cut.giveup' in diff:
            parts.append('giveup' if diff['cut.giveup'] else 'nogiveup')
        dnames[k] = 'dnn-' + '-'.join(parts or ['x'])
    snames = {}
    for k, (sd, depths) in sbs.items():
        lo_d, hi_d = min(depths), max(depths)
        snames[k] = 'sb-root' if hi_d == 0 else f'sb-d{lo_d}' if lo_d == hi_d else f'sb-d{lo_d}-{hi_d}'
    if len(set(snames.values())) < len(snames):
        for i, k in enumerate(sorted(snames, key=lambda k: min(sbs[k][1]))):
            snames[k] += f'-{i + 1}'

    out = [f'# {os.path.relpath(os.path.abspath(path), ROOT)} in params version 2 (docs/params_v2_design.md),',
           '# translated from version 1 by tools/params_v1_to_v2.py: the same search. Version 1\'s levels, with their',
           '# comments, are at git tag params-v1. Each block notes the version-1 level it comes from.']
    if v1.sym_file:
        out.append(f'# Version 1 named the symmetry file {v1.sym_file}: pass -s {v1.sym_file}.')
    if v1.max_depth >= 0:
        out.append(f'# Version 1 limited the search to depth {v1.max_depth}: pass -d {v1.max_depth}.')
    out.append('')
    out.append('[settings]')
    out += settings_out
    out.append('')
    for k, v in qpbs.items():
        out.append(f'[qpb {qnames[k]}]')
        out += [f'{kk} = {fmt(vv)}' for kk, vv in v.items()]
        out.append('')
    for k, v in branches.items():
        out.append(f'[branch {bnames[k]}]')
        out += [f'{kk} = {fmt(vv)}' for kk, vv in v.items()]
        out.append('')
    for k, (diff, _) in dnns.items():
        out.append(f'[dnn {dnames[k]}]')
        out += [f'{kk} = {fmt(vv)}' for kk, vv in diff.items()]
        out.append('')
    for k, (sd, _) in sorted(sbs.items(), key=lambda kv: min(kv[1][1])):
        out.append(f'[sb {snames[k]}]')
        for kk in ('sb.all', 'sb.power', 'sb.gap', 'sb.exp'):
            v = sd[kk]
            if kk == 'sb.exp':
                if v is not None:
                    out.append(f'sb.exp = {fmt(v[1]) if v[0] == "L" else "auto" if v[1] == 0.10 else "auto:" + fmt(v[1])}')
            elif v != typed(kk, REG[kk][1], v2=True):
                out.append(f'{kk} = {fmt(v)}')
        if out[-1].startswith('[sb '):
            out.append("# [settings]' sb keys")
        out.append('')
    names = set()
    for blk in blocks:
        last = blk is blocks[-1]
        if blk['b'] == INF:
            dname = f'd{blk["a"]}+' if blk['a'] > 0 else 'all'
        else:
            dname = f'd{blk["a"]}' if blk['a'] == blk['b'] else f'd{blk["a"]}-{blk["b"]}'
        name = 'rest' if last else dname + (f'-gt{_gap_text(v1, blk["lo"])}' if blk['lo'] is not None else '')
        assert name not in names, name
        names.add(name)
        lv = blk['levels']
        out.append(f'# version 1: level{"s" if len(lv) > 1 else ""} ' + ', '.join(str(i + 1) for i in lv))
        out.append(f'[block {name}]')
        if not last:
            w = f'depth {blk["a"]}' + ('' if blk['a'] == blk['b'] else ':' if blk['b'] == INF else f':{blk["b"]}')
            if blk['lo'] is not None:
                w += f', gap > {_gap_text(v1, blk["lo"])}'
            out.append(f'when = {w}')
        out.append(f'branch = {bnames[_freeze(blk["branch"])]}')
        if blk['sb'] is not None:
            out.append(f'strong = {snames[_freeze(blk["sb"])]}')
        b = qnames[_freeze(blk['qpb'])]
        if blk['dnn'] is not None:
            b += ', ' + ('dnn' if blk['dnn'] == 'dnn' else dnames[_freeze(blk['dnn'])])
        out.append(f'bounds = {b}')
        out.append('')
    return '\n'.join(out).rstrip('\n') + '\n'


def _gap_texts(raw, nlevel):
    """the gap thresholds' text as the version-1 file wrote them (for when lines)"""
    toks = []
    for line in raw:
        if line.strip().startswith('['):
            break
        if line.split():
            toks.append(line.split()[0])
    # sym, (file), max depth, nlevel, then per level: gap, depth (not the last), 7 values
    i = 3 if toks[0] == '0' else 4
    out = []
    for k in range(nlevel):
        if k < nlevel - 1:
            out.append(toks[i])
            i += 9
        else:
            out.append(None)
    return out


def deepest(v1):
    """past this depth nothing in the file varies"""
    ds = [lv['depth'] for lv in v1.levels[:-1]]
    if v1.dnn:
        ds += list(v1.dnn)
    if v1.sb:
        ds += list(v1.sb)
    ds += [v1.sb_all] + [d for d, _ in v1.sb_power + v1.sb_gap] + [d for d, _ in v1.sb_exp]
    if v1.cut_maxdepth < 1 << 20:
        ds.append(v1.cut_maxdepth)
    ds.append(v1.giveup_depth)
    return max([0] + [d for d in ds if d < 1000])


def _freeze(x):
    if x is None:
        return None
    if isinstance(x, dict):
        return tuple(sorted((k, _freeze(v)) for k, v in x.items()))
    if isinstance(x, (list, tuple)):
        return tuple(_freeze(v) for v in x)
    return x


def _qpb_label(v, full=False):
    kind = v['qpb.kind']
    base = {'qp-param': 'qpb', 'qp': 'qp', 'qp-glb': 'qpglb', 'glb': 'glb', 'pb': 'pb'}[kind]
    if kind not in FW_KINDS:
        return base
    s = f'{base}{v["qpb.fw"]}'
    if full:
        s += f'-{v["qpb.fw_giveup"]}' + (f'-s{v["qpb.param_step"]}' if kind in STEP_KINDS else '')
    return s


def _branch_label(v, full=False):
    s = f'r{v["rule"]}'
    if full:
        if 'lookahead_fw' in v:
            s += f'-la{v["lookahead_fw"]}'
        if 'candidates' in v:
            s += f'-c{v["candidates"]}'
    return s


def _names(short, full):
    """the short label where it names one section, else the full one"""
    out = {}
    counts = {}
    for _, s in short:
        counts[s] = counts.get(s, 0) + 1
    for (k, s), f in zip(short, full):
        out[k] = s if counts[s] == 1 else f
    assert len(set(out.values())) == len(out), out
    return out


# ---------------------------------------------------------------- the check

def gap_grid(*models):
    ts = set()
    for m in models:
        if isinstance(m, V1Model):
            ts |= {lv['gap'] for lv in m.levels[:-1]}
        else:
            ts |= {x for _, c, _ in m.blocks if c for x in (c[2], c[3]) if abs(x) != INF}
    grid = {1e-9, 0.05, 0.5, 1.0, 1.5, 3.0, INF}
    for t in ts:
        grid |= {t, math.nextafter(t, INF), math.nextafter(t, -INF)}
    return sorted(g for g in grid if g > 0)   # a node's gap: positive, or +inf (NaN) before an incumbent


def check(v1_path, v2_text=None, v2_path=None):
    """[] when the version-2 file resolves every node as the version-1 file does, else the differences"""
    v1 = V1Model(v1_path)
    v2 = V2Model(v2_path) if v2_path else V2Model(v2_text if v2_text is not None else translate(v1_path), is_text=True)
    bad = []
    depths = range(0, max(deepest(v1), max([c[0] for _, c, _ in v2.blocks if c] + [0])) + 3)
    for d in depths:
        for g in gap_grid(v1, v2):
            a, b = v1.node(d, g), v2.node(d, g)
            if a != b:
                diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
                bad.append(f'depth {d}, gap {g!r}: ' + ', '.join(
                    f'{k}: {a.get(k)!r} vs {b.get(k)!r}' if k not in ('dnn', 'sb', 'branch') else
                    f'{k}: ' + _dict_diff(a.get(k), b.get(k)) for k in diff))
                if len(bad) > 20:
                    return bad
    if v1.run_wide() != v2.run:
        bad.append('run-wide: ' + _dict_diff(v1.run_wide(), v2.run))
    a1, a2 = v1.dnn_anchor(), v2.dnn_anchor()
    if a1 != a2:
        bad.append(f'the deepest DNN depth (dnn.ext counts from it): {a1} vs {a2}')
    if a1 is not None and v1.run_wide()['dnn.ext'] > 0:
        for d in range(a1 + 1, a1 + v1.run_wide()['dnn.ext'] + 1):
            if v1.dnn_keys(d) != v2.ext_dnn:
                bad.append(f'a child of a miss at depth {d}: ' + _dict_diff(v1.dnn_keys(d), v2.ext_dnn))
                break
    return bad


def _dict_diff(a, b):
    if a is None or b is None:
        return f'{"none" if a is None else "set"} vs {"none" if b is None else "set"}'
    return '; '.join(f'{k} {a.get(k)!r} vs {b.get(k)!r}' for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k))


def tracked_v1():
    files = subprocess.run(['git', 'ls-files', '*.par'], cwd=ROOT, capture_output=True, text=True).stdout.split()
    out = []
    for f in files:
        p = os.path.join(ROOT, f)
        first = next((l.split()[0] for l in open(p) if l.split() and not l.strip().startswith('#')), '')
        if first == '0' or first == '1':
            try:
                read_v1(p)
                out.append(f)
            except (V1Error, ValueError, IndexError):
                pass
    return out


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__.split('\n\n')[1])
    cmd = argv[1]
    if cmd == 'translate':
        text = translate(argv[2])
        if len(argv) > 3:
            open(argv[3], 'w').write(text)
        else:
            sys.stdout.write(text)
    elif cmd == 'check':
        try:
            bad = check(argv[2], v2_path=argv[3] if len(argv) > 3 else None)
        except (V1Error, V2Error) as e:
            bad = [f'{type(e).__name__}: {e}']
        print('\n'.join(bad) if bad else 'the same at every depth and gap checked')
        sys.exit(1 if bad else 0)
    elif cmd == 'resolve':
        m = V2Model(argv[2])
        for name, c, v in m.blocks:
            print(name, c, v)
    elif cmd == 'all':
        write = '--write' in argv
        files = tracked_v1()
        nbad = 0
        for f in files:
            try:
                text = translate(os.path.join(ROOT, f))
                bad = check(os.path.join(ROOT, f), v2_text=text)
            except (V1Error, V2Error, AssertionError, KeyError, ValueError) as e:
                bad = [f'{type(e).__name__}: {e}']
            if bad:
                nbad += 1
                print(f'{f}: {len(bad)} difference(s)\n  ' + '\n  '.join(bad[:5]))
            elif write:
                open(os.path.join(ROOT, f), 'w').write(text)
        print(f'{len(files)} version-1 files, {len(files) - nbad} translated and checked, {nbad} with differences')
        sys.exit(1 if nbad else 0)
    else:
        sys.exit(__doc__.split('\n\n')[1])


if __name__ == '__main__':
    main(sys.argv)
