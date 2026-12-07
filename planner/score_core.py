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
from fractions import Fraction
from .calendar_core import due_minute
from .graph_core import descendants
from .shapes import parse_date, parse_start
from .text_core import date_text, hours_text, plural
TERM_NAMES = {'started': 'started work', 'float_band': 'float band', 'float': 'float', 'unlock_hours': 'hours it frees', 'unlock_now': 'tasks that can start at once', 'importance': 'importance', 'due_slack': 'time to spare before due', 'age': 'days waiting', 'size': 'size (smaller first)'}
_HIGHER_FIRST = ('started', 'unlock_hours', 'unlock_now', 'importance', 'age')

def _number_text(x):
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x)

def band_labels(bands):
    labels = ['critical']
    for i in range(1, len(bands)):
        top = _number_text(bands[i])
        if i == 1:
            labels.append('up to %s %s' % (top, 'day' if bands[i] == 1 else 'days'))
        else:
            labels.append('%s to %s days' % (_number_text(bands[i - 1]), top))
    last = bands[-1]
    labels.append('over %s %s' % (_number_text(last), 'day' if last == 1 else 'days'))
    return labels

def _band(tf, bands, D):
    if tf == 0:
        return 0
    for i in range(1, len(bands)):
        if tf <= Fraction(str(bands[i])) * D:
            return i
    return len(bands)

