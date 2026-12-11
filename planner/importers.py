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
import re
from datetime import datetime, timedelta
from .shapes import HOURS_MOST, natural_key, parse_start
from .text_core import plural
TRACKER_STATUS = {'To Do': 'waiting', 'Backlog': 'waiting', 'Selected for Development': 'waiting', 'In Progress': 'mine', 'In Review': 'with_reviewer', 'Changes Requested': 'returned', 'Done': 'closed', 'Closed': 'closed', 'Cancelled': 'cancelled', "Won't Do": 'cancelled'}
FINISHED_STATUS = ('Done', 'Closed')
STARTED = ('mine', 'with_reviewer', 'returned', 'accepted')
_PART = re.compile('^(.+)\\.p(\\d+)$')
_STAMP_ZONE = re.compile('([+-]\\d{2}):?(\\d{2})$')

def local_moment(stamp):
    if not stamp:
        return None
    text = stamp.strip()
    m = _STAMP_ZONE.search(text)
    if m:
        text = text[:m.start()]
    if text.endswith('Z'):
        text = text[:-1]
    text = text.split('.')[0]
    return datetime.strptime(text, '%Y-%m-%dT%H:%M:%S')

def cut_moment(value):
    day, minute = parse_start(value, 'at')
    if minute is None:
        return datetime(day.year, day.month, day.day) + timedelta(days=1) - timedelta(seconds=1)
    return datetime(day.year, day.month, day.day) + timedelta(minutes=minute)

def start_text_of(moment):
    hour = moment.hour % 12 or 12
    return '%s %d:%02d %s' % (moment.date().isoformat(), hour, moment.minute, 'AM' if moment.hour < 12 else 'PM')

def _status_at(record, cut):
    moves = sorted(record.get('moves') or [], key=lambda m: local_moment(m['at']))
    if not moves:
        return record.get('status')
    status = moves[0]['from']
    for m in moves:
        if local_moment(m['at']) <= cut:
            status = m['to']
    return status

def _assignee_at(record, cut):
    changes = sorted(record.get('assigned') or [], key=lambda a: local_moment(a['at']))
    if not changes:
        return record.get('assignee')
    who = None
    for a in changes:
        if local_moment(a['at']) <= cut:
            who = a['to']
    return who

def finished_at(record):
    for m in sorted(record.get('moves') or [], key=lambda m: local_moment(m['at'])):
        if m['to'] in FINISHED_STATUS:
            return local_moment(m['at'])
    return None

def started_at(record):
    for m in sorted(record.get('moves') or [], key=lambda m: local_moment(m['at'])):
        if TRACKER_STATUS.get(m['to']) in STARTED or m['to'] in FINISHED_STATUS:
            return local_moment(m['at'])
    return None
_SECTION = re.compile('<h[1-6][^>]*>(?:\\s*<a[^>]*>\\s*</a>)?[^<]*Dependenc[^<]*</h[1-6]>(.*?)(?=<h[1-6]|\\Z)', re.S)
_LINKED_KEY = re.compile('data-jira-key="([A-Z][A-Z0-9]*-\\d+)"')

def text_links(html):
    m = _SECTION.search(html or '')
    if not m:
        return []
    return sorted(set(_LINKED_KEY.findall(m.group(1))), key=natural_key)

def _reaches(succs, a, b):
    seen, todo = ({a}, [a])
    while todo:
        x = todo.pop()
        if x == b:
            return True
        for y in succs.get(x, ()):
            if y not in seen:
                seen.add(y)
                todo.append(y)
    return False

