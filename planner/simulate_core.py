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
from fractions import Fraction
from statistics import NormalDist
from .calendar_core import due_minute, finish_text, mins, piece_minutes, round_half_up
from .schedule_core import build_schedule
from .shapes import natural_key, parse_date, problem
from .text_core import date_text, hours_text
_MASK = (1 << 64) - 1
_NORMAL = NormalDist()
_Z95 = _NORMAL.inv_cdf(0.95)
CAUSES = (('size', 'Tasks bigger than their estimate'), ('returns', 'Returns from review'), ('review', 'Review waits and review time'), ('merge', 'Merge waits'), ('answers', 'Waits for answers'), ('days_off', 'Unplanned days off'), ('developer', 'Waits for a free developer'))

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

    def __init__(self, sim, run):
        self.sim = sim
        self.zrun = _mix64(sim.zseed ^ run)
        self.zkey = {}
        self.factor_cache = {}

    def u(self, key, q, k):
        z = self.zkey.get(key)
        if z is None:
            z = _mix64(self.zrun ^ self.sim.hash_of(key))
            self.zkey[key] = z
        return _unit(_mix64(z ^ (q << 32 | k)))

    def factor(self, pid):
        if pid in self.factor_cache:
            return self.factor_cache[pid]
        sim = self.sim
        task = sim.info[sim.parts[pid]['task']]
        if task['low_hours'] is not None:
            est = task['estimate_hours']
            lo, hi = (task['low_hours'] / est, task['high_hours'] / est)
            f = None if lo == 1 == hi else split_lognormal(self.u(pid, 1, 0), lo, 1, hi)
        else:
            ef = sim.params['estimate_factor']
            f = None if _flat(ef) else split_lognormal(self.u(pid, 1, 0), ef['low'], ef['typical'], ef['high'])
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
        if _flat(mw):
            return self.sim.parts[pid]['merge']
        return _to_minutes(split_lognormal(self.u(pid, 5, 0), mw['low'], mw['typical'], mw['high']))

    def returned(self, pid, k):
        sim = self.sim
        own = sim.info[sim.parts[pid]['task']]['return_chance']
        chance = sim.params['return_chance'] if own is None else own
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
        return {v: [d for d in range(sim.horizon) if self.u(v, 8, d) < chance] for v in sim.dev_ids}

    def as_dict(self):
        return {'work': self.work, 'review': self.review, 'merge': self.merge, 'returned': self.returned, 'fix': self.fix, 'answer': self.answer, 'off': self.off()}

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

def chain_causes(graph, schedule, items, off=None):
    parts = graph['parts']
    sp = schedule['parts']
    speed = {d['id']: d['speed'] for d in graph['developers']}
    hours = {}
    D = graph['axis'].minutes_per_day
    for d in graph['developers']:
        hours[d['id']] = D if d.get('hours_per_day') is None else min(D, mins(d['hours_per_day']))
    reviews = {r['id']: r for r in schedule['reviews']}
    out = {name: 0 for name, _ in CAUSES}
    waits = {name: [] for name, _ in CAUSES}
    size_by_task = {}
    off_sets = {v: set(days) for v, days in (off or {}).items()}
    for item in items:
        kind = item['kind']
        pid = item['part']
        if kind in ('build', 'fix'):
            dev = item['developer']
            if _planned_piece(item):
                extra = item['minutes'] - piece_minutes(parts[pid]['W'], speed[dev])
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

class _Sim:

    def __init__(self, graph, params, horizon):
        self.graph = graph
        self.params = params
        self.parts = graph['parts']
        self.info = graph['tasks']
        self.zseed = _mix64(params['seed'])
        self.dev_ids = sorted((d['id'] for d in graph['developers']), key=natural_key)
        self.horizon = horizon
        self.hashes = {}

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

def simulate(graph, ranked, params, runs=None, plain=None):
    axis = graph['axis']
    D = axis.minutes_per_day
    if plain is None:
        plain = build_schedule(graph, ranked, params)
    n_runs = runs or params.get('runs') or default_runs(graph)
    plain_end = plain['end']['minute']
    horizon = 3 * (plain_end // D) + 10
    sim = _Sim(graph, params, horizon)
    info = graph['tasks']
    task_keys = [k for k in graph['order'] if info[k]['kind'] == 'open']
    own_parts = {k: info[k]['parts'] for k in task_keys}
    first_part = {k: own_parts[k][0] for k in task_keys}
    ends = []
    done = {k: [] for k in task_keys}
    critical = {k: 0 for k in task_keys}
    cause_sum = {name: 0 for name, _ in CAUSES}
    cause_runs = {name: 0 for name, _ in CAUSES}
    size_sum = {}
    answer_total = 0
    answer_by_task = {}
    for run in range(n_runs):
        draws = _Draws(sim, run).as_dict()
        s = build_schedule(graph, ranked, params, draws)
        ends.append(s['end']['minute'])
        sp = s['parts']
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
        causes, sizes = chain_causes(graph, s, items, draws['off'])
        for name, minutes in causes.items():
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
    order = {name: i for i, (name, _) in enumerate(CAUSES)}
    for name, label in CAUSES:
        mean = Fraction(cause_sum[name], n_runs)
        drivers.append({'cause': name, 'label': label, 'mean_minutes': round(float(mean), 4), 'share': _share(cause_runs[name], n_runs), 'text': _driver_text(label, mean, _percent(cause_runs[name], n_runs))})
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
    return {'runs': n_runs, 'seed': params['seed'], 'plain_end': {'minute': plain_end, 'text': finish_text(axis, plain_end)}, 'end': end, 'tasks': tasks_out, 'drivers': drivers[:5], 'size_tasks': size_tasks, 'answers': answers, 'problems': problems, 'text': text}

def _driver_text(label, mean, percent):
    if mean < 0:
        return '%s save %s h on average (more than 0 in %d%% of runs).' % (label, hours_text(-mean), percent)
    return '%s add %s h on average (in %d%% of runs).' % (label, hours_text(mean), percent)
