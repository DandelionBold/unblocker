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
import math
from fractions import Fraction
from .calendar_core import finish_text, make_person_calendar, piece_minutes
from .graph_core import may_take
from .schedule_core import available_minutes, build_schedule
from .shapes import natural_key
from .simulate_core import _mix64
from .text_core import days_text, plural
SEARCH_BUDGET = 30000
SEARCH_MOST = 1000
NEAR_MINUTES = 60
_SALT = 6202052
_MIXES = tuple((Fraction(a, 16 - a) for a in range(1, 16)))

class _Draws:

    def __init__(self, seed):
        self.z = _mix64(_mix64(seed) ^ _SALT)
        self.n = 0

    def below(self, n):
        self.n += 1
        self.z = _mix64(self.z ^ self.n)
        return self.z * n >> 64

def _needs_writing(p):
    return p['state'] not in ('with_reviewer', 'accepted')

def _speed(person):
    s = person.get('speed', 1)
    return s if isinstance(s, (int, Fraction)) else Fraction(str(s))

def _write_least(w, person):
    if person.get('velocity') is None:
        return piece_minutes(w, person.get('speed', 1))
    return max(0, math.ceil(Fraction(w) / _speed(person)) - 1)

def _facts(graph):
    info, parts = (graph['tasks'], graph['parts'])
    devs = {d['id']: d for d in graph['developers']}
    reviewers = graph['reviewers']
    write, review = ({}, {})
    for pid, p in parts.items():
        facts = info[p['task']]
        if _needs_writing(p):
            who = facts['owner'] if facts['owner'] in devs else facts['assignee'] if facts['assignee'] in devs else None
            people = [devs[who]] if who is not None else list(devs.values())
            write[pid] = min((_write_least(p['W'], d) for d in people)) if people else p['W']
        if p['state'] == 'accepted':
            review[pid] = 0
        elif reviewers is None:
            review[pid] = p['review']
        else:
            fit = [r for r in reviewers if may_take(r, facts['track'])] or list(reviewers)
            review[pid] = min((p['review'] if r.get('review_minutes') is None else r['review_minutes'] for r in fit))
    return (write, review)

def _chain_bound(graph, params, write, review):
    info, parts, preds = (graph['tasks'], graph['parts'], graph['part_preds'])
    t0 = graph['axis'].t0
    written = params.get('start_when', 'merged') == 'written'
    after_merge = params['parts_start'] == 'after_merge'
    waits = graph.get('review_waits') or {}
    hand = {pid: t0 for pid in parts}
    merged = {pid: t0 for pid in parts}
    order = list(graph['part_order'])
    for _ in range(len(order) + 2):
        moved = False
        for pid in order:
            p = parts[pid]
            task = p['task']
            if pid in write:
                ready = t0
                if not p['started']:
                    for j, _lag in preds[pid]:
                        same = parts[j]['task'] == task
                        at = (merged[j] if after_merge else hand[j]) if same else hand[j] if written else merged[j]
                        ready = max(ready, at)
                    if p.get('first') and (p.get('release') or 0) > ready:
                        ready = p['release']
                h = ready + write[pid]
            else:
                h = t0
            start = h
            if written and p['state'] != 'accepted':
                before = [b for b in info[task]['preds'] if info[b]['kind'] == 'open'] + list(waits.get(task, ()))
                for b in before:
                    for q in info[b]['parts']:
                        start = max(start, merged[q])
            m = start + review[pid] + p['merge']
            if h != hand[pid] or m != merged[pid]:
                hand[pid], merged[pid] = (h, m)
                moved = True
        if not moved:
            break
    return max(merged.values(), default=t0)

def _room_bound(graph, write, review, top):
    axis, parts = (graph['axis'], graph['parts'])
    t0 = axis.t0
    work = sum((p['W'] for pid, p in parts.items() if pid in write))
    count = sum((1 for p in parts.values() if p['state'] != 'accepted'))
    reviewers = graph['reviewers']
    length = {}
    if reviewers is not None and count:
        shortest = min((p['review'] for p in parts.values() if p['state'] != 'accepted'))
        for r in reviewers:
            own = r.get('review_minutes')
            length[r['id']] = shortest if own is None else own
        if any((m <= 0 for m in length.values())):
            length = {}
    people = {}
    for d in graph['developers']:
        people[d['id']] = {'cal': make_person_calendar(axis, d), 'speed': _speed(d), 'w': d.get('parallel') or 1, 'r': 0, 'rate': 0, 'slack': 0 if d.get('velocity') is None else 1}
    for r in reviewers or ():
        row = people.setdefault(r['id'], {'cal': make_person_calendar(axis, r), 'speed': 0, 'w': 0, 'r': 0, 'rate': 0, 'slack': 0})
        row['r'] = r.get('parallel') or 1
        row['rate'] = Fraction(1, length[r['id']]) if length else 0
    rows = [people[k] for k in sorted(people, key=natural_key)]

    def holds(T, mixes):
        got = []
        for row in rows:
            a = available_minutes(row['cal'], t0, T)
            got.append((row['speed'], row['rate'], row['w'] * a + row['slack'], row['r'] * a, max(row['w'], row['r']) * a + row['slack']))
        for alpha, beta in mixes:
            can = 0
            for speed, rate, x_most, y_most, both in got:
                if alpha * speed >= beta * rate:
                    x = min(x_most, both)
                    y = min(y_most, both - x)
                else:
                    y = min(y_most, both)
                    x = min(x_most, both - y)
                can += alpha * speed * x + beta * rate * max(0, y)
            if alpha * work + beta * count > can:
                return False
        return True

    def first(mixes):
        if not holds(top, mixes):
            return None
        lo, hi = (t0, top)
        while lo < hi:
            mid = (lo + hi) // 2
            if holds(mid, mixes):
                hi = mid
            else:
                lo = mid + 1
        return lo
    writing = first([(1, 0)]) if work and rows else None
    both = None
    if length:
        top_speed = max((r['speed'] for r in rows))
        top_rate = max((r['rate'] for r in rows))
        both = first([(1, 0), (0, 1)] + [(m.numerator, m.denominator * top_speed / top_rate) for m in _MIXES if work])
    return (writing, both)

