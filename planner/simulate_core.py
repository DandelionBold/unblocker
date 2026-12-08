# Copyright 2026 Kamal Nady
#
# This program is free software: you can redistribute it and/or modify it under the terms of
# the GNU Affero General Public License as published by the Free Software Foundation,
# version 3 of the License only.
#
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY;
# without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License along with this
# program. If not, see <https://www.gnu.org/licenses/>.
import hashlib
import math
from datetime import date as _date
from datetime import timedelta as _delta
from fractions import Fraction
from statistics import NormalDist
from .calendar_core import due_minute, finish_text, mins, piece_minutes, round_half_up
from .graph_core import _working_days_in, read_events, weekly_history
from .schedule_core import build_schedule, new_settings
from .shapes import THREE_POINT, natural_key, parse_date, problem
from .text_core import date_text, days_text, hours_text, plural
_MASK = (1 << 64) - 1
_NORMAL = NormalDist()
_Z95 = _NORMAL.inv_cdf(0.95)
CAUSES = (('size', 'Tasks bigger than their estimate'), ('returns', 'Returns from review'), ('review', 'Review waits and review time'), ('merge', 'Merge waits'), ('answers', 'Waits for answers'), ('days_off', 'Unplanned days off'), ('developer', 'Waits for a free developer'))
PACE_CAUSE = ('pace', 'People slower than their usual pace')
SPREAD_WEEKS_LEAST = 3
AWAY_WEEKS_LEAST = 4
REDRAW_WEEKS = 4
CAUSE_RUNS = 30
ADDS_UP_DAYS = 2
BETWEEN_LEVEL = 0.95
_TEAM = '\x00team'
DEFAULT_RETURN_CHANCE = 0.25

def _mix64(z):
    z = z + 11400714819323198485 & _MASK
    z = (z ^ z >> 30) * 13787848793156543929 & _MASK
    z = (z ^ z >> 27) * 10723151780598845931 & _MASK
    return z ^ z >> 31

def _name_hash(key):
    return int.from_bytes(hashlib.sha256(key.encode('utf-8')).digest()[:8], 'big')

def _unit(z):
    return ((z >> 11) + 0.5) / 9007199254740992.0

def draw_u(seed, run, key, q, k):
    z = _mix64(_mix64(seed) ^ run)
    z = _mix64(z ^ _name_hash(key))
    return _unit(_mix64(z ^ (q << 32 | k)))

def split_lognormal(u, low, typical, high):
    if low == typical == high:
        return typical
    z = _NORMAL.inv_cdf(u)
    if z < 0:
        sigma = (math.log(typical) - math.log(low)) / _Z95
    else:
        sigma = (math.log(high) - math.log(typical)) / _Z95
    return typical * math.exp(z * sigma)

def split_lognormal_mean(low, typical, high):
    if low == typical == high or typical <= 0 or low <= 0:
        return typical
    s1 = (math.log(typical) - math.log(low)) / _Z95
    s2 = (math.log(high) - math.log(typical)) / _Z95
    return typical * (math.exp(s1 * s1 / 2) * _NORMAL.cdf(-s1) + math.exp(s2 * s2 / 2) * _NORMAL.cdf(s2))

