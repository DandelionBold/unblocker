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
import json
from datetime import date as _date, timedelta as _delta
from fractions import Fraction
from .bottleneck_core import bottlenecks
from .calendar_core import finish_text, make_axis, round_half_up
from .graph_core import build_graph, count_paths, read_events, reduce_for_drawing
from .schedule_core import DAYS_MOST, TooLong, _day_text as day_text, build_schedule, next_up
from .score_core import explain_all
from .search_core import search_order
from .shapes import QUIET_DEFAULTS, has_errors, load_parameters, load_tasks, natural_key, problem
from .simulate_core import add_runs, average_paces, next_run, pace_held, simulate
from .split_core import apply_splits, decide_splits, shaping_of, split_summary
from .text_core import clock_text, date_text, days_text, hours_text, plural
from .whatif_core import _curve_summary, compare_rules, developer_curve, plain_plan, same_moment, team_sizes
VERSION = 1
TOO_LONG_HOW = 'Look for an estimate that is far too large or a pace that is far too small.'

def too_long_text(e, what='The plan'):
    if isinstance(e, TooLong):
        return '%s runs more than %s working days from its start, further than a plan can be drawn. %s' % (what, '{:,}'.format(DAYS_MOST), TOO_LONG_HOW)
    return '%s runs past the year 9999, so no calendar can hold it. %s' % (what, TOO_LONG_HOW)

def _refused(problems, code, text):
    return {'version': VERSION, 'ok': False, 'problems': list(problems) + [problem('error', code, [], text)]}

def _split_input(tasks_data, params_data):
    if isinstance(tasks_data, str):
        text = tasks_data.lstrip('\ufeff').strip()
        if text.startswith('{'):
            try:
                tasks_data = json.loads(text)
            except ValueError:
                pass
    if isinstance(tasks_data, dict) and 'parameters' in tasks_data:
        inner = tasks_data['parameters']
        if params_data is None:
            params_data = inner
        elif isinstance(params_data, dict) and isinstance(inner, dict):
            merged = dict(inner)
            merged.update(params_data.get('parameters', params_data))
            params_data = merged
        tasks_data = tasks_data.get('tasks', [])
    return (tasks_data, params_data)

def _raw_params(params_data):
    if params_data is None:
        return {}
    if isinstance(params_data, str):
        try:
            params_data = json.loads(params_data.lstrip('\ufeff'))
        except ValueError:
            return params_data
    if isinstance(params_data, dict) and isinstance(params_data.get('parameters'), dict):
        return dict(params_data['parameters'])
    return dict(params_data) if isinstance(params_data, dict) else params_data

def load_input(tasks_data, params_data=None, fmt='json', overrides=None):
    tasks_data, params_data = _split_input(tasks_data, params_data) if fmt == 'json' else (tasks_data, params_data)
    raw = _raw_params(params_data)
    if isinstance(raw, dict):
        for name, value in sorted((overrides or {}).items()):
            if value is not None:
                raw[name] = value
    tasks, problems = load_tasks(tasks_data, fmt)
    params, found = load_parameters(raw)
    return (tasks, params, problems + found)
_PLAIN_TYPES = frozenset((str, int, float, bool, dict, list))

def _clean(value):
    t = type(value)
    if t is str or t is int or t is bool or (value is None):
        return value
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items() if _is_data(v)}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value if _is_data(v)]
    if isinstance(value, float):
        if value != value or value in (float('inf'), float('-inf')):
            return None
        return round(value, 4)
    return value

def _is_data(v):
    return type(v) in _PLAIN_TYPES or v is None or isinstance(v, (dict, list, tuple, str, int, float, bool))

def plan_json(plan):
    return json.dumps(_clean(plan), sort_keys=True, ensure_ascii=False, separators=(',', ':'))

