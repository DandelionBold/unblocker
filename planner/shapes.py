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
import csv
import io
import json
import math
import re
from datetime import date
STATES = ('waiting', 'mine', 'with_reviewer', 'returned', 'accepted', 'closed', 'cancelled', 'outside')
PART_STATES = ('waiting', 'mine', 'with_reviewer', 'returned', 'accepted', 'closed', 'cancelled')
STARTED_STATES = ('mine', 'with_reviewer', 'returned', 'accepted')
TASK_FIELDS = ('key', 'title', 'state', 'estimate_hours', 'estimate_lines', 'low_hours', 'high_hours', 'depends_on', 'track', 'assignee', 'importance', 'due', 'created', 'done_pct', 'parts', 'return_chance', 'expected', 'suggested')
PART_FIELDS = ('title', 'estimate_hours', 'state', 'done_pct')
CSV_COLUMNS = ('key', 'title', 'state', 'estimate_hours', 'estimate_lines', 'low_hours', 'high_hours', 'depends_on', 'track', 'assignee', 'importance', 'due', 'created', 'done_pct', 'parts', 'expected', 'return_chance')
WEEKDAY_NAMES = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
IMPORTANCE_NAMES = {'lowest': 0.25, 'low': 0.5, 'medium': 1, 'high': 2, 'highest': 4}
ORDER_TERMS = ('started', 'float', 'float_band', 'unlock_hours', 'unlock_now', 'importance', 'due_slack', 'age', 'size', 'key')
DEFAULT_ORDER = ['started', 'float_band', 'unlock_hours', 'unlock_now', 'importance', 'due_slack', 'age', 'size', 'key']
THREE_POINT = {'review_hours': ({'low': 0.5, 'typical': 1, 'high': 3}, True), 'merge_wait_hours': ({'low': 0.5, 'typical': 2, 'high': 12}, True), 'estimate_factor': ({'low': 0.8, 'typical': 1, 'high': 2}, False), 'fix_share': ({'low': 0.05, 'typical': 0.2, 'high': 0.6}, True), 'answer_wait_hours': ({'low': 1, 'typical': 4, 'high': 16}, True)}
PARAMETER_NAMES = ('start', 'hours_per_day', 'day_start', 'working_days', 'holidays', 'time_zone_label', 'developers', 'in_hand', 'reviewers', 'review_hours', 'merge_wait_hours', 'estimate_factor', 'return_chance', 'return_again', 'max_returns', 'fix_share', 'answer_chance', 'answer_wait_hours', 'unplanned_off_chance', 'parts_start', 'review_needs_whole', 'review_order', 'review_wait_limit_days', 'near_critical_hours', 'order', 'float_bands_days', 'importance_names', 'seed', 'runs', 'percentiles', 'split_above_lines', 'max_parts', 'lines_per_hour', 'start_when', 'target_per_week', 'pace_spread', 'hand_out', 'pace_history', 'pace_weeks', 'review_target_per_week', 'writers_review', 'writers_review_pace', 'review_own', 'order_search', 'search_tries')
REVIEW_ORDERS = ('first_come', 'frees_most')
PACE_SPREAD = {'low': 0.8, 'typical': 1, 'high': 1.25}
QUIET_DEFAULTS = {'review_order': 'first_come', 'review_wait_limit_days': 20, 'start_when': 'merged', 'target_per_week': None, 'pace_spread': PACE_SPREAD, 'hand_out': None, 'pace_history': None, 'pace_weeks': 1, 'review_target_per_week': None, 'writers_review': False, 'writers_review_pace': None, 'review_own': 'when_needed', 'order_search': 'rules', 'search_tries': None}
START_WHEN = ('merged', 'written')
HAND_OUT = ('free', 'earliest', 'areas', 'longest')
WRITERS_REVIEW_TOGETHER = 'together'
REVIEW_OWN = ('when_needed', 'never')
ORDER_SEARCH = ('rules', 'search')
PERSON_FIELDS = ('id', 'kind', 'tracks', 'hours_per_day', 'days_off', 'speed', 'in_hand', 'velocity', 'parallel', 'review_parallel')
PERSON_KNOWN = frozenset(PERSON_FIELDS + ('first',))
PARALLEL_MOST = 20
HOURS_MOST = 100000
VELOCITY_LEAST = 0.001
VELOCITY_MOST = 100000
SEARCH_TRIES_MOST = 100000
_RUNS = re.compile('[0-9]+|[^0-9]+')
_DATE = re.compile('^\\d{4}-\\d{2}-\\d{2}$')
_CLOCK = re.compile('^(\\d{1,2}):(\\d{2})\\s*([AaPp][Mm])$')
_NUMBER = re.compile('^[+-]?(\\d+(\\.\\d*)?|\\.\\d+)([eE][+-]?\\d+)?$')