def nearest_rank(values, p):
    if not values:
        return None
    ordered = sorted(values)
    n = len(ordered)
    return ordered[max(1, (p * n + 99) // 100) - 1]

def _to_minutes(hours):
    return math.floor(hours * 60 + 0.5)

def _flat(three):
    return three['low'] == three['typical'] == three['high']

def default_runs(graph):
    n = len(graph['parts'])
    return 2000 if n <= 500 else 1000 if n <= 2000 else 500

class _Draws:

    def __init__(self, sim, run, only=None):
        self.sim = sim
        self.zrun = _mix64(sim.zseed ^ run)
        self.zkey = {}
        self.factor_cache = {}
        self.only = only

    def on(self, kind):
        return self.only is None or kind in self.only

    def u(self, key, q, k):
        z = self.zkey.get(key)
        if z is None:
            z = _mix64(self.zrun ^ self.sim.hash_of(key))
            self.zkey[key] = z
        return _unit(_mix64(z ^ (q << 32 | k)))

    def factor(self, pid):
        if pid in self.factor_cache:
            return self.factor_cache[pid]
        if not self.on('size'):
            return None
        sim = self.sim
        task = sim.info[sim.parts[pid]['task']]
        if task['low_hours'] is not None:
            est = task['estimate_hours']
            lo, hi = (task['low_hours'] / est, task['high_hours'] / est)
            f = None if lo == 1 == hi else split_lognormal(self.u(pid, 1, 0), lo, 1, hi)
            if f is not None and sim.velocity:
                f /= split_lognormal_mean(lo, 1, hi)
        else:
            ef = sim.params['estimate_factor']
            f = None if _flat(ef) else split_lognormal(self.u(pid, 1, 0), ef['low'], ef['typical'], ef['high'])
            if f is not None and sim.velocity:
                f = f * ef['typical'] / split_lognormal_mean(ef['low'], ef['typical'], ef['high'])
        self.factor_cache[pid] = f
        return f

    def full(self, pid):
        p = self.sim.parts[pid]
        f = self.factor(pid)
        return round_half_up(p['E'] * (p['tf'] if f is None else f))

    def fix_share(self, pid, k):
        fs = self.sim.params['fix_share']
        if _flat(fs):
            return fs['typical']
        return split_lognormal(self.u(pid, 4, k), fs['low'], fs['typical'], fs['high'])

    def work(self, pid):
        p = self.sim.parts[pid]
        state = p['input_state']
        if state in ('with_reviewer', 'accepted'):
            return 0
        f = self.factor(pid)
        if state == 'returned':
            if f is None and _flat(self.sim.params['fix_share']):
                return p['W']
            return round_half_up(self.full(pid) * self.fix_share(pid, 0))
        if f is None:
            return p['W']
        return round_half_up(p['E'] * f * (100 - p['done_pct']) / 100)

    def review(self, pid, k):
        rh = self.sim.params['review_hours']
        if _flat(rh):
            return self.sim.parts[pid]['review']
        return _to_minutes(split_lognormal(self.u(pid, 2, k), rh['low'], rh['typical'], rh['high']))

    def merge(self, pid):
        mw = self.sim.params['merge_wait_hours']
        if _flat(mw) or self.sim.flat_merge:
            return self.sim.parts[pid]['merge']
        return _to_minutes(split_lognormal(self.u(pid, 5, 0), mw['low'], mw['typical'], mw['high']))

    def returned(self, pid, k):
        sim = self.sim
        own = sim.info[sim.parts[pid]['task']]['return_chance']
        chance = sim.return_chance if own is None else own
        chance = chance * sim.params['return_again'] ** (k - 1)
        return self.u(pid, 3, k) < chance

    def fix(self, pid, k):
        return round_half_up(self.full(pid) * self.fix_share(pid, k))

    def answer(self, key):
        sim = self.sim
        if not self.u(key, 6, 0) < sim.params['answer_chance']:
            return 0
        aw = sim.params['answer_wait_hours']
        if _flat(aw):
            return mins(aw['typical'])
        return _to_minutes(split_lognormal(self.u(key, 7, 0), aw['low'], aw['typical'], aw['high']))

    def off(self):
        sim = self.sim
        chance = sim.params['unplanned_off_chance']
        if chance <= 0:
            return {}
        return {v: [d for d in range(sim.horizon) if self.u(v, 8, d) < chance] for v in sim.dev_ids if v not in sim.velocity or v in sim.away}

    def reviewers_off(self):
        sim = self.sim
        chance = sim.params['unplanned_off_chance']
        if chance <= 0 or not sim.away_reviewers:
            return {}
        return {r: [d for d in range(sim.horizon) if self.u(r, 8, d) < chance] for r in sim.away_reviewers}

    def pace(self):
        sim = self.sim
        ps = sim.params.get('pace_spread') or {'low': 1, 'typical': 1, 'high': 1}
        out = {}
        for v in sim.paced:
            mine = sim.weeks.get(v) or {}
            found = {}
            for k in sim.kinds.get(v, ()):
                info = mine.get(k)
                if info is None and _flat(ps):
                    continue
                total = 0.0
                for b in range(sim.blocks):
                    total += self._block(v, b, info, ps)
                found[k] = total / sim.blocks
            if found:
                out[v] = _one_or_two(found, v in sim.jokers)
        return out

    def _block(self, v, b, info, ps):
        sim = self.sim
        s = sim.shared
        if info is not None:
            if s > 0 and self.u(_TEAM, 10, b) < s:
                w = sim.team_weeks[int(self.u(_TEAM, 11, b) * len(sim.team_weeks))]
                if w in info['rates']:
                    return float(info['rates'][w] / info['used'])
            w = info['order'][int(self.u(v, 9, b) * len(info['order']))]
            return float(info['rates'][w] / info['used'])
        u = self.u(v, 9, b)
        if s > 0:
            z = math.sqrt(s) * _NORMAL.inv_cdf(self.u(_TEAM, 12, b)) + math.sqrt(1 - s) * _NORMAL.inv_cdf(u)
            u = min(max(_NORMAL.cdf(z), 1e-12), 1 - 1e-12)
        return split_lognormal(u, ps['low'], ps['typical'], ps['high'])

    def as_dict(self):
        on = self.on
        out = {'work': self.work, 'fix': self.fix}
        if on('review'):
            out['review'] = self.review
        if on('merge'):
            out['merge'] = self.merge
        if on('returns'):
            out['returned'] = self.returned
        if on('answers'):
            out['answer'] = self.answer
        out['off'] = self.off() if on('days_off') else {}
        if self.sim.paced:
            out['pace'] = self.pace() if on('pace') else {}
        return out

def trace(graph, schedule):
    sp = schedule['parts']
    if not sp:
        return []
    parts = graph['parts']
    info = graph['tasks']
    end = schedule['end']['minute']
    rank = {k: t['rank'] for k, t in schedule['tasks'].items()}
    last = min((pid for pid, x in sp.items() if x['merged'] == end), key=lambda pid: (rank[parts[pid]['task']], parts[pid]['number']))
    pieces = {}
    for dev in schedule['developers'].values():
        for piece in dev['pieces']:
            pieces[piece['id']] = piece
    reviews = {r['id']: r for r in schedule['reviews']}
    t0 = graph['axis'].t0
    items = []
    seen = set()
    cause = 'merge:' + last
    while cause != 'start':
        if cause in seen:
            raise RuntimeError('the causes of the schedule run in a circle at %s' % cause)
        seen.add(cause)
        kind, _, rest = cause.partition(':')
        if kind == 'merge':
            x = sp[rest]
            items.append({'id': cause, 'kind': 'merge', 'task': x['task'], 'part': rest, 'start': x['review_end'], 'end': x['merged']})
            cause = x['merge_cause']
        elif kind in ('build', 'fix'):
            piece = pieces[cause]
            items.append({'id': cause, 'kind': kind, 'task': piece['task'], 'part': piece['part'], 'start': piece['start'], 'end': piece['end'], 'developer': piece['developer'], 'cause': piece['cause'], 'minutes': piece['minutes'], 'work': piece['work']})
            cause = piece['cause']
        elif kind == 'review':
            r = reviews[cause]
            items.append({'id': cause, 'kind': 'review', 'task': parts[r['part']]['task'], 'part': r['part'], 'start': r['start'], 'end': r['end'], 'queued': r['queued'], 'round': r['round'], 'minutes': r['minutes']})
            cause = r['cause']
        elif kind == 'answer':
            first = info[rest]['parts'][0]
            x = sp[first]
            items.append({'id': cause, 'kind': 'answer', 'task': rest, 'part': first, 'start': x['base'], 'end': x['ready']})
            cause = x['base_cause']
        elif kind == 'release':
            items.append({'id': cause, 'kind': 'release', 'task': rest, 'part': None, 'start': t0, 'end': info[rest]['release']})
            break
        else:
            raise RuntimeError('unknown cause %s' % cause)
    return items

def _planned_piece(item):
    return item['kind'] == 'build' or (item['kind'] == 'fix' and item['id'].endswith(':0'))

def union_minutes(spans):
    out = 0
    end = None
    for a, b in sorted(((a, b) for a, b in spans if b > a)):
        if end is None or a > end:
            out += b - a
            end = b
        elif b > end:
            out += b - end
            end = b
    return out

def chain_causes(graph, schedule, items, off=None, pace=None):
    parts = graph['parts']
    sp = schedule['parts']
    speed = {d['id']: d['speed'] for d in graph['developers']}
    hours = {}
    D = graph['axis'].minutes_per_day
    for d in graph['developers']:
        hours[d['id']] = D if d.get('hours_per_day') is None else min(D, mins(d['hours_per_day']))
    reviews = {r['id']: r for r in schedule['reviews']}
    own_review = {r['id']: r['review_minutes'] for r in graph['reviewers'] or () if r.get('review_minutes') is not None}
    causes = CAUSES + ((PACE_CAUSE,) if pace is not None else ())
    out = {name: 0 for name, _ in causes}
    waits = {name: [] for name, _ in causes}
    size_by_task = {}
    off_sets = {v: set(days) for v, days in (off or {}).items()}
    for item in items:
        kind = item['kind']
        pid = item['part']
        if kind in ('build', 'fix'):
            dev = item['developer']
            if _planned_piece(item):
                extra = item['minutes'] - piece_minutes(parts[pid]['W'], speed[dev])
                if pace is not None:
                    at_pace = piece_minutes(item['work'], speed[dev])
                    out['pace'] += item['minutes'] - at_pace
                    extra = at_pace - piece_minutes(parts[pid]['W'], speed[dev])
                out['size'] += extra
                size_by_task[item['task']] = size_by_task.get(item['task'], 0) + extra
                x = sp[pid]
                if item['cause'] != x['ready_cause'] and x['ready'] is not None:
                    waits['developer'].append((x['ready'], item['start']))
            else:
                out['returns'] += item['minutes']
                waits['returns'].append((reviews[item['cause']]['end'], item['start']))
            days = off_sets.get(dev)
            if days and item['end'] > item['start']:
                first, last = (item['start'] // D, (item['end'] - 1) // D)
                out['days_off'] += hours[dev] * sum((1 for d in days if first <= d <= last))
        elif kind == 'review':
            who = reviews[item['id']]['reviewer']
            if who in own_review:
                if pace is not None:
                    out['pace'] += item['minutes'] - own_review[who]
                if item['round'] == 1:
                    waits['review'].append((item['queued'], item['start']))
                else:
                    out['returns'] += item['minutes']
                    waits['returns'].append((item['queued'], item['start']))
                continue
            if item['round'] == 1:
                out['review'] += item['minutes'] - parts[pid]['review']
                waits['review'].append((item['queued'], item['start']))
            else:
                out['returns'] += item['minutes']
                waits['returns'].append((item['queued'], item['start']))
        elif kind == 'merge':
            out['merge'] += item['end'] - item['start'] - parts[pid]['merge']
        elif kind == 'answer':
            out['answers'] += item['end'] - item['start']
    for name, spans in waits.items():
        out[name] += union_minutes(spans)
    return (out, size_by_task)

def _clean_series(h, kind, pid, params):
    mine = (h.get(kind) or {}).get(pid)
    if mine is None:
        return None
    end = _date.fromisoformat(h['measured_on'])
    left_out = h['bulk_weeks'][kind].get(pid, set())
    out = {}
    for w in h['weeks']:
        if _date.fromisoformat(w) + _delta(days=7) > end or w in left_out:
            continue
        days = _working_days_in(w, params)
        if days > 0:
            out[w] = Fraction(mine.get(w, {}).get('count', 0), days)
    return out

def team_weeks(graph, params):
    return {pid: max(kinds.values(), key=lambda f: (len(f['order']), f['kind'] == 'writes')) for pid, kinds in kind_weeks(graph, params).items()}

def kind_weeks(graph, params):
    history = params.get('pace_history')
    paces = graph.get('paces') or {}
    if not history or not paces:
        return {}
    h = weekly_history(history)
    out = {}
    for pid in sorted(paces, key=natural_key):
        found = []
        for name, kind in (('writes', 'written'), ('reviews', 'reviewed')):
            row = paces[pid].get(name)
            if not row or row.get('used') is None:
                continue
            series = _clean_series(h, kind, pid, params)
            if series is None:
                continue
            rates = {w: r for w, r in series.items() if r > 0}
            span = row.get('span_weeks', 1) if row.get('source') in ('measured', 'earlier_week', 'slowest') else None
            found.append({'kind': name, 'used': Fraction(str(row['used'])), 'series': series, 'rates': rates, 'order': sorted(rates), 'span': span})
        if found:
            out[pid] = {f['kind']: f for f in found}
    return out

def _kinds_of(graph):
    out = {}
    for d in graph['developers']:
        if d.get('velocity') is not None:
            out.setdefault(d['id'], []).append('writes')
    for r in graph.get('reviewers') or ():
        if r.get('velocity') is not None:
            out.setdefault(r['id'], []).append('reviews')
    return out

def _one_or_two(found, joker):
    if joker:
        return dict(found)
    return next(iter(found.values()))

def _jokers(graph):
    return {d['id'] for d in graph['developers']} & {r['id'] for r in graph.get('reviewers') or ()}

def _correlation(xs, ys):
    n = len(xs)
    mx, my = (sum(xs) / n, sum(ys) / n)
    sxy = sum(((x - mx) * (y - my) for x, y in zip(xs, ys)))
    sxx = sum(((x - mx) ** 2 for x in xs))
    syy = sum(((y - my) ** 2 for y in ys))
    if not sxx or not syy:
        return None
    return float(sxy) / math.sqrt(float(sxx) * float(syy))

def shared_share(weeks):
    series = [weeks[v][k]['series'] for v in sorted(weeks, key=natural_key) for k in sorted(weeks[v])]
    found = []
    for i, a in enumerate(series):
        for b in series[i + 1:]:
            common = sorted(set(a) & set(b))
            if len(common) < SPREAD_WEEKS_LEAST:
                continue
            c = _correlation([a[w] for w in common], [b[w] for w in common])
            if c is not None:
                found.append(c)
    if not found:
        return 0.0
    return float(_two(min(1.0, max(0.0, sum(found) / len(found)))))

def measured_return_share(params):
    history = params.get('pace_history')
    if not history or 'events' not in history:
        return None
    got = read_events(history)['returns']['written']
    moves = sum((v[0] for v in got.values()))
    if not moves:
        return None
    return sum((v[1] for v in got.values())) / moves

def average_paces(graph, params):
    weeks = kind_weeks(graph, params)
    kinds = _kinds_of(graph)
    jokers = _jokers(graph)
    out = {}
    for v, by_kind in weeks.items():
        found = {}
        for k in kinds.get(v, ()):
            info = by_kind.get(k)
            if info and info['order']:
                mean = sum(info['rates'].values(), Fraction(0)) / len(info['order'])
                found[k] = float(mean / info['used'])
        if found:
            out[v] = _one_or_two(found, v in jokers)
    return (out, len({w for by_kind in weeks.values() for info in by_kind.values() for w in info['order']}))

def pace_held(graph, params):
    weeks = kind_weeks(graph, params)
    kinds = _kinds_of(graph)
    groups = []
    for kind in ('writes', 'reviews'):
        group = [by_kind[kind] for v, by_kind in weeks.items() if kind in by_kind and kind in kinds.get(v, ())]
        if group:
            groups.append(group)
    if not groups:
        return 0
    every = sorted({w for group in groups for info in group for w in info['series']}, reverse=True)
    held = 0
    for w in every:
        days = _working_days_in(w, params)
        for group in groups:
            used = sum((info['used'] for info in group), Fraction(0))
            total = sum((info['series'].get(w, Fraction(0)) * days for info in group), Fraction(0))
            plan = used * days
            if not plan or abs(total - plan) > plan / 4:
                return held
        held += 1
    return held

def _binom_tail(n, q, r):
    if q <= 0:
        return 0.0 if r > 0 else 1.0
    if q >= 1:
        return 1.0
    lq, lp = (math.log(q), math.log1p(-q))
    top = math.lgamma(n + 1)
    total = 0.0
    for x in range(r, n + 1):
        total += math.exp(top - math.lgamma(x + 1) - math.lgamma(n - x + 1) + x * lq + (n - x) * lp)
    return min(1.0, total)

def percentile_between(values, p, level=BETWEEN_LEVEL):
    v = sorted(values)
    n = len(v)
    r = max(1, (p * n + 99) // 100)

    def first(target):
        lo, hi = (1, n)
        while lo < hi:
            mid = (lo + hi) // 2
            if _binom_tail(n, mid / n, r) >= target:
                hi = mid
            else:
                lo = mid + 1
        return v[lo - 1]
    a = (1 - level) / 2
    return (first(a), first(1 - a))
BETWEEN_METHOD = 'exact bootstrap of the nearest-rank percentile over the runs (a binomial count, no random resample), %d%% sure' % round(BETWEEN_LEVEL * 100)

class _Sim:

    def __init__(self, graph, params, horizon, plain_end=None):
        self.graph = graph
        self.params = params
        self.parts = graph['parts']
        self.info = graph['tasks']
        self.zseed = _mix64(params['seed'])
        self.dev_ids = sorted((d['id'] for d in graph['developers']), key=natural_key)
        self.horizon = horizon
        self.hashes = {}
        self.velocity = {d['id'] for d in graph['developers'] if d.get('velocity') is not None}
        self.paced = sorted({p['id'] for p in list(graph['developers']) + list(graph.get('reviewers') or ()) if p.get('velocity') is not None}, key=natural_key)
        self.kinds = _kinds_of(graph)
        self.jokers = _jokers(graph)
        known = kind_weeks(graph, params) if self.paced else {}
        self.weeks = {}
        for v, by_kind in known.items():
            mine = {k: w for k, w in by_kind.items() if k in self.kinds.get(v, ()) and len(w['order']) >= SPREAD_WEEKS_LEAST}
            if v in self.paced and mine:
                self.weeks[v] = mine
        self.team_weeks = sorted({w for mine in self.weeks.values() for info in mine.values() for w in info['order']})
        self.shared = shared_share(known) if self.paced else 0.0
        self.blocks = 1
        if self.paced and plain_end is not None:
            week = len(params['working_days']) * graph['axis'].minutes_per_day
            self.blocks = max(1, -(-(plain_end - graph['axis'].t0) // (REDRAW_WEEKS * week)))
        self.away = {v for v, by_kind in known.items() if v in self.paced and any((w['span'] is not None and w['span'] < AWAY_WEEKS_LEAST for k, w in by_kind.items() if k in self.kinds.get(v, ())))}
        jokers = set(self.dev_ids)
        self.away_reviewers = sorted((r['id'] for r in graph.get('reviewers') or () if r['id'] in self.away and r['id'] not in jokers), key=natural_key)
        self.return_chance = params['return_chance']
        self.flat_merge = False
        self.measured_returns = None
        if self.paced:
            if params['return_chance'] == DEFAULT_RETURN_CHANCE:
                self.measured_returns = measured_return_share(params)
                self.return_chance = self.measured_returns or 0
            self.flat_merge = params['merge_wait_hours'] == THREE_POINT['merge_wait_hours'][0]

    def luck_on(self):
        p = self.params
        out = []
        if any((t['low_hours'] is not None and (not t['low_hours'] == t['estimate_hours'] == t['high_hours']) for t in self.info.values() if t.get('kind') == 'open')) or not _flat(p['estimate_factor']):
            out.append('size')
        if p['max_returns'] > 0 and (self.return_chance > 0 or any(((t.get('return_chance') or 0) > 0 for t in self.info.values()))):
            out.append('returns')
        if not _flat(p['review_hours']):
            out.append('review')
        if not _flat(p['merge_wait_hours']) and (not self.flat_merge):
            out.append('merge')
        if p['answer_chance'] > 0:
            out.append('answers')
        if p['unplanned_off_chance'] > 0 and (self.away or any((v not in self.velocity for v in self.dev_ids))):
            out.append('days_off')
        if self.paced and (self.weeks or not _flat(p.get('pace_spread') or {'low': 1, 'typical': 1, 'high': 1})):
            out.append('pace')
        return out

    def graph_for(self, off):
        if not off:
            return self.graph
        axis = self.graph['axis']
        reviewers = []
        for r in self.graph['reviewers']:
            days = off.get(r['id'])
            if days:
                r = dict(r, days_off=list(r.get('days_off') or ()) + [axis.date_of(d) for d in days])
            reviewers.append(r)
        return dict(self.graph, reviewers=reviewers)

    def hash_of(self, key):
        h = self.hashes.get(key)
        if h is None:
            h = _name_hash(key)
            self.hashes[key] = h
        return h

def _share(count, total):
    return round(count / total, 4) if total else 0.0

def _percent(count, total):
    return round_half_up(Fraction(count * 100, total)) if total else 0

def _range(axis, values, percentiles):
    out = {}
    for p in percentiles:
        m = nearest_rank(values, p)
        out['p%d' % p] = {'minute': m, 'text': finish_text(axis, m)}
    mean = sum(values) / len(values)
    out['mean'] = round(mean, 4)
    out['mean_text'] = finish_text(axis, round_half_up(mean))
    low, high = (min(values), max(values))
    out['earliest'] = {'minute': low, 'text': finish_text(axis, low)}
    out['latest'] = {'minute': high, 'text': finish_text(axis, high)}
    return out

def simulate(graph, ranked, params, runs=None, plain=None, first_run=0, what_moved=False):
    axis = graph['axis']
    D = axis.minutes_per_day
    if plain is None:
        plain = build_schedule(graph, ranked, params)
    n_runs = runs or params.get('runs') or default_runs(graph)
    plain_end = plain['end']['minute']
    horizon = 3 * (plain_end // D) + 10
    sim = _Sim(graph, params, horizon, plain_end)
    info = graph['tasks']
    task_keys = [k for k in graph['order'] if info[k]['kind'] == 'open']
    own_parts = {k: info[k]['parts'] for k in task_keys}
    first_part = {k: own_parts[k][0] for k in task_keys}
    ends = []
    done = {k: [] for k in task_keys}
    critical = {k: 0 for k in task_keys}
    causes_used = CAUSES + ((PACE_CAUSE,) if sim.paced else ())
    cause_sum = {name: 0 for name, _ in causes_used}
    cause_runs = {name: 0 for name, _ in causes_used}
    named = new_settings(graph, params)
    written_ends = []
    futures = []
    base = {name: 0 for name, _ in causes_used}
    if named:
        base, _ = chain_causes(graph, plain, trace(graph, plain), None, {} if sim.paced else None)
    size_sum = {}
    answer_total = 0
    answer_by_task = {}
    for run in range(first_run, first_run + n_runs):
        maker = _Draws(sim, run)
        draws = maker.as_dict()
        s = build_schedule(sim.graph_for(maker.reviewers_off()), ranked, params, draws)
        ends.append(s['end']['minute'])
        sp = s['parts']
        if named:
            written_ends.append(_written_end(axis, s))
            drawn = draws.get('pace') or {}
            one = {v: f if not isinstance(f, dict) else f.get('writes', f.get('reviews')) for v, f in drawn.items()}
            future = {'run': run, 'all_written': written_ends[-1], 'all_merged': s['end']['minute'], 'pace': {v: _two(one[v]) for v in sorted(one, key=natural_key)}}
            both = {v: f['reviews'] for v, f in drawn.items() if isinstance(f, dict) and 'reviews' in f}
            if both:
                future['pace_reviews'] = {v: _two(both[v]) for v in sorted(both, key=natural_key)}
            futures.append(future)
        for k in task_keys:
            done[k].append(max((sp[p]['merged'] for p in own_parts[k])))
            wait = sp[first_part[k]]['answer']
            if wait:
                answer_total += wait
                answer_by_task[k] = answer_by_task.get(k, 0) + wait
        items = trace(graph, s)
        on_chain = set()
        for item in items:
            if item['kind'] in ('build', 'fix', 'review', 'merge'):
                on_chain.add(item['task'])
        for k in on_chain:
            critical[k] += 1
        causes, sizes = chain_causes(graph, s, items, draws['off'], draws.get('pace') if sim.paced else None)
        for name, minutes in causes.items():
            minutes -= base[name]
            cause_sum[name] += minutes
            if minutes > 0:
                cause_runs[name] += 1
        for k, minutes in sizes.items():
            size_sum[k] = size_sum.get(k, 0) + minutes
    percentiles = sorted(set(params['percentiles']) | {80})
    end = _range(axis, ends, percentiles)
    end['on_or_before_plain'] = _share(sum((1 for e in ends if e <= plain_end)), n_runs)
    problems = []
    tasks_out = {}
    for k in task_keys:
        row = _range(axis, done[k], percentiles)
        row['critical_runs'] = critical[k]
        row['criticality'] = float(Fraction(round_half_up(Fraction(critical[k] * 1000, n_runs)), 1000))
        due = info[k]['due']
        if due is not None:
            limit = due_minute(axis, due)
            on_time = sum((1 for x in done[k] if x <= limit))
            row['on_time'] = _share(on_time, n_runs)
            p80 = nearest_rank(done[k], 80)
            if p80 > limit:
                problems.append(problem('warning', 'W_DUE_AT_RISK', [k], '%s may miss its due date %s: it is done in time in %d%% of the runs (80%% date %s).' % (k, date_text(parse_date(due), axis.base_year), _percent(on_time, n_runs), finish_text(axis, p80))))
        tasks_out[k] = row
    drivers = []
    order = {name: i for i, (name, _) in enumerate(causes_used)}
    for name, label in causes_used:
        mean = Fraction(cause_sum[name], n_runs)
        drivers.append({'cause': name, 'label': label, 'mean_minutes': round(float(mean), 4), 'share': _share(cause_runs[name], n_runs), 'text': _driver_text(label, mean, _percent(cause_runs[name], n_runs), axis if named else None)})
    drivers.sort(key=lambda d: (-Fraction(cause_sum[d['cause']], n_runs), order[d['cause']]))
    size_tasks = []
    for k in sorted(size_sum, key=lambda k: (-size_sum[k], natural_key(k))):
        if size_sum[k] <= 0 or len(size_tasks) == 5:
            break
        mean = Fraction(size_sum[k], n_runs)
        size_tasks.append({'key': k, 'mean_minutes': round(float(mean), 4), 'text': '%s adds %s h on average on the chain that decides the end, by being bigger than its estimate.' % (k, hours_text(mean))})
    largest = min(answer_by_task, key=lambda k: (-answer_by_task[k], natural_key(k)), default=None)
    answers = {'mean_total': round(answer_total / n_runs, 4), 'mean_on_chain': round(cause_sum['answers'] / n_runs, 4), 'largest': None if largest is None else {'key': largest, 'mean_minutes': round(answer_by_task[largest] / n_runs, 4)}}
    said = ['by %s in %d%% of the runs' % (end['p%d' % p]['text'], p) for p in percentiles]
    text = 'The plan ends %s (%s runs, seed %d). The plain plan ends %s.' % (', '.join(said), format(n_runs, ','), params['seed'], finish_text(axis, plain_end))
    out = {'runs': n_runs, 'seed': params['seed'], 'plain_end': {'minute': plain_end, 'text': finish_text(axis, plain_end)}, 'end': end, 'tasks': tasks_out, 'drivers': drivers[:5], 'size_tasks': size_tasks, 'answers': answers, 'problems': problems, 'text': text}
    if named:
        wanted = sorted(set(percentiles) | {50, 80, 95})
        out['all_written'] = _named_day(axis, written_ends, wanted)
        out['all_merged'] = _named_day(axis, ends, wanted)
        out['futures'] = futures
        out['first_run'] = first_run
        out['between_method'] = BETWEEN_METHOD
        kinds = sim.luck_on()
        out['luck_on'] = kinds
        if what_moved:
            out['moved'], out['drivers'] = _moved(sim, graph, ranked, params, kinds, ends, plain_end, first_run)
        else:
            out['moved'] = {'day': 'all_merged', 'percentile': 80, 'runs': 0, 'schedules': 0, 'real_minutes': 0, 'sum_minutes': 0, 'adds_up': False, 'asked': False, 'text': 'What moved the day most was not worked out (it is off unless asked: it costs %s again).' % plural(min(len(ends), CAUSE_RUNS) * len(kinds), 'schedule')}
            out['drivers'] = []
        if sim.paced:
            out['spread'] = _spread_out(sim)
    return out

def _written_end(axis, s):
    return max([x['handover'] for x in s['parts'].values() if x['handover'] is not None] or [axis.t0])

def _moved(sim, graph, ranked, params, kinds, ends, plain_end, first_run):
    axis = graph['axis']
    D = axis.minutes_per_day
    m = min(len(ends), CAUSE_RUNS)
    real = nearest_rank(ends[:m], 80) - plain_end
    labels = dict(CAUSES + (PACE_CAUSE,))
    rows = []
    for kind in kinds:
        alone = []
        for run in range(first_run, first_run + m):
            maker = _Draws(sim, run, only={kind})
            draws = maker.as_dict()
            off = maker.reviewers_off() if kind == 'days_off' else {}
            alone.append(build_schedule(sim.graph_for(off), ranked, params, draws)['end']['minute'])
        shift = nearest_rank(alone, 80) - plain_end
        later = sum((1 for e in alone if e > plain_end))
        text = "%s: did not make the day later than the plan's own day." % labels[kind] if shift <= 0 else "%s: alone, moves the 80%% day %s working days later than the plan's own day (later in %d%% of runs)." % (labels[kind], days_text(Fraction(shift), axis), _percent(later, m))
        rows.append({'cause': kind, 'label': labels[kind], 'mean_minutes': shift, 'share': _share(later, m), 'text': text})
    total = sum((r['mean_minutes'] for r in rows))
    adds_up = abs(total - real) <= ADDS_UP_DAYS * D
    rows.sort(key=lambda r: -r['mean_minutes'])
    said = 'Each kind of luck alone, on the first %s, moves the 80%% day by %s working days in all; with every kind on together it moves %s.' % (plural(m, 'run'), days_text(Fraction(total), axis), days_text(Fraction(real), axis))
    if not adds_up:
        said += ' They do not add up (the kinds make each other worse or hide each other), so none is named.'
    moved = {'day': 'all_merged', 'percentile': 80, 'runs': m, 'schedules': m * len(kinds), 'real_minutes': real, 'sum_minutes': total, 'adds_up': adds_up, 'asked': True, 'text': said}
    return (moved, rows if adds_up else [])

def _spread_out(sim):
    people = {v: max((len(i['order']) for i in sim.weeks[v].values())) for v in sorted(sim.weeks, key=natural_key)}
    by_kind = {v: {k: len(i['order']) for k, i in sorted(sim.weeks[v].items())} for v in sorted(sim.weeks, key=natural_key)}
    assumed = [v for v in sim.paced if v not in sim.weeks]
    assumed_kinds = {v: [k for k in sim.kinds.get(v, ()) if k not in sim.weeks.get(v, {})] for v in sim.paced}
    return {'source': 'history' if people else 'assumed', 'weeks': len(sim.team_weeks), 'people': people, 'assumed_for': assumed, 'people_by_kind': by_kind, 'assumed_kinds': {v: k for v, k in assumed_kinds.items() if k}, 'shared': sim.shared, 'redraw_weeks': REDRAW_WEEKS, 'draws_a_run': sim.blocks, 'redraw_method': "the run's pace is the mean of its draws (the schedule takes one pace a run; a draw for every %d working weeks of the plan's own length)" % REDRAW_WEEKS, 'days_off_drawn': sorted(sim.away, key=natural_key), 'returns': 'measured' if sim.measured_returns is not None and 'returns' in sim.luck_on() else 'none' if sim.return_chance == 0 else 'given', 'least_weeks': SPREAD_WEEKS_LEAST}

def join_runs(axis, *forecasts):
    futures = sorted((f for fc in forecasts for f in fc.get('futures') or ()), key=lambda f: f['run'])
    wanted = sorted({int(k[1:]) for fc in forecasts for k in fc.get('all_merged') or {} if k[0] == 'p' and k[1:].isdigit()} | {50, 80, 95})
    out = {'runs': len(futures), 'futures': futures}
    for name in ('all_written', 'all_merged'):
        out[name] = _named_day(axis, [f[name] for f in futures], wanted)
    return out

def next_run(old, plain_end, seed):
    if not old or not old.get('futures') or old.get('seed') != seed:
        return 0
    if (old.get('plain_end') or {}).get('minute') != plain_end:
        return 0
    return max((f['run'] for f in old['futures'])) + 1

def add_runs(axis, old, new):
    joined = join_runs(axis, old, new)
    out = dict(new)
    out.update(joined)
    out['first_run'] = min(old.get('first_run', 0), new.get('first_run', 0))
    ends = joined['all_merged']['runs']
    percentiles = sorted((int(k[1:]) for k in new['end'] if k[0] == 'p' and k[1:].isdigit()))
    end = _range(axis, ends, percentiles)
    end['on_or_before_plain'] = _share(sum((1 for e in ends if e <= new['plain_end']['minute'])), len(ends))
    out['end'] = end
    out['joined'] = {'runs_before': old['runs'], 'runs_added': new['runs']}
    return out

def _two(x):
    r = Fraction(round_half_up(Fraction(str(x)) * 100), 100)
    return int(r) if r.denominator == 1 else float(r)

def _named_day(axis, values, percentiles):
    out = {'p%d' % p: {'minute': nearest_rank(values, p), 'text': finish_text(axis, nearest_rank(values, p))} for p in percentiles}
    for p in percentiles:
        out['p%d_between' % p] = [{'minute': m, 'text': finish_text(axis, m)} for m in percentile_between(values, p)]
    out['earliest'] = {'minute': min(values), 'text': finish_text(axis, min(values))}
    out['latest'] = {'minute': max(values), 'text': finish_text(axis, max(values))}
    out['runs'] = sorted(values)
    return out

def _driver_text(label, mean, percent, axis=None):
    if axis is not None:
        if mean <= 0:
            return "%s: did not make the day later than the plan's own day." % label
        return "%s: %s working days later than the plan's own day, on average (in %d%% of runs)." % (label, days_text(mean, axis), percent)
    if mean < 0:
        return '%s save %s h on average (more than 0 in %d%% of runs).' % (label, hours_text(-mean), percent)
    return '%s add %s h on average (in %d%% of runs).' % (label, hours_text(mean), percent)
