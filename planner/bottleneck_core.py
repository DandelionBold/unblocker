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
from fractions import Fraction
from .calendar_core import finish_text, round_half_up, start_text
from .graph_core import count_paths
from .schedule_core import new_settings
from .score_core import score_terms
from .shapes import natural_key
from .simulate_core import trace, union_minutes
from .text_core import days_text, hours_text, plural
from .whatif_core import apply_changes, plain_plan
STAGES = (('developers', 'Waiting for a free developer'), ('reviewers', 'Waiting for a reviewer'), ('merge', 'Waiting for the merge'), ('outside', 'Waiting for outside blockers'), ('answers', 'Waiting for answers (from the simulation)'))
TOP_TASKS = 10

def _percent(part, whole):
    return round_half_up(Fraction(part * 100, whole)) if whole else 0

def _days(minutes, axis):
    return _day_words(days_text(minutes, axis))

def bottlenecks(graph, cpm_result, schedule, params, tasks=None, scores=None, simulation=None, order=None):
    if scores is None:
        scores = score_terms(graph, cpm_result, params)
    if order is None and params.get('order_search') == 'search':
        order = laid_order(schedule)
    stages = _stages(graph, schedule, simulation)
    end_now = schedule['end']['minute']
    fix = None
    if tasks is not None:
        fix = _fix(graph, params, tasks, stages[0], end_now, order)
    return {'tasks': _tasks(graph, cpm_result, scores), 'stages': stages, 'fix': fix, 'people': _people(schedule), 'blockers': _blockers(graph, cpm_result, params, tasks, end_now, order)}

def laid_order(schedule):
    rows = schedule.get('tasks') or {}
    return sorted(rows, key=lambda k: (rows[k]['rank'], natural_key(k)))

def _tasks(graph, cpm_result, scores):
    paths = count_paths(graph)
    total = paths['total']
    rows = []
    for k, record in scores['tasks'].items():
        through = paths['through'][k]
        rows.append((record, through))
    rows.sort(key=lambda r: (-r[0]['unlock_hours'], -Fraction(r[1], total or 1), natural_key(r[0]['key'])))
    out = []
    for record, through in rows[:TOP_TASKS]:
        k = record['key']
        share = _percent(through, total)
        unlock = hours_text(Fraction(record['unlock_hours'], 100))
        tf = cpm_result['tasks'][k]['total_float']
        out.append({'key': k, 'unlock_hours': round(record['unlock_hours'] / 6000, 4), 'freed': record['freed'], 'paths': through, 'path_share': share, 'float': tf, 'float_text': hours_text(tf), 'text': '%s frees %s = %s h and lies on %d%% of the paths through the map; float %s h.' % (k, plural(record['freed'], 'task'), unlock, share, hours_text(tf))})
    return out

def _stages(graph, schedule, simulation):
    axis = graph['axis']
    t0 = axis.t0
    parts = graph['parts']
    sp = schedule['parts']
    waits = {name: [] for name, _ in STAGES}
    for pid in graph['part_order']:
        x = sp[pid]
        task = parts[pid]['task']
        if x['start'] is not None and x['ready'] is not None:
            waits['developers'].append((x['start'] - x['ready'], task))
        if parts[pid]['first'] and parts[pid]['release'] > t0:
            waits['outside'].append((parts[pid]['release'] - t0, task))
        if x['merged'] is not None and x['review_end'] is not None:
            waits['merge'].append((x['merged'] - x['review_end'], task))
    for review in schedule['reviews']:
        waits['reviewers'].append((review['start'] - review['queued'], parts[review['part']]['task']))
    spans = {name: [] for name, _ in STAGES}
    for item in trace(graph, schedule):
        kind = item['kind']
        if kind == 'build' or (kind == 'fix' and item['id'].endswith(':0')):
            x = sp[item['part']]
            if item['cause'] != x['ready_cause'] and x['ready'] is not None:
                spans['developers'].append((x['ready'], item['start']))
        elif kind == 'review':
            spans['reviewers'].append((item['queued'], item['start']))
        elif kind == 'merge':
            spans['merge'].append((item['start'], item['end']))
        elif kind == 'release':
            spans['outside'].append((item['start'], item['end']))
    cost = {name: union_minutes(spans[name]) for name, _ in STAGES}
    out = []
    for name, label in STAGES:
        if name == 'answers':
            if simulation is None:
                continue
            answers = simulation['answers']
            total = round_half_up(Fraction(str(answers['mean_total'])))
            stage_cost = round_half_up(Fraction(str(answers['mean_on_chain'])))
            big = answers['largest']
            largest = None if big is None else (round_half_up(Fraction(str(big['mean_minutes']))), big['key'])
            count = None
        else:
            found = [w for w in waits[name] if w[0] > 0]
            total = sum((w for w, _ in found))
            largest = min(found, key=lambda w: (-w[0], natural_key(w[1]))) if found else None
            count = len(found)
            stage_cost = cost[name]
        row = {'stage': name, 'label': label, 'total': total, 'total_hours': hours_text(total), 'largest': None if largest is None else {'key': largest[1], 'minutes': largest[0], 'hours': hours_text(largest[0])}, 'parts_waited': count, 'cost': stage_cost, 'cost_days': days_text(stage_cost, axis)}
        row['text'] = _stage_text(row, axis)
        out.append(row)
    order = {name: i for i, (name, _) in enumerate(STAGES)}
    out.sort(key=lambda r: (-r['cost'], -r['total'], order[r['stage']]))
    return out