def from_history(records, tracker=None, at=None, estimate='ship_hours'):
    tracker = tracker or {}
    cut = cut_moment(at) if at else None
    notes = []
    known = [r for r in records if 'summary' in r]
    if len(known) < len(records):
        notes.append('%s without a tracker entry left out.' % plural(len(records) - len(known), 'record'))
    if cut is not None:
        later = [r for r in known if local_moment(r['created']) > cut]
        known = [r for r in known if local_moment(r['created']) <= cut]
        if later:
            notes.append('%s created after the cut left out.' % plural(len(later), 'task'))
    keys = {r['key'] for r in known}
    created = {r['key']: (local_moment(r['created']), natural_key(r['key'])) for r in known}
    tasks = {}
    unknown_status = set()
    for r in sorted(known, key=lambda r: natural_key(r['key'])):
        status = _status_at(r, cut) if cut is not None else r.get('status')
        state = TRACKER_STATUS.get(status)
        if state is None:
            unknown_status.add(status)
            state = 'waiting'
        t = {'key': r['key'], 'title': r.get('summary') or '', 'state': state, 'created': local_moment(r['created']).date().isoformat()}
        hours = (r.get('v1') or {}).get(estimate)
        if isinstance(hours, (int, float)) and hours > 0:
            t['estimate_hours'] = hours
        who = _assignee_at(r, cut) if cut is not None else r.get('assignee')
        if who:
            t['assignee'] = who
        tasks[r['key']] = t
    if unknown_status:
        notes.append('Statuses not known, planned as waiting: %s.' % ', '.join(sorted((str(s) for s in unknown_status))))
    succs = {}
    deps = {k: set() for k in tasks}

    def add(blocker, task):
        deps[task].add(blocker)
        succs.setdefault(blocker, set()).add(task)
    for r in known:
        for link in r.get('links') or []:
            other = link.get('other')
            if other not in keys or other == r['key']:
                continue
            if link.get('says') == 'is blocked by':
                add(other, r['key'])
            elif link.get('says') == 'blocks':
                add(r['key'], other)
    explicit = sum((len(v) for v in deps.values()))
    forward = circles = kept = 0
    for r in sorted(known, key=lambda r: created[r['key']]):
        html = (tracker.get(r['key']) or {}).get('description_html')
        for other in text_links(html):
            if other not in keys or other == r['key'] or other in deps[r['key']]:
                continue
            if created[other] >= created[r['key']]:
                forward += 1
                continue
            if _reaches(succs, r['key'], other):
                circles += 1
                continue
            add(other, r['key'])
            kept += 1
    for k, t in tasks.items():
        if deps[k]:
            t['depends_on'] = sorted(deps[k], key=natural_key)
    notes.append("Links: %d from the tracker's links, %d from the Dependencies section of the task text; %d text links to newer tasks and %d that would close a circle were not used." % (explicit, kept, forward, circles))
    out = sorted(tasks.values(), key=lambda t: natural_key(t['key']))
    states = {}
    for t in out:
        states[t['state']] = states.get(t['state'], 0) + 1
    notes.insert(0, 'Read %s%s: %s.' % (plural(len(out), 'task'), '' if cut is None else ' as they were at %s' % start_text_of(cut), ', '.join(('%d %s' % (states[s], s) for s in sorted(states)))))
    return (out, notes)

