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
from fractions import Fraction
from .calendar_core import make_axis, mins, release_minute, round_half_up
from .shapes import STARTED_STATES, check_keys, has_errors, natural_key, problem, unique_links
from .text_core import hours_text
_ROUTE = ' → '

def _person(pid, params, tracks=()):
    return {'id': pid, 'kind': 'person', 'tracks': sorted(set(tracks), key=natural_key), 'hours_per_day': params['hours_per_day'], 'days_off': [], 'speed': 1, 'in_hand': params['in_hand']}

def _filled(person, params):
    if person.get('hours_per_day') is None:
        person['hours_per_day'] = params['hours_per_day']
    if person.get('in_hand') is None:
        person['in_hand'] = params['in_hand']
    if person.get('speed') is None:
        person['speed'] = 1
    person.setdefault('tracks', [])
    person.setdefault('days_off', [])
    return person

def _numbered(prefix, count, taken):
    out = []
    i = 0
    while len(out) < count:
        i += 1
        pid = '%s-%d' % (prefix, i)
        if pid not in taken:
            out.append(pid)
    return out

def resolve_team(started, params):
    problems = []
    given = params['developers']
    owners = sorted({s['owner'] for s in started}, key=natural_key)
    reviewers_given = params['reviewers']
    named_reviewers = {r['id'] for r in reviewers_given} if isinstance(reviewers_given, list) else set()
    if isinstance(given, list):
        ids = {d['id'] for d in given}
        for s in started:
            if s['owner'] not in ids:
                problems.append(problem('error', 'E_UNKNOWN_OWNER', [s['key']], '%s is started by %s, who is not in the list of developers.' % (s['key'], s['owner'])))
        developers = [_filled(dict(d), params) for d in given]
    elif isinstance(given, dict):
        people = {}
        for s in started:
            if s['track'] is None:
                problems.append(problem('error', 'E_STARTED_NO_TRACK', [s['key']], '%s is started by %s but has no track; give it a track, or give developers as one number.' % (s['key'], s['owner'])))
            elif s['track'] not in given:
                problems.append(problem('error', 'E_NO_DEVELOPER_FOR_TRACK', [s['key']], '%s is started in the track %s, which has no developers in the parameters.' % (s['key'], s['track'])))
        taken = set(owners) | named_reviewers
        for track in sorted(given, key=natural_key):
            mine = sorted({s['owner'] for s in started if s['track'] == track}, key=natural_key)
            if len(mine) > given[track]:
                problems.append(problem('error', 'E_TOO_MANY_OWNERS', mine, '%d people have started tasks in the track %s (%s) but it has %d developers.' % (len(mine), track, ', '.join(mine), given[track])))
            new = _numbered(track, given[track] - len(mine), taken)
            taken.update(new)
            for pid in mine + new:
                people.setdefault(pid, _person(pid, params))['tracks'].append(track)
        developers = list(people.values())
        for d in developers:
            d['tracks'] = sorted(set(d['tracks']), key=natural_key)
    else:
        if len(owners) > given:
            problems.append(problem('error', 'E_TOO_MANY_OWNERS', owners, '%d people have started tasks (%s) but developers is %d.' % (len(owners), ', '.join(owners), given)))
        developers = [_person(pid, params) for pid in owners + _numbered('developer', given - len(owners), set(owners) | named_reviewers)]
    developers.sort(key=lambda d: natural_key(d['id']))
    reviewers = reviewers_given
    if reviewers is None:
        pass
    elif isinstance(reviewers, list):
        reviewers = [_filled(dict(r), params) for r in reviewers]
    else:
        reviewers = [_person(pid, params) for pid in _numbered('reviewer', reviewers, {d['id'] for d in developers})]
    if reviewers is not None:
        both = sorted({d['id'] for d in developers} & {r['id'] for r in reviewers}, key=natural_key)
        if both:
            problems.append(problem('error', 'E_PERSON_TWICE', both, '%s %s named as a developer and as a reviewer. One person cannot build and review in the same minute, so the plan would be wrong: name them once, as a developer or as a reviewer.' % (', '.join(both), 'is' if len(both) == 1 else 'are')))
    return (developers, reviewers, problems)

def may_take(person, track):
    return track is None or not person['tracks'] or track in person['tracks']