def _stage_text(row, axis):
    if row['total'] == 0:
        return '%s: no waiting.' % row['label']
    counted = '' if row['parts_waited'] is None else ' over %s' % plural(row['parts_waited'], 'part')
    longest = '' if row['largest'] is None else ', longest %s %s h' % (row['largest']['key'], row['largest']['hours'])
    return '%s: %s h in all%s%s; the chain that decides the end waits %s for it.' % (row['label'], row['total_hours'], counted, longest, _days(row['cost'], axis))

def _candidates(graph, params):
    out = []
    given = params['developers']
    if isinstance(given, dict):
        for track in sorted(given, key=natural_key):
            out.append(({'add_developer': track}, 'one more developer in %s' % track))
    elif isinstance(given, list) and any((d.get('tracks') for d in given)):
        for track in sorted({t for d in given for t in d.get('tracks') or []}, key=natural_key):
            out.append(({'add_developer': track}, 'one more developer in %s' % track))
        if any((not d.get('tracks') for d in given)):
            out.append(({'add_developer': None}, 'one more developer who takes any track'))
    else:
        out.append(({'add_developer': None}, 'one more developer'))
    if params['reviewers'] is not None:
        out.append(({'add_reviewer': True}, 'one more reviewer'))
    info = graph['tasks']
    D = graph['axis'].minutes_per_day
    for k in graph['order']:
        if info[k]['kind'] == 'outside' and info[k]['succs'] and (info[k]['release'] > graph['axis'].t0):
            out.append(({'slip_blocker': k, 'days': -(info[k]['release'] // D)}, '%s ready now' % k))
    return out

def _end_after(tasks, params, changes, order=None):
    new_tasks, new_params, problems, _ = apply_changes(tasks, params, changes)
    if any((p['level'] == 'error' for p in problems)):
        return None
    plan = plain_plan(new_tasks, new_params, order)
    return plan['schedule']['end']['minute'] if plan['ok'] else None

def _fix(graph, params, tasks, top, end_now, order=None):
    axis = graph['axis']
    out = {'stage': top['stage'], 'change': None, 'change_text': None, 'gain': 0, 'gain_days': '0', 'end': end_now, 'end_text': finish_text(axis, end_now), 'tried': [], 'text': ''}
    if top['cost'] <= 0:
        out['text'] = 'Nothing waits on the chain that decides the end, so no change of the team helps.'
        return out
    if new_settings(graph, params):
        out['text'] = 'No change was tried with this plan: try one on the Bottlenecks page, where each change is planned when it is pressed.'
        return out
    best = None
    for change, label in _candidates(graph, params):
        end = _end_after(tasks, params, [change], order)
        if end is None:
            continue
        gain = end_now - end
        out['tried'].append({'change': change, 'change_text': label, 'end': end, 'end_text': finish_text(axis, end), 'gain': gain, 'gain_days': days_text(gain, axis)})
        if best is None or gain > best[0]:
            best = (gain, change, label, end)
    if best is None or best[0] <= 0:
        out['text'] = 'None of these changes ends the plan sooner: %s.' % (', '.join((t['change_text'] for t in out['tried'])) or 'no change to try')
        return out
    gain, change, label, end = best
    out.update({'change': change, 'change_text': label, 'gain': gain, 'gain_days': days_text(gain, axis), 'end': end, 'end_text': finish_text(axis, end)})
    out['text'] = 'Helps most: %s. The plan then ends %s, %s sooner.' % (label, out['end_text'], _days(gain, axis))
    return out

def _people(schedule):

    def rows(people, work_word):
        out = []
        for pid, x in people.items():
            out.append({'id': pid, 'load': x['load'], 'busy': x['busy'], 'available': x['available'], 'hours': hours_text(x['busy']), 'text': '%s: busy %d%% of the time, %s h of %s.' % (pid, x['load'], hours_text(x['busy']), work_word)})
        out.sort(key=lambda r: (-r['load'], natural_key(r['id'])))
        return out
    return {'developers': rows(schedule['developers'], 'work'), 'reviewers': rows(schedule['reviewers'], 'reviews')}

def _blockers(graph, cpm_result, params, tasks, end_now, order=None):
    axis = graph['axis']
    out = []
    for k, b in cpm_result['blockers'].items():
        row = {'key': k, 'release': b['release'], 'release_text': start_text(axis, b['release']), 'blocks': b['blocks'], 'slack': b['slack'], 'slack_text': b['slack_text'], 'cost_1': None, 'cost_1_days': None, 'cost_5': None, 'cost_5_days': None, 'text': ''}
        if tasks is not None and b['blocks']:
            one = _end_after(tasks, params, [{'slip_blocker': k, 'days': 1}], order)
            five = _end_after(tasks, params, [{'slip_blocker': k, 'days': 5}], order)
            if one is not None and five is not None:
                row['cost_1'] = one - end_now
                row['cost_1_days'] = days_text(one - end_now, axis)
                per_day = Fraction(five - end_now, 5)
                row['cost_5'] = round(float(per_day), 4)
                row['cost_5_days'] = days_text(per_day, axis)
        row['text'] = _blocker_text(row)
        out.append(row)
    out.sort(key=lambda r: (-(r['cost_5'] or 0), r['slack'] if r['slack'] is not None else 0, natural_key(r['key'])))
    return out

def _blocker_text(row):
    if not row['blocks']:
        return '%s (ready %s) blocks no open task.' % (row['key'], row['release_text'])
    text = '%s (ready %s): %s h of slack' % (row['key'], row['release_text'], row['slack_text'])
    if row['cost_1'] is None:
        return text + '.'
    one = 'does not move the end' if row['cost_1'] == 0 else 'moves the end %s later' % _day_words(row['cost_1_days'])
    return text + '; one day late %s; each day of delay costs %s.' % (one, _day_words(row['cost_5_days']))

def _day_words(text):
    return '%s %s' % (text, 'day' if text == '1' else 'days')