def _axis_out(axis, params, last_minute):
    D = axis.minutes_per_day
    days = []
    for d in range(0, max(0, last_minute) // D + 2):
        day = axis.date_of(d)
        days.append({'day': d, 'date': day.isoformat(), 'text': date_text(day, axis.base_year), 'weekday': day.weekday()})
    return {'start': axis.to_dict()['start'], 't0': axis.t0, 'minutes_per_day': D, 'day_start': clock_text(axis.day_start), 'day_end': clock_text(axis.day_start + D), 'hours_per_day': params['hours_per_day'], 'working_days': list(params['working_days']), 'time_zone_label': params['time_zone_label'], 'base_year': axis.base_year, 'days': days}

def _dropped_links(problems):
    out = {}
    for p in problems:
        if p['code'] != 'W_STARTED_BEFORE_BLOCKER' or len(p['keys']) != 2:
            continue
        dependent, blocker = p['keys']
        out.setdefault(blocker, []).append('%s waits for it but is already started, so the plan does not wait: this float does not say %s can slip.' % (dependent, blocker))
        out.setdefault(dependent, []).append('The plan does not wait for %s, which is not done yet.' % blocker)
    return {k: ' '.join(v) for k, v in out.items()}

def _graph_out(graph, ranked, cpm_result, schedule, problems=()):
    info = graph['tasks']
    rank = {k: i for i, k in enumerate(ranked)}
    by_level = {}
    for k in graph['order']:
        by_level.setdefault(info[k]['level'], []).append(k)
    place = {}
    for level, keys in by_level.items():
        keys.sort(key=lambda k: (info[k]['kind'] == 'outside', rank.get(k, len(rank)), natural_key(k)))
        for i, k in enumerate(keys):
            place[k] = i
    paths = count_paths(graph)
    notes = _dropped_links(problems)
    out = {}
    for k in graph['order']:
        f = info[k]
        row = {'key': k, 'title': f['title'], 'kind': f['kind'], 'state': f['state'], 'level': f['level'], 'order_in_level': place[k], 'preds': list(f['preds']), 'succs': list(f['succs']), 'parts': list(f['parts']), 'track': f['track'], 'assignee': f['assignee'], 'owner': f['owner'], 'importance': f['importance'], 'due': f['due'], 'estimate_hours': f['estimate_hours'], 'estimate_filled': f['estimate_filled'], 'suggested': list(f['suggested']), 'paths_through': paths['through'].get(k, 0)}
        if f['kind'] == 'outside':
            b = cpm_result['blockers'].get(k, {})
            row.update({'expected': f['expected'], 'release': f['release'], 'release_text': b.get('release_text')})
        else:
            c = cpm_result['tasks'][k]
            s = schedule['tasks'][k]
            row.update({'critical': c['critical'], 'near_critical': c['near_critical'], 'total_float': c['total_float'], 'free_float': c['free_float'], 'rank': rank.get(k, 0) + 1, 'scheduled_owner': s['owner'], 'start': s['start'], 'done': s['done'], 'start_text': s['start_text'], 'done_text': s['done_text'], 'float_note': notes.get(k)})
        out[k] = row
    return {'tasks': out, 'drawing_links': reduce_for_drawing(graph), 'paths_total': paths['total'], 'levels': 1 + max((f['level'] for f in info.values()), default=-1)}

def _schedule_out(schedule):
    out = {'end': schedule['end'], 'parts': schedule['parts'], 'tasks': schedule['tasks'], 'developers': schedule['developers'], 'reviewers': schedule['reviewers'], 'limited_reviewers': schedule['limited_reviewers']}
    for name in ('all_written', 'all_merged'):
        if name in schedule:
            out[name] = schedule[name]
    return out

def _printed(params, velocity=False):
    return {k: v for k, v in params.items() if k not in QUIET_DEFAULTS or v != QUIET_DEFAULTS[k] or (velocity and k == 'pace_spread')}

def _searched_rows(tasks, params, graph, curve, order):
    axis = graph['axis']
    T = None if curve['floor'] is None else curve['floor']['minute']
    for i, c in enumerate(curve['curves']):
        team, _, _ = team_sizes(graph, params, c['track'])
        before = None
        for row in c['rows']:
            if row['end'] is None:
                before = None
                continue
            p = dict(params)
            p['developers'] = team(row['n'])
            p, _ = load_parameters(p)
            g = build_graph(tasks, p)
            end = build_schedule(g, order, p)['end']['minute']
            row.update({'end': end, 'end_text': finish_text(axis, end), 'change_minutes': None, 'change_days': None, 'later': False})
            if before is not None:
                row['change_minutes'] = end - before
                row['change_days'] = days_text(end - before, axis)
                row['later'] = end > before
            before = end
        curve['curves'][i] = _curve_summary(c['track'], c['current'], c['n_max'], c['rows'], T, axis)

def _team_table(tasks, params, base, forecast, extra, runs, order=None):
    curve = developer_curve(tasks, params, n_max=None if extra is None else _current(params) + extra)
    if not curve['curves']:
        return {'problems': curve['problems'], 'floor': None, 'curves': []}
    graph = base['graph']
    axis = graph['axis']
    if order is not None:
        _searched_rows(tasks, params, graph, curve, order)
    out = []
    for c in curve['curves']:
        team, _, current = team_sizes(graph, params, c['track'])
        cur_p80 = None if forecast is None else forecast['end']['p80']['minute']
        cur_end = base['schedule']['end']['minute']
        for row in c['rows']:
            row['current'] = row['n'] == current
            if row['end'] is None:
                continue
            row['change_from_now'] = days_text(row['end'] - cur_end, axis)
            if runs == 0 or forecast is None:
                continue
            if row['n'] == current:
                p80 = cur_p80
            else:
                p = dict(params)
                p['developers'] = team(row['n'])
                p, _ = load_parameters(p)
                plan = plain_plan(tasks, p)
                ranked, plain = (plan['ranked'], plan['schedule'])
                if order is not None:
                    ranked, plain = (order, build_schedule(plan['graph'], order, p))
                p80 = simulate(plan['graph'], ranked, p, runs=runs or forecast['runs'], plain=plain)['end']['p80']['minute']
            row['p80'] = p80
            row['p80_text'] = finish_text(axis, p80)
            row['p80_change_from_now'] = days_text(p80 - cur_p80, axis)
        out.append(c)
    return {'problems': curve['problems'], 'floor': curve['floor'], 'curves': out, 'runs': None if forecast is None or runs == 0 else runs or forecast['runs']}

def _velocity_team(graph):
    return any((p.get('velocity') is not None for p in list(graph['developers']) + list(graph['reviewers'] or ())))

def _current(params):
    given = params['developers']
    if isinstance(given, dict):
        return max(given.values())
    if isinstance(given, list):
        return len(given)
    return given

def _people_count(graph):

    def rows(people, role):
        out = []
        for p in people:
            row = {'id': p['id'], 'role': role, 'kind': p.get('kind') or 'person', 'hours_per_day': p['hours_per_day'], 'days_off': list(p.get('days_off') or []), 'tracks': list(p.get('tracks') or []), 'speed': p.get('speed', 1), 'in_hand': p.get('in_hand') if role == 'developer' else None}
            if p.get('velocity') is not None:
                row['velocity'] = p['velocity']
                row['speed'] = float(p['speed']) if role == 'developer' else 1
                if p.get('review_minutes') is not None:
                    row['review_minutes'] = p['review_minutes']
            if (p.get('parallel') or 1) > 1:
                row['parallel'] = p['parallel']
            out.append(row)
        return out
    people = rows(graph['developers'], 'developer')
    if graph['reviewers'] is not None:
        by_id = {row['id']: row for row in people}
        for p, row in zip(graph['reviewers'], rows(graph['reviewers'], 'reviewer')):
            mine = by_id.get(p['id'])
            if mine is None:
                people.append(row)
                continue
            mine['role'] = 'joker'
            mine['review_velocity'] = p.get('velocity')
            mine['review_minutes'] = p.get('review_minutes')
            mine['first'] = p.get('first') or 'review'
            if row.get('parallel') is not None:
                mine['review_parallel'] = row['parallel']
            if p.get('from_setting'):
                mine['reviews_when_free'] = True
                if p.get('beside'):
                    mine['reviews_while_writing'] = True
    for row in people:
        pace = (graph.get('paces') or {}).get(row['id'])
        if pace:
            row['pace'] = pace
        said = _at_once(row)
        if said is not None:
            row['at_once_forced'] = True
            row['at_once_text'] = said
    out = {'developers': [d['id'] for d in graph['developers']], 'reviewers': None if graph['reviewers'] is None else [r['id'] for r in graph['reviewers']], 'people': people}
    if 'areas' in graph:
        out['areas'] = graph['areas']
    return out

def _at_once(row):
    write = row.get('parallel') if row['role'] in ('developer', 'joker') else None
    review = row.get('review_parallel') if row['role'] == 'joker' else row.get('parallel') if row['role'] == 'reviewer' else None
    said = []
    for n, kind, unit in ((write, 'writes', 'writing'), (review, 'reviews', 'reviewing')):
        if n is None or n <= 1:
            continue
        measured = ((row.get('pace') or {}).get(kind) or {}).get('measured') is not None
        said.append('%d %s sessions at once against 1 %s, so the plan expects %d times that output' % (n, unit, 'in the week their pace was measured' if measured else 'for the pace given', n))
    if not said:
        return None
    return '%s: %s. A what-if the team chose, like a forced pace.' % (row['id'], '; '.join(said))

def _counts(tasks, graph):
    states = {}
    for t in tasks:
        states[t['state']] = states.get(t['state'], 0) + 1
    open_tasks = [k for k in graph['order'] if graph['tasks'][k]['kind'] == 'open']
    hours = sum((p['W'] for p in graph['parts'].values()))
    return {'input': len(tasks), 'by_state': states, 'open': len(open_tasks), 'outside': sum((1 for k in graph['order'] if graph['tasks'][k]['kind'] == 'outside')), 'work_minutes': hours, 'parts': len(graph['parts'])}

def _percentiles_of(plan):
    return sorted(set(plan['parameters']['percentiles']) | {80})

def _summary(plan, axis):
    if not plan['counts']['open']:
        return ['There is no open task to plan.']
    if 'all_merged' in plan['schedule']:
        return _summary_named(plan, axis)
    sched = plan['schedule']['end']
    T = plan['cpm']['end']
    lines = ['With %s the plan ends %s.' % (plural(len(plan['team']['developers']), 'developer'), sched['text'])]
    fc = plan.get('forecast')
    if fc:
        said = ['by %s in %d%% of the runs' % (fc['end']['p%d' % p]['text'], p) for p in _percentiles_of(plan)]
        lines.append('Allowing for what could happen: done %s.' % ', '.join(said))
        reached = round_half_up(Fraction(str(fc['end']['on_or_before_plain'])) * fc['runs'])
        lines.append("%s of the %s runs end by %s, the plain plan's own date." % (reached, format(fc['runs'], ','), sched['text']))
    lines.append('No team size can end it before %s: that is the critical path.' % T['text'])
    return lines

def _summary_named(plan, axis):
    sched = plan['schedule']
    team = plan['team']
    D = axis.minutes_per_day
    who = plural(len(team['developers']), 'writer')
    if team['reviewers'] is not None:
        free = sum((1 for p in team['people'] if p.get('reviews_when_free')))
        if len(team['reviewers']) > free or not free:
            who += ' and %s' % plural(len(team['reviewers']) - free, 'reviewer')
        if free:
            if free == len(team['developers']):
                said = 'the writer also reviews' if free == 1 else 'the writers also review'
            else:
                said = '%s of the writers also %s' % (_num(free), 'reviews' if free == 1 else 'review')
            together = any((p.get('reviews_while_writing') for p in team['people']))
            who += ' (%s %s)' % (said, 'while they write' if together else 'when they have nothing to write')
    written, merged = (sched['all_written'], sched['all_merged'])
    lines = ['With %s, all code is written %s and all is merged %s.' % (who, written['text'], merged['text'])]
    fc = plan.get('forecast')
    if fc and fc.get('all_merged'):
        said = ['by %s in %d%% of the runs' % (fc['all_merged']['p%d' % p]['text'], p) for p in _percentiles_of(plan)]
        lines.append('Allowing for what could happen: all merged %s.' % ', '.join(said))
    whys = [t.get('why') or {} for t in sched['tasks'].values()]
    began = [w for w in whys if w.get('held_by') is not None]
    held = sum((1 for w in began if w['held_by'] == 'writer'))
    if began and 2 * held >= len(began):
        lines.append("The writers' pace sets the day all code is written: %s of the %s tasks still to start could start earlier than they do and wait for a free writer." % (format(held, ','), format(len(began), ',')))
    else:
        lines.append('The order of the work sets the day all code is written: most tasks start the moment the code before them is written.')
    gap = merged['minute'] - written['minute']
    if gap >= D:
        rate = ''
        paces = [p.get('review_velocity') if p['role'] == 'joker' else p.get('velocity') for p in team['people'] if p['role'] in ('reviewer', 'joker') and (not p.get('reviews_when_free'))]
        if paces and all((v is not None for v in paces)):
            total = sum((Fraction(str(v)) for v in paces))
            rate = ' (the reviewers pass %s reviews a working day together' % _num(total)
            if any((p.get('reviews_while_writing') for p in team['people'])):
                rate += ', more from the writers, who review while they write'
            elif any((p.get('reviews_when_free') for p in team['people'])):
                rate += ', more when the writers have nothing to write'
            rate += ')'
        lines.append('The review rate sets the day all is merged: reviews go on %s after the last code is written%s.' % (plural(gap // D, 'working day'), rate))
    else:
        lines.append('The writing sets the day all is merged: the last merge follows the last code within a working day.')
    target = target_line(plan, axis)
    if target is not None:
        lines.append(target['text'])
    return lines

def target_line(plan, axis):
    params = plan['parameters']
    each = params.get('target_per_week')
    review_each = params.get('review_target_per_week')
    if each is None and review_each is None:
        return None
    days = len(params['working_days'])
    merged = plan['schedule'].get('all_merged')
    spent = None if merged is None else Fraction(merged['minute'] - axis.t0, axis.minutes_per_day)
    per_day = None if not spent or spent <= 0 else Fraction(plan['counts']['open']) / spent
    out = {'each': None, 'writers': None, 'team_week': None, 'reviews_a_day': None, 'merged_week': None}
    texts = []
    if each is not None:
        writers = len({t['owner'] for t in plan['schedule']['tasks'].values() if t.get('owner') is not None})
        team_week = Fraction(str(each)) * writers
        a_day = team_week / days
        rate = None if per_day is None else per_day * days
        text = 'The target is %s a week each: %s a week for %s, %s reviews a working day.' % (_num(Fraction(str(each))), _num(team_week), plural(writers, 'writer'), _num(a_day))
        if rate is not None:
            text += ' The plan merges about %s a week.' % _num(Fraction(round_half_up(rate)))
        texts.append(text)
        out.update({'each': each, 'writers': writers, 'team_week': _num(team_week), 'reviews_a_day': _num(a_day), 'merged_week': None if rate is None else round_half_up(rate)})
    if review_each is not None:
        team = plan['team']
        rows = [p for p in team['people'] if p['role'] in ('reviewer', 'joker') and (not p.get('reviews_when_free'))]
        reviewers = len(rows)
        r_week = Fraction(str(review_each)) * reviewers
        r_day = r_week / days
        paces = [((p.get('pace') or {}).get('reviews') or {}).get('used', p.get('review_velocity') if p['role'] == 'joker' else p.get('velocity')) for p in rows]
        if paces and all((v is not None for v in paces)):
            passing = sum((Fraction(str(v)) for v in paces))
        else:
            passing = per_day
        text = "The reviewers' target is %s a week each: %s a week for %s, %s a working day." % (_num(Fraction(str(review_each))), _num(r_week), plural(reviewers, 'reviewer'), _num(r_day))
        if passing is not None:
            text += ' They pass %s a working day.' % _num(Fraction(round_half_up(passing * 10), 10))
        texts.append(text)
        out.update({'review_each': review_each, 'reviewers': reviewers, 'review_team_week': _num(r_week), 'review_a_day': _num(r_day), 'review_pass_a_day': None if passing is None else _num(Fraction(round_half_up(passing * 10), 10))})
    out['text'] = ' '.join(texts)
    return out

def _num(x):
    x = Fraction(x)
    if x.denominator == 1:
        return str(x.numerator)
    return ('%.2f' % float(x)).rstrip('0').rstrip('.')

def line_check(decisions, params, line=None, tasks=None):
    return ([], {'name': None, 'given': False, 'checked': [], 'warnings': 0})

def make_plan(tasks_data, params_data=None, fmt='json', overrides=None, runs=None, team_runs=None, extra_developers=3, rules_runs=0, previous=None, line=None, what_moved=False, add_to=None, search_found=None):
    try:
        return _make_plan(tasks_data, params_data, fmt=fmt, overrides=overrides, runs=runs, team_runs=team_runs, extra_developers=extra_developers, rules_runs=rules_runs, previous=previous, line=line, what_moved=what_moved, add_to=add_to, search_found=search_found)
    except OverflowError as e:
        return _refused([], 'E_TOO_LONG', too_long_text(e, 'A plan worked out beside this one'))

def _make_plan(tasks_data, params_data=None, fmt='json', overrides=None, runs=None, team_runs=None, extra_developers=3, rules_runs=0, previous=None, line=None, what_moved=False, add_to=None, search_found=None):
    tasks, params, problems = load_input(tasks_data, params_data, fmt, overrides)
    if has_errors(problems):
        return {'version': VERSION, 'ok': False, 'problems': problems}
    decisions, said = decide_splits(tasks, params)
    problems = problems + said
    if has_errors(problems):
        return {'version': VERSION, 'ok': False, 'problems': problems}
    tasks, said = apply_splits(tasks, decisions)
    problems = problems + said
    said, line_checked = line_check(decisions, params, line, tasks)
    problems = problems + said
    try:
        base = plain_plan(tasks, params)
    except OverflowError as e:
        return _refused(problems, 'E_TOO_LONG', too_long_text(e))
    except RuntimeError as e:
        if not str(e).startswith('the plan cannot place task'):
            raise
        return _refused(problems, 'E_CANNOT_PLACE', 'With this team %s.' % e)
    if not base['ok']:
        return {'version': VERSION, 'ok': False, 'problems': problems + base['problems']}
    graph, c = (base['graph'], base['cpm'])
    searched = None
    if params.get('order_search') == 'search':
        rules_ranked = base['ranked']
        base['ranked'], base['schedule'], searched = search_order(graph, rules_ranked, params, base['schedule'], search_found)
    schedule, ranked = (base['schedule'], base['ranked'])
    axis = graph['axis']
    problems = problems + base['problems']
    order = explain_all(base['scores'], ranked)
    if searched is not None and searched['moved']:
        _searched_words(order, rules_ranked)
    forecast = None
    if runs != 0:
        first = next_run(add_to, schedule['end']['minute'], params['seed'])
        try:
            forecast = simulate(graph, ranked, params, runs=runs, plain=schedule, what_moved=what_moved, first_run=first)
        except OverflowError as e:
            return _refused(problems, 'E_TOO_LONG', too_long_text(e, 'A run of the forecast'))
        if first:
            forecast = add_runs(axis, add_to, forecast)
        problems = problems + forecast['problems']
    plan = {'version': VERSION, 'ok': True, 'problems': problems, 'parameters': _printed(params, _velocity_team(graph)), 'tasks_in': tasks, 'team': _people_count(graph), 'counts': _counts(tasks, graph), 'graph': _graph_out(graph, ranked, c, schedule, problems), 'cpm': {k: c[k] for k in ('end', 'parts', 'tasks', 'blockers', 'critical_paths', 'critical_paths_count')}, 'order': order, 'schedule': _schedule_out(schedule), 'next_up': next_up(schedule, order), 'bottlenecks': bottlenecks(graph, c, schedule, params, tasks=tasks, scores=base['scores'], simulation=forecast), 'forecast': forecast, 'splits': split_summary(decisions, params), 'line': line_checked}
    plan['team_table'] = None if _velocity_team(graph) else _team_table(tasks, params, base, forecast, extra_developers, 0 if runs == 0 else team_runs, order=ranked if searched is not None and searched['moved'] else None)
    plan['rules'] = compare_rules(tasks, params, runs=rules_runs) if rules_runs else None
    _busy_said(plan, schedule)
    last = max(schedule['end']['minute'], c['end']['minute'])
    plan['axis'] = _axis_out(axis, params, last)
    plan['summary'] = _summary(plan, axis)
    if searched is not None:
        plan['order_search'] = searched
        plan['summary'].append(searched['text'])
    if (params.get('target_per_week') is not None or params.get('review_target_per_week') is not None) and 'all_merged' in plan['schedule']:
        plan['target'] = target_line(plan, axis)
    plan['drift'] = drift(previous, plan) if previous else None
    history = params.get('pace_history')
    if history and 'events' in history:
        plan['team']['returns'] = returns_of(history)
    arrivals = arrivals_of(tasks, graph, params)
    if arrivals is not None:
        plan['arrivals'] = arrivals
    if history and any((row.get('low') is not None for pace in (graph.get('paces') or {}).values() for row in pace.values())):
        plan['range'] = range_of(graph, params, ranked, schedule)
    if arrivals is not None and 'all_merged' in plan['schedule']:
        growth = growth_of(plan, schedule, axis)
        if growth is not None:
            plan['growth'] = growth
            if growth['text']:
                plan['summary'].append(growth['text'])
    return _clean(plan)

def _searched_words(order, rules):
    was = {k: i + 1 for i, k in enumerate(rules)}
    for row in order:
        said = " in the searched order (the order rules put it number %d), with the rules' reasons: " % was[row['key']]
        row['text'] = row['text'].replace(' because: ', said, 1)
        row['team_text'] = row['team_text'].replace(' because: ', said, 1)
        other = row['ahead_of']
        if other is not None and was[other] < was[row['key']]:
            row['ahead_of_next'] = 'Ahead of %s in the order the search found (the order rules put %s first).' % (other, other)

def _busy_said(plan, schedule):
    for name, work in (('developers', 'work'), ('reviewers', 'reviews')):
        for row in ((plan.get('bottlenecks') or {}).get('people') or {}).get(name) or ():
            n = (schedule[name].get(row['id']) or {}).get('places')
            if n:
                row['places'] = n
                row['text'] = '%s: busy %d%% of %d sessions at once (each working hour counted %d times), %s h of %s.' % (row['id'], row['load'], n, n, hours_text(row['busy']), work)

def returns_of(history):
    r = read_events(history)
    end = _date.fromisoformat(history['measured_on'])
    full = [w for w in r['weeks'] if _date.fromisoformat(w) + _delta(days=7) <= end]

    def row(moves, repeats):
        return {'moves': moves, 'repeats': repeats, 'share': float(round_half_up(Fraction(repeats * 100, moves))) / 100 if moves else None}
    people, team = ({}, {})
    for kind in ('written', 'reviewed'):
        got = r['returns'][kind]
        for pid in sorted(got, key=natural_key):
            people.setdefault(pid, {})[kind] = row(*got[pid])
        team[kind] = row(sum((v[0] for v in got.values())), sum((v[1] for v in got.values())))
    return {'weeks': [full[0], full[-1]] if full else None, 'team': team, 'people': {p: people[p] for p in sorted(people, key=natural_key)}}
ARRIVAL_WEEKS = 8

def arrivals_of(tasks, graph, params):
    history = params.get('pace_history') or {}
    extra = history.get('created') or {}
    days = {t['key']: t.get('created') or extra.get(t['key']) for t in tasks}
    days = {k: d for k, d in days.items() if d}
    if not days:
        return None
    through = history.get('measured_on') or graph['axis'].day0.isoformat()
    end = _date.fromisoformat(through)
    last = end - _delta(days=(end.weekday() + 1) % 7)
    open_keys = {k for k in graph['order'] if graph['tasks'][k]['kind'] == 'open'}
    weeks = []
    for i in range(ARRIVAL_WEEKS, 0, -1):
        w = last - _delta(days=7 * i)
        lo, hi = (w.isoformat(), (w + _delta(days=7)).isoformat())
        inside = [k for k, d in days.items() if lo <= d < hi]
        weeks.append({'week': lo, 'created': len(inside), 'open': sum((1 for k in inside if k in open_keys))})
    return {'through': through, 'weeks': weeks, 'dated': len(days), 'open_dated': sum((1 for k in days if k in open_keys))}

def range_of(graph, params, ranked, schedule):

    def days(s):
        return {name: s.get(name) for name in ('all_written', 'all_merged')}
    factors, weeks = average_paces(graph, params)
    s = build_schedule(graph, ranked, params, {'pace': factors})
    axis = graph['axis']
    written = max([x['handover'] for x in s['parts'].values() if x['handover'] is not None] or [axis.t0])
    merged = s['end']['minute']
    average = {'all_written': {'minute': written, 'text': day_text(axis, written, True)}, 'all_merged': {'minute': merged, 'text': day_text(axis, merged, True)}}
    return {'plan': days(schedule), 'average': average, 'weeks': weeks, 'held': pace_held(graph, params)}
GROWTH_WEEKS = 4

def growth_of(plan, schedule, axis):
    arrivals = plan.get('arrivals')
    if not arrivals or not arrivals['weeks']:
        return None
    last = arrivals['weeks'][-GROWTH_WEEKS:]
    created = Fraction(sum((w['created'] for w in last)), len(last))
    week = len(plan['parameters']['working_days']) * axis.minutes_per_day
    t0 = axis.t0
    ends = {}
    for pid, x in schedule['parts'].items():
        k = x['task']
        h = x['handover']
        ends.setdefault(k, []).append(h)
    done = sorted((max(hs) for hs in ends.values() if all((h is not None for h in hs)) and max(hs) > t0))
    span = min(GROWTH_WEEKS * week, done[-1] - t0 if done else 0)
    if span <= 0:
        return None
    written = Fraction(sum((1 for d in done if d <= t0 + span)) * week, span)

    def tenth(x):
        r = Fraction(round_half_up(x * 10), 10)
        return int(r) if r.denominator == 1 else float(r)
    out = {'weeks': [w['week'] for w in last], 'created_a_week': tenth(created), 'written_a_week': tenth(written), 'net_a_week': tenth(created - written), 'plan_weeks': tenth(Fraction(span, week))}
    out['text'] = None
    if created > written:
        out['text'] = 'The list grew by %s a week over the last %s: no end day means anything unless that stops.' % (_num(Fraction(str(out['net_a_week']))), plural(len(last), 'week'))
    return out
CHANGES = [('reviewer_more', 'One more reviewer', "Plan again with one more reviewer, at the reviewers' mean pace."), ('writers_review', 'Writers also review', "Every writer also reviews when they have nothing to write, at the reviewers' mean pace."), ('writers_review_off', 'Only the reviewers review', 'The writers no longer review when they have nothing to write: only the reviewers review.'), ('frees_most', 'Review first what frees the most', 'The reviewers take first the review whose merge lets the most work go on.'), ('after_merge', 'Start only after the merge', 'A task starts only when everything before it is merged, not when it is written.')]

def _person_in(p):
    out = {k: v for k, v in p.items() if v is not None and k not in ('review_minutes',)}
    if out.get('velocity') is not None:
        out.pop('speed', None)
    return out

def _params_in(plan):
    raw = dict(plan['parameters'])
    for name in ('developers', 'reviewers'):
        if isinstance(raw.get(name), list):
            raw[name] = [_person_in(p) for p in raw[name]]
    return raw

def _mean_review_pace(reviewers, plan=None):
    used = {}
    for row in ((plan or {}).get('team') or {}).get('people') or ():
        r = ((row.get('pace') or {}).get('reviews') or {}).get('used')
        if r is not None:
            used[row['id']] = r
    paces = [Fraction(str(r['velocity'] if r.get('velocity') is not None else used[r['id']])) for r in reviewers if r.get('velocity') is not None or r['id'] in used]
    if not paces:
        return None
    m = sum(paces, Fraction(0)) / len(paces)
    return int(m) if m.denominator == 1 else float(m)

def _changed(plan, name):
    raw = _params_in(plan)
    devs, revs = (raw.get('developers'), raw.get('reviewers'))
    if isinstance(revs, int) and (not isinstance(revs, bool)):
        revs = [{'id': r} for r in (plan.get('team') or {}).get('reviewers') or []]
    if name == 'reviewer_more':
        if revs is None:
            return None
        team = plan.get('team') or {}
        taken = {p['id'] for p in revs} | set(team.get('developers') or []) | set(team.get('reviewers') or [])
        i = 1
        while 'reviewer-%d' % i in taken:
            i += 1
        extra = {'id': 'reviewer-%d' % i}
        pace = _mean_review_pace(revs, plan)
        if pace is not None:
            extra['velocity'] = pace
        raw['reviewers'] = revs + [extra]
    elif name == 'writers_review':
        if revs is None or raw.get('writers_review'):
            return None
        team = plan.get('team') or {}
        named = {r['id'] for r in revs}
        if not [d for d in team.get('developers') or [] if d not in named]:
            return None
        raw['writers_review'] = True
    elif name == 'writers_review_off':
        if not raw.get('writers_review'):
            return None
        raw['writers_review'] = False
        raw.pop('writers_review_pace', None)
    elif name == 'frees_most':
        if revs is None or raw.get('review_order', 'first_come') == 'frees_most':
            return None
        raw['review_order'] = 'frees_most'
    elif name == 'after_merge':
        if raw.get('start_when', 'merged') != 'written':
            return None
        raw['start_when'] = 'merged'
    else:
        raise ValueError('no such change: %s' % name)
    return raw

def changes_for(plan):
    if not plan.get('ok'):
        return []
    return [c for c in CHANGES if _changed(plan, c[0]) is not None]

def try_change(plan, name):
    raw = _changed(plan, name)
    if raw is None:
        return None
    tasks = plan['tasks_in']
    params, problems = load_parameters(raw)
    if has_errors(problems):
        return {'version': VERSION, 'ok': False, 'problems': problems}
    graph = build_graph(tasks, params)
    if not graph['ok']:
        return {'version': VERSION, 'ok': False, 'problems': problems + graph['problems']}
    ranked = [e['key'] for e in sorted(plan['order'], key=lambda e: e['rank'])]
    try:
        schedule = build_schedule(graph, ranked, params)
    except OverflowError as e:
        return _refused(problems + graph['problems'], 'E_TOO_LONG', too_long_text(e, 'The plan with this change'))
    except RuntimeError as e:
        if not str(e).startswith('the plan cannot place task'):
            raise
        return _refused(problems + graph['problems'], 'E_CANNOT_PLACE', 'With this change %s.' % e)
    rows = {}
    for k, row in plan['graph']['tasks'].items():
        row = dict(row)
        s = schedule['tasks'].get(k)
        if s is not None:
            row.update({'scheduled_owner': s['owner'], 'start': s['start'], 'done': s['done'], 'start_text': s['start_text'], 'done_text': s['done_text']})
        rows[k] = row
    label = next((x[1] for x in CHANGES if x[0] == name))
    out = {'version': VERSION, 'ok': True, 'problems': problems + graph['problems'], 'parameters': _printed(params, _velocity_team(graph)), 'team': _people_count(graph), 'counts': _counts(tasks, graph), 'cpm': {'end': plan['cpm']['end']}, 'schedule': _schedule_out(schedule), 'forecast': None, 'team_table': None, 'change': {'name': name, 'label': label}}
    last = max(schedule['end']['minute'], plan['cpm']['end']['minute'])
    out['axis'] = _axis_out(graph['axis'], params, last)
    out = _clean(out)
    out['graph'] = dict(plan['graph'], tasks=rows)
    out['summary'] = _summary(out, graph['axis'])
    return out

def _axis_of(plan):
    return make_axis(plan['parameters'])

def _moved(t, old_axis, new_axis):
    return same_moment(t, old_axis, new_axis)

def drift(old_plan, new_plan):
    if not (old_plan and new_plan and old_plan.get('ok') and new_plan.get('ok')):
        return None
    old_axis, new_axis = (_axis_of(old_plan), _axis_of(new_plan))
    D = new_axis.minutes_per_day

    def change(old_minute, new_minute):
        if old_minute is None or new_minute is None:
            return None
        delta = new_minute - _moved(old_minute, old_axis, new_axis)
        return {'minutes': delta, 'days': days_text(delta, D)}

    def p80(plan):
        fc = plan.get('forecast')
        return None if not fc else fc['end']['p80']['minute']
    out = {'end': change(old_plan['schedule']['end']['minute'], new_plan['schedule']['end']['minute']), 'p80': change(p80(old_plan), p80(new_plan)), 'tasks': {}}
    old_open = {k for k, t in old_plan['graph']['tasks'].items() if t['kind'] == 'open'}
    new_open = {k for k, t in new_plan['graph']['tasks'].items() if t['kind'] == 'open'}
    new_state = {t['key']: t['state'] for t in new_plan['tasks_in']}
    out['new'] = sorted(new_open - old_open, key=natural_key)
    out['finished'] = sorted((k for k in old_open if new_state.get(k) == 'closed'), key=natural_key)
    out['gone'] = sorted((k for k in old_open if k not in new_state or new_state[k] == 'cancelled'), key=natural_key)
    old_fc = (old_plan.get('forecast') or {}).get('tasks', {})
    new_fc = (new_plan.get('forecast') or {}).get('tasks', {})
    for k in sorted(old_open & new_open, key=natural_key):
        row = {'end': change(old_plan['schedule']['tasks'][k]['done'], new_plan['schedule']['tasks'][k]['done'])}
        if k in old_fc and k in new_fc:
            row['p80'] = change(old_fc[k]['p80']['minute'], new_fc[k]['p80']['minute'])
        out['tasks'][k] = row
    old_due = {p['text'] for p in old_plan['problems'] if p['code'] == 'W_DUE_AT_RISK'}
    out['due_at_risk_new'] = sorted((p['text'] for p in new_plan['problems'] if p['code'] == 'W_DUE_AT_RISK' and p['text'] not in old_due))
    moved = sorted(((abs(r['end']['minutes']), k) for k, r in out['tasks'].items() if r['end']['minutes']), key=lambda x: (-x[0], natural_key(x[1])))
    out['moved_most'] = [k for _, k in moved[:5]]
    out['text'] = _drift_text(out, old_plan)
    return out

def _drift_text(d, old_plan):

    def words(ch):
        if ch is None:
            return 'not known'
        if ch['minutes'] == 0:
            return 'no change'
        n = ch['days'].lstrip('-')
        return '%s %s %s' % (n, 'day' if n == '1' else 'days', 'later' if ch['minutes'] > 0 else 'sooner')
    text = 'Since the plan of %s: the end %s' % (old_plan['axis']['start'], words(d['end']))
    if d['p80'] is not None:
        text += ', the 80%% date %s' % words(d['p80'])
    text += '; %s finished, %s new, %s gone.' % (plural(len(d['finished']), 'task'), len(d['new']), len(d['gone']))
    return text