def _status(t):
    if t['state'] in ('closed', 'cancelled'):
        return t['state']
    if isinstance(t['parts'], list):
        states = {p['state'] for p in t['parts']}
        if states == {'cancelled'}:
            return 'cancelled'
        if states <= {'closed', 'cancelled'}:
            return 'closed'
    return None

def _needs_estimate(t):
    return not isinstance(t['parts'], list) and (t['state'] in ('waiting', 'mine', 'returned') or t['parts'] > 1)

def _fill_value(open_tasks):
    given = []
    for t in open_tasks:
        if isinstance(t['parts'], list):
            given.append(sum((Fraction(str(p['estimate_hours'])) for p in t['parts'])))
        elif t['estimate_hours'] is not None:
            given.append(Fraction(str(t['estimate_hours'])))
    if not given:
        return None
    given.sort()
    return given[(len(given) - 1) // 2]

def _raw_parts(t, estimate):
    if isinstance(t['parts'], list):
        return [(k, p['state'], mins(p['estimate_hours']), p['done_pct']) for k, p in enumerate(t['parts'], 1)]
    n = t['parts']
    q, r = divmod(mins(estimate) if estimate is not None else 0, n)
    out = []
    for k in range(1, n + 1):
        state = t['state'] if k == 1 else 'waiting'
        out.append((k, state, q + 1 if k <= r else q, t['done_pct'] if k == 1 else 0))
    return out

def _work(state, E, done_pct, tf, params):
    full = Fraction(E) * tf
    if state == 'waiting':
        return round_half_up(full)
    if state == 'mine':
        return round_half_up(full * (100 - Fraction(str(done_pct))) / 100)
    if state == 'returned':
        return round_half_up(full * Fraction(str(params['fix_share']['typical'])))
    return 0

def build_graph(tasks, params):
    axis = make_axis(params)
    problems = []
    graph = {'problems': problems, 'ok': False, 'axis': axis, 'params': params, 'order': [], 'tasks': {}}
    tasks = sorted(tasks, key=lambda t: natural_key(t['key']))
    problems.extend(check_keys(tasks))
    if has_errors(problems):
        return graph
    nk = {t['key']: natural_key(t['key']) for t in tasks}
    gone = {t['key']: _status(t) for t in tasks if _status(t)}
    remaining = [t for t in tasks if t['key'] not in gone]
    info = graph['tasks']
    for t in remaining:
        info[t['key']] = {'key': t['key'], 'title': t['title'], 'kind': 'outside' if t['state'] == 'outside' else 'open', 'state': t['state'], 'preds': [], 'succs': [], 'parts': [], 'owner': None, 'assignee': t['assignee'], 'track': t['track'], 'importance': t['importance'], 'weight': None, 'due': t['due'], 'created': t['created'], 'estimate_hours': t['estimate_hours'], 'estimate_filled': False, 'low_hours': t['low_hours'], 'high_hours': t['high_hours'], 'return_chance': t['return_chance'], 'suggested': list(t['suggested']), 'started': False, 'release': None, 'expected': t['expected'], 'level': None, 'order_in_level': None}
    graph['order'] = [t['key'] for t in remaining]
    for t in remaining:
        key = t['key']
        deps, repeated = unique_links(t['depends_on'])
        for b in repeated:
            problems.append(problem('warning', 'W_DUP_LINK', [key, b], '%s lists %s more than once in depends_on; it is used once.' % (key, b)))
        if t['state'] == 'outside':
            if deps:
                problems.append(problem('warning', 'W_OUTSIDE_LINK', [key], '%s is an outside blocker; it is ready at its expected date, so its own depends_on is not used.' % key))
            continue
        for b in deps:
            if gone.get(b) == 'closed':
                continue
            if gone.get(b) == 'cancelled':
                problems.append(problem('warning', 'W_CANCELLED_LINK', [key, b], '%s waited for %s, which is cancelled; %s no longer waits for it.' % (key, b, key)))
            elif b not in info:
                problems.append(problem('warning', 'W_UNKNOWN_LINK', [key, b], '%s depends on %s, which is not in the task list; the link is not used.' % (key, b)))
            else:
                info[key]['preds'].append(b)
                info[b]['succs'].append(key)
    for k in info:
        info[k]['succs'].sort(key=natural_key)
    for c in find_cycles(graph):
        problems.append(problem('error', 'E_CYCLE', c['keys'], 'These tasks wait for each other in a circle: %s.' % _ROUTE.join(c['circle'])))
    for t in remaining:
        if t['state'] == 'outside':
            if t['expected'] is None:
                info[t['key']]['release'] = axis.t0
                problems.append(problem('warning', 'W_BLOCKER_NO_DATE', [t['key']], '%s is an outside blocker with no expected date; it is taken as ready now.' % t['key']))
            else:
                info[t['key']]['release'] = release_minute(axis, t['expected'])
    open_tasks = [t for t in remaining if t['state'] != 'outside']
    if not open_tasks:
        problems.append(problem('warning', 'W_NO_TASKS', [], 'There is no open task to plan: %s.' % ('the task list is empty' if not tasks else 'every task in the list is closed, cancelled or an outside blocker')))
    fill = _fill_value(open_tasks)
    estimates = {}
    for t in open_tasks:
        key = t['key']
        est = t['estimate_hours']
        if isinstance(t['parts'], list):
            est = sum((Fraction(str(p['estimate_hours'])) for p in t['parts']))
            est = int(est) if est.denominator == 1 else float(est)
        elif est is None and _needs_estimate(t):
            used = fill if fill is not None else Fraction(4)
            est = int(used) if used.denominator == 1 else float(used)
            info[key]['estimate_filled'] = True
            why = 'the middle of the other estimates' if fill is not None else 'no task has an estimate'
            problems.append(problem('warning', 'W_NO_ESTIMATE', [key], '%s has no estimate; %s h is used (%s).' % (key, hours_text(mins(est)), why)))
        estimates[key] = est
        info[key]['estimate_hours'] = est
        imp = t['importance']
        if isinstance(imp, str):
            if imp not in params['importance_names']:
                problems.append(problem('error', 'E_BAD_FIELD', [key], 'Task %s: importance "%s" is not a known name (%s).' % (key, imp, ', '.join(sorted(params['importance_names'])))))
                continue
            imp = params['importance_names'][imp]
        info[key]['importance'] = imp
        info[key]['weight'] = round_half_up(Fraction(str(imp)) * 100)
    review = mins(params['review_hours']['typical'])
    merge = mins(params['merge_wait_hours']['typical'])
    parts = {}
    for t in open_tasks:
        key = t['key']
        tf = Fraction(1) if t['low_hours'] is not None else Fraction(str(params['estimate_factor']['typical']))
        built = []
        for number, state, E, done_pct in _raw_parts(t, estimates[key]):
            if state in ('closed', 'cancelled'):
                continue
            W = _work(state, E, done_pct, tf, params)
            built.append({'id': '%s#%d' % (key, number), 'task': key, 'number': number, 'state': state, 'input_state': state, 'E': E, 'W': W, 'L': merge if state == 'accepted' else review + merge, 'review': 0 if state == 'accepted' else review, 'merge': merge, 'needs_review': state != 'accepted', 'done_pct': done_pct if state in ('mine', 'returned') else 0, 'tf': float(tf), 'own_range': t['low_hours'] is not None, 'started': state != 'waiting', 'owner': None, 'release': axis.t0, 'speed': 1, 'first': False})
        built[0]['first'] = True
        if t['assignee'] is None:
            for p in built:
                if p['state'] in ('mine', 'returned'):
                    problems.append(problem('warning', 'W_NO_OWNER', [key], '%s is marked %s but has no assignee; it is planned as waiting work (%s h left).' % (key, p['state'], hours_text(p['W']))))
                    p['state'], p['started'] = ('waiting', False)
        started = any((p['started'] for p in built))
        info[key]['started'] = started
        if started and t['assignee'] is not None:
            info[key]['owner'] = t['assignee']
            for p in built:
                p['owner'] = t['assignee']
        if isinstance(t['parts'], list):
            info[key]['state'] = built[0]['state']
        elif t['state'] in ('mine', 'returned') and (not started):
            info[key]['state'] = 'waiting'
        for p in built:
            parts[p['id']] = p
        info[key]['parts'] = [p['id'] for p in built]
    for key in graph['order']:
        if not info[key]['started']:
            continue
        for b in list(info[key]['preds']):
            problems.append(problem('warning', 'W_STARTED_BEFORE_BLOCKER', [key, b], '%s is already started but depends on %s, which is not done yet; the plan does not wait for %s.' % (key, b, b)))
            info[b]['succs'].remove(key)
        info[key]['preds'] = []
    started_owned = [{'key': k, 'owner': info[k]['owner'], 'track': info[k]['track']} for k in graph['order'] if info[k]['owner'] is not None]
    developers, reviewers, team_problems = resolve_team(started_owned, params)
    problems.extend(team_problems)
    if has_errors(problems):
        return graph
    by_id = {d['id']: d for d in developers}
    no_developer = []
    no_reviewer = []
    for t in open_tasks:
        key = t['key']
        facts = info[key]
        if facts['owner'] is None and facts['assignee'] is not None:
            person = by_id.get(facts['assignee'])
            if person is None:
                problems.append(problem('warning', 'W_ASSIGNEE_NOT_DEVELOPER', [key], '%s is assigned to %s, who is not one of the developers; any developer may take it.' % (key, facts['assignee'])))
                facts['assignee'] = None
            elif not may_take(person, facts['track']):
                problems.append(problem('warning', 'W_ASSIGNEE_WRONG_TRACK', [key], '%s is assigned to %s, who does not take the track %s; any developer of that track may take it.' % (key, facts['assignee'], facts['track'])))
                facts['assignee'] = None
        own = facts['parts']
        if facts['owner'] is None and any((parts[p]['state'] == 'waiting' for p in own)) and (not any((may_take(d, facts['track']) for d in developers))):
            no_developer.append(key)
        if reviewers is not None and any((parts[p]['needs_review'] for p in own)) and (not any((may_take(r, facts['track']) for r in reviewers))):
            no_reviewer.append(key)
        if facts['owner'] is not None and facts['owner'] in by_id:
            speed = by_id[facts['owner']]['speed']
        elif facts['assignee'] is not None and facts['assignee'] in by_id:
            speed = by_id[facts['assignee']]['speed']
        else:
            speed = max([d['speed'] for d in developers if may_take(d, facts['track'])] or [1])
        for p in own:
            parts[p]['speed'] = speed
    if no_developer:
        problems.append(problem('error', 'E_NO_DEVELOPER_FOR_TRACK', no_developer, 'No developer may take the track of these tasks: %s.' % ', '.join(('%s (%s)' % (k, info[k]['track']) for k in no_developer))))
    if no_reviewer:
        problems.append(problem('error', 'E_NO_REVIEWER_FOR_TRACK', no_reviewer, 'No reviewer may take the track of these tasks: %s.' % ', '.join(('%s (%s)' % (k, info[k]['track']) for k in no_reviewer))))
    if has_errors(problems):
        return graph
    part_succs = {pid: [] for pid in parts}
    part_preds = {pid: [] for pid in parts}

    def link(i, j, lag):
        part_succs[i].append([j, lag])
        part_preds[j].append([i, lag])
    after_merge = params['parts_start'] == 'after_merge'
    for t in open_tasks:
        key = t['key']
        own = info[key]['parts']
        first = parts[own[0]]
        for b in info[key]['preds']:
            if info[b]['kind'] == 'outside':
                first['release'] = max(first['release'], info[b]['release'])
            else:
                for i in info[b]['parts']:
                    link(i, first['id'], parts[i]['L'])
        for a, b in zip(own, own[1:]):
            if parts[b]['state'] == 'waiting':
                link(a, b, parts[a]['L'] if after_merge else 0)
    part_key = {pid: (nk[p['task']], p['number']) for pid, p in parts.items()}
    for pid in parts:
        part_succs[pid].sort(key=lambda e: part_key[e[0]])
        part_preds[pid].sort(key=lambda e: part_key[e[0]])
    graph.update({'ok': True, 'parts': parts, 'part_succs': part_succs, 'part_preds': part_preds, 'developers': developers, 'reviewers': reviewers, 'near_critical_minutes': mins(params['near_critical_hours'])})
    graph['topo'] = _kahn(graph['order'], lambda k: info[k]['preds'], lambda k: info[k]['succs'], nk.get)
    graph['part_order'] = _kahn(sorted(parts, key=part_key.get), lambda p: part_preds[p], lambda p: [j for j, _ in part_succs[p]], part_key.get)
    lv = levels(graph)
    by_level = {}
    for k in graph['order']:
        info[k]['level'] = lv[k]
        by_level.setdefault(lv[k], []).append(k)
    for keys in by_level.values():
        for i, k in enumerate(keys):
            info[k]['order_in_level'] = i
    return graph

def _kahn(nodes, preds_of, succs_of, sort_key):
    waiting = {n: len(preds_of(n)) for n in nodes}
    ready = [(sort_key(n), n) for n in nodes if waiting[n] == 0]
    heapq.heapify(ready)
    out = []
    while ready:
        _, n = heapq.heappop(ready)
        out.append(n)
        for s in succs_of(n):
            waiting[s] -= 1
            if waiting[s] == 0:
                heapq.heappush(ready, (sort_key(s), s))
    return out

def topo_order(graph):
    if 'topo' in graph:
        return graph['topo']
    info = graph['tasks']
    return _kahn(graph['order'], lambda k: info[k]['preds'], lambda k: info[k]['succs'], natural_key)

def find_cycles(graph):
    info = graph['tasks']
    succs = {k: info[k]['succs'] for k in graph['order']}
    index, low, on, stack, comps = ({}, {}, set(), [], [])
    counter = 0
    for root in graph['order']:
        if root in index:
            continue
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on.add(root)
        work = [[root, 0]]
        while work:
            frame = work[-1]
            v = frame[0]
            if frame[1] < len(succs[v]):
                w = succs[v][frame[1]]
                frame[1] += 1
                if w not in index:
                    index[w] = low[w] = counter
                    counter += 1
                    stack.append(w)
                    on.add(w)
                    work.append([w, 0])
                elif w in on:
                    low[v] = min(low[v], index[w])
                continue
            work.pop()
            if work:
                u = work[-1][0]
                low[u] = min(low[u], low[v])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                if len(comp) > 1 or v in succs[v]:
                    comps.append(comp)
    out = []
    for comp in comps:
        keys = sorted(comp, key=natural_key)
        out.append({'keys': keys, 'circle': _circle(keys[0], set(comp), succs)})
    out.sort(key=lambda c: natural_key(c['keys'][0]))
    return out

def _circle(start, inside, succs):
    parent = {start: None}
    queue = [start]
    for u in queue:
        for w in succs[u]:
            if w not in inside:
                continue
            if w == start:
                path = [u]
                while parent[path[-1]] is not None:
                    path.append(parent[path[-1]])
                return list(reversed(path)) + [start]
            if w not in parent:
                parent[w] = u
                queue.append(w)
    return [start, start]

def levels(graph):
    info = graph['tasks']
    out = {}
    for k in topo_order(graph):
        preds = info[k]['preds']
        out[k] = 1 + max((out[p] for p in preds)) if preds else 0
    return out

def _bits(graph):
    info = graph['tasks']
    index = {k: i for i, k in enumerate(graph['order'])}
    reach = {}
    for k in reversed(topo_order(graph)):
        r = 0
        for s in info[k]['succs']:
            r |= reach[s] | 1 << index[s]
        reach[k] = r
    return (index, reach)

def descendants(graph):
    _, reach = _bits(graph)
    return (list(graph['order']), reach)

def reduce_for_drawing(graph):
    info = graph['tasks']
    index, reach = _bits(graph)
    out = []
    for k in graph['order']:
        others = 0
        for s in info[k]['succs']:
            others |= reach[s]
        for s in info[k]['succs']:
            if not others >> index[s] & 1:
                out.append([k, s])
    return out

def count_paths(graph):
    info = graph['tasks']
    order = topo_order(graph)
    from_start = {}
    for k in order:
        preds = info[k]['preds']
        from_start[k] = sum((from_start[p] for p in preds)) if preds else 1
    to_end = {}
    for k in reversed(order):
        succs = info[k]['succs']
        to_end[k] = sum((to_end[s] for s in succs)) if succs else 1
    through = {k: from_start[k] * to_end[k] for k in order}
    total = sum((to_end[k] for k in order if not info[k]['preds']))
    keyed = lambda d: {k: d[k] for k in graph['order']}
    return {'from_start': keyed(from_start), 'to_end': keyed(to_end), 'through': keyed(through), 'total': total}
