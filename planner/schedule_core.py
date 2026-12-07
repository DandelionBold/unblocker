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
from bisect import insort
from fractions import Fraction
from .calendar_core import advance, finish_text, make_person_calendar, next_available, piece_minutes, round_half_up, start_text
from .graph_core import may_take
from .shapes import natural_key
_BUILT, _REVIEWED, _MERGED, _READY, _BACK = range(5)
_FIX, _NEXT, _STARTED = range(3)

class _Run:

    def __init__(self, graph, ranked, params, draws):
        self.graph = graph
        self.axis = graph['axis']
        self.t0 = self.axis.t0
        self.parts = graph['parts']
        self.info = graph['tasks']
        self.after_merge = params['parts_start'] == 'after_merge'
        self.max_returns = params['max_returns']
        self.draws = draws or {}
        self.task_rank = {k: i for i, k in enumerate(ranked)}
        missing = [k for k in graph['order'] if self.info[k]['kind'] == 'open' and k not in self.task_rank]
        if missing:
            raise ValueError('these tasks have no place in the order: %s' % ', '.join(missing))
        self.rank = {pid: (self.task_rank[p['task']], p['number']) for pid, p in self.parts.items()}
        off = self.draws.get('off') or {}
        self.devs = {}
        for d in graph['developers']:
            self.devs[d['id']] = {'person': d, 'cal': make_person_calendar(self.axis, d, off.get(d['id'], ())), 'busy': None, 'owned': [], 'open_tasks': set(), 'pieces': [], 'last_free': None, 'wake': None}
        self.dev_ids = sorted(self.devs, key=natural_key)
        self.place = {v: i for i, v in enumerate(self.dev_ids)}
        self.reviewers = None
        if graph['reviewers'] is not None:
            self.reviewers = {}
            for r in graph['reviewers']:
                self.reviewers[r['id']] = {'person': r, 'cal': make_person_calendar(self.axis, r), 'busy': False, 'reviews': [], 'wake': None}
            self.rev_ids = sorted(self.reviewers, key=natural_key)
            self.rev_place = {r: i for i, r in enumerate(self.rev_ids)}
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
        for k, owner in self.owner.items():
            if owner is not None and owner in self.devs:
                self.devs[owner]['open_tasks'].add(k)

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
        if self.reviewers is None:
            review['start'], review['end'], review['cause'] = (t, t + review['minutes'], cause)
            if self.S[pid]['review_start'] is None:
                self.S[pid]['review_start'] = t
            self.push(review['end'], _REVIEWED, review, self.rank[pid])
        else:
            r = self.rank[pid]
            insort(self.queue, (t, r[0], r[1], pid, k))

    def _handed_over(self, pid, t, cause):
        self.S[pid]['handover'] = t
        if not self.after_merge:
            task = self.parts[pid]['task']
            for j, _ in self.graph['part_succs'][pid]:
                if self.parts[j]['task'] == task:
                    self._satisfy(j, t, cause, self.rank[pid])

    def _merge_at(self, pid, t, cause):
        end = t + self._merge_minutes(pid)
        self.S[pid]['merge_cause'] = cause
        self.push(end, _MERGED, pid, self.rank[pid])

    def handle(self, t, kind, payload):
        if kind == _BUILT:
            dev_id, piece = payload
            dev = self.devs[dev_id]
            dev['busy'] = None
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
                self.reviewers[review['reviewer']]['busy'] = False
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
            self.left[task] -= 1
            if self.left[task] == 0:
                owner = self.owner[task]
                if owner is not None and owner in self.devs:
                    self.devs[owner]['open_tasks'].discard(task)
                    self.devs[owner]['last_free'] = (t, 'merge:' + pid)
            for j, _ in self.graph['part_succs'][pid]:
                if self.parts[j]['task'] != task or self.after_merge:
                    self._satisfy(j, t, 'merge:' + pid, self.rank[pid])
        elif kind == _READY:
            self._available(payload, t, 'build')
        else:
            who, seat = payload
            (self.devs if seat == 'dev' else self.reviewers)[who]['wake'] = None

    def _free(self, person, t):
        return next_available(person['cal'], t) == t

    def _wake(self, who, person, t, kind):
        at = next_available(person['cal'], t)
        if person['wake'] != at:
            person['wake'] = at
            self.push(at, _BACK, (who, kind))

    def assign(self, t):
        if self.reviewers is not None and self.queue:
            self._reviews(t)
        for v in self.dev_ids:
            dev = self.devs[v]
            if dev['busy'] is None and dev['owned']:
                if self._free(dev, t):
                    _, _, pid, kind = dev['owned'].pop(0)
                    self._begin(v, pid, kind, t)
                else:
                    self._wake(v, dev, t, 'dev')
        if any(self.pool.values()):
            self._new_tasks(t)

    def _reviews(self, t):
        free = [r for r in self.rev_ids if not self.reviewers[r]['busy'] and self._free(self.reviewers[r], t)]
        if free:
            taken = []
            for entry in self.queue:
                if not free:
                    break
                queued, _, _, pid, k = entry
                track = self.info[self.parts[pid]['task']]['track']
                fit = [r for r in free if may_take(self.reviewers[r]['person'], track)]
                if not fit:
                    continue
                review = self.S[pid]['rounds'][k - 1]
                m = review['minutes']
                best = min(fit, key=lambda r: (advance(self.reviewers[r]['cal'], t, m), self.rev_place[r]))
                free.remove(best)
                taken.append(entry)
                rev = self.reviewers[best]
                rev['busy'] = True
                if t == next_available(rev['cal'], queued) or not rev['reviews']:
                    review['cause'] = review['handover_cause']
                else:
                    review['cause'] = rev['reviews'][-1]['id']
                review['reviewer'], review['start'] = (best, t)
                review['end'] = advance(rev['cal'], t, m)
                rev['reviews'].append(review)
                if self.S[pid]['review_start'] is None:
                    self.S[pid]['review_start'] = t
                self.push(review['end'], _REVIEWED, review, self.rank[pid])
            for entry in taken:
                self.queue.remove(entry)
        if self.queue:
            for r in self.rev_ids:
                rev = self.reviewers[r]
                if not rev['busy'] and (not self._free(rev, t)):
                    self._wake(r, rev, t, 'rev')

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
            if dev['busy'] is not None or dev['owned']:
                continue
            if len(dev['open_tasks']) >= dev['person']['in_hand']:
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
            best = min(fit, key=lambda v: (advance(self.devs[v]['cal'], t, piece_minutes(w, self.devs[v]['person']['speed'])), self.place[v]))
            candidates.remove(best)
            taken.append(item)
            self.owner[task] = best
            self.devs[best]['open_tasks'].add(task)
            self._begin(best, pid, kind, t)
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
        minutes = piece_minutes(w, dev['person']['speed'])
        end = advance(dev['cal'], t, minutes)
        if self._is_return_fix(pid, kind):
            piece_id = 'fix:%s:%d' % (pid, s['returns'])
            cause = s['rounds'][-1]['id']
        else:
            piece_id = ('fix:%s:0' if kind == 'fix' else 'build:%s') % pid
            cause = self._build_cause(dev, s, t)
        if s['start'] is None and (not self._is_return_fix(pid, kind)):
            s['start'] = t
        s['owner'] = v
        piece = {'id': piece_id, 'kind': kind, 'part': pid, 'task': self.parts[pid]['task'], 'developer': v, 'start': t, 'end': end, 'work': w, 'minutes': minutes, 'cause': cause}
        dev['pieces'].append(piece)
        dev['busy'] = end
        self.push(end, _BUILT, (v, piece), self.rank[pid])

    def _build_cause(self, dev, s, t):
        if t == next_available(dev['cal'], s['ready']):
            return s['ready_cause']
        last_piece = (dev['pieces'][-1]['end'], dev['pieces'][-1]['id']) if dev['pieces'] else None
        options = [x for x in (dev['last_free'], last_piece) if x is not None and x[0] <= t]
        if not options:
            return 'start'
        return max(options, key=lambda x: (x[0], x[1].startswith('merge:')))[1]

    def run(self):
        self.start()
        total = len(self.parts)
        t = self.t0
        self.assign(t)
        while self.merged_count < total:
            if not self.heap:
                raise RuntimeError('the schedule cannot go on: work is left that nobody may take')
            t = self.heap[0][0]
            while self.heap and self.heap[0][0] == t:
                _, kind, _, _, payload = heapq.heappop(self.heap)
                self.handle(t, kind, payload)
            self.assign(t)
        return t if total else self.t0