class _Bad(Exception):
    pass

def problem(level, code, keys, text):
    return {'level': level, 'code': code, 'keys': list(keys), 'text': text}

def has_errors(problems):
    return any((p['level'] == 'error' for p in problems))

def natural_key(s):
    runs = tuple(((0, int(r)) if r[0].isdigit() else (1, r.lower()) for r in _RUNS.findall(s)))
    return (runs, s)

def _show(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)

def _number(value, field):
    if isinstance(value, bool) or value is None:
        raise _Bad('%s "%s" is not a number.' % (field, _show(value)))
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (not math.isfinite(value)):
            raise _Bad('%s "%s" is not a number.' % (field, _show(value)))
        return value
    if isinstance(value, str) and _NUMBER.match(value.strip()):
        text = value.strip()
        return int(text) if re.match('^[+-]?\\d+$', text) else float(text)
    raise _Bad('%s "%s" is not a number.' % (field, _show(value)))

def _integer(value, field, low):
    n = _number(value, field)
    if isinstance(n, float):
        if not n.is_integer():
            raise _Bad('%s "%s" is not a whole number.' % (field, _show(value)))
        n = int(n)
    if n < low:
        raise _Bad('%s "%s" must be %d or more.' % (field, _show(value), low))
    return n

def _between(value, field, low, high, low_open=False):
    n = _number(value, field)
    if n < low or n > high or (low_open and n == low):
        if low_open:
            raise _Bad('%s "%s" must be above %s and at most %s.' % (field, _show(value), low, high))
        raise _Bad('%s "%s" must be from %s to %s.' % (field, _show(value), low, high))
    return n

def _positive(value, field):
    n = _number(value, field)
    if n <= 0:
        raise _Bad('%s "%s" must be above 0.' % (field, _show(value)))
    return n

def _not_negative(value, field):
    n = _number(value, field)
    if n < 0:
        raise _Bad('%s "%s" must be 0 or more.' % (field, _show(value)))
    return n

def _hours_size(value, field, reader):
    n = reader(value, field)
    if n > HOURS_MOST:
        raise _Bad('%s "%s" is more than %s hours; no plan can hold a task that long.' % (field, _show(value), '{:,}'.format(HOURS_MOST)))
    return n

def _pace(value, field):
    n = _positive(value, field)
    if n < VELOCITY_LEAST or n > VELOCITY_MOST:
        raise _Bad('%s "%s" must be from %s to %s a working day.' % (field, _show(value), VELOCITY_LEAST, '{:,}'.format(VELOCITY_MOST)))
    return n

def _text(value, field):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise _Bad('%s "%s" is not a text.' % (field, _show(value)))
    text = str(value).strip()
    return text or None

def parse_date(value, field='date'):
    if isinstance(value, date):
        return value
    if isinstance(value, str) and _DATE.match(value.strip()):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            pass
    raise ValueError('%s "%s" is not a date (use YYYY-MM-DD).' % (field, _show(value)))

def _date_text(value, field):
    if value is None:
        return None
    try:
        return parse_date(value, field).isoformat()
    except ValueError as e:
        raise _Bad(str(e))

def parse_clock(value, field='time'):
    m = _CLOCK.match(value.strip()) if isinstance(value, str) else None
    if m:
        hour, minute, half = (int(m.group(1)), int(m.group(2)), m.group(3).upper())
        if 1 <= hour <= 12 and minute < 60:
            return hour % 12 * 60 + minute + (720 if half == 'PM' else 0)
    raise ValueError('%s "%s" is not a time (use the form 9:00 AM).' % (field, _show(value)))

def parse_start(value, field='start'):
    if isinstance(value, str):
        text = value.strip()
        if _DATE.match(text):
            return (parse_date(text, field), None)
        parts = text.split(None, 1)
        if len(parts) == 2 and _DATE.match(parts[0]):
            try:
                return (parse_date(parts[0], field), parse_clock(parts[1], field))
            except ValueError:
                pass
    raise ValueError('%s "%s" is not a start moment (use the form 2026-11-30 9:00 AM).' % (field, _show(value)))

def _key_list(value, field, sep=';'):
    if value is None:
        return []
    if isinstance(value, str):
        items = value.split(sep)
    elif isinstance(value, list):
        items = value
    else:
        raise _Bad('%s "%s" is not a list of keys.' % (field, _show(value)))
    out = []
    for item in items:
        key = _text(item, field)
        if key:
            out.append(key)
    return out