def lower_bound(graph, params, top):
    axis = graph['axis']
    parts = graph['parts']
    t0 = axis.t0
    if not parts:
        return {'minute': t0, 'text': finish_text(axis, t0), 'chain': t0, 'writing': None, 'places': None, 'from': 'chain'}
    write, review = _facts(graph)
    chain = _chain_bound(graph, params, write, review)
    writing, both = _room_bound(graph, write, review, top)
    if writing is not None:
        writing += min((review[pid] + parts[pid]['merge'] for pid in write))
    if both is not None:
        both += min((p['merge'] for p in parts.values()))
    found = [(chain, 'chain')] + [(v, name) for v, name in ((writing, 'writing'), (both, 'places')) if v is not None]
    minute, name = max(found, key=lambda x: x[0])
    minute = min(minute, top)
    return {'minute': minute, 'text': finish_text(axis, minute), 'chain': chain, 'writing': writing, 'places': both, 'from': name}
BOUND_FROM = {'chain': 'the longest chain of work that waits on each other, each piece by the fastest person who may do it', 'writing': "the open writing against every writer's places, then the last review and merge", 'places': "the open writing and reviews against everybody's places, then the last merge"}

def _value(schedule):
    return (schedule['end']['minute'], sum((p['merged'] for p in schedule['parts'].values())))

def _rule_orders(graph, ranked, write, review):
    info, parts = (graph['tasks'], graph['parts'])
    place = {k: i for i, k in enumerate(ranked)}
    own = {k: sum((write.get(p, 0) + review.get(p, 0) + parts[p]['merge'] for p in info[k]['parts'])) for k in ranked}
    tail = {}
    after = {}
    for k in reversed([k for k in graph['topo'] if k in place]):
        succs = [j for j in info[k]['succs'] if j in place]
        tail[k] = own[k] + max((tail[j] for j in succs), default=0)
        seen = set()
        for j in succs:
            seen.add(j)
            seen |= after[j]
        after[k] = seen

    def started(k):
        return 0 if info[k]['started'] else 1
    return [sorted(ranked, key=lambda k: (started(k), -tail[k], place[k])), sorted(ranked, key=lambda k: (started(k), -len(after[k]), place[k])), sorted(ranked, key=lambda k: (started(k), own[k], place[k])), sorted(ranked, key=lambda k: (started(k), -own[k], place[k]))]

def _late_chain(graph, schedule):
    info = graph['tasks']
    done = {}
    for p in schedule['parts'].values():
        if p['merged'] is not None and p['merged'] >= done.get(p['task'], -1):
            done[p['task']] = p['merged']
    if not done:
        return []
    k = max(done, key=lambda q: (done[q], natural_key(q)))
    out = [k]
    while True:
        before = [b for b in info[k]['preds'] if b in done]
        if not before:
            return out
        k = max(before, key=lambda q: (done[q], natural_key(q)))
        out.append(k)

