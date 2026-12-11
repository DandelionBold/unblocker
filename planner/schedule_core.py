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
import heapq
import math
from math import gcd
from bisect import insort
from fractions import Fraction
from .calendar_core import advance, finish_text, make_person_calendar, next_available, piece_minutes, round_half_up, start_text
from .graph_core import may_take
from .shapes import natural_key
from .text_core import date_text
_BUILT, _REVIEWED, _MERGED, _READY, _BACK = range(5)
_FIX, _NEXT, _STARTED = range(3)
DAYS_MOST = 100000

class TooLong(OverflowError):

    def __init__(self, days):
        OverflowError.__init__(self, 'the plan runs %d project days, more than %d' % (days, DAYS_MOST))
        self.days = days

class _Run:

    def __init__(self, graph, ranked, params, draws):
        self.graph = graph
        self.axis = graph['axis']
        self.t0 = self.axis.t0
        self.parts = graph['parts']
        self.info = graph['tasks']
        self.after_merge = params['parts_start'] == 'after_merge'
        self.max_returns = params['max_returns']
        self.frees_most = params.get('review_order', 'first_come') == 'frees_most'
        self.wait_limit = params.get('review_wait_limit_days', 20) * graph['axis'].minutes_per_day
        self.draws = draws or {}
        self.written = params.get('start_when', 'merged') == 'written'
        hand = params.get('hand_out')
        if hand is None:
            hand = 'earliest' if any((d.get('velocity') is not None for d in graph['developers'])) else 'free'
        self.earliest = hand != 'free'
        self.longest = hand == 'longest'
        self.owners = {}
        if hand == 'areas':
            self.owners = {a: set(row['owners']) for a, row in (graph.get('areas') or {}).items() if row['owners']}
        self.task_rank = {k: i for i, k in enumerate(ranked)}
        missing = [k for k in graph['order'] if self.info[k]['kind'] == 'open' and k not in self.task_rank]
        if missing:
            raise ValueError('these tasks have no place in the order: %s' % ', '.join(missing))
        self.rank = {pid: (self.task_rank[p['task']], p['number']) for pid, p in self.parts.items()}
        off = self.draws.get('off') or {}
        self.devs = {}
        for d in graph['developers']:
            self.devs[d['id']] = {'person': d, 'cal': make_person_calendar(self.axis, d, off.get(d['id'], ())), 'running': [], 'slots': d.get('parallel') or 1, 'done': None, 'owned': [], 'open_tasks': set(), 'pieces': [], 'last_free': None, 'wake': None, 'carry': None if d.get('velocity') is None else 0}
        self.dev_ids = sorted(self.devs, key=natural_key)
        self.place = {v: i for i, v in enumerate(self.dev_ids)}
        self.reviewers = None
        if graph['reviewers'] is not None:
            self.reviewers = {}
            for r in graph['reviewers']:
                self.reviewers[r['id']] = {'person': r, 'cal': make_person_calendar(self.axis, r), 'running': 0, 'slots': r.get('parallel') or 1, 'done': None, 'reviews': [], 'wake': None}
            self.rev_ids = sorted(self.reviewers, key=natural_key)
            self.rev_place = {r: i for i, r in enumerate(self.rev_ids)}
        self.jokers = set(self.devs) & set(self.reviewers or ())
        self.write_first = set()
        for j in self.jokers:
            self.reviewers[j]['cal'] = self.devs[j]['cal']
            if self.reviewers[j]['person'].get('first') == 'write':
                self.write_first.add(j)
        self.cap = {j: max(self.devs[j]['slots'], self.reviewers[j]['slots']) for j in self.jokers}
        self.gate = {v: max(dev['person']['in_hand'], dev['slots']) for v, dev in self.devs.items()}
        self.multi = any((dev['slots'] > 1 for dev in self.devs.values())) or any((c > 1 for c in self.cap.values()))
        self.begun = 0
        self.beside = {j for j in self.jokers if self.reviewers[j]['person'].get('beside')}
        self.last_did = {}
        self.one_each = False
        self.own_never = params.get('review_own', 'when_needed') == 'never'
        self.by_setting = {r: 1 if self.reviewers[r]['person'].get('from_setting') else 0 for r in self.reviewers or ()}
        self.worked = {}
        self._own_ok = {}
        self.first_minute = bool(self.jokers) or new_settings(graph, params)
        self._pm = {}
        self._pace6 = {}
        drawn = self.draws.get('pace') or {}
        self.pace = {v: f['writes'] if isinstance(f, dict) else f for v, f in drawn.items() if not isinstance(f, dict) or 'writes' in f}
        self.review_pace = {v: f['reviews'] if isinstance(f, dict) else f for v, f in drawn.items() if not isinstance(f, dict) or 'reviews' in f}
        self.queue = []
        self.pool = {}
        self.in_pool = {}
        self.heap = []
        self.seq = 0
        self.owner = {k: self.info[k]['owner'] for k in graph['order']}
        self.left = {k: len(self.info[k]['parts']) for k in graph['order']}
        self.anyone = {}
        self.reviews = []
        self.merged_count = 0
        self.S = {}
        for pid, p in self.parts.items():
            self.S[pid] = {'pending': len(graph['part_preds'][pid]), 'pred_t': None, 'pred_rank': None, 'pred_cause': None, 'ready': None, 'ready_cause': None, 'start': None, 'handover': None, 'review_start': None, 'review_end': None, 'merged': None, 'owner': None, 'rounds': [], 'returns': 0, 'answer': 0, 'work': None, 'merge_cause': None, 'base': None, 'base_cause': None}
        self.unwritten = {k: sum((1 for p in self.info[k]['parts'] if self.parts[p]['state'] not in ('with_reviewer', 'accepted'))) for k in graph['order']}
        for k, owner in self.owner.items():
            if owner is not None and owner in self.devs and (not self.written or self.unwritten[k]):
                self.devs[owner]['open_tasks'].add(k)
        if self.written:
            self._start_holds()
        if self.frees_most and self.reviewers is not None:
            self._start_counts()

    def _start_holds(self):
        info = self.info
        waits = self.graph.get('review_waits') or {}
        self.rdeps = {}
        self.rblock = {}
        for j in self.graph['order']:
            if info[j]['kind'] != 'open':
                continue
            before = [b for b in info[j]['preds'] if info[b]['kind'] == 'open'] + list(waits.get(j, ()))
            self.rblock[j] = before
            for b in before:
                self.rdeps.setdefault(b, []).append(j)
        self.unmerged = {j: len(b) for j, b in self.rblock.items()}
        self.held = {}
        self.frees = {}

    def _last_unmerged(self, j):
        return next((b for b in self.rblock[j] if self.left[b] > 0))

    def _hold(self, pid, k):
        task = self.parts[pid]['task']
        self.held.setdefault(task, []).append((pid, k))
        if self.unmerged[task] == 1:
            b = self._last_unmerged(task)
            self.frees[b] = self.frees.get(b, 0) + 1

    def _merged_before(self, task, t, cause):
        for j in self.rdeps.get(task, ()):
            self.unmerged[j] -= 1
            held = self.held.get(j)
            if self.unmerged[j] == 1 and held:
                b = self._last_unmerged(j)
                self.frees[b] = self.frees.get(b, 0) + len(held)
            elif self.unmerged[j] == 0 and held:
                self.frees[task] -= len(held)
                del self.held[j]
                for pid, k in held:
                    self._release(pid, k, t, cause)

    def _release(self, pid, k, t, cause):
        review = self.S[pid]['rounds'][k - 1]
        review['released'], review['release_cause'] = (t, cause)
        if self.reviewers is None:
            review['start'], review['end'], review['cause'] = (t, t + review['minutes'], cause)
            if self.S[pid]['review_start'] is None:
                self.S[pid]['review_start'] = t
            self.push(review['end'], _REVIEWED, review, self.rank[pid])
        else:
            r = self.rank[pid]
            insort(self.queue, (review['queued'], r[0], r[1], pid, k))

    def _start_counts(self):
        info = self.info
        self.waiting = set()
        self.before = {}
        self.stats = {k: [0, 0, 0] for k in self.graph['order'] if info[k]['kind'] == 'open'}
        for k in self.stats:
            self.before[k] = sum((1 for b in info[k]['preds'] if info[b]['kind'] == 'open'))
            if not info[k]['started']:
                self.waiting.add(k)
        top = max(self.before.values(), default=0)
        L = 1
        for n in range(2, top + 1):
            L = L * n // gcd(L, n)
        self.whole = [0] + [L // n for n in range(1, top + 1)]
        for j in self.waiting:
            self._count(j, 1)

    def _count(self, j, sign):
        n = self.before[j]
        if n == 0:
            return
        for b in self.info[j]['preds']:
            if b in self.stats and self.left[b] > 0:
                st = self.stats[b]
                st[0] += sign if n == 1 else 0
                st[1] += sign * self.whole[n]
                st[2] += sign

    def _task_merged(self, task):
        succs = [j for j in self.info[task]['succs'] if j in self.before]
        for j in succs:
            if j in self.waiting:
                self._count(j, -1)
        self.left[task] -= 1
        for j in succs:
            self.before[j] -= 1
            if j in self.waiting:
                self._count(j, 1)

    def _task_begun(self, task):
        if task in self.waiting:
            self._count(task, -1)
            self.waiting.discard(task)

    def _work(self, pid):
        f = self.draws.get('work')
        return self.parts[pid]['W'] if f is None else f(pid)

    def _review_minutes(self, pid, k):
        f = self.draws.get('review')
        return self.parts[pid]['review'] if f is None else f(pid, k)

    def _merge_minutes(self, pid):
        f = self.draws.get('merge')
        return self.parts[pid]['merge'] if f is None else f(pid)

    def _answer(self, key):
        f = self.draws.get('answer')
        return 0 if f is None or self.info[key]['started'] else f(key)

    def push(self, t, kind, payload, rank=(0, 0)):
        self.seq += 1
        heapq.heappush(self.heap, (t, kind, rank, self.seq, payload))

    def start(self):
        t0 = self.t0
        for pid in self.graph['part_order']:
            p = self.parts[pid]
            s = self.S[pid]
            if p['started']:
                s['owner'] = self.owner[p['task']]
                s['ready'], s['ready_cause'] = (t0, 'start')
                if p['state'] == 'accepted':
                    s['review_end'] = t0
                    self._handed_over(pid, t0, 'start')
                    self._merge_at(pid, t0, 'start')
                elif p['state'] == 'with_reviewer':
                    self._handed_over(pid, t0, 'start')
                    self._enqueue(pid, t0, 1, 'start')
                else:
                    self._available(pid, t0, 'fix' if p['state'] == 'returned' else 'build')
            elif not self.graph['part_preds'][pid]:
                self._make_ready(pid, t0)

    def _make_ready(self, pid, now):
        p = self.parts[pid]
        s = self.S[pid]
        if p['first']:
            base, cause = (self.t0, 'start')
            if s['pred_t'] is not None and s['pred_t'] >= base:
                base, cause = (s['pred_t'], s['pred_cause'])
            if p['release'] > base:
                base, cause = (p['release'], 'release:' + self._release_key(p))
            s['base'], s['base_cause'] = (base, cause)
            answer = self._answer(p['task'])
            s['answer'] = answer
            ready = base + answer
            if answer > 0:
                cause = 'answer:' + p['task']
        else:
            ready, cause = (s['pred_t'], s['pred_cause'])
        s['ready'], s['ready_cause'] = (ready, cause)
        if ready <= now:
            self._available(pid, now, 'build')
        else:
            self.push(ready, _READY, pid, self.rank[pid])

    def _release_key(self, p):
        blockers = [b for b in self.info[p['task']]['preds'] if self.info[b]['kind'] == 'outside' and self.info[b]['release'] == p['release']]
        return sorted(blockers, key=natural_key)[0]

    def _satisfy(self, j, t, cause, rank):
        s = self.S[j]
        s['pending'] -= 1
        if s['pred_t'] is None or t > s['pred_t'] or (t == s['pred_t'] and rank < s['pred_rank']):
            s['pred_t'], s['pred_rank'], s['pred_cause'] = (t, rank, cause)
        if s['pending'] == 0:
            self._make_ready(j, t)

    def _is_return_fix(self, pid, kind):
        return kind == 'fix' and self.S[pid]['returns'] > 0

    def _available(self, pid, now, kind):
        task = self.parts[pid]['task']
        owner = self.owner[task]
        item_rank = self.rank[pid]
        if owner is not None:
            if self._is_return_fix(pid, kind):
                group = _FIX
            elif self.parts[pid]['started']:
                group = _STARTED
            else:
                group = _NEXT
            insort(self.devs[owner]['owned'], (group, item_rank, pid, kind))
        else:
            track = self.info[task]['track']
            insort(self.pool.setdefault(track, []), (item_rank[0], item_rank[1], pid, kind))
            self.in_pool[task] = self.in_pool.get(task, 0) + 1

    def _enqueue(self, pid, t, k, cause):
        review = {'id': 'review:%s:%d' % (pid, k), 'part': pid, 'round': k, 'queued': t, 'reviewer': None, 'start': None, 'end': None, 'minutes': self._review_minutes(pid, k), 'returned': False, 'handover_cause': cause, 'cause': None}
        self.S[pid]['rounds'].append(review)
        self.reviews.append(review)
        if self.written and self.unmerged[self.parts[pid]['task']] > 0:
            self._hold(pid, k)
        elif self.reviewers is None:
            review['start'], review['end'], review['cause'] = (t, t + review['minutes'], cause)
            if self.S[pid]['review_start'] is None:
                self.S[pid]['review_start'] = t
            self.push(review['end'], _REVIEWED, review, self.rank[pid])
        else:
            r = self.rank[pid]
            insort(self.queue, (t, r[0], r[1], pid, k))

    def _handed_over(self, pid, t, cause):
        self.S[pid]['handover'] = t
        task = self.parts[pid]['task']
        if not self.after_merge or self.written:
            for j, _ in self.graph['part_succs'][pid]:
                same = self.parts[j]['task'] == task
                if same and (not self.after_merge) or (not same and self.written):
                    self._satisfy(j, t, cause, self.rank[pid])
        if self.written and self.parts[pid]['state'] not in ('with_reviewer', 'accepted'):
            self.unwritten[task] -= 1
            owner = self.owner[task]
            if not self.unwritten[task] and owner is not None and (owner in self.devs):
                self.devs[owner]['open_tasks'].discard(task)

    def _merge_at(self, pid, t, cause):
        end = t + self._merge_minutes(pid)
        self.S[pid]['merge_cause'] = cause
        self.push(end, _MERGED, pid, self.rank[pid])

    def handle(self, t, kind, payload):
        if kind == _BUILT:
            dev_id, piece = payload
            dev = self.devs[dev_id]
            dev['running'] = [x for x in dev['running'] if x is not piece]
            dev['done'] = piece
            pid = piece['part']
            s = self.S[pid]
            if s['handover'] is None:
                self._handed_over(pid, t, piece['id'])
            self._enqueue(pid, t, len(s['rounds']) + 1, piece['id'])
        elif kind == _REVIEWED:
            review = payload
            pid = review['part']
            s = self.S[pid]
            s['review_end'] = t
            if review['reviewer'] is not None:
                rev = self.reviewers[review['reviewer']]
                rev['running'] -= 1
                rev['done'] = review
            returned = self.draws.get('returned')
            if returned is not None and s['returns'] < self.max_returns and returned(pid, review['round']):
                review['returned'] = True
                s['returns'] += 1
                s['fix_' + str(s['returns'])] = self.draws['fix'](pid, s['returns'])
                self._available(pid, t, 'fix')
            else:
                self._merge_at(pid, t, review['id'])
        elif kind == _MERGED:
            pid = payload
            s = self.S[pid]
            s['merged'] = t
            self.merged_count += 1
            task = self.parts[pid]['task']
            if self.left[task] == 1 and self.frees_most and (self.reviewers is not None):
                self._task_merged(task)
            else:
                self.left[task] -= 1
            if self.left[task] == 0:
                owner = self.owner[task]
                if self.written:
                    self._merged_before(task, t, 'merge:' + pid)
                elif owner is not None and owner in self.devs:
                    self.devs[owner]['open_tasks'].discard(task)
                    self.devs[owner]['last_free'] = (t, 'merge:' + pid)
            for j, _ in self.graph['part_succs'][pid]:
                same = self.parts[j]['task'] == task
                if same and self.after_merge or (not same and (not self.written)):
                    self._satisfy(j, t, 'merge:' + pid, self.rank[pid])
        elif kind == _READY:
            self._available(payload, t, 'build')
        else:
            who, seat = payload
            (self.devs if seat == 'dev' else self.reviewers)[who]['wake'] = None

    def _free(self, person, t):
        return next_available(person['cal'], t) == t

    def _minutes(self, v, w):
        dev = self.devs[v]
        if dev['carry'] is not None:
            got = dev.get('paced')
            if got is None:
                got = dev['paced'] = {}
            m = got.get(w)
            if m is None:
                m = got[w] = self._paced(v, w, dev['carry'])[0]
            return m
        key = (v, w)
        m = self._pm.get(key)
        if m is None:
            m = piece_minutes(w, dev['person']['speed'])
            if v in self.pace and m:
                m = math.ceil(m / self.pace[v])
            self._pm[key] = m
        return m

    def _paced(self, v, w, carry):
        rate = self._pace6.get(v)
        if rate is None:
            pace = self.pace.get(v, 1)
            if not isinstance(pace, (int, Fraction)):
                pace = Fraction(round_half_up(Fraction(str(pace)) * 10 ** 6), 10 ** 6)
            speed = self.devs[v]['person']['speed']
            r = (Fraction(speed) if isinstance(speed, (int, Fraction)) else Fraction(str(speed))) * pace
            rate = self._pace6[v] = (r.numerator, r.denominator)
        n = rate[0]
        exact = carry + w * rate[1]
        m = (2 * exact + n) // (2 * n)
        return (m, exact - m * n)

    def _hands(self, v):
        dev = self.devs[v]
        if not self.written:
            return len(dev['open_tasks'])
        tasks = {it[2] for it in dev['owned']}
        tasks = {self.parts[pid]['task'] for pid in tasks}
        for piece in dev['running']:
            tasks.add(piece['task'])
        return len(tasks)

    def _dev_idle(self, v):
        dev = self.devs[v]
        n = len(dev['running'])
        if n >= dev['slots']:
            return False
        return v not in self.jokers or n + self.reviewers[v]['running'] < self.cap[v]

    def _rev_idle(self, r):
        rev = self.reviewers[r]
        if rev['running'] >= rev['slots']:
            return False
        return r not in self.jokers or rev['running'] + len(self.devs[r]['running']) < self.cap[r]

    def _may_review(self, r, pid, track):
        if r not in self.jokers or self.S[pid]['owner'] != r:
            return True
        if self.own_never:
            return False
        key = (r, track)
        if key not in self._own_ok:
            self._own_ok[key] = not any((o != r and (not self._idle_only(o)) and may_take(self.reviewers[o]['person'], track) for o in self.rev_ids))
        return self._own_ok[key]

    def _idle_only(self, r):
        person = self.reviewers[r]['person']
        return bool(person.get('from_setting')) and (not person.get('beside'))

    def _kept_from_writer(self, entry, t):
        review = self.S[entry[3]]['rounds'][entry[4] - 1]
        if 'writer_free' not in review:
            review['writer_free'] = t

    def _wake(self, who, person, t, kind):
        at = next_available(person['cal'], t)
        if person['wake'] != at:
            person['wake'] = at
            self.push(at, _BACK, (who, kind))

    def assign(self, t):
        if self.reviewers is not None and self.queue:
            skip = self.write_first
            if self.beside:
                skip = self.write_first - self.beside | {j for j in self.beside if self.last_did.get(j) == 'review'}
                self.one_each = True
            self._reviews(t, skip)
            self.one_each = False
        self._writes(t)
        if self.multi:
            n = -1
            while n != self.begun:
                n = self.begun
                self._writes(t)
        if self.write_first and self.queue and any((self._rev_idle(j) for j in self.write_first)):
            self._reviews(t, ())

    def _writes(self, t):
        for v in self.dev_ids:
            dev = self.devs[v]
            while dev['owned'] and self._dev_idle(v):
                if not self._free(dev, t):
                    self._wake(v, dev, t, 'dev')
                    break
                _, _, pid, kind = dev['owned'].pop(0)
                self._begin(v, pid, kind, t)
        if any(self.pool.values()):
            if self.longest:
                self._new_tasks_longest(t)
            elif self.earliest:
                self._new_tasks_earliest(t)
            else:
                self._new_tasks(t)

    def _fit_to_review(self, entry, track, free, t):
        fit = [r for r in free if may_take(self.reviewers[r]['person'], track)]
        if self.jokers:
            mine = fit
            fit = [r for r in fit if self._may_review(r, entry[3], track)]
            if self.own_never and mine and (not fit):
                self._kept_from_writer(entry, t)
        return fit

    def _reviews(self, t, skip):
        free = [r for r in self.rev_ids if r not in skip and self._rev_idle(r) and self._free(self.reviewers[r], t)]
        if free:
            if self.frees_most:
                self._reviews_frees_most(t, free)
            else:
                taken = []
                for entry in self.queue:
                    if not free:
                        break
                    track = self.info[self.parts[entry[3]]['task']]['track']
                    fit = self._fit_to_review(entry, track, free, t)
                    if not fit:
                        continue
                    self._give(entry, fit, free, t)
                    taken.append(entry)
                for entry in taken:
                    self.queue.remove(entry)
        if self.queue:
            for r in self.rev_ids:
                rev = self.reviewers[r]
                if self._rev_idle(r) and (not self._free(rev, t)):
                    self._wake(r, rev, t, 'rev')

    def _reviews_frees_most(self, t, free):
        while free and self.queue:
            best = None
            most = 0
            fits = {}
            zero_seen = False
            frees = self.frees if self.written else None
            for entry in self.queue:
                if zero_seen and (not frees.get(self.parts[entry[3]]['task'])):
                    continue
                track = self.info[self.parts[entry[3]]['task']]['track']
                fit = fits.get(track)
                if fit is None:
                    fit = fits[track] = [r for r in free if may_take(self.reviewers[r]['person'], track)]
                if self.jokers:
                    mine = fit
                    fit = [r for r in fit if self._may_review(r, entry[3], track)]
                    if self.own_never and mine and (not fit):
                        self._kept_from_writer(entry, t)
                if not fit:
                    continue
                st = self.stats[self.parts[entry[3]]['task']]
                if self.written:
                    st = (self.frees.get(self.parts[entry[3]]['task'], 0), 0, 0)
                    if not st[0]:
                        zero_seen = True
                most = max(most, st[0])
                key = (-(st[0] * self.wait_limit + t - entry[0]), -st[1], -st[2], entry)
                if best is None or key < best[0]:
                    best = (key, entry, fit, st[0])
            if best is None:
                return
            _, entry, fit, freed = best
            late = freed < most
            review = self._give(entry, fit, free, t)
            review['freed'] = freed
            review['waited_past_limit'] = late
            self.queue.remove(entry)

    def _give(self, entry, fit, free, t):
        queued, _, _, pid, k = entry
        review = self.S[pid]['rounds'][k - 1]

        def length(r):
            own = self.reviewers[r]['person'].get('review_minutes')
            if own is not None and r in self.review_pace:
                own = max(1, round_half_up(own / self.review_pace[r]))
            return review['minutes'] if own is None else own
        best = min(fit, key=lambda r: (self.by_setting[r], advance(self.reviewers[r]['cal'], t, length(r)), self.rev_place[r]))
        m = review['minutes'] = length(best)
        rev = self.reviewers[best]
        last = rev['reviews'][-1] if rev['slots'] == 1 and rev['reviews'] else rev['done']
        rev['running'] += 1
        if best in self.beside:
            self.last_did[best] = 'review'
        if not self._rev_idle(best) or (self.one_each and best in self.beside):
            free.remove(best)
        if 'released' in review:
            if t == next_available(rev['cal'], review['released']) or last is None:
                review['cause'] = review['release_cause']
            else:
                review['cause'] = last['id']
        elif t == next_available(rev['cal'], queued) or last is None:
            review['cause'] = review['handover_cause']
        else:
            review['cause'] = last['id']
        review['reviewer'], review['start'] = (best, t)
        review['end'] = advance(rev['cal'], t, m)
        self.worked[best] = max(self.worked.get(best, review['end']), review['end'])
        rev['reviews'].append(review)
        if self.S[pid]['review_start'] is None:
            self.S[pid]['review_start'] = t
        self.push(review['end'], _REVIEWED, review, self.rank[pid])
        return review

    def _fits(self, dev, task):
        facts = self.info[task]
        if facts['assignee'] is not None and facts['assignee'] != dev['person']['id']:
            return False
        if may_take(dev['person'], facts['track']):
            return True
        if task not in self.anyone:
            self.anyone[task] = not any((may_take(d['person'], facts['track']) for d in self.devs.values()))
        return self.anyone[task]

    def _new_tasks(self, t):
        candidates = []
        for v in self.dev_ids:
            dev = self.devs[v]
            if dev['owned'] or not self._dev_idle(v):
                continue
            if self._hands(v) >= self.gate[v]:
                continue
            if self._free(dev, t):
                candidates.append(v)
            else:
                self._wake(v, dev, t, 'dev')
        if not candidates:
            return
        taken = []
        for item in heapq.merge(*[lst for lst in self.pool.values() if lst]):
            if not candidates:
                break
            _, _, pid, kind = item
            task = self.parts[pid]['task']
            if self.owner[task] is not None:
                continue
            fit = [v for v in candidates if self._fits(self.devs[v], task)]
            if not fit:
                continue
            w = self._piece_work(pid, kind)
            best = min(fit, key=lambda v: (advance(self.devs[v]['cal'], t, self._minutes(v, w)), self.place[v]))
            candidates.remove(best)
            taken.append(item)
            self.owner[task] = best
            self.devs[best]['open_tasks'].add(task)
            self._begin(best, pid, kind, t)
        self._taken_from_pool(taken, t)

    def _waited(self, v):
        dev = self.devs[v]
        return (self.worked.get(v, self.t0 - 1), len({p['task'] for p in dev['pieces']}), self.place[v])

    def _new_tasks_longest(self, t):
        candidates = []
        for v in self.dev_ids:
            dev = self.devs[v]
            if dev['owned'] or not self._dev_idle(v):
                continue
            if self._hands(v) >= self.gate[v]:
                continue
            if self._free(dev, t):
                candidates.append(v)
            else:
                self._wake(v, dev, t, 'dev')
        if not candidates:
            return
        taken = []
        for item in heapq.merge(*[lst for lst in self.pool.values() if lst]):
            if not candidates:
                break
            _, _, pid, kind = item
            task = self.parts[pid]['task']
            if self.owner[task] is not None:
                continue
            fit = [v for v in candidates if self._fits(self.devs[v], task)]
            if not fit:
                continue
            best = min(fit, key=self._waited)
            candidates.remove(best)
            taken.append(item)
            self.owner[task] = best
            self.devs[best]['open_tasks'].add(task)
            self._begin(best, pid, kind, t)
        self._taken_from_pool(taken, t)

    def _taken_from_pool(self, taken, t):
        for item in taken:
            task = self.parts[item[2]]['task']
            lst = self.pool[self.info[task]['track']]
            lst.remove(item)
            self.in_pool[task] -= 1
            if self.in_pool[task]:
                for it in [it for it in lst if self.parts[it[2]]['task'] == task]:
                    lst.remove(it)
                    self.in_pool[task] -= 1
                    self._available(it[2], t, it[3])

    def _leaves_hands(self, dev):
        if not self.written or not dev['pieces']:
            return False
        piece = min(dev['running'], key=lambda p: (p['end'], p['id'])) if dev['running'] else dev['pieces'][-1]
        return self.S[piece['part']]['handover'] is not None or self.unwritten[piece['task']] == 1 or self.after_merge

    def _new_tasks_earliest(self, t):
        free = []
        later = {}
        for v in self.dev_ids:
            dev = self.devs[v]
            if dev['owned']:
                continue
            room = self._dev_idle(v)
            if not room and len(dev['running']) < dev['slots']:
                continue
            hands = self._hands(v)
            if room:
                if hands >= self.gate[v]:
                    continue
                if self._free(dev, t):
                    free.append(v)
                else:
                    self._wake(v, dev, t, 'dev')
                    later[v] = next_available(dev['cal'], t)
            elif hands - (1 if self._leaves_hands(dev) else 0) < self.gate[v]:
                later[v] = min((p['end'] for p in dev['running']))
        if not free:
            return
        taken = []
        left_for = []
        planned = {}

        def finish(v, at, w):
            return advance(self.devs[v]['cal'], at, self._minutes(v, w))

        def give(item, fit):
            _, _, pid, kind = item
            task = self.parts[pid]['task']
            w = self._piece_work(pid, kind)
            best = min(fit, key=lambda v: (finish(v, t, w), self.place[v]))
            free.remove(best)
            taken.append(item)
            self.owner[task] = best
            self.devs[best]['open_tasks'].add(task)
            self._begin(best, pid, kind, t)
        for item in heapq.merge(*[lst for lst in self.pool.values() if lst]):
            if not free:
                break
            _, _, pid, kind = item
            task = self.parts[pid]['task']
            if self.owner[task] is not None:
                continue
            fit = [v for v in free if self._fits(self.devs[v], task)]
            if not fit:
                continue
            w = self._piece_work(pid, kind)
            owners = self.owners.get(self.info[task]['track'])
            if owners and self.info[task]['assignee'] is None:
                mine = [v for v in fit if v in owners]
                rivals = [(finish(v, at, w), self.place[v], v) for v, at in later.items() if v in owners and self._fits(self.devs[v], task)]
                if not mine:
                    if rivals:
                        end, _, v = min(rivals)
                        later[v] = end
                    left_for.append(item)
                    continue
                fit = mine
            else:
                rivals = [(finish(v, at, w), self.place[v], v) for v, at in later.items() if self._fits(self.devs[v], task)]
            now = min(((finish(v, t, w), self.place[v]) for v in fit))[0]
            if rivals:
                end, _, v = min(rivals)
                if end < now:
                    later[v] = end
                    planned[item] = end
                    left_for.append(item)
                    continue
            give(item, fit)
        for item in left_for:
            if not free:
                break
            task = self.parts[item[2]]['task']
            if not self._owned(item) or self.owner[task] is not None:
                continue
            fit = [v for v in free if self._fits(self.devs[v], task)]
            if fit:
                give(item, fit)
        rest = [it for it in left_for if not self._owned(it)]
        while free and rest:
            best = None
            for i, item in enumerate(rest):
                task = self.parts[item[2]]['task']
                if self.owner[task] is not None:
                    continue
                w = self._piece_work(item[2], item[3])
                for v in free:
                    if self._fits(self.devs[v], task):
                        key = (finish(v, t, w) - planned[item], -i, self.place[v])
                        if best is None or key < best[0]:
                            best = (key, item, v)
            if best is None:
                break
            _, item, v = best
            rest.remove(item)
            give(item, [v])
        self._taken_from_pool(taken, t)

    def _owned(self, item):
        if not self.owners:
            return False
        facts = self.info[self.parts[item[2]]['task']]
        return facts['assignee'] is None and bool(self.owners.get(facts['track']))

    def _piece_work(self, pid, kind):
        s = self.S[pid]
        if self._is_return_fix(pid, kind):
            return s['fix_' + str(s['returns'])]
        if s['work'] is None:
            s['work'] = self._work(pid)
        return s['work']

    def _begin(self, v, pid, kind, t):
        dev = self.devs[v]
        s = self.S[pid]
        w = self._piece_work(pid, kind)
        minutes = self._minutes(v, w)
        if dev['carry'] is not None:
            dev['carry'] = self._paced(v, w, dev['carry'])[1]
            dev['paced'] = None
        end = advance(dev['cal'], t, minutes)
        if self._is_return_fix(pid, kind):
            piece_id = 'fix:%s:%d' % (pid, s['returns'])
            cause = s['rounds'][-1]['id']
        else:
            piece_id = ('fix:%s:0' if kind == 'fix' else 'build:%s') % pid
            cause = self._build_cause(dev, s, t)
        if s['start'] is None and (not self._is_return_fix(pid, kind)):
            s['start'] = t
        if self.frees_most and self.reviewers is not None:
            self._task_begun(self.parts[pid]['task'])
        s['owner'] = v
        piece = {'id': piece_id, 'kind': kind, 'part': pid, 'task': self.parts[pid]['task'], 'developer': v, 'start': t, 'end': end, 'work': w, 'minutes': minutes, 'cause': cause}
        dev['pieces'].append(piece)
        dev['running'].append(piece)
        if v in self.beside:
            self.last_did[v] = 'write'
        self.worked[v] = max(self.worked.get(v, end), end)
        self.begun += 1
        self.push(end, _BUILT, (v, piece), self.rank[pid])

    def _build_cause(self, dev, s, t):
        if t == next_available(dev['cal'], s['ready']):
            return s['ready_cause']
        last = dev['pieces'][-1] if dev['slots'] == 1 and dev['pieces'] else dev['done']
        last_piece = (last['end'], last['id']) if last is not None else None
        options = [x for x in (dev['last_free'], last_piece) if x is not None and x[0] <= t]
        if not options:
            return 'start'
        return max(options, key=lambda x: (x[0], x[1].startswith('merge:')))[1]

    def run(self):
        self.start()
        total = len(self.parts)
        t = self.t0
        while self.first_minute and self.heap and (self.heap[0][0] == t):
            _, kind, _, _, payload = heapq.heappop(self.heap)
            self.handle(t, kind, payload)
        self.assign(t)
        while self.merged_count < total:
            if not self.heap:
                raise RuntimeError(self._stuck())
            t = self.heap[0][0]
            while self.heap and self.heap[0][0] == t:
                _, kind, _, _, payload = heapq.heappop(self.heap)
                self.handle(t, kind, payload)
            self.assign(t)
        return t if total else self.t0

    def _stuck(self):
        pid = min((p for p in self.parts if self.S[p]['merged'] is None), key=lambda p: self.rank.get(p, (0, 0)))
        s = self.S[pid]
        task = self.parts[pid]['task']
        if s['rounds'] and s['rounds'][-1]['start'] is None:
            if self.written and self.unmerged.get(task):
                why = 'its review waits for %s to be merged' % self._last_unmerged(task)
            else:
                why = 'nobody may review it'
        elif s['handover'] is None and s['ready'] is None:
            why = 'it waits for work before it that can never be done'
        else:
            why = 'nobody may write it'
        return 'the plan cannot place task %s (part %s): %s' % (task, pid, why)

def build_schedule(graph, ranked, params, draws=None):
    run = _Run(graph, ranked, params, draws)
    end = run.run()
    if run.parts:
        end = max((s['merged'] for s in run.S.values()))
    if end // graph['axis'].minutes_per_day > DAYS_MOST:
        raise TooLong(end // graph['axis'].minutes_per_day)
    plain = draws is None
    axis = graph['axis']
    info = graph['tasks']
    parts_out = {}
    for pid in graph['part_order']:
        s = run.S[pid]
        first = s['rounds'][0] if s['rounds'] else None
        parts_out[pid] = {'task': run.parts[pid]['task'], 'owner': s['owner'], 'ready': s['ready'], 'ready_cause': s['ready_cause'], 'answer': s['answer'], 'start': s['start'], 'handover': s['handover'], 'review_start': s['review_start'], 'review_end': s['review_end'], 'merged': s['merged'], 'reviewer': first['reviewer'] if first else None, 'returns': s['returns'], 'merge_cause': s['merge_cause'], 'base': s['base'], 'base_cause': s['base_cause']}
    tasks_out = {}
    for k in graph['order']:
        if info[k]['kind'] != 'open':
            continue
        own = info[k]['parts']
        starts = [run.S[p]['start'] for p in own if run.S[p]['start'] is not None]
        readies = [run.S[p]['ready'] for p in own if run.S[p]['ready'] is not None]
        tasks_out[k] = {'owner': run.owner[k], 'started': info[k]['started'], 'state': info[k]['state'], 'rank': run.task_rank[k] + 1, 'ready': min(readies) if readies else None, 'start': min(starts) if starts else None, 'done': max((run.S[p]['merged'] for p in own))}
    developers = {}
    for v in run.dev_ids:
        dev = run.devs[v]
        path = []
        for piece in dev['pieces']:
            if piece['task'] not in path:
                path.append(piece['task'])
        developers[v] = {'path': path, 'pieces': dev['pieces'], 'busy': sum((p['minutes'] for p in dev['pieces']))}
    reviewers = {}
    if run.reviewers is not None:
        for r in run.rev_ids:
            rev = run.reviewers[r]
            reviewers[r] = {'reviews': rev['reviews'], 'busy': sum((x['minutes'] for x in rev['reviews']))}
    result = {'end': {'minute': end}, 'parts': parts_out, 'tasks': tasks_out, 'developers': developers, 'reviewers': reviewers, 'reviews': run.reviews, 'limited_reviewers': run.reviewers is not None}
    if plain:
        _add_loads(result, run, end)
        _add_texts(result, axis)
        if new_settings(graph, params):
            _add_why(result, run, axis)
    return result

def new_settings(graph, params):
    people = list(graph['developers']) + list(graph['reviewers'] or ())
    return params.get('start_when', 'merged') != 'merged' or params.get('target_per_week') is not None or params.get('pace_history') is not None or bool(params.get('writers_review')) or (params.get('hand_out') in ('earliest', 'areas', 'longest')) or (params.get('review_own', 'when_needed') != 'when_needed') or any((p.get('velocity') is not None or (p.get('parallel') or 1) > 1 for p in people))

def _day_text(axis, t, finish):
    D = axis.minutes_per_day
    d = (t - 1) // D if finish and t > 0 else t // D
    return date_text(axis.date_of(max(0, d)), axis.base_year)

def _opened_by(run, cause):
    kind, _, rest = cause.partition(':')
    if kind == 'merge':
        rounds = run.S[rest]['rounds']
        return ('merged', run.parts[rest]['task'], rounds[-1]['reviewer'] if rounds else None)
    if kind in ('build', 'fix'):
        pid = rest.rsplit(':', 1)[0] if kind == 'fix' else rest
        return ('written', run.parts[pid]['task'], run.S[pid]['owner'])
    if kind == 'release':
        return ('release', rest, None)
    return ('start', None, None)

def _add_why(result, run, axis):
    info = run.info
    pieces = {v: run.devs[v]['pieces'] for v in run.dev_ids}
    place = {}
    for v in run.dev_ids:
        for i, x in enumerate(pieces[v]):
            place.setdefault((x['part'], x['start']), i)
    written_all = run.t0
    for k, out in result['tasks'].items():
        own = info[k]['parts']
        handovers = [run.S[p]['handover'] for p in own]
        written = max(handovers) if all((h is not None for h in handovers)) else None
        if written is not None:
            written_all = max(written_all, written)
        out['written'] = written
        out['written_text'] = None if written is None else _day_text(axis, written, True)
        out['merged'] = out['done']
        out['merged_text'] = _day_text(axis, out['done'], True)
        begun = [p for p in own if run.S[p]['start'] is not None]
        kept = _kept_from_writer(run, own, axis)
        if not begun:
            out['why'] = {'could': None, 'began': None, 'held_by': None, 'before': None}
            if kept is not None:
                out['why']['review_by_another'] = kept
            continue
        p0 = min(begun, key=lambda p: (run.S[p]['start'], run.parts[p]['number']))
        s = run.S[p0]
        could, began = (s['ready'], s['start'])
        event, task, by = _opened_by(run, s['ready_cause'])
        dev = s['owner']
        mine = pieces[dev]
        at = place[p0, began]
        before = next((mine[i]['task'] for i in range(at - 1, -1, -1) if mine[i]['task'] != k), None)
        if began == could:
            held = 'gate'
        elif began == next_available(run.devs[dev]['cal'], could):
            held = 'calendar'
        else:
            held = 'writer'
        out['why'] = {'could': {'minute': could, 'text': _day_text(axis, could, False), 'event': event, 'task': task, 'by': by}, 'began': {'minute': began, 'text': _day_text(axis, began, False)}, 'held_by': held, 'before': before}
        if kept is not None:
            out['why']['review_by_another'] = kept
    end = result['end']['minute']
    result['all_written'] = {'minute': written_all, 'text': _day_text(axis, written_all, True)}
    result['all_merged'] = {'minute': end, 'text': _day_text(axis, end, True)}

def _kept_from_writer(run, own, axis):
    for pid in own:
        for review in run.S[pid]['rounds']:
            if 'writer_free' not in review or review['start'] is None:
                continue
            writer = run.S[pid]['owner']
            free, start = (review['writer_free'], review['start'])
            text = '%s was free to review it %s, but nobody reviews a task they wrote here (review_own "never"): it waited for %s, who reviewed it %s.' % (writer, _day_text(axis, free, False), review['reviewer'], _day_text(axis, start, False))
            return {'writer': writer, 'free': {'minute': free, 'text': _day_text(axis, free, False)}, 'reviewed': {'minute': start, 'text': _day_text(axis, start, False)}, 'by': review['reviewer'], 'text': text}
    return None

def available_minutes(cal, a, b):
    if b <= a:
        return 0
    D, H = (cal.D, cal.H)
    total = 0
    for d in range(a // D, (b - 1) // D + 1):
        if d in cal.off:
            continue
        lo = max(a, d * D)
        hi = min(b, d * D + H)
        if hi > lo:
            total += hi - lo
    return total

def _percent(part, whole):
    if whole <= 0:
        return 0
    return round_half_up(Fraction(part * 100, whole))

def places_of(run, who, seat):
    if who in run.jokers:
        return run.cap[who]
    return (run.devs if seat == 'dev' else run.reviewers)[who]['slots']

def _add_loads(result, run, end):
    t0 = run.t0
    for seat, people in (('dev', result['developers']), ('rev', result['reviewers'])):
        for who, out in people.items():
            cal = (run.devs if seat == 'dev' else run.reviewers)[who]['cal']
            n = places_of(run, who, seat)
            avail = available_minutes(cal, t0, end) * n
            out['available'] = avail
            out['load'] = _percent(out['busy'], avail)
            if n > 1:
                out['places'] = n

def _add_texts(result, axis):
    result['end']['text'] = finish_text(axis, result['end']['minute'])
    for p in result['parts'].values():
        for name in ('ready', 'start', 'review_start'):
            p[name + '_text'] = None if p[name] is None else start_text(axis, p[name])
        for name in ('handover', 'review_end', 'merged'):
            p[name + '_text'] = None if p[name] is None else finish_text(axis, p[name])
        if p['review_start'] is not None and p['review_start'] == p['review_end']:
            p['review_start_text'] = p['review_end_text']
    for t in result['tasks'].values():
        t['ready_text'] = None if t['ready'] is None else start_text(axis, t['ready'])
        t['start_text'] = None if t['start'] is None else start_text(axis, t['start'])
        t['done_text'] = finish_text(axis, t['done'])
    for dev in result['developers'].values():
        for piece in dev['pieces']:
            piece['end_text'] = finish_text(axis, piece['end'])
            piece['start_text'] = piece['end_text'] if piece['start'] == piece['end'] else start_text(axis, piece['start'])
    for review in result['reviews']:
        review['end_text'] = finish_text(axis, review['end'])
        review['start_text'] = review['end_text'] if review['start'] == review['end'] else start_text(axis, review['start'])
NOTHING_TO_DO = {'with_reviewer': 'Nothing to build here: it is with the reviewer.', 'accepted': 'Nothing to build here: it is accepted and waiting for the merge.'}

def next_up(schedule, order_entries):
    text = {e['key']: e.get('team_text') or e['text'] for e in order_entries}
    rank = {e['key']: e['rank'] for e in order_entries}
    tasks = schedule['tasks']
    out = {}
    for v, dev in schedule['developers'].items():
        started = sorted((k for k, t in tasks.items() if t['owner'] == v and t['started']), key=rank.get)
        mine = started + [k for k in dev['path'] if not tasks[k]['started']]
        work = [k for k in mine if tasks[k]['start'] is not None]
        idle = [k for k in mine if tasks[k]['start'] is None]
        picked = (work + idle)[:3]
        rows = []
        for place, k in enumerate(picked, 1):
            t = tasks[k]
            row = {'key': k, 'text': text[k], 'rank': rank[k], 'place': place, 'ready': t['ready'], 'ready_text': t.get('ready_text'), 'start': t['start'], 'start_text': t.get('start_text'), 'nothing_to_do': t['start'] is None, 'note': None}
            if row['nothing_to_do']:
                row['note'] = NOTHING_TO_DO.get(t['state'], 'Nothing to build here yet.')
            else:
                row['note'] = _why_before(k, picked[place:], tasks, rank)
            rows.append(row)
        out[v] = rows
    return out

def _why_before(key, later, tasks, rank):
    for other in later:
        if rank[other] >= rank[key]:
            continue
        mine, theirs = (tasks[key], tasks[other])
        if theirs['ready'] is not None and (mine['ready'] is None or theirs['ready'] > mine['ready']):
            return "Before %s (number %d in the team's order), which is not ready before %s." % (other, rank[other], theirs['ready_text'])
        return "Before %s (number %d in the team's order), which this plan starts %s." % (other, rank[other], theirs['start_text'] or theirs['done_text'])
    return None