def _state(value, field, allowed):
    if value is None:
        return 'waiting'
    if not isinstance(value, str):
        raise _Bad('%s "%s" is not a state.' % (field, _show(value)))
    state = re.sub('[\\s-]+', '_', value.strip().lower())
    if not state:
        return 'waiting'
    if state not in allowed:
        raise _Bad('%s "%s" is not one of: %s.' % (field, value, ', '.join(allowed)))
    return state

def _unkeyed(raw):
    title = ''
    if isinstance(raw, dict):
        value = raw.get('title')
        if isinstance(value, str):
            title = value.strip()
    if title:
        return 'The task titled "%s"' % title
    return 'A task with no title'

def _task(raw, where, from_csv, unknown, problems):
    try:
        key = _text(raw.get('key'), 'key')
    except _Bad:
        key = None
    if not key:
        problems.append(problem('error', 'E_NO_KEY', [], '%s has no key.' % where))
        return None
    if not from_csv:
        where = 'Task %s' % key
    for name in raw:
        if name not in TASK_FIELDS:
            unknown.setdefault(name, []).append(key)
    t = {'key': key}
    bad = []

    def field(name, reader):
        try:
            t[name] = reader(raw.get(name))
        except _Bad as e:
            bad.append(str(e))
            t[name] = None
    field('title', lambda v: _text(v, 'title') or '')
    field('state', lambda v: _state(v, 'state', STATES))
    field('estimate_hours', lambda v: None if v is None else _hours_size(v, 'estimate_hours', _not_negative))
    field('estimate_lines', lambda v: None if v is None else _integer(v, 'estimate_lines', 0))
    field('low_hours', lambda v: None if v is None else _hours_size(v, 'low_hours', _positive))
    field('high_hours', lambda v: None if v is None else _hours_size(v, 'high_hours', _positive))
    field('depends_on', lambda v: _key_list(v, 'depends_on'))
    field('track', lambda v: _text(v, 'track'))
    field('assignee', lambda v: _text(v, 'assignee'))
    field('importance', _importance)
    field('due', lambda v: _date_text(v, 'due'))
    field('created', lambda v: _date_text(v, 'created'))
    field('done_pct', lambda v: 0 if v is None else _between(v, 'done_pct', 0, 100))
    field('parts', lambda v: _parts(v, from_csv, key, unknown))
    field('return_chance', lambda v: None if v is None else _between(v, 'return_chance', 0, 1))
    field('expected', lambda v: _date_text(v, 'expected'))
    field('suggested', _suggested)
    if not bad:
        low, high, est = (t['low_hours'], t['high_hours'], t['estimate_hours'])
        if (low is None) != (high is None):
            bad.append('low_hours and high_hours go together: give both or neither.')
        elif low is not None and isinstance(t['parts'], list):
            bad.append('low_hours and high_hours need an estimate for the whole task; they cannot be used with a list of parts.')
        elif low is not None and est is None:
            bad.append('low_hours and high_hours need estimate_hours too.')
        elif low is not None and (not low <= est <= high):
            bad.append('low_hours, estimate_hours and high_hours must be in that order (%s, %s, %s).' % (low, est, high))
    for text in bad:
        problems.append(problem('error', 'E_BAD_FIELD', [key], '%s: %s' % (where, text)))
    if t['depends_on'] is None:
        t['depends_on'] = []
    return t

def _importance(value):
    if value is None:
        return 1
    if isinstance(value, str) and (not _NUMBER.match(value.strip())):
        name = value.strip().lower()
        if not name:
            return 1
        return name
    return _positive(value, 'importance')

def _suggested(value):
    if value is None:
        return []
    if not isinstance(value, list) or not all((isinstance(v, str) for v in value)):
        raise _Bad('suggested "%s" is not a list of field names.' % _show(value))
    return sorted(set((v.strip() for v in value if v.strip())))

def _parts(value, from_csv, key, unknown):
    if value is None:
        return 1
    if isinstance(value, list) and (not from_csv):
        if not value:
            raise _Bad('parts is an empty list.')
        out = []
        for i, part in enumerate(value, 1):
            if not isinstance(part, dict):
                raise _Bad('part %d is not an object.' % i)
            for name in part:
                if name not in PART_FIELDS:
                    unknown.setdefault('parts.' + name, []).append(key)
            if part.get('estimate_hours') is None:
                raise _Bad('part %d has no estimate_hours.' % i)
            out.append({'title': _text(part.get('title'), 'part %d title' % i) or '', 'estimate_hours': _hours_size(part['estimate_hours'], 'part %d estimate_hours' % i, _not_negative), 'state': _state(part.get('state'), 'part %d state' % i, PART_STATES), 'done_pct': 0 if part.get('done_pct') is None else _between(part['done_pct'], 'part %d done_pct' % i, 0, 100)})
        return out
    return _integer(value, 'parts', 1)