def tries_for(graph, params):
    given = params.get('search_tries')
    if given is not None:
        return given
    return min(SEARCH_MOST, SEARCH_BUDGET // max(1, len(graph['parts'])))

def find_order(graph, ranked, params, plain, bound=None, tries=0, seed=1):
    draws = _Draws(seed)
    first = _value(plain)
    best = [first, list(ranked), plain]
    floor = None if bound is None else bound['minute']
    n = len(ranked)
    done = {'tried': 0, 'stopped': 'tries'}
    seen = {tuple(ranked): first}

    def out_of_room():
        if floor is not None and best[0][0] <= floor:
            done['stopped'] = 'bound'
            return True
        if done['tried'] >= tries:
            done['stopped'] = 'tries'
            return True
        if n <= 12 and len(seen) >= math.factorial(n):
            done['stopped'] = 'all'
            return True
        return False

    def lay(order):
        key = tuple(order)
        v = seen.get(key)
        if v is not None:
            return v
        done['tried'] += 1
        try:
            s = build_schedule(graph, order, params)
        except (RuntimeError, OverflowError):
            seen[key] = (math.inf, 0)
            return seen[key]
        v = _value(s)
        if len(seen) < 200000:
            seen[key] = v
        if v < best[0]:
            best[:] = [v, list(order), s]
        return v
    if n > 1 and (not out_of_room()):
        write, review = _facts(graph)
        for order in _rule_orders(graph, ranked, write, review):
            if out_of_room():
                break
            lay(order)
    if n > 1:
        cur, cur_v = (list(best[1]), best[0])
        chain, chain_of = (_late_chain(graph, best[2]), best[0])
        stale = 0
        while not out_of_room():
            if chain_of != best[0]:
                chain, chain_of = (_late_chain(graph, best[2]), best[0])
            new = list(cur)
            move = draws.below(20)
            if move < 7 and chain:
                k = chain[draws.below(len(chain))]
                i = new.index(k)
                new.insert(draws.below(i + 1), new.pop(i))
            elif move < 13:
                i = draws.below(n)
                new.insert(draws.below(i + 1), new.pop(i))
            elif move < 17:
                i, j = (draws.below(n), draws.below(n))
                new[i], new[j] = (new[j], new[i])
            else:
                i = draws.below(n)
                new.insert(i + draws.below(n - i), new.pop(i))
            if new == cur:
                stale += 1
            else:
                v = lay(new)
                if v <= cur_v:
                    stale = 0 if v < cur_v else stale + 1
                    cur, cur_v = (new, v)
                else:
                    stale += 1
            if stale > 30 + 4 * n:
                cur, cur_v = (list(best[1]), best[0])
                for _ in range(1 + draws.below(3)):
                    i, j = (draws.below(n), draws.below(n))
                    cur[i], cur[j] = (cur[j], cur[i])
                cur_v = lay(cur) if not out_of_room() else cur_v
                stale = 0
    elif floor is not None and best[0][0] <= floor:
        done['stopped'] = 'bound'
    else:
        done['stopped'] = 'all'
    return (best[1], best[2], {'tried': done['tried'], 'stopped': done['stopped']})

def _orders(n):
    return '%s %s' % ('{:,}'.format(n), 'order' if n == 1 else 'orders')

def _span(minutes, axis):
    if minutes < axis.minutes_per_day:
        h, m = divmod(int(minutes), 60)
        return ' '.join(([plural(h, 'working hour')] if h else []) + (['%d min' % m] if m or not h else []))
    text = days_text(minutes, axis)
    return '%s working %s' % (text, 'day' if text == '1' else 'days')

def search_order(graph, ranked, params, plain, found=None):
    axis = graph['axis']
    first = plain['end']['minute']
    bound = lower_bound(graph, params, first)
    if found is not None and sorted(found.get('order') or ()) == sorted(ranked):
        order = list(found['order'])
        schedule = plain if order == list(ranked) else build_schedule(graph, order, params)
        facts = {'tried': found['tried'], 'stopped': found['stopped']}
    elif first - bound['minute'] <= NEAR_MINUTES:
        order, schedule, facts = (list(ranked), plain, {'tried': 0, 'stopped': 'near'})
    else:
        order, schedule, facts = find_order(graph, ranked, params, plain, bound, tries_for(graph, params), params.get('seed', 1))
    end = schedule['end']['minute']
    gap = max(0, end - bound['minute'])
    moved = order != list(ranked)

    def at(minute):
        return {'minute': minute, 'text': finish_text(axis, minute)}
    out = {'rules_end': at(first), 'best_end': at(end), 'lower_bound': bound, 'gap_minutes': gap, 'gap_days': days_text(gap, axis), 'saved_minutes': first - end, 'saved_days': days_text(first - end, axis), 'tried': facts['tried'], 'stopped': facts['stopped'], 'moved': moved, 'order': order, 'bound_text': BOUND_FROM[bound['from']]}
    tried = _orders(facts['tried'])
    if facts['stopped'] == 'near':
        found_text = 'The order rules end %s, within a working hour of the earliest any order could end, so no other order was tried.' % out['rules_end']['text']
    elif end < first:
        found_text = 'The order rules end %s; the best order found ends %s, %s sooner (%s tried). The plan shown is that order.' % (out['rules_end']['text'], out['best_end']['text'], _span(first - end, axis), tried)
    elif moved:
        found_text = 'The order rules end %s; the best order found ends at the same moment and merges the tasks sooner on the whole (%s tried). The plan shown is that order.' % (out['rules_end']['text'], tried)
    else:
        found_text = 'The order rules end %s, and the search found no order that ends sooner (%s tried).' % (out['rules_end']['text'], tried)
    if gap:
        bound_text = 'No order can end before %s, so at most %s could still be saved by any order.' % (bound['text'], _span(gap, axis))
    else:
        bound_text = 'No order can end before that: this is the earliest end there is.'
    out['text'] = 'Order of the work, searched. %s %s' % (found_text, bound_text)
    return (order, schedule, out)
