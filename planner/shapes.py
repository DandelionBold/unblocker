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
PARAMETER_NAMES = ('start', 'hours_per_day', 'day_start', 'working_days', 'holidays', 'time_zone_label', 'developers', 'in_hand', 'reviewers', 'review_hours', 'merge_wait_hours', 'estimate_factor', 'return_chance', 'return_again', 'max_returns', 'fix_share', 'answer_chance', 'answer_wait_hours', 'unplanned_off_chance', 'parts_start', 'review_needs_whole', 'near_critical_hours', 'order', 'float_bands_days', 'importance_names', 'seed', 'runs', 'percentiles', 'split_above_lines', 'max_parts', 'lines_per_hour')
PERSON_FIELDS = ('id', 'kind', 'tracks', 'hours_per_day', 'days_off', 'speed', 'in_hand')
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
    field('estimate_hours', lambda v: None if v is None else _not_negative(v, 'estimate_hours'))
    field('estimate_lines', lambda v: None if v is None else _integer(v, 'estimate_lines', 0))
    field('low_hours', lambda v: None if v is None else _positive(v, 'low_hours'))
    field('high_hours', lambda v: None if v is None else _positive(v, 'high_hours'))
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
            out.append({'title': _text(part.get('title'), 'part %d title' % i) or '', 'estimate_hours': _not_negative(part['estimate_hours'], 'part %d estimate_hours' % i), 'state': _state(part.get('state'), 'part %d state' % i, PART_STATES), 'done_pct': 0 if part.get('done_pct') is None else _between(part['done_pct'], 'part %d done_pct' % i, 0, 100)})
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

def _person(raw, label, number, project_hours):
    if not isinstance(raw, dict):
        raise _Bad('%s number %d is not an object.' % (label, number))
    pid = _text(raw.get('id'), 'id')
    if not pid:
        raise _Bad('%s number %d has no id.' % (label, number))
    who = '%s "%s"' % (label, pid)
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
    except _Bad as e:
        raise _Bad('%s: %s' % (who, e))
    return {'id': pid, 'kind': kind, 'tracks': sorted(set(tracks), key=natural_key), 'hours_per_day': hours, 'days_off': days_off, 'speed': speed, 'in_hand': in_hand}

def _people(value, label, project_hours):
    out = [_person(raw, label, i, project_hours) for i, raw in enumerate(value, 1)]
    seen = set()
    for person in out:
        if person['id'] in seen:
            raise _Bad('%s "%s" appears more than once.' % (label, person['id']))
        seen.add(person['id'])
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
    read('developers', 1, lambda v: _developers(v, hours))
    read('reviewers', None, lambda v: _reviewers(v, hours))
    for name, (default, zero_ok) in THREE_POINT.items():
        read(name, dict(default), lambda v, n=name, z=zero_ok: _three_point(v, n, z))
    read('return_chance', 0.25, lambda v: _between(v, 'return_chance', 0, 1))
    read('return_again', 0.5, lambda v: _between(v, 'return_again', 0, 1))
    read('max_returns', 3, lambda v: _integer(v, 'max_returns', 0))
    read('answer_chance', 0.1, lambda v: _between(v, 'answer_chance', 0, 1))
    read('unplanned_off_chance', 0.02, lambda v: _between(v, 'unplanned_off_chance', 0, 0.5))
    read('parts_start', 'after_merge', _parts_start)
    read('review_needs_whole', True, lambda v: _flag(v, 'review_needs_whole'))
    read('near_critical_hours', hours, lambda v: _not_negative(v, 'near_critical_hours'))
    read('order', list(DEFAULT_ORDER), _order)
    read('float_bands_days', [0, 1, 3, 10], _bands)
    read('importance_names', dict(IMPORTANCE_NAMES), _importance_names)
    read('seed', 1, lambda v: _integer(v, 'seed', 0))
    read('runs', None, lambda v: _integer(v, 'runs', 1))
    read('percentiles', [50, 80, 95], _percentiles)
    read('split_above_lines', 800, lambda v: _integer(v, 'split_above_lines', 1))
    read('max_parts', 10, lambda v: _integer(v, 'max_parts', 1))
    read('lines_per_hour', None, lambda v: _three_point(v, 'lines_per_hour', False))
    return (p, problems)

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

def _developers(value, hours):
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
        return _people(value, 'Developer', hours)
    return _integer(value, 'developers', 1)

def _reviewers(value, hours):
    if isinstance(value, list):
        if not value:
            raise _Bad('the list of reviewers is empty (leave it out for no limit).')
        return _people(value, 'Reviewer', hours)
    return _integer(value, 'reviewers', 1)

def _flag(value, field):
    if not isinstance(value, bool):
        raise _Bad('%s "%s" is not true or false.' % (field, _show(value)))
    return value

def _parts_start(value):
    if value not in ('after_merge', 'after_handover'):
        raise _Bad('"%s" is not one of: after_merge, after_handover.' % _show(value))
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