def _read_json(data, name, wanted):
    if isinstance(data, bytes):
        data = data.decode('utf-8-sig')
    if isinstance(data, str):
        try:
            data = json.loads(data.lstrip('\ufeff'))
        except ValueError as e:
            raise _Bad('The %s is not valid JSON: %s.' % (name, e))
    if isinstance(data, dict) and wanted in data:
        data = data[wanted]
    return data

def _read_csv(data):
    if isinstance(data, bytes):
        data = data.decode('utf-8-sig')
    if not isinstance(data, str):
        raise _Bad('The task list in CSV form must be text.')
    reader = csv.reader(io.StringIO(data.lstrip('\ufeff')))
    problems = []
    header = None
    rows = []
    for cells in reader:
        if not cells or all((not c.strip() for c in cells)):
            continue
        line = reader.line_num
        if header is None:
            header = [c.strip().lower() for c in cells]
            seen = set()
            for name in header:
                if name in seen:
                    raise _Bad('Row %d: the column "%s" appears twice.' % (line, name))
                seen.add(name)
            if 'key' not in header:
                raise _Bad('Row %d: the header has no key column.' % line)
            for name in header:
                if name not in CSV_COLUMNS:
                    problems.append(problem('warning', 'W_UNKNOWN_COLUMN', [], 'The column "%s" is not known and is not used.' % name))
            continue
        if len(cells) > len(header):
            problems.append(problem('error', 'E_BAD_ROW', [], 'Row %d has more cells than the header (a comma inside a title needs quotes).' % line))
            continue
        row = {}
        for name, cell in zip(header, cells):
            if name in CSV_COLUMNS and cell.strip():
                row[name] = cell.strip()
        rows.append((line, row))
    if header is None:
        raise _Bad('The CSV text has no header row.')
    return (rows, problems)

def load_tasks(data, fmt='json'):
    problems = []
    unknown = {}
    tasks = []
    try:
        if fmt == 'csv':
            rows, problems = _read_csv(data)
            for line, row in rows:
                t = _task(row, 'Row %d' % line, True, unknown, problems)
                if t is not None:
                    tasks.append(t)
        elif fmt == 'json':
            items = _read_json(data, 'task list', 'tasks')
            if not isinstance(items, list):
                raise _Bad('The task list must be a list of tasks.')
            for raw in items:
                if not isinstance(raw, dict):
                    problems.append(problem('error', 'E_BAD_INPUT', [], '%s is not an object.' % _unkeyed(raw)))
                    continue
                t = _task(raw, _unkeyed(raw), False, unknown, problems)
                if t is not None:
                    tasks.append(t)
        else:
            raise _Bad('The format "%s" is not known (use json or csv).' % fmt)
    except _Bad as e:
        return ([], problems + [problem('error', 'E_BAD_INPUT', [], str(e))])
    for name in sorted(unknown):
        keys = sorted(set(unknown[name]), key=natural_key)
        problems.append(problem('warning', 'W_UNKNOWN_FIELD', keys, 'The field "%s" is not known and is not used (%s).' % (name, ', '.join(keys))))
    problems.extend(check_keys(tasks))
    tasks.sort(key=lambda t: natural_key(t['key']))
    for t in tasks:
        t['depends_on'], repeated = unique_links(t['depends_on'])
        for k in repeated:
            problems.append(problem('warning', 'W_DUP_LINK', [t['key'], k], '%s lists %s more than once in depends_on; it is used once.' % (t['key'], k)))
    return (tasks, problems)

def check_keys(tasks):
    problems = []
    seen = {}
    by_lower = {}
    for t in tasks:
        seen[t['key']] = seen.get(t['key'], 0) + 1
        by_lower.setdefault(t['key'].lower(), set()).add(t['key'])
    for key in sorted(seen, key=natural_key):
        if seen[key] > 1:
            problems.append(problem('error', 'E_DUP_KEY', [key], 'The key %s is used by %d tasks.' % (key, seen[key])))
    for lower in sorted(by_lower):
        spellings = sorted(by_lower[lower], key=natural_key)
        if len(spellings) > 1:
            problems.append(problem('error', 'E_KEY_CASE', spellings, 'The keys %s differ only in upper and lower case; give each task one spelling.' % ' and '.join(spellings)))
    return problems