def build_schedule(graph, ranked, params, draws=None):
    run = _Run(graph, ranked, params, draws)
    end = run.run()
    if run.parts:
        end = max((s['merged'] for s in run.S.values()))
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
    return result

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

def _add_loads(result, run, end):
    t0 = run.t0
    for v, out in result['developers'].items():
        avail = available_minutes(run.devs[v]['cal'], t0, end)
        out['available'] = avail
        out['load'] = _percent(out['busy'], avail)
    for r, out in result['reviewers'].items():
        avail = available_minutes(run.reviewers[r]['cal'], t0, end)
        out['available'] = avail
        out['load'] = _percent(out['busy'], avail)

def _add_texts(result, axis):
    result['end']['text'] = finish_text(axis, result['end']['minute'])
    for p in result['parts'].values():
        for name in ('ready', 'start', 'review_start'):
            p[name + '_text'] = None if p[name] is None else start_text(axis, p[name])
        for name in ('handover', 'review_end', 'merged'):
            p[name + '_text'] = None if p[name] is None else finish_text(axis, p[name])
    for t in result['tasks'].values():
        t['ready_text'] = None if t['ready'] is None else start_text(axis, t['ready'])
        t['start_text'] = None if t['start'] is None else start_text(axis, t['start'])
        t['done_text'] = finish_text(axis, t['done'])
    for dev in result['developers'].values():
        for piece in dev['pieces']:
            piece['start_text'] = start_text(axis, piece['start'])
            piece['end_text'] = finish_text(axis, piece['end'])
    for review in result['reviews']:
        review['start_text'] = start_text(axis, review['start'])
        review['end_text'] = finish_text(axis, review['end'])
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