def _nearest_rank(values, p):
    ordered = sorted(values)
    return ordered[max(1, (p * len(ordered) + 99) // 100) - 1]

def _three(values, floor):
    low, typical, high = (max(floor, round(_nearest_rank(values, p), 2)) for p in (5, 50, 95))
    typical = max(low, typical)
    return {'low': low, 'typical': typical, 'high': max(typical, high)}

def history_parameters(records, at, base=None, estimate='ship_hours', window_days=28, min_samples=5, prs=()):
    cut = cut_moment(at)
    params = dict(base or {})
    params['start'] = start_text_of(cut)
    notes = []
    known = [r for r in records if 'summary' in r]
    done = [r for r in known if finished_at(r) is not None and finished_at(r) <= cut]
    ratios = []
    for r in done:
        est = (r.get('v1') or {}).get(estimate)
        real = ((r.get('path') or {}).get('work_hours') or {}).get('mine')
        if est and real:
            ratios.append(real / est)
    if len(ratios) >= min_samples:
        params['estimate_factor'] = _three(ratios, 0.05)
        notes.append('Estimate factor from %d finished tasks: %s / %s / %s (real build hours divided by the estimate).' % (len(ratios), params['estimate_factor']['low'], params['estimate_factor']['typical'], params['estimate_factor']['high']))
    reviewed = [r for r in done if (r.get('path') or {}).get('handovers')]
    if len(reviewed) >= min_samples:
        back = [r for r in reviewed if r['path'].get('rounds')]
        params['return_chance'] = round(len(back) / len(reviewed), 2)
        notes.append('Return chance %s: %d of %d reviewed tasks came back.' % (params['return_chance'], len(back), len(reviewed)))
        if len(back) >= min_samples:
            twice = sum((1 for r in back if len(r['path']['rounds']) > 1))
            again = twice / len(back)
            base_chance = params['return_chance']
            measured = 0 if not base_chance else round(again / base_chance, 2)
            params['return_again'] = min(1, measured)
            notes.append('Came back a second time %d of %d times (%d%% of the tasks that came back once): %s times the base chance%s.' % (twice, len(back), round(again * 100), measured, ', kept at 1, the most a later round may be' if measured > 1 else ''))
        waits = []
        for r in reviewed:
            hours = r['path'].get('work_hours', {}).get('with_reviewer') or 0
            waits.append(hours / (1 + len(r['path'].get('rounds') or [])))
        params['merge_wait_hours'] = _three(waits, 0.1)
        params['review_hours'] = 0
        notes.append('Wait with the reviewer per round from %d tasks: %s / %s / %s h.' % (len(waits), params['merge_wait_hours']['low'], params['merge_wait_hours']['typical'], params['merge_wait_hours']['high']))
        shares = []
        for r in back:
            wh = r['path'].get('work_hours', {})
            if wh.get('mine') and wh.get('mine_fix'):
                shares.append(wh['mine_fix'] / wh['mine'])
        if len(shares) >= min_samples:
            params['fix_share'] = _three(shares, 0.01)
    rates = []
    for r in done:
        hours = ((r.get('path') or {}).get('work_hours') or {}).get('mine')
        changed = _merged_lines(r, cut)
        if hours and changed:
            rates.append(changed / hours)
    if len(rates) >= min_samples:
        params['lines_per_hour'] = _three(rates, 1)
        notes.append('Lines a build hour changed, from the merged pull requests of %d finished tasks: %s / %s / %s (additions and deletions divided by the real build hours).' % (len(rates), params['lines_per_hour']['low'], params['lines_per_hour']['typical'], params['lines_per_hour']['high']))
    elif rates:
        notes.append("Lines a build hour changed: not measured (%s with both a merged pull request and build hours, and %d are needed), so no size is worked out from a task's hours." % (plural(len(rates), 'finished task'), min_samples))
    carried, _ = tests_with_code([p for p in prs or () if isinstance(p, dict) and _merged_before(p, cut)])
    if carried['with_code']:
        notes.append('Tests travelling with the code: %s of the %s that changed code before the cut carried a test file in the same pull request.' % (carried['carried'] or 'none', plural(carried['with_code'], 'merged pull request')))
    team, in_hand = _team_at(known, cut, window_days)
    if team:
        params['developers'] = [{'id': p} for p in team]
        params['in_hand'] = in_hand
        notes.append('Team at the cut: %s; tasks in hand per person: %d (measured over the %d days before).' % (', '.join(team), in_hand, window_days))
    return (params, notes)

def _merged_before(pr, cut):
    at = local_moment(pr.get('merged_at') or pr.get('merged'))
    return at is not None and at <= cut

def _merged_lines(record, cut):
    total = 0
    for pr in record.get('prs') or []:
        merged = local_moment(pr.get('merged'))
        if merged is None or merged > cut:
            continue
        total += (pr.get('size') or {}).get('hand') or 0
    return total
TEST_PARTS = ('test', 'tests', 'spec', 'specs', '__tests__', 'testing')
_TEST_NAME = re.compile('(^|[._-])(test|tests|spec|specs)([._-]|$)', re.I)

def is_test_path(path):
    text = str(path or '').replace('\\', '/')
    bits = [b for b in text.split('/') if b]
    if not bits:
        return False
    if any((b.lower() in TEST_PARTS for b in bits[:-1])):
        return True
    name = bits[-1].rsplit('.', 1)[0]
    return bool(_TEST_NAME.search(name)) or name.lower().endswith('tests')

def tests_with_code(prs):
    with_tests, without = ([], [])
    merged = 0
    for pr in sorted((p for p in prs if isinstance(p, dict)), key=lambda p: p.get('number') or 0):
        if not (pr.get('merged_at') or pr.get('merged')):
            continue
        merged += 1
        paths = [f.get('path') for f in pr.get('files') or [] if isinstance(f, dict)]
        tests = [p for p in paths if is_test_path(p)]
        code = [p for p in paths if not is_test_path(p)]
        if not code:
            continue
        (with_tests if tests else without).append(pr.get('number'))
    both = len(with_tests) + len(without)
    out = {'merged': merged, 'with_code': both, 'carried': len(with_tests), 'not_carried': len(without), 'with_tests': sorted((x for x in with_tests if x is not None)), 'without_tests': sorted((x for x in without if x is not None)), 'share': None if not both else round(len(with_tests) / both, 2)}
    notes = []
    if not both:
        notes.append('No merged pull request changed code, so nothing can be said about tests travelling with it.')
    elif not with_tests:
        notes.append('None of the %d merged pull requests that changed code carried a test file: the tests were somewhere else.' % both)
    else:
        notes.append('%d of %d merged pull requests that changed code carried their tests in the same pull request.' % (len(with_tests), both))
    return (out, notes)

def _team_at(known, cut, window_days):
    people = set()
    for r in known:
        state = TRACKER_STATUS.get(_status_at(r, cut))
        who = _assignee_at(r, cut)
        if who and state in STARTED:
            people.add(who)
        f = finished_at(r)
        if who and f is not None and (cut - timedelta(days=window_days) <= f <= cut):
            people.add(who)
    if not people:
        return ([], 1)
    counts = []
    for d in range(window_days, 0, -1):
        noon = datetime(cut.year, cut.month, cut.day, 13) - timedelta(days=d)
        per = {}
        for r in known:
            s, f = (started_at(r), finished_at(r))
            if s is None or s > noon or (f is not None and f <= noon):
                continue
            who = _assignee_at(r, noon)
            if who in people:
                per[who] = per.get(who, 0) + 1
        if per:
            counts.append(max(per.values()))
    in_hand = max(1, _nearest_rank(counts, 50)) if counts else 1
    return (sorted(people, key=natural_key), in_hand)
JIRA_CATEGORY = {'to do': 'waiting', 'in progress': 'mine', 'done': 'closed'}
JIRA_POINTS = ('Story Points', 'Story points', 'Custom field (Story Points)', 'Custom field (Story point estimate)', 'Story point estimate')
_LINK = re.compile('^(Inward|Outward) issue link \\((.+)\\)$')
STATUS_WORDS = {'done': 'closed', 'started': 'mine', 'review': 'with_reviewer', 'sent back': 'returned', 'not started': 'waiting', 'cancelled': 'cancelled'}
STATE_SAID = {'closed': 'done', 'cancelled': 'cancelled', 'mine': 'started', 'waiting': 'not started', 'with_reviewer': 'in review', 'returned': 'sent back', 'accepted': 'accepted'}

class Unreadable(ValueError):
    pass

def status_key(name):
    return ' '.join((name or '').split()).lower()
_TRACKER_KEYS = {status_key(name): state for name, state in TRACKER_STATUS.items()}

def status_mapping(values):
    out = {}
    for value in values or []:
        name, eq, word = value.partition('=')
        name, word = (name.strip(), ' '.join(word.split()).lower())
        if not eq or not name:
            raise ValueError('--status "%s" needs the form "NAME=STATE", such as "Code Review=review".' % value)
        if word not in STATUS_WORDS:
            raise ValueError('--status "%s": "%s" is not a state this knows; use one of %s.' % (value, word, ', '.join(sorted(STATUS_WORDS))))
        out[status_key(name)] = STATUS_WORDS[word]
    return out

def _jira_state(status, category, mapped=None):
    name = status_key(status)
    if mapped and name in mapped:
        return (mapped[name], 'mapped')
    if category and category.strip().lower() in JIRA_CATEGORY:
        return (JIRA_CATEGORY[category.strip().lower()], 'category')
    if name in _TRACKER_KEYS:
        return (_TRACKER_KEYS[name], 'name')
    return ('waiting', 'unknown')

def _hours(cell, unit_hours, key=None):
    cell = (cell or '').strip()
    if not cell:
        return None
    try:
        value = float(cell)
    except ValueError:
        return None
    if not math.isfinite(value):
        raise Unreadable('%s has the estimate "%s", which is not a number of seconds or points.' % (key or 'A task', cell))
    if value <= 0:
        return None
    hours = value * unit_hours
    if not math.isfinite(hours) or hours > HOURS_MOST:
        raise Unreadable('%s has the estimate "%s", which is more than %s hours; no plan can hold a task that long.' % (key or 'A task', cell, '{:,}'.format(HOURS_MOST)))
    return int(hours) if hours == int(hours) else round(hours, 2)
AREA_COLUMNS = {'parent': ['Parent summary', 'Parent Summary', 'Parent key', 'Parent Key', 'Parent', 'Parent id', 'Parent Id'], 'component': ['Component/s', 'Components', 'Component'], 'label': ['Labels', 'Label']}

def from_jira_csv(rows, link='Blocks', hours_per_point=None, keep_epics=False, statuses=None, area=None):
    if area is not None and area not in AREA_COLUMNS:
        raise ValueError('area "%s" is not one of: %s.' % (area, ', '.join(sorted(AREA_COLUMNS))))
    if not rows or not any((c.strip() for row in rows for c in row)):
        raise Unreadable('The file is empty, so there is nothing to plan.')
    rows = [row for row in rows if any((c.strip() for c in row))]
    head = [h.strip().lstrip('\ufeff') for h in rows[0]]

    def cols(name):
        return [i for i, h in enumerate(head) if h == name]

    def first(row, names):
        for name in names:
            for i in cols(name):
                if i < len(row) and row[i].strip():
                    return row[i].strip()
        return ''
    if not cols('Issue key'):
        hint = ''
        for mark, word in ((';', 'semicolons'), ('\t', 'tabs')):
            if len(head) == 1 and 'Issue key' in [h.strip() for h in head[0].split(mark)]:
                hint = ' It looks separated by %s; export it separated by commas.' % word
        raise Unreadable('The file has no "Issue key" column, so it is not a tracker export this can read.%s Its columns are: %s.' % (hint, ', '.join(head[:12])))
    links = {}
    for i, h in enumerate(head):
        m = _LINK.match(h)
        if m:
            links.setdefault(m.group(2), {'Inward': [], 'Outward': []})[m.group(1)].append(i)
    tasks, by_key = ([], {})
    states, unknown, epics, no_size = ({}, {}, 0, 0)
    areas, no_area = ({}, 0)
    seen = {}
    for row in rows[1:]:
        if not any((c.strip() for c in row)):
            continue
        key = first(row, ['Issue key'])
        if not key or key == 'Issue key':
            continue
        kind = first(row, ['Issue Type'])
        if kind.lower() == 'epic' and (not keep_epics):
            epics += 1
            continue
        status = first(row, ['Status'])
        state, how = _jira_state(status, first(row, ['Status Category']), statuses)
        mark = seen.setdefault(status or '(no status)', [0, state])
        mark[0] += 1
        if how == 'unknown':
            unknown[status or '(no status)'] = unknown.get(status or '(no status)', 0) + 1
        task = {'key': key, 'title': first(row, ['Summary']) or key, 'state': state}
        size = _hours(first(row, ['Original Estimate', 'Σ Original Estimate']), 1 / 3600.0, key)
        if size is None:
            size = _hours(first(row, ['Remaining Estimate', 'Σ Remaining Estimate']), 1 / 3600.0, key)
        if size is None and hours_per_point:
            size = _hours(first(row, JIRA_POINTS), float(hours_per_point), key)
        if size is not None:
            task['estimate_hours'] = size
        elif state not in ('closed', 'cancelled'):
            no_size += 1
        who = first(row, ['Assignee'])
        if who:
            task['assignee'] = who
        if area is not None:
            where = first(row, AREA_COLUMNS[area])
            if where:
                task['track'] = where
                areas[where] = areas.get(where, 0) + 1
            else:
                no_area += 1
        task['depends_on'] = []
        states[state] = states.get(state, 0) + 1
        tasks.append(task)
        by_key[key] = (task, row)
    if not tasks and (not epics):
        raise Unreadable('The file has its header but no task under it, so there is nothing to plan.')
    used = 0
    for key, (task, row) in by_key.items():
        for side in ('Inward', 'Outward'):
            for i in (links.get(link) or {}).get(side, []):
                other = row[i].strip() if i < len(row) else ''
                if not other or other == key:
                    continue
                if side == 'Inward':
                    if other not in task['depends_on']:
                        task['depends_on'].append(other)
                        used += 1
                elif other in by_key:
                    deps = by_key[other][0]['depends_on']
                    if key not in deps:
                        deps.append(key)
                        used += 1
    for task in tasks:
        task['depends_on'] = sorted(task['depends_on'], key=natural_key)
        if not task['depends_on']:
            del task['depends_on']
    open_people = sorted({t['assignee'] for t in tasks if t.get('assignee') and t['state'] not in ('closed', 'cancelled')}, key=lambda s: s.lower())
    said = STATE_SAID
    notes = ['Read %s from the export: %s.' % (plural(len(tasks), 'task'), ', '.join(('%d %s' % (n, said.get(s, s)) for s, n in sorted(states.items()))))]
    if seen:
        notes.append('Statuses in the export: %s.' % '; '.join(('%s (%s) %s' % (name, '{:,}'.format(n), said.get(s, s)) for name, (n, s) in sorted(seen.items(), key=lambda kv: (-kv[1][0], kv[0].lower(), kv[0])))))
    if epics:
        notes.append('Left out %s: an epic holds tasks rather than being one.' % plural(epics, 'epic'))
    if links:
        kinds = ', '.join(('%s (%d)' % (name, sum((1 for t in by_key.values() for i in v['Inward'] + v['Outward'] if i < len(t[1]) and t[1][i].strip()))) for name, v in sorted(links.items())))
        notes.append('Link types in the file: %s. %s read as "cannot start until that is finished", giving %d %s.' % (kinds, link, used, 'dependency' if used == 1 else 'dependencies'))
        if link not in links:
            notes.append('No link of the type "%s" is in the file, so no task waits for another. Give the right one with --link.' % link)
    else:
        notes.append('The file has no link columns, so no task waits for another. Export with the issue links included to get them.')
    if unknown:
        notes.append('Statuses this did not know, read as not started: %s. Export with the "Status Category" column to have the tracker say which are started and which are done.' % ', '.join(('%s (%d)' % kv for kv in sorted(unknown.items()))))
    if no_size:
        notes.append('%s still open %s no estimate; the plan gives each the middle of the others and says so.' % (plural(no_size, 'task'), 'has' if no_size == 1 else 'have'))
    if area is not None:
        if not any((cols(name) for name in AREA_COLUMNS[area])):
            notes.append('The file has no %s column (%s), so no task has an area.' % (area, ', '.join(AREA_COLUMNS[area])))
        else:
            notes.append('Areas from the %s column: %s; %s.' % (area, plural(len(areas), 'area'), plural(no_area, 'task') + ' with none'))
    if open_people:
        notes.append('Open work is assigned to %d %s: %s.' % (len(open_people), 'person' if len(open_people) == 1 else 'people', ', '.join(open_people)))
    return (tasks, notes, open_people)