def unique_links(keys):
    seen = set()
    repeated = set()
    for k in keys:
        if k in seen:
            repeated.add(k)
        seen.add(k)
    order = lambda k: natural_key(k)
    return (sorted(seen, key=order), sorted(repeated, key=order))

def _three_point(value, name, zero_ok):
    if isinstance(value, dict):
        missing = [k for k in ('low', 'typical', 'high') if value.get(k) is None]
        if missing:
            raise _Bad('%s needs low, typical and high (missing: %s).' % (name, ', '.join(missing)))
        low = _not_negative(value['low'], name + ' low')
        typical = _not_negative(value['typical'], name + ' typical')
        high = _not_negative(value['high'], name + ' high')
    else:
        low = typical = high = _not_negative(value, name)
    if not low <= typical <= high:
        raise _Bad('%s must have low <= typical <= high (%s, %s, %s).' % (name, low, typical, high))
    if low == 0 and (not (zero_ok and high == 0)):
        if zero_ok:
            raise _Bad('%s may be 0 only when low, typical and high are all 0.' % name)
        raise _Bad('%s must be above 0.' % name)
    return {'low': low, 'typical': typical, 'high': high}

def _person(raw, label, number, project_hours, strange=None):
    if not isinstance(raw, dict):
        raise _Bad('%s number %d is not an object.' % (label, number))
    pid = _text(raw.get('id'), 'id')
    if not pid:
        raise _Bad('%s number %d has no id.' % (label, number))
    who = '%s "%s"' % (label, pid)
    names = sorted((str(name) for name in raw if name not in PERSON_KNOWN))
    if names and strange is not None:
        strange.append((label, pid, names))
    try:
        kind = raw.get('kind') or 'person'
        if kind not in ('person', 'automatic'):
            raise _Bad('kind "%s" is not one of: person, automatic.' % _show(kind))
        tracks = _key_list(raw.get('tracks'), 'tracks', sep=',')
        hours = None if raw.get('hours_per_day') is None else _positive(raw['hours_per_day'], 'hours_per_day')
        if hours is not None:
            if hours > project_hours:
                raise _Bad("hours_per_day %s is more than the project's %s." % (hours, project_hours))
            if hours * 60 < 0.5:
                raise _Bad('hours_per_day must give at least one minute a day.')
        days_off = sorted(set((_date_text(d, 'days_off') for d in _list(raw.get('days_off'), 'days_off'))))
        speed = 1 if raw.get('speed') is None else _positive(raw['speed'], 'speed')
        in_hand = None if raw.get('in_hand') is None else _integer(raw['in_hand'], 'in_hand', 1)
        velocity = None if raw.get('velocity') is None else _pace(raw['velocity'], 'velocity')
        if velocity is not None and raw.get('speed') is not None and (raw['speed'] != 1):
            raise _Bad('give speed or velocity, not both: velocity already says how fast they are.')
        first = raw.get('first')
        if first is not None and (label != 'Reviewer' or first not in ('review', 'write')):
            raise _Bad('first "%s" is not one of: review, write (a reviewer who also writes only).' % _show(first))
        places = {}
        for name in ('parallel', 'review_parallel'):
            if raw.get(name) is not None:
                places[name] = _integer(raw[name], name, 1)
                if places[name] > PARALLEL_MOST:
                    raise _Bad('%s %s is more than %d sessions at once.' % (name, places[name], PARALLEL_MOST))
        if label == 'Reviewer' and 'review_parallel' in places:
            raise _Bad("review_parallel belongs to a developer who reviews by the setting writers_review; a reviewer's own sessions at once are their parallel.")
    except _Bad as e:
        raise _Bad('%s: %s' % (who, e))
    out = {'id': pid, 'kind': kind, 'tracks': sorted(set(tracks), key=natural_key), 'hours_per_day': hours, 'days_off': days_off, 'speed': speed, 'in_hand': in_hand}
    if velocity is not None:
        out['velocity'] = velocity
    if first is not None:
        out['first'] = first
    for name, n in places.items():
        if n != 1:
            out[name] = n
    return out

def _people(value, label, project_hours, strange=None):
    out = [_person(raw, label, i, project_hours, strange) for i, raw in enumerate(value, 1)]
    seen = set()
    spelt = {}
    for person in out:
        if person['id'] in seen:
            raise _Bad('%s "%s" appears more than once.' % (label, person['id']))
        seen.add(person['id'])
        other = spelt.setdefault(person['id'].casefold(), person['id'])
        if other != person['id']:
            raise _Bad('%ss "%s" and "%s" differ only in upper and lower case; give each person one spelling.' % (label, other, person['id']))
    return sorted(out, key=lambda p: natural_key(p['id']))

