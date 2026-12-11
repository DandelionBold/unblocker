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
from .calendar_core import finish_text, make_axis, mins, release_minute
from .cpm_core import cpm
from .graph_core import build_graph, may_take
from .schedule_core import build_schedule
from .score_core import rank, score_terms
from .shapes import has_errors, load_parameters, load_tasks, natural_key, parse_date, parse_start, problem
from .simulate_core import simulate
from .text_core import date_text, days_text, plural
RULES = (('default', None, "the project's order"), ('critical_first', ['started', 'float', 'key'], 'critical first'), ('most_unlock', ['started', 'unlock_hours', 'float', 'key'], 'most work freed first'), ('shortest_first', ['started', 'size', 'key'], 'shortest first'), ('longest_first', ['started', '-size', 'key'], 'longest first'), ('longest_waiting', ['started', 'age', 'key'], 'longest waiting first'), ('due_first', ['started', 'due_slack', 'key'], 'nearest due date first'))
RUNS_COMPARE = 200
CHANGE_NAMES = ('developers', 'add_developer', 'add_reviewer', 'add_task', 'remove_task', 'slip_blocker', 'take_off', 'set')

def _copy(value):
    if isinstance(value, dict):
        return {k: _copy(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_copy(v) for v in value]
    return value

def _days(minutes, axis):
    text = days_text(abs(minutes), axis)
    return '%s %s' % (text, 'day' if text == '1' else 'days')

def plain_plan(tasks, params, order=None):
    graph = build_graph(tasks, params)
    if not graph['ok']:
        return {'ok': False, 'problems': graph['problems']}
    c = cpm(graph, graph['axis'])
    scores = score_terms(graph, c, params)
    ranked = rank(scores)
    if order is not None and sorted(order) == sorted(ranked):
        ranked = list(order)
    return {'ok': True, 'problems': graph['problems'], 'graph': graph, 'cpm': c, 'scores': scores, 'ranked': ranked, 'schedule': build_schedule(graph, ranked, params)}

def _team_word(value):
    if isinstance(value, dict):
        return ', '.join(('%s %s' % (t, value[t]) for t in sorted(value, key=natural_key)))
    if isinstance(value, list):
        return plural(len(value), 'named developer')
    return plural(value, 'developer')

def _named_ids(value) -> set:
    return {p['id'] for p in value if isinstance(p, dict) and p.get('id')} if isinstance(value, list) else set()

def _free_id(prefix, taken):
    i = 1
    while '%s-%d' % (prefix, i) in taken:
        i += 1
    return '%s-%d' % (prefix, i)

def _dates(first, last):
    out = []
    day = first
    while day <= last:
        out.append(day.isoformat())
        day = day.fromordinal(day.toordinal() + 1)
    return out

def apply_changes(tasks, params, changes):
    tasks = _copy(tasks)
    params = _copy(params)
    problems = []
    texts = []

    def bad(number, text):
        problems.append(problem('error', 'E_BAD_CHANGE', [], 'Change %d: %s' % (number, text)))
    for number, change in enumerate(changes, 1):
        names = [n for n in CHANGE_NAMES if isinstance(change, dict) and n in change]
        if len(names) != 1:
            bad(number, 'give exactly one of %s.' % ', '.join(CHANGE_NAMES))
            continue
        name = names[0]
        value = change[name]
        if name == 'developers':
            texts.append('%s instead of %s.' % (_team_word(value), _team_word(params['developers'])))
            params['developers'] = value
        elif name == 'add_developer':
            text = _add_developer(params, value)
            if text.startswith('!'):
                bad(number, text[1:])
            else:
                texts.append(text)
        elif name == 'add_reviewer':
            reviewers = params['reviewers']
            if reviewers is None:
                bad(number, 'reviews have no limit (reviewers is not set), so one more reviewer changes nothing.')
                continue
            if isinstance(reviewers, list):
                reviewers.append({'id': _free_id('reviewer', {r['id'] for r in reviewers} | _named_ids(params['developers']))})
            else:
                params['reviewers'] = reviewers + 1
            texts.append('One more reviewer.')
        elif name == 'add_task':
            loaded, found = load_tasks([value])
            problems.extend(found)
            if loaded:
                tasks.append(loaded[0])
                texts.append('Task %s added.' % loaded[0]['key'])
        elif name == 'remove_task':
            if not any((t['key'] == value for t in tasks)):
                bad(number, 'there is no task %s to remove.' % value)
                continue
            tasks = [t for t in tasks if t['key'] != value]
            for t in tasks:
                if value in t['depends_on']:
                    t['depends_on'] = [k for k in t['depends_on'] if k != value]
            texts.append('Task %s removed.' % value)
        elif name == 'slip_blocker':
            text = _slip(tasks, params, value, change.get('days'))
            if text.startswith('!'):
                bad(number, text[1:])
            else:
                texts.append(text)
        elif name == 'take_off':
            text, found = _take_off(tasks, params, value, change.get('from'), change.get('to'))
            problems.extend(found)
            if text.startswith('!'):
                bad(number, text[1:])
            elif text:
                texts.append(text)
        else:
            if not isinstance(value, dict) or not value:
                bad(number, 'set needs a map of parameter names to values.')
                continue
            for key in sorted(value):
                params[key] = value[key]
            texts.append('Changed %s.' % ', '.join(sorted(value)))
        params, found = load_parameters(params)
        if has_errors(found):
            problems.extend((p for p in found if p['level'] == 'error'))
            return (tasks, params, problems, texts)
    loaded, found = load_parameters(params)
    problems.extend(found)
    return (tasks, loaded, problems, texts)

def _add_developer(params, track):
    given = params['developers']
    if isinstance(given, dict):
        if not track:
            return '!developers is a map of tracks, so add_developer needs a track.'
        given[track] = given.get(track, 0) + 1
        return 'One more developer in %s.' % track
    if isinstance(given, list):
        given.append({'id': _free_id('developer', {d['id'] for d in given} | _named_ids(params['reviewers'])), 'tracks': [track] if track else []})
        return 'One more developer%s.' % (' in %s' % track if track else '')
    if track:
        return '!developers is one number, so add_developer takes no track.'
    params['developers'] = given + 1
    return 'One more developer.'

def _slip(tasks, params, key, days):
    if isinstance(days, bool) or not isinstance(days, int):
        return '!slip_blocker needs a whole number of days.'
    found = [t for t in tasks if t['key'] == key]
    if not found or found[0]['state'] != 'outside':
        return '!%s is not an outside blocker.' % key
    t = found[0]
    axis = make_axis(params)
    release = axis.t0 if t['expected'] is None else release_minute(axis, t['expected'])
    old = release // axis.minutes_per_day
    new = max(0, old + days)
    t['expected'] = axis.date_of(new).isoformat()
    word = 'later' if days >= 0 else 'earlier'
    return '%s ready %s %s: %s instead of %s.' % (key, plural(abs(days), 'day'), word, date_text(axis.date_of(new), axis.base_year), date_text(axis.date_of(old), axis.base_year))

def _take_off(tasks, params, who, first, last):
    try:
        first_day = parse_date(first, 'from')
        last_day = None if last is None else parse_date(last, 'to')
    except ValueError as e:
        return ('!' + str(e), [])
    if last_day is not None and last_day < first_day:
        return ("!the 'to' date is before the 'from' date.", [])
    graph = build_graph(tasks, params)
    if not graph['ok']:
        return ('!the plan has errors, so the team cannot be worked out.', graph['problems'])
    given, given_r = (params['developers'], params['reviewers'])
    developers = [_copy(d) for d in (given if isinstance(given, list) else graph['developers'])]
    if graph['reviewers'] is None:
        reviewers = None
    else:
        reviewers = [_copy(r) for r in (given_r if isinstance(given_r, list) else graph['reviewers'])]
    if any((d['id'] == who for d in developers)):
        seat, people, field = ('developer', developers, 'developers')
    elif reviewers is not None and any((r['id'] == who for r in reviewers)):
        seat, people, field = ('reviewer', reviewers, 'reviewers')
    else:
        return ('!%s is not one of the developers or reviewers.' % who, [])
    if last_day is None:
        if first_day > parse_start(params['start'])[0]:
            return ("!%s can leave the team only from the start of the plan; give a 'to' date for time off later." % who, [])
        people = [p for p in people if p['id'] != who]
        if not people:
            return ('!%s is the only %s.' % (who, seat), [])
        params[field] = people
        if seat == 'developer':
            for t in tasks:
                if t['assignee'] == who:
                    t['assignee'] = None
        return ('%s leaves the team; the tasks they hold are handed back.' % who, [])
    person = [p for p in people if p['id'] == who][0]
    person['days_off'] = sorted(set(person['days_off']) | set(_dates(first_day, last_day)))
    params[field] = people
    year = parse_start(params['start'])[0].year
    return ('%s is off from %s to %s.' % (who, date_text(first_day, year), date_text(last_day, year)), [])

def _summary(plan, params, ranges, runs):
    axis = plan['graph']['axis']
    end = plan['schedule']['end']['minute']
    out = {'end': end, 'end_text': finish_text(axis, end)}
    if ranges:
        sim = simulate(plan['graph'], plan['ranked'], params, runs=runs, plain=plan['schedule'])
        out['range'] = sim['end']
        out['runs'] = sim['runs']
    return out

def what_if(tasks, params, changes, ranges=False, runs=None):
    before = plain_plan(tasks, params)
    out = {'problems': [], 'changes': [], 'before': None, 'after': None, 'change_minutes': None, 'change_days': None, 'change_text': ''}
    if not before['ok']:
        out['problems'] = before['problems']
        out['change_text'] = 'The plan before the change has errors.'
        return out
    out['before'] = _summary(before, params, ranges, runs)
    new_tasks, new_params, problems, texts = apply_changes(tasks, params, changes)
    out['changes'] = texts
    if has_errors(problems):
        out['problems'] = problems
        out['change_text'] = 'The change cannot be made.'
        return out
    after = plain_plan(new_tasks, new_params)
    out['problems'] = problems + after['problems']
    if not after['ok']:
        out['change_text'] = 'The plan after the change has errors.'
        return out
    out['after'] = _summary(after, new_params, ranges, runs)
    axis = before['graph']['axis']
    delta = same_moment(out['after']['end'], after['graph']['axis'], axis) - out['before']['end']
    out['change_minutes'] = delta
    out['change_days'] = days_text(delta, axis)
    out['change_text'] = 'The plan ends %s instead of %s: %s.' % (out['after']['end_text'], out['before']['end_text'], _change_words(delta, axis))
    if ranges:
        a, b = (out['after']['range']['p80'], out['before']['range']['p80'])
        out['change_text'] += ' 80%% date: %s instead of %s.' % (a['text'], b['text'])
    return out

def same_moment(t, source, target):
    if t <= 0:
        d, pos = (0, 0)
    else:
        d = (t - 1) // source.minutes_per_day
        pos = t - d * source.minutes_per_day
    day = source.date_of(d)
    clock = source.day_start + pos
    i = target.index_on_or_before(day)
    if i < 0:
        return target.t0
    D = target.minutes_per_day
    if target.date_of(i) != day:
        return (i + 1) * D
    return max(target.t0, i * D + min(max(clock - target.day_start, 0), D))

def _change_words(delta, axis):
    if delta == 0:
        return 'no change'
    return '%s %s' % (_days(delta, axis), 'later' if delta > 0 else 'sooner')

def end_bound(graph, cpm_result, n=None):
    if graph['reviewers'] is not None:
        return None
    if graph['params'].get('start_when', 'merged') != 'merged':
        return None
    axis = graph['axis']
    D = axis.minutes_per_day
    devs = graph['developers']
    for d in devs:
        if d['tracks'] or d['speed'] != 1 or d['days_off'] or (mins(d['hours_per_day']) < D):
            return None
    info = graph['tasks']
    parts = graph['parts']
    single_hand = all((d['in_hand'] == 1 for d in devs))
    releases = [axis.t0]
    for k in graph['order']:
        facts = info[k]
        if facts['kind'] != 'open':
            continue
        if facts['started'] or facts['assignee'] is not None:
            return None
        if not single_hand and len(facts['parts']) > 1:
            return None
        releases.append(parts[facts['parts'][0]]['release'])
    n = len(devs) if n is None else n
    T = cpm_result['end']['minute']
    P = sum((p['W'] + p['L'] for p in parts.values()))
    return T + (P - (T - max(releases))) // n

def _width(graph, cpm_result, track=None):
    info = graph['tasks']
    events = []
    for pid, p in graph['parts'].items():
        c = cpm_result['parts'][pid]
        if c['duration'] <= 0:
            continue
        if track is not None and info[p['task']]['track'] not in (None, track):
            continue
        events.append((c['es'], 1))
        events.append((c['ef'], -1))
    events.sort()
    best = now = 0
    for _, step in events:
        now += step
        best = max(best, now)
    return best

def _team_sizes(graph, params, track):
    info = graph['tasks']
    given = params['developers']
    owners = sorted({info[k]['owner'] for k in graph['order'] if info[k]['owner'] is not None and (track is None or info[k]['track'] == track)}, key=natural_key)
    if isinstance(given, dict):

        def team(n):
            out = dict(given)
            out[track] = n
            return out
        return (team, max(1, len(owners)), given[track])
    if isinstance(given, list):
        if track is None:
            pool, others = (list(given), [])
        else:
            pool = [d for d in given if may_take(d, track)]
            others = [d for d in given if not may_take(d, track)]
        ordered = [d for d in pool if d['id'] in owners] + [d for d in pool if d['id'] not in owners]

        def team(n):
            out = [_copy(d) for d in others] + [_copy(d) for d in ordered[:n]]
            taken = {d['id'] for d in given} | _named_ids(params['reviewers'])
            while len(out) < len(others) + n:
                new = _free_id('developer', taken)
                taken.add(new)
                out.append({'id': new, 'tracks': [track] if track else []})
            return out
        return (team, max(1, len(owners)), len(pool))
    return (lambda n: n, max(1, len(owners)), given)

def _who(before, after):
    if not (isinstance(before, list) and isinstance(after, list)):
        return {}
    was = {d['id'] for d in before}
    now = {d['id'] for d in after}
    return {'left': sorted(was - now, key=natural_key), 'new': [{'id': d['id'], 'tracks': list(d.get('tracks') or [])} for d in after if d['id'] not in was]}

def _tracks_of(graph, params):
    given = params['developers']
    if isinstance(given, dict):
        return sorted(given, key=natural_key)
    if isinstance(given, list):
        tracks = sorted({t for d in given for t in d.get('tracks') or []}, key=natural_key)
        if tracks:
            return tracks
    return [None]

def team_sizes(graph, params, track=None):
    return _team_sizes(graph, params, track)

def developer_curve(tasks, params, n_max=None):
    base = plain_plan(tasks, params)
    if not base['ok']:
        return {'problems': base['problems'], 'floor': None, 'curves': []}
    graph = base['graph']
    axis = graph['axis']
    T = base['cpm']['end']['minute']
    written = params.get('start_when', 'merged') != 'merged'
    given = params['developers']
    tracks = _tracks_of(graph, params)
    curves = []
    for track in tracks:
        team, first, current = _team_sizes(graph, params, track)
        top = n_max if n_max is not None else min(50, max(current, _width(graph, base['cpm'], track)))
        top = max(top, first)
        rows = []
        for n in range(first, top + 1):
            p = _copy(params)
            value = team(n)
            p['developers'] = value
            p, _ = load_parameters(p)
            plan = plain_plan(tasks, p)
            if not plan['ok']:
                rows.append({'n': n, 'end': None, 'end_text': None, 'problems': plan['problems'], 'who': _who(given, value)})
                continue
            end = plan['schedule']['end']['minute']
            bound = end_bound(plan['graph'], plan['cpm'])
            row = {'n': n, 'end': end, 'end_text': finish_text(axis, end), 'bound': bound, 'bound_text': None if bound is None else finish_text(axis, bound), 'who': _who(given, value), 'change_minutes': None, 'change_days': None, 'later': False}
            if rows and rows[-1]['end'] is not None:
                row['change_minutes'] = end - rows[-1]['end']
                row['change_days'] = days_text(end - rows[-1]['end'], axis)
                row['later'] = end > rows[-1]['end']
            rows.append(row)
        curves.append(_curve_summary(track, current, top, rows, None if written else T, axis))
    floor = None if written else {'minute': T, 'text': finish_text(axis, T)}
    return {'problems': base['problems'], 'floor': floor, 'curves': curves}

def _curve_summary(track, current, top, rows, T, axis):
    ok = [r for r in rows if r['end'] is not None]
    out = {'track': track, 'current': current, 'n_max': top, 'rows': rows, 'stops_helping_at': None, 'best': None, 'limit_reached': False, 'text': '', 'notes': []}
    if not ok:
        return out
    last_end = ok[-1]['end']
    stops = ok[-1]['n']
    for r in reversed(ok):
        if r['end'] != last_end:
            break
        stops = r['n']
    best = min(ok, key=lambda r: (r['end'], r['n']))
    out['stops_helping_at'] = stops
    out['best'] = best['n']
    out['limit_reached'] = T is not None and best['end'] == T
    where = '' if track is None else ' who take %s' % track
    who = 'developers' + where
    out['text'] = 'The plan ends earliest with %s%s: %s.' % (plural(best['n'], 'developer'), where, best['end_text'])
    if out['limit_reached']:
        out['text'] += ' That is the critical path limit; more developers cannot end it sooner.'
    elif best['n'] == ok[-1]['n'] and len(ok) > 1:
        out['text'] += ' One more developer still helps at %d, so a larger team may end it sooner.' % top
    elif T is None:
        out['text'] += ' More developers (up to %d) do not end it sooner.' % top
    else:
        out['text'] += ' More developers (up to %d) do not end it sooner; the critical path alone would allow %s.' % (top, finish_text(axis, T))
    for prev, r in zip(ok, ok[1:]):
        if r['end'] > prev['end']:
            out['notes'].append('With %d %s the plan ends later than with %d (%s instead of %s): people take tasks at other moments, so the same order works out worse.' % (r['n'], who, prev['n'], r['end_text'], prev['end_text']))
    return out

def compare_rules(tasks, params, runs=RUNS_COMPARE):
    graph = build_graph(tasks, params)
    if not graph['ok']:
        return {'problems': graph['problems'], 'rules': [], 'best': None, 'text': ''}
    axis = graph['axis']
    scores = score_terms(graph, cpm(graph, axis), params)
    rows = []
    for name, order, label in RULES:
        used = list(params['order']) if order is None else list(order)
        ranked = rank(scores, used)
        schedule = build_schedule(graph, ranked, params)
        end = schedule['end']['minute']
        p80 = simulate(graph, ranked, params, runs=runs, plain=schedule)['end']['p80']['minute']
        rows.append({'rule': name, 'label': label, 'order': used, 'end': end, 'end_text': finish_text(axis, end), 'p80': p80, 'p80_text': finish_text(axis, p80)})
    base, base80 = (rows[0]['end'], rows[0]['p80'])
    for row in rows:
        row['change_days'] = days_text(row['end'] - base, axis)
        row['p80_change_days'] = days_text(row['p80'] - base80, axis)
    best = min(range(len(rows)), key=lambda i: (rows[i]['p80'], rows[i]['end'], i))
    win = rows[best]
    if best == 0:
        text = "The project's order ends earliest (80%% date %s); no other rule ends sooner." % win['p80_text']
    elif win['p80'] < base80:
        text = "The rule %s ends earliest (80%% date %s), %s before the project's order." % (win['label'], win['p80_text'], _days(base80 - win['p80'], axis))
    else:
        text = "The rule %s ends earliest (80%% date %s, the same as the project's order; plain plan %s, %s before it)." % (win['label'], win['p80_text'], win['end_text'], _days(base - win['end'], axis))
    return {'problems': graph['problems'], 'rules': rows, 'best': win['rule'], 'text': text}
