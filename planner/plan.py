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
from fractions import Fraction
from .bottleneck_core import bottlenecks
from .calendar_core import finish_text, make_axis, round_half_up
from .graph_core import count_paths, reduce_for_drawing
from .schedule_core import next_up
from .score_core import explain_all
from .shapes import has_errors, load_parameters, load_tasks, natural_key, problem
from .simulate_core import simulate
from .split_core import apply_splits, decide_splits, shaping_of, split_summary
from .text_core import clock_text, date_text, days_text, plural
from .whatif_core import compare_rules, developer_curve, plain_plan, same_moment, team_sizes
VERSION = 1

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

def _clean(value):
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
    return v is None or isinstance(v, (dict, list, tuple, str, int, float, bool))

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
    return {'end': schedule['end'], 'parts': schedule['parts'], 'tasks': schedule['tasks'], 'developers': schedule['developers'], 'reviewers': schedule['reviewers'], 'limited_reviewers': schedule['limited_reviewers']}

def _team_table(tasks, params, base, forecast, extra, runs):
    curve = developer_curve(tasks, params, n_max=None if extra is None else _current(params) + extra)
    if not curve['curves']:
        return {'problems': curve['problems'], 'floor': None, 'curves': []}
    graph = base['graph']
    axis = graph['axis']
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
                p80 = simulate(plan['graph'], plan['ranked'], p, runs=runs or forecast['runs'], plain=plan['schedule'])['end']['p80']['minute']
            row['p80'] = p80
            row['p80_text'] = finish_text(axis, p80)
            row['p80_change_from_now'] = days_text(p80 - cur_p80, axis)
        out.append(c)
    return {'problems': curve['problems'], 'floor': curve['floor'], 'curves': out, 'runs': None if forecast is None or runs == 0 else runs or forecast['runs']}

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
            out.append({'id': p['id'], 'role': role, 'kind': p.get('kind') or 'person', 'hours_per_day': p['hours_per_day'], 'days_off': list(p.get('days_off') or []), 'tracks': list(p.get('tracks') or []), 'speed': p.get('speed', 1), 'in_hand': p.get('in_hand') if role == 'developer' else None})
        return out
    people = rows(graph['developers'], 'developer')
    if graph['reviewers'] is not None:
        people += rows(graph['reviewers'], 'reviewer')
    return {'developers': [d['id'] for d in graph['developers']], 'reviewers': None if graph['reviewers'] is None else [r['id'] for r in graph['reviewers']], 'people': people}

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

def line_check(decisions, params, line=None, tasks=None):
    return ([], {'name': None, 'given': False, 'checked': [], 'warnings': 0})

def make_plan(tasks_data, params_data=None, fmt='json', overrides=None, runs=None, team_runs=None, extra_developers=3, rules_runs=0, previous=None, line=None):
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
    base = plain_plan(tasks, params)
    if not base['ok']:
        return {'version': VERSION, 'ok': False, 'problems': problems + base['problems']}
    graph, c, schedule, ranked = (base['graph'], base['cpm'], base['schedule'], base['ranked'])
    axis = graph['axis']
    problems = problems + base['problems']
    order = explain_all(base['scores'], ranked)
    forecast = None
    if runs != 0:
        forecast = simulate(graph, ranked, params, runs=runs, plain=schedule)
        problems = problems + forecast['problems']
    plan = {'version': VERSION, 'ok': True, 'problems': problems, 'parameters': params, 'tasks_in': tasks, 'team': _people_count(graph), 'counts': _counts(tasks, graph), 'graph': _graph_out(graph, ranked, c, schedule, problems), 'cpm': {k: c[k] for k in ('end', 'parts', 'tasks', 'blockers', 'critical_paths', 'critical_paths_count')}, 'order': order, 'schedule': _schedule_out(schedule), 'next_up': next_up(schedule, order), 'bottlenecks': bottlenecks(graph, c, schedule, params, tasks=tasks, scores=base['scores'], simulation=forecast), 'forecast': forecast, 'splits': split_summary(decisions, params), 'line': line_checked}
    plan['team_table'] = _team_table(tasks, params, base, forecast, extra_developers, 0 if runs == 0 else team_runs)
    plan['rules'] = compare_rules(tasks, params, runs=rules_runs) if rules_runs else None
    last = max(schedule['end']['minute'], c['end']['minute'])
    plan['axis'] = _axis_out(axis, params, last)
    plan['summary'] = _summary(plan, axis)
    plan['drift'] = drift(previous, plan) if previous else None
    return _clean(plan)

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