def _list(value, name):
    if value is None:
        return []
    if not isinstance(value, list):
        raise _Bad('%s "%s" is not a list.' % (name, _show(value)))
    return value

def load_parameters(data):
    problems = []

    def bad(name, text):
        problems.append(problem('error', 'E_BAD_PARAMETER', [], 'Parameter "%s": %s' % (name, text)))
    try:
        raw = _read_json(data, 'parameter list', 'parameters')
    except _Bad as e:
        return ({}, [problem('error', 'E_BAD_INPUT', [], str(e))])
    if not isinstance(raw, dict):
        return ({}, [problem('error', 'E_BAD_INPUT', [], 'The parameters must be an object.')])
    for name in sorted(raw):
        if name not in PARAMETER_NAMES:
            problems.append(problem('warning', 'W_UNKNOWN_PARAMETER', [], 'The parameter "%s" is not known and is not used.' % name))
    p = {}

    def read(name, default, reader):
        value = raw.get(name)
        if value is None:
            p[name] = default
            return
        try:
            p[name] = reader(value)
        except (_Bad, ValueError) as e:
            bad(name, str(e))
            p[name] = default
    if raw.get('start') is None:
        problems.append(problem('error', 'E_MISSING_PARAMETER', [], 'Parameter "start" is missing (the first moment of the plan, like 2026-11-30 9:00 AM).'))
        p['start'] = None
    else:
        read('start', None, lambda v: (parse_start(v), v.strip())[1])
    read('hours_per_day', 8, lambda v: _between(v, 'hours_per_day', 0, 24, low_open=True))
    read('day_start', '9:00 AM', lambda v: (parse_clock(v, 'day_start'), v.strip())[1])
    if p['hours_per_day'] * 60 < 0.5:
        bad('hours_per_day', 'a working day must have at least one minute.')
        p['hours_per_day'] = 8
    if parse_clock(p['day_start']) + p['hours_per_day'] * 60 > 24 * 60:
        bad('hours_per_day', 'the working day (from %s, %s hours) must end by midnight.' % (p['day_start'], p['hours_per_day']))
    read('working_days', list(WEEKDAY_NAMES[:5]), _working_days)
    read('holidays', [], lambda v: sorted(set((_date_text(d, 'holidays') for d in _list(v, 'holidays')))))
    read('time_zone_label', '', lambda v: _text(v, 'time_zone_label') or '')
    read('in_hand', 1, lambda v: _integer(v, 'in_hand', 1))
    hours = p['hours_per_day']
    strange = []
    read('developers', 1, lambda v: _developers(v, hours, strange))
    read('reviewers', None, lambda v: _reviewers(v, hours, strange))
    for label, pid, names in strange:
        problems.append(problem('warning', 'W_UNKNOWN_PERSON_FIELD', [], '%s "%s": the field%s %s %s not known and %s not used.' % (label, pid, '' if len(names) == 1 else 's', ', '.join(('"%s"' % n for n in names)), 'is' if len(names) == 1 else 'are', 'is' if len(names) == 1 else 'are')))
    if isinstance(p['developers'], list) and isinstance(p['reviewers'], list):
        both = {r['id'] for r in p['reviewers']}
        for d in p['developers']:
            if d.get('review_parallel') is not None and d['id'] in both:
                bad('developers', 'Developer "%s": review_parallel is for a writer who reviews by the setting writers_review; %s is also a reviewer, so give it as parallel on their reviewer entry.' % (d['id'], d['id']))
    for name, (default, zero_ok) in THREE_POINT.items():
        read(name, dict(default), lambda v, n=name, z=zero_ok: _three_point(v, n, z))
    read('return_chance', 0.25, lambda v: _between(v, 'return_chance', 0, 1))
    read('return_again', 0.5, lambda v: _between(v, 'return_again', 0, 1))
    read('max_returns', 3, lambda v: _integer(v, 'max_returns', 0))
    read('answer_chance', 0.1, lambda v: _between(v, 'answer_chance', 0, 1))
    read('unplanned_off_chance', 0.02, lambda v: _between(v, 'unplanned_off_chance', 0, 0.5))
    read('parts_start', 'after_merge', _parts_start)
    read('review_needs_whole', True, lambda v: _flag(v, 'review_needs_whole'))
    read('review_order', 'first_come', _review_order)
    read('review_wait_limit_days', 20, lambda v: _integer(v, 'review_wait_limit_days', 1))
    read('near_critical_hours', hours, lambda v: _not_negative(v, 'near_critical_hours'))
    if isinstance(raw.get('order'), str) and raw['order'].strip() in ORDER_SEARCH:
        raw = dict(raw, order=None, order_search=raw.get('order_search') or raw['order'].strip())
    read('order', list(DEFAULT_ORDER), _order)
    read('order_search', 'rules', _order_search)
    read('search_tries', None, lambda v: _between(_integer(v, 'search_tries', 0), 'search_tries', 0, SEARCH_TRIES_MOST))
    read('float_bands_days', [0, 1, 3, 10], _bands)
    read('importance_names', dict(IMPORTANCE_NAMES), _importance_names)
    read('seed', 1, lambda v: _integer(v, 'seed', 0))
    read('runs', None, lambda v: _integer(v, 'runs', 1))
    read('percentiles', [50, 80, 95], _percentiles)
    read('split_above_lines', 800, lambda v: _integer(v, 'split_above_lines', 1))
    read('max_parts', 10, lambda v: _integer(v, 'max_parts', 1))
    read('lines_per_hour', None, lambda v: _three_point(v, 'lines_per_hour', False))
    read('start_when', 'merged', _start_when)
    read('target_per_week', None, lambda v: _positive(v, 'target_per_week'))
    read('review_target_per_week', None, lambda v: _positive(v, 'review_target_per_week'))
    read('pace_spread', dict(PACE_SPREAD), lambda v: _three_point(v, 'pace_spread', False))
    read('hand_out', None, _hand_out)
    read('pace_history', None, _pace_history)
    read('pace_weeks', 1, lambda v: _integer(v, 'pace_weeks', 1))
    read('writers_review', False, _writers_review)
    read('writers_review_pace', None, lambda v: _pace(v, 'writers_review_pace'))
    read('review_own', 'when_needed', _review_own)
    return (p, problems)