def _weighted_sums(order, values, reach):
    n = len(order)
    nbytes = max(1, (n + 7) // 8)
    tables = []
    for c in range(nbytes):
        chunk = [values[i] if i < n else 0 for i in range(c * 8, c * 8 + 8)]
        table = [0] * 256
        for b in range(1, 256):
            low = b & -b
            table[b] = table[b ^ low] + chunk[low.bit_length() - 1]
        tables.append(table)
    out = {}
    for k in order:
        r = reach[k]
        if not r:
            out[k] = 0
            continue
        total = 0
        for table, b in zip(tables, r.to_bytes(nbytes, 'little')):
            if b:
                total += table[b]
        out[k] = total
    return out

def score_terms(graph, cpm_result, params):
    axis = graph['axis']
    D = axis.minutes_per_day
    info = graph['tasks']
    parts = graph['parts']
    bands = params['float_bands_days']
    labels = band_labels(bands)
    start_day = parse_start(params['start'])[0]
    keys, reach = descendants(graph)
    index = {k: i for i, k in enumerate(keys)}
    open_keys = [k for k in keys if info[k]['kind'] == 'open']
    size = {k: sum((parts[p]['W'] for p in info[k]['parts'])) for k in open_keys}
    values = [size[k] * info[k]['weight'] if info[k]['kind'] == 'open' else 0 for k in keys]
    unlock = _weighted_sums(keys, values, reach)
    t0 = axis.t0

    def not_done(b):
        return info[b]['kind'] == 'open' or info[b]['release'] > t0
    unlock_now = {k: 0 for k in open_keys}
    for j in open_keys:
        waiting = [b for b in info[j]['preds'] if not_done(b)]
        if len(waiting) == 1 and info[waiting[0]]['kind'] == 'open':
            unlock_now[waiting[0]] += 1
    out = {}
    for k in open_keys:
        facts = info[k]
        c = cpm_result['tasks'][k]
        tf = c['total_float']
        band = _band(tf, bands, D)
        due_slack = None
        due_text = None
        if facts['due'] is not None:
            due_slack = due_minute(axis, facts['due']) - c['done']
            due_text = date_text(parse_date(facts['due']), axis.base_year)
        age = 0
        if facts['created'] is not None:
            age = max(0, (start_day - parse_date(facts['created'])).days)
        started_parts = [parts[p]['state'] for p in facts['parts'] if parts[p]['started']]
        out[k] = {'key': k, 'started': 1 if facts['started'] else 0, 'float': tf, 'float_band': band, 'unlock_hours': unlock[k], 'unlock_now': unlock_now[k], 'importance': facts['importance'], 'due_slack': due_slack, 'age': age, 'size': size[k], 'freed': bin(reach[k]).count('1'), 'band_label': labels[band], 'due': facts['due'], 'due_text': due_text, 'owner': facts['owner'], 'started_state': started_parts[0] if started_parts else None, 'suggested': list(facts['suggested'])}
    return {'tasks': out, 'reach': reach, 'index': index, 'order': list(params['order']), 'bands': list(bands), 'position': {k: i for i, k in enumerate(open_keys)}}

def _sort_value(record, term, position):
    if term == 'key':
        v = position[record['key']]
    elif term == 'due_slack':
        v = math.inf if record['due_slack'] is None else record['due_slack']
    elif term == 'importance':
        v = Fraction(str(record['importance']))
    else:
        v = record[term]
    return -v if term in _HIGHER_FIRST else v

def _parse_term(term):
    return (term[1:], True) if term.startswith('-') else (term, False)

def rank(scores, order=None):
    terms = _full_order(order if order is not None else scores['order'])
    records = scores['tasks']
    position = scores['position']

    def sort_key(k):
        out = []
        for term in terms:
            name, turned = _parse_term(term)
            v = _sort_value(records[k], name, position)
            out.append(-v if turned else v)
        return tuple(out)
    return sorted(records, key=sort_key)

def _full_order(order):
    terms = list(order)
    if not any((_parse_term(t)[0] == 'key' for t in terms)):
        terms.append('key')
    return terms

def _hours(minutes):
    return hours_text(minutes) + ' h'

def _show(record, term):
    v = record[term]
    if term == 'started':
        return 'started' if v else 'not started'
    if term == 'float_band':
        return record['band_label']
    if term in ('float', 'size'):
        return _hours(v)
    if term == 'unlock_hours':
        return _hours(Fraction(v, 100))
    if term == 'due_slack':
        return 'no due date' if v is None else _hours(v)
    if term == 'age':
        return plural(v, 'day')
    if term == 'importance':
        return _number_text(v)
    return str(v)

def _mark(record, field):
    return ' (suggested)' if field in record['suggested'] else ''

def reason_text(record, place, total=None):
    k = record['key']
    p = 'first' if place == 1 else 'number %d' % place
    if total is not None:
        p = "number %d of %d in the team's order" % (place, total)
    if record['started']:
        state = record['started_state']
        if state == 'with_reviewer':
            return '%s %s because: already with the reviewer.' % (k, p)
        if state == 'accepted':
            return '%s %s because: already accepted, waiting for the merge.' % (k, p)
        who = record['owner'] or 'its owner'
        return '%s %s because: already started by %s, %s left%s.' % (k, p, who, _hours(record['size']), _mark(record, 'estimate_hours'))
    if record['due_slack'] is None:
        due = 'no due date'
    elif record['due_slack'] >= 0:
        due = 'due %s (%s to spare)%s' % (record['due_text'], _hours(record['due_slack']), _mark(record, 'due'))
    else:
        due = 'due %s (%s late)%s' % (record['due_text'], _hours(-record['due_slack']), _mark(record, 'due'))
    return '%s %s because: float %s (%s), frees %s = %s, %d can start at once, importance %s%s, %s, waiting %s, %s of work%s.' % (k, p, _hours(record['float']), record['band_label'], plural(record['freed'], 'task'), _show(record, 'unlock_hours'), record['unlock_now'], _number_text(record['importance']), _mark(record, 'importance'), due, plural(record['age'], 'day'), _hours(record['size']), _mark(record, 'estimate_hours'))

def deciding_term(scores, a, b, order=None):
    records = scores['tasks']
    position = scores['position']
    for term in _full_order(order if order is not None else scores['order']):
        name, _ = _parse_term(term)
        if _sort_value(records[a], name, position) != _sort_value(records[b], name, position):
            return term
    return 'key'

def ahead_text(scores, a, b, order=None):
    term = deciding_term(scores, a, b, order)
    name, turned = _parse_term(term)
    if name == 'key':
        return 'Ahead of %s on key order.' % b
    label = TERM_NAMES[name]
    if turned:
        label = 'size (larger first)' if name == 'size' else label + ' (order turned round)'
    records = scores['tasks']
    return 'Ahead of %s on %s: %s against %s.' % (b, label, _show(records[a], name), _show(records[b], name))

def explain(scores, ranked, i, order=None):
    records = scores['tasks']
    key = ranked[i]
    record = records[key]
    other = ranked[i + 1] if i + 1 < len(ranked) else None
    terms = {t: record[t] for t in ('started', 'float', 'float_band', 'unlock_hours', 'unlock_now', 'importance', 'due_slack', 'age', 'size')}
    terms['unlock_hours'] = round(record['unlock_hours'] / 6000, 4)
    terms['float_hours'] = round(record['float'] / 60, 4)
    terms['freed'] = record['freed']
    return {'key': key, 'rank': i + 1, 'terms': terms, 'text': reason_text(record, i + 1), 'team_text': reason_text(record, i + 1, len(ranked)), 'ahead_of': other, 'ahead_of_next': None if other is None else ahead_text(scores, key, other, order)}

def explain_all(scores, ranked, order=None):
    return [explain(scores, ranked, i, order) for i in range(len(ranked))]