PACE_KINDS = ('written', 'reviewed')

def _pace_events(value):
    events = []
    for e in _list(value.get('events'), 'pace_history.events'):
        if not isinstance(e, dict):
            raise _Bad('pace_history.events "%s" must be an object with key, kind, day and who.' % _show(e))
        key, who = (_text(e.get('key'), 'pace_history event key'), _text(e.get('who'), 'pace_history event who'))
        if key is None or who is None:
            raise _Bad('pace_history.events "%s" needs a key and a who.' % _show(e))
        if e.get('kind') not in PACE_KINDS:
            raise _Bad('pace_history event kind "%s" is not one of: written, reviewed.' % _show(e.get('kind')))
        day = _date_text(e.get('day'), 'pace_history event day')
        if day is None:
            raise _Bad('pace_history.events "%s" needs a day (YYYY-MM-DD).' % _show(e))
        events.append({'key': key, 'kind': e['kind'], 'day': day, 'who': who})
    events.sort(key=lambda e: (e['day'], e['kind'], natural_key(e['who']), natural_key(e['key'])))
    out = {'events': events}
    created = value.get('created')
    if created is not None:
        if not isinstance(created, dict):
            raise _Bad('pace_history.created must be an object of task keys and days.')
        out['created'] = {str(k): _date_text(created[k], 'pace_history.created') for k in sorted(created, key=lambda k: natural_key(str(k)))}
    return out

def _pace_history(value):
    if not isinstance(value, dict):
        raise _Bad('pace_history must be an object with measured_on, weeks, written and reviewed (or measured_on and events).')
    measured_on = _date_text(value.get('measured_on'), 'pace_history.measured_on')
    if measured_on is None:
        raise _Bad('pace_history needs measured_on, the day it was measured (YYYY-MM-DD).')
    weeks = sorted(set((_date_text(w, 'pace_history.weeks') for w in _list(value.get('weeks'), 'pace_history.weeks'))))
    out = {'measured_on': measured_on, 'weeks': weeks}
    if 'events' in value:
        out.update(_pace_events(value))
        return out
    for kind in ('written', 'reviewed'):
        given = value.get(kind) or {}
        if not isinstance(given, dict):
            raise _Bad('pace_history.%s must be an object of people.' % kind)
        people = {}
        for pid in sorted(given, key=natural_key):
            per = given[pid]
            if not isinstance(per, dict):
                raise _Bad('pace_history.%s "%s" must be an object of weeks.' % (kind, _show(pid)))
            mine = {}
            for w in sorted(per):
                c = per[w]
                n = c.get('count') if isinstance(c, dict) else c
                mine[_date_text(w, 'pace_history week')] = {'count': _integer(n, 'pace_history.%s count' % kind, 0)}
            people[pid] = mine
        out[kind] = people
    return out

def _hand_out(value):
    if value not in HAND_OUT:
        raise _Bad('"%s" is not one of: %s.' % (_show(value), ', '.join(HAND_OUT)))
    return value

def _writers_review(value):
    if value == WRITERS_REVIEW_TOGETHER:
        return value
    if not isinstance(value, bool):
        raise _Bad('"%s" is not one of: false, true (a writer reviews when they have nothing to write), "together" (the writers review each other\'s work while they write).' % _show(value))
    return value

def _review_own(value):
    if value not in REVIEW_OWN:
        raise _Bad('"%s" is not one of: when_needed (a person reviews their own task only when nobody else may), never (another person always reviews it).' % _show(value))
    return value

def _order_search(value):
    if value not in ORDER_SEARCH:
        raise _Bad('"%s" is not one of: rules (the order the order rules give), search (the best order a search finds).' % _show(value))
    return value

def _working_days(value):
    days = []
    for d in _list(value, 'working_days'):
        name = d.strip()[:3].title() if isinstance(d, str) else None
        if name not in WEEKDAY_NAMES:
            raise _Bad('"%s" is not a day name (use Mon, Tue, Wed, Thu, Fri, Sat, Sun).' % _show(d))
        days.append(name)
    if not days:
        raise _Bad('at least one working day is needed.')
    return [d for d in WEEKDAY_NAMES if d in days]

def _developers(value, hours, strange=None):
    if isinstance(value, dict):
        if not value:
            raise _Bad('the map of tracks is empty.')
        out = {}
        for track in sorted(value, key=lambda s: natural_key(str(s))):
            name = _text(track, 'track')
            if not name:
                raise _Bad('a track name is empty.')
            out[name] = _integer(value[track], 'developers for %s' % name, 0)
        if sum(out.values()) < 1:
            raise _Bad('at least one developer is needed.')
        return out
    if isinstance(value, list):
        if not value:
            raise _Bad('the list of developers is empty.')
        return _people(value, 'Developer', hours, strange)
    return _integer(value, 'developers', 1)

def _reviewers(value, hours, strange=None):
    if isinstance(value, list):
        if not value:
            raise _Bad('the list of reviewers is empty (leave it out for no limit).')
        return _people(value, 'Reviewer', hours, strange)
    return _integer(value, 'reviewers', 1)

def _flag(value, field):
    if not isinstance(value, bool):
        raise _Bad('%s "%s" is not true or false.' % (field, _show(value)))
    return value

def _parts_start(value):
    if value not in ('after_merge', 'after_handover'):
        raise _Bad('"%s" is not one of: after_merge, after_handover.' % _show(value))
    return value

def _start_when(value):
    if value not in START_WHEN:
        raise _Bad('"%s" is not one of: %s.' % (_show(value), ', '.join(START_WHEN)))
    return value

def _review_order(value):
    if value not in REVIEW_ORDERS:
        raise _Bad('"%s" is not one of: %s.' % (_show(value), ', '.join(REVIEW_ORDERS)))
    return value

def _order(value):
    terms = []
    for term in _list(value, 'order'):
        name = term[1:] if isinstance(term, str) and term.startswith('-') else term
        if name not in ORDER_TERMS:
            raise _Bad('"%s" is not a term (use %s; a leading "-" turns the order round).' % (_show(term), ', '.join(ORDER_TERMS)))
        if any((t.lstrip('-') == name for t in terms)):
            raise _Bad('the term "%s" appears more than once.' % name)
        terms.append(term)
    if not any((t.lstrip('-') == 'key' for t in terms)):
        terms.append('key')
    return terms

def _bands(value):
    bands = [_not_negative(b, 'float_bands_days') for b in _list(value, 'float_bands_days')]
    if not bands or bands[0] != 0:
        raise _Bad('the list must start with 0.')
    if any((b <= a for a, b in zip(bands, bands[1:]))):
        raise _Bad('the list must go up (each number larger than the one before).')
    return bands

def _importance_names(value):
    if not isinstance(value, dict):
        raise _Bad('"%s" is not a map of names to numbers.' % _show(value))
    names = dict(IMPORTANCE_NAMES)
    for name, weight in value.items():
        names[str(name).strip().lower()] = _positive(weight, 'importance of %s' % name)
    return names

def _percentiles(value):
    out = sorted(set((_integer(v, 'percentiles', 1) for v in _list(value, 'percentiles'))))
    if not out or out[-1] > 100:
        raise _Bad('give whole numbers from 1 to 100.')
    return out
