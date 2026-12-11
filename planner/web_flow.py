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
from datetime import date, timedelta
from . import web_core
from .calendar_core import mins
from .report import esc
from .shapes import WEEKDAY_NAMES, natural_key
from .web_core import Page, clip, copy_button, date_of, dumps, empty, href, href_reviewer, href_task, idle_stretches, link_person, link_task, num, square
from .web_reviewers import day_text
DAY_W, WEEK_W, OFF_W = (46, 58, 8)
BAR_W, WEEK_LANE_H = (14, 64)
SQ, SQ_STEP, PER_ROW, MAX_ROWS = (9, 11, 4, 5)
HEAD_H, STRIP_H, LANE_PAD = (40, 5, 6)
NAME_W = 150
SHOW_HELD = 40
PRE_W = 74
LEVELS = ('months', 'weeks', 'days', 'tasks', 'hours')
LEVEL_SAID = {'months': 'a column a month', 'weeks': 'a column a week', 'days': 'a column a day', 'tasks': 'every task of a day, with its key', 'hours': 'a day cut into its working hours'}
MONTH_W, MONTH_BAR = (116, 22)
TBOX_W, TBOX_H, TSTEP_W, TSTEP_H, TPER = (62, 15, 65, 18, 3)
TDAY_W = TPER * TSTEP_W + 6
HOUR_W = TSTEP_W + 3
HEAD_T = 58
_MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')

def _num_ok(v):
    return isinstance(v, (int, float)) and (not isinstance(v, bool))

def _first_weekday(plan):
    names = list(WEEKDAY_NAMES)
    working = (plan.get('parameters') or {}).get('working_days') or (plan.get('axis') or {}).get('working_days') or ['Mon']
    idx = [names.index(d) for d in working if d in names] or [0]
    return next((i for i in idx if (i - 1) % 7 not in idx), idx[0])

def _plain(text):
    bits = str(text or '').split()
    if len(bits) >= 2 and bits[-1] in ('AM', 'PM'):
        bits = bits[:-2]
    return ' '.join(bits)

def own_hours(plan):
    axis = plan.get('axis') or {}
    pd = axis.get('minutes_per_day') or 0
    index = {d['date']: d.get('day', i) for i, d in enumerate(axis.get('days') or [])}
    out = {}
    for row in (plan.get('team') or {}).get('people') or []:
        if not isinstance(row, dict):
            continue
        h = row.get('hours_per_day')
        mine = pd if not _num_ok(h) else min(pd, int(mins(h)))
        out[row.get('id')] = (mine, {index[d] for d in row.get('days_off') or [] if d in index})
    return out

def worked_by_day(pd, hours, start, end):
    mine, off = hours
    out, d = ({}, int(start // pd))
    while d * pd < end:
        a, b = (max(start, d * pd), min(end, d * pd + mine))
        if b > a and d not in off:
            out[d] = out.get(d, 0) + (b - a)
        d += 1
    return out

def flow_facts(plan):
    axis = plan.get('axis') or {}
    pd, t0 = (axis.get('minutes_per_day'), axis.get('t0') or 0)
    sched = plan.get('schedule') or {}
    if not pd or not axis.get('days'):
        return None
    hours = own_hours(plan)

    def ds(m):
        return max(0, int(m // pd))

    def de(m):
        return max(0, int((m - 1) // pd))
    stasks = sched.get('tasks') or {}
    tasks = {}

    def row(k):
        if k not in tasks:
            st = stasks.get(k) or {}
            tasks[k] = {'by': st.get('owner'), 'w': None, 'wm': None, 'wt': '', 's': None, 'st': _plain(st.get('start_text')), 'rv': None, 'rd': None, 'rt': '', 'm': None, 'mm': None, 'mt': '', 'first': None, 'before': None, 'rs': None, 'pre': False, 'rm': None}
        return tasks[k]
    busy = {}

    def add(days, who, p):
        for d, m in worked_by_day(pd, hours.get(who, (pd, ())), p['start'], p['end']).items():
            days[d] = days.get(d, 0) + m
    for pid, dev in (sched.get('developers') or {}).items():
        days = busy.setdefault(pid, {})
        for p in dev.get('pieces') or []:
            if not (_num_ok(p.get('start')) and _num_ok(p.get('end'))):
                continue
            add(days, pid, p)
            k = p.get('task')
            if not k or (p.get('kind') or 'build') != 'build':
                continue
            t = row(k)
            if t['wm'] is None or p['end'] >= t['wm']:
                t['wm'], t['by'], t['wt'] = (p['end'], pid, _plain(p.get('end_text')))
            if t['first'] is None or p['start'] < t['first']['start']:
                t['first'] = p
    parts = sched.get('parts') or {}
    for part in parts.values():
        k, m = (part.get('task'), part.get('merged'))
        if k and _num_ok(m):
            t = row(k)
            if t['mm'] is None or m >= t['mm']:
                t['mm'], t['mt'] = (m, _plain(part.get('merged_text')))
    for k, st in stasks.items():
        if _num_ok(st.get('written')):
            t = row(k)
            t['wm'], t['wt'] = (st['written'], _plain(st.get('written_text')))
        if _num_ok(st.get('merged')):
            t = row(k)
            t['mm'], t['mt'] = (st['merged'], _plain(st.get('merged_text')))
    for k, t in tasks.items():
        st = stasks.get(k) or {}
        if t['first'] is None and st.get('start') is None and (t['wm'] is not None) and (t['wm'] <= t0):
            t['wm'], t['wt'], t['pre'] = (None, '', True)
    review = {}
    for rid, rv in (sched.get('reviewers') or {}).items():
        review.setdefault(rid, {})
        days = busy.setdefault(rid, {})
        for r in rv.get('reviews') or []:
            if not (_num_ok(r.get('start')) and _num_ok(r.get('end'))):
                continue
            add(days, rid, r)
            if r.get('returned'):
                continue
            k = (parts.get(r.get('part')) or {}).get('task') or str(r.get('part', '')).split('#')[0]
            if not k:
                continue
            t = row(k)
            if t['rs'] is None or r['start'] < t['rs']:
                t['rs'] = r['start']
            if t['rd'] is None or de(r['end']) >= t['rd']:
                t['rv'], t['rd'], t['rt'] = (rid, de(r['end']), _plain(r.get('end_text')))
                t['rm'] = r['end']
    for k, t in tasks.items():
        t['w'] = de(t['wm']) if t['wm'] is not None else None
        t['m'] = de(t['mm']) if t['mm'] is not None else None
        t['s'] = t['first']['start'] if t['first'] else (stasks.get(k) or {}).get('start')
        if not t['st'] and t['first']:
            t['st'] = _plain(t['first'].get('start_text'))
        cause = str((t['first'] or {}).get('cause') or '')
        if cause.startswith('build:'):
            prev = cause[6:].split('#')[0]
            t['before'] = prev if prev != k else None
        t.pop('first')
    write = {}
    for k in sorted(tasks, key=natural_key):
        t = tasks[k]
        if t['w'] is not None and t['by']:
            write.setdefault(t['by'], {}).setdefault(t['w'], []).append(k)
    for k in sorted(tasks, key=natural_key):
        t = tasks[k]
        if t['rd'] is not None:
            review.setdefault(t['rv'], {}).setdefault(t['rd'], []).append(k)
    for lanes in list(write.values()) + list(review.values()):
        for d in lanes:
            lanes[d].sort(key=lambda k: (tasks[k]['wm'] or 0, natural_key(k)))
    pre = sorted((k for k, t in tasks.items() if t['pre'] or (t['w'] is None and t['m'] is not None)), key=natural_key)
    ws = [t['w'] for t in tasks.values() if t['w'] is not None]
    ms = [t['m'] for t in tasks.values() if t['m'] is not None]
    rds = [t['rd'] for t in tasks.values() if t['rd'] is not None]
    last = max(ws + ms + rds + [len(axis['days']) - 1 if not (ws or ms) else 0])
    written, merged = ([0] * (last + 1), [0] * (last + 1))
    for d in ws:
        written[d] += 1
    for d in ms:
        merged[d] += 1
    for i in range(1, last + 1):
        written[i] += written[i - 1]
        merged[i] += merged[i - 1]

    def named(key, days):
        rec = sched.get(key)
        if isinstance(rec, dict) and rec.get('text'):
            return {'text': _plain(rec['text']), 'day': ds(rec['minute']) if _num_ok(rec.get('minute')) else max(days) if days else None}
        if not days:
            return None
        return {'text': day_text(plan, t0 + max(days) * pd), 'day': max(days)}
    return {'pd': pd, 't0': t0, 'last': last, 'tasks': tasks, 'write': write, 'review': review, 'busy': busy, 'pre': pre, 'written': written, 'merged': merged, 'all_written': named('all_written', ws), 'all_merged': named('all_merged', ms)}
FIRST_WORDS = {'review': 'reviews first, writes when no review waits', 'write': 'writes first, reviews when nothing can be written'}

def both_ways(plan):
    sched = plan.get('schedule') or {}
    return set(sched.get('developers') or {}) & set(sched.get('reviewers') or {})

def first_of(plan, pid):
    for row in (plan.get('team') or {}).get('people') or []:
        if isinstance(row, dict) and row.get('id') == pid and row.get('first'):
            return row['first']
    for row in (plan.get('parameters') or {}).get('reviewers') or []:
        if isinstance(row, dict) and row.get('id') == pid and row.get('first'):
            return row['first']
    return 'review'

def joined_lane(f, pid):
    out = {}
    for src in (f['write'].get(pid) or {}, f['review'].get(pid) or {}):
        for d, keys in src.items():
            out.setdefault(d, []).extend(keys)
    return out

def facts_of(ctx):
    return ctx.memo('flow.facts', lambda: flow_facts(ctx.plan))

def dates(ctx, f):

    def make():
        out = []
        for i in range(f['last'] + 1):
            iso = date_of(ctx.plan, f['t0'] + i * f['pd'])
            out.append(date.fromisoformat(iso))
        return out
    return ctx.memo('flow.dates', make)

def weeks_of(plan, days):
    first = _first_weekday(plan)
    out, key = ([], None)
    for i, d in enumerate(days):
        k = d - timedelta(days=(d.weekday() - first) % 7)
        if k != key:
            out.append([i, i])
            key = k
        else:
            out[-1][1] = i
    return [tuple(w) for w in out]

def dtext(plan, f, i):
    return day_text(plan, f['t0'] + i * f['pd'])

def short(d):
    return '%d %s' % (d.day, _MONTHS[d.month - 1])

def months_of(days):
    out = []
    for i, d in enumerate(days):
        if out and (days[out[-1][0]].year, days[out[-1][0]].month) == (d.year, d.month):
            out[-1][1] = i
        else:
            out.append([i, i])
    return [tuple(m) for m in out]

def hours_a_day(f):
    return max(1, int(math.ceil(f['pd'] / 60.0)))

def hour_of(f, minute):
    return max(0, int((minute - 1) % f['pd'] // 60))

def clock(start_text, minutes):
    bits = str(start_text or '9:00').split()
    try:
        h, m = (int(x) for x in bits[0].split(':')[:2])
    except (ValueError, IndexError):
        h, m = (9, 0)
    ampm = bits[1].upper() if len(bits) > 1 else ''
    if ampm == 'PM' and h != 12:
        h += 12
    elif ampm == 'AM' and h == 12:
        h = 0
    t = (h * 60 + m + int(minutes)) % (24 * 60)
    h, m = divmod(t, 60)
    if ampm:
        hh = h % 12 or 12
        return ('%d' % hh if not m else '%d:%02d' % (hh, m)) + (' AM' if h < 12 else ' PM')
    return '%02d:%02d' % (h, m)

def clock_span(start_text, a, b):

    def at(m):
        got = clock(start_text, m).split()
        if ':' not in got[0]:
            got[0] += ':00'
        return got
    ta, tb = (at(a), at(b))
    return '%s–%s' % (ta[0] if ta[1:] == tb[1:] else ' '.join(ta), ' '.join(tb))

def hm(m):
    h, m = divmod(int(round(m)), 60)
    return '%d min' % m if not h else '%d h' % h + (' %d min' % m if m else '')

def counts_at(f, i):
    i = max(0, min(i, f['last']))
    w, m = (f['written'][i], f['merged'][i])
    return (w, len(f['pre']) + w - m, m)

def person_counts(f, pid):
    n = f['last'] + 1
    out = {k: [0] * (n + 1) for k in ('written', 'waiting', 'merged', 'passed')}

    def mark(kind, d, by=1):
        out[kind][max(0, min(d, n))] += by
    for t in f['tasks'].values():
        if t['by'] == pid:
            pre = t['pre'] or (t['w'] is None and t['m'] is not None)
            if t['w'] is not None:
                mark('written', t['w'])
            if pre or t['w'] is not None:
                mark('waiting', 0 if pre else t['w'])
                if t['m'] is not None:
                    mark('merged', t['m'])
                    mark('waiting', t['m'], -1)
        if t['rv'] == pid and t['rd'] is not None:
            mark('passed', t['rd'])
    for k in out:
        for i in range(1, n):
            out[k][i] += out[k][i - 1]
        out[k] = out[k][:n]
    return out

def idle_of(ctx, f, pid):

    def make():
        plan, pd, t0 = (ctx.plan, f['pd'], f['t0'])
        dev = ((plan.get('schedule') or {}).get('developers') or {}).get(pid) or {}
        pieces = sorted((p for p in dev.get('pieces') or [] if _num_ok(p.get('start')) and _num_ok(p.get('end'))), key=lambda p: (p['start'], p['end']))
        graph = (plan.get('graph') or {}).get('tasks') or {}
        out = []
        for a, b in idle_stretches(plan, pid):
            lo = 0 if a <= t0 else int((a - 1) // pd) + 1
            hi = int(b // pd) - 1
            if hi < lo:
                da, db = (int(a // pd), int(b // pd))
                lo = hi = da if (da + 1) * pd - a >= b - db * pd else db
            if hi < lo:
                continue
            nxt = next((p for p in pieces if p['start'] >= b), None)
            k = (nxt or {}).get('task')
            n = sum((1 for q in (graph.get(k) or {}).get('preds') or [] if (f['tasks'].get(q) or {}).get('mm') is not None and f['tasks'][q]['mm'] > a))
            days = hi - lo + 1
            label = 'waiting, %s day%s: none of theirs can start yet' % (num(days), '' if days == 1 else 's')
            if n:
                label += ', waits for %s review%s' % (num(n), '' if n == 1 else 's')
            out.append((lo, hi, label, k))
        aw = (f['all_written'] or {}).get('day')
        if pieces and aw is not None:
            end = int((max((p['end'] for p in pieces)) - 1) // pd) + 1
            if end <= aw:
                out.append((end, aw, 'no task left', None))
        return out
    return ctx.memo('flow.idle:' + str(pid), make)

def why_of(plan, f, k):
    st = ((plan.get('schedule') or {}).get('tasks') or {}).get(k) or {}
    rec = st.get('why')
    if not isinstance(rec, dict) or not isinstance(rec.get('could'), dict):
        return None
    could = dict(rec['could'])
    could['text'] = _plain(could.get('text'))
    began = dict(rec.get('began') or {})
    began['text'] = _plain(began.get('text')) or f['tasks'].get(k, {}).get('st', '')
    return {'could': could, 'began': began, 'held_by': rec.get('held_by') or 'gate', 'before': rec.get('before')}

def why_sentence(plan, f, k):
    w = why_of(plan, f, k)
    if not w:
        return ''
    t = f['tasks'].get(k) or {}
    who = t.get('by') or ((plan.get('schedule') or {}).get('tasks') or {}).get(k, {}).get('owner') or 'Nobody named'
    c = w['could']
    if w['held_by'] == 'writer' and w.get('before'):
        a, b = (c.get('minute'), (w['began'] or {}).get('minute'))
        if _num_ok(a) and _num_ok(b) and (int(a // f['pd']) == int(b // f['pd'])) or (c['text'] and c['text'] == w['began']['text']):
            return 'Why then: %s finished %s earlier that day.' % (who, w['before'])
        return 'Why then: %s was on %s until %s; it could have started %s.' % (who, w['before'], w['began']['text'], c['text'])
    if w['held_by'] == 'calendar':
        return 'Why then: %s does not work until %s; it could have started %s.' % (who, w['began']['text'], c['text'])
    if c.get('event') == 'start' or not c.get('task'):
        return 'Why then: nothing before it holds it; it starts when %s is free.' % who
    verb = {'written': 'was written', 'merged': 'was merged', 'review': 'went into review'}.get(c.get('event'), 'was ' + str(c.get('event') or 'done'))
    by = ' by %s' % c['by'] if c.get('by') else ''
    return 'Why then: %s %s %s%s.' % (c['task'], verb, c['text'], by)

def opener(plan, f, k):
    w = why_of(plan, f, k)
    if w:
        if w['held_by'] == 'writer' and w.get('before'):
            return w['before']
        return w['could'].get('task')
    graph = (plan.get('graph') or {}).get('tasks') or {}
    preds = [q for q in (graph.get(k) or {}).get('preds') or [] if (f['tasks'].get(q) or {}).get('mm') is not None]
    if not preds:
        return None
    return max(preds, key=lambda q: (f['tasks'][q]['mm'], natural_key(q)))

def lets_start(plan, f, k):
    graph = (plan.get('graph') or {}).get('tasks') or {}
    succs = [s for s in (graph.get(k) or {}).get('succs') or [] if s in f['tasks']]
    if any((why_of(plan, f, s) for s in succs)):
        succs = [s for s in succs if opener(plan, f, s) == k]
    return sorted(succs, key=lambda s: (f['tasks'][s]['s'] if _num_ok(f['tasks'][s]['s']) else float('inf'), natural_key(s)))

def held_by_writer(plan, f):
    out = []
    pd = f['pd']
    for k, st in ((plan.get('schedule') or {}).get('tasks') or {}).items():
        rec = st.get('why') if isinstance(st, dict) else None
        if not isinstance(rec, dict) or rec.get('held_by') != 'writer':
            continue
        a = (rec.get('could') or {}).get('minute')
        b = (rec.get('began') or {}).get('minute')
        if _num_ok(a) and _num_ok(b) and (b > a) and (k in f['tasks']):
            out.append((k, Fraction(b - a, pd) if isinstance(a, int) and isinstance(b, int) else (b - a) / pd))
    out.sort(key=lambda r: (-r[1], natural_key(r[0])))
    return out

def middle(values):
    v = sorted(values)
    if not v:
        return 0
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2

def _wd(d):
    d = Fraction(d).limit_denominator(100) if not isinstance(d, Fraction) else d
    if d < 1:
        return 'under a working day'
    n = int(d + Fraction(1, 2))
    return '%s working day%s' % (num(n), '' if n == 1 else 's')

def review_wait(f, k):
    t = f['tasks'].get(k) or {}
    if t.get('rs') is None:
        return None
    since = t['wm'] if t.get('wm') is not None else f['t0']
    if t['rs'] <= since:
        return 0
    return Fraction(int(t['rs'] - since), int(f['pd'])) if isinstance(t['rs'], int) and isinstance(since, int) else (t['rs'] - since) / f['pd']

def _span_text(a, b):
    da, db = (a.split(), b.split())
    if len(da) > 2 and da[:-2] == db[:-2]:
        return '%s to %s' % (a, ' '.join(db[-2:]))
    return '%s to %s' % (a, b)

def task_moments(plan, k):
    parts = [p for pid, p in sorted(((plan.get('schedule') or {}).get('parts') or {}).items()) if isinstance(p, dict) and (p.get('task') or str(pid).split('#')[0]) == k]

    def pick(field, last=False):
        got = [p for p in parts if _num_ok(p.get(field)) and p.get(field + '_text')]
        return (max if last else min)(got, key=lambda p: p[field]) if got else None
    out = []
    p = pick('ready')
    if p:
        out.append(('Could start', p['ready_text'], None))
    a, b = (pick('start'), pick('handover', True))
    if a and b:
        out.append(('Writing', _span_text(a['start_text'], b['handover_text']), b.get('owner')))
    a, b = (pick('review_start'), pick('review_end', True))
    if a and b:
        out.append(('Review', _span_text(a['review_start_text'], b['review_end_text']), b.get('reviewer')))
    p = pick('merged', True)
    if p:
        out.append(('Merged', p['merged_text'], None))
    return out

def _int(text, default):
    try:
        return int(text)
    except (TypeError, ValueError):
        return default

def _day_from_iso(days, iso, default):
    if not iso:
        return default
    for i, d in enumerate(days):
        if d.isoformat() >= str(iso):
            return i
    return len(days) - 1 if days else default

def flow_page(ctx):
    title, sub = ('How it will go', 'Who does what, day by day.')
    if not ctx.plan.get('ok'):
        return Page(title, empty('No plan yet', 'Read a board from Data to see how it will go.'), subtitle=sub, active='flow')
    f = facts_of(ctx)
    if f is None or not (f['write'] or f['review']):
        return Page(title, empty('The plan holds no days', "Give the board a start date and working hours in Settings, and each person's work is drawn here day by day.", '<a class="btn" href="%s">Open Settings</a>' % href('/settings')), subtitle=sub, active='flow')
    days = dates(ctx, f)
    weeks = weeks_of(ctx.plan, days)
    q = ctx.query
    sel = q.get('task') if q.get('task') in f['tasks'] else None
    zoom = q.get('zoom') if q.get('zoom') in LEVELS else 'days'
    day = min(_day_from_iso(days, q.get('day'), 0), f['last'])
    at = _day_from_iso(days, q.get('from'), None) if q.get('from') else None
    view = _View(ctx, f, days, weeks, day, sel, zoom, at)
    body = [view.named(), view.held(), view.controls(), view.lanes()]
    return Page(title, ''.join(body), subtitle=sub, active='flow')

class _View:
    base, extra, only = ('/flow', {}, None)

    def __init__(self, ctx, f, days, weeks, day, sel, zoom, at, only=None, base=None, extra=None):
        self.ctx, self.f, self.days, self.weeks = (ctx, f, days, weeks)
        self.day, self.sel, self.zoom, self.at = (day, sel, zoom, at)
        self.plan = ctx.plan
        if only is not None:
            self.only, self.base, self.extra = (only, base or self.base, dict(extra or {}))
        self.own = ctx.memo('flow.hours', lambda: own_hours(ctx.plan))
        self._cache = {}
        self._sel_drawn = False
        self.pre_by = {}
        for k in f['pre']:
            by = f['tasks'][k]['by']
            self.pre_by[by] = self.pre_by.get(by, 0) + 1
        self.week_of = {}
        for n, (a, b) in enumerate(weeks):
            for i in range(a, b + 1):
                self.week_of[i] = n
        self.months = months_of(days)
        self.group = zoom in ('months', 'weeks')
        self.boxes = zoom in ('tasks', 'hours')
        self.head_h = HEAD_T if self.boxes else HEAD_H
        self.group_of = {}
        for n, (a, b) in enumerate(self.months if zoom == 'months' else weeks):
            for i in range(a, b + 1):
                self.group_of[i] = n
        self.hours = hours_a_day(f)
        self.day_n, self.hour_n = ({}, {})
        for t in f['tasks'].values():
            for d, m, kind, who in ((t['w'], t['wm'], 0, t['by']), (t['rd'], t['rm'], 1, t['rv'])):
                if d is None or (self.only is not None and who != self.only):
                    continue
                self.day_n.setdefault(d, [0, 0])[kind] += 1
                if m is not None:
                    self.hour_n.setdefault((d, hour_of(f, m)), [0, 0])[kind] += 1
        self.mine = person_counts(f, self.only) if self.only is not None else None
        self.marks = set()
        self.cols = self._columns()
        self.pos = {}

    def _columns(self):
        cols, x = ([], 0)
        if self.f['pre']:
            cols.append({'kind': 'pre', 'x': 0, 'w': PRE_W})
            x = PRE_W
        self.col_at = {}
        groups = self.months if self.zoom == 'months' else self.weeks
        day_w = {'days': DAY_W, 'tasks': TDAY_W, 'hours': HOUR_W * self.hours}.get(self.zoom)
        for a, b in groups:
            if a > self.f['last']:
                break
            b = min(b, self.f['last'])
            if self.group:
                for i in range(a, b + 1):
                    self.col_at[i] = len(cols)
                w = MONTH_W if self.zoom == 'months' else WEEK_W
                cols.append({'kind': 'week', 'a': a, 'b': b, 'x': x, 'w': w})
                x += w
                continue
            for i in range(a, b + 1):
                if cols and cols[-1]['kind'] == 'day' and ((self.days[i] - self.days[cols[-1]['a']]).days > 1):
                    cols.append({'kind': 'off', 'x': x, 'w': OFF_W})
                    x += OFF_W
                    self.marks.add('off')
                self.col_at[i] = len(cols)
                cols.append({'kind': 'day', 'a': i, 'b': i, 'x': x, 'w': day_w})
                x += day_w
        self.width = x
        self._first_day_col = next((c for c in cols if c['kind'] == 'day'), None)
        return cols

    def col_of(self, i):
        return self.col_at.get(i, len(self.cols) - 1)

    def day_x(self, i):
        c = self.cols[self.col_of(i)]
        if c['kind'] != 'week':
            return c['x'] + c['w'] - 1
        n = c['b'] - c['a'] + 1
        return c['x'] + int(round(c['w'] * (i - c['a'] + 1) / n)) - 1

    def link(self, **over):
        q = dict(self.extra)
        q.update({'zoom': None if self.zoom == 'days' else self.zoom, 'day': self.days[self.day].isoformat() if self.day else None, 'task': self.sel, 'held': self.ctx.query.get('held')})
        q.update(over)
        return href(self.base, **q)

    def figures(self, i):
        if self.mine is None:
            w, q, m = counts_at(self.f, i)
            return [('fl-w', w, 'written'), ('fl-q', q, 'waiting for review'), ('fl-m', m, 'merged')]
        i = max(0, min(i, self.f['last']))
        c, out = (self.mine, [])
        if self.only in self.f['write'] or c['waiting'][-1] or c['written'][-1]:
            out += [('fl-w', c['written'][i], 'written by them'), ('fl-q', c['waiting'][i], 'of theirs waiting for review'), ('fl-m', c['merged'][i], 'of theirs merged')]
        if self.only in self.f['review'] or c['passed'][-1]:
            out.append(('fl-p', c['passed'][i], 'passed by them'))
        return out or [('fl-w', 0, 'written by them')]

    def named(self):
        f = self.f
        aw, am = (f['all_written'], f['all_merged'])
        out = [web_core.pace_days(self.plan)]
        for label, gone, gapw in (('All code written', not aw, 'the plan writes no code'), ('All merged', not am, 'the plan merges nothing: name the reviewers in Settings')):
            if gone:
                out.append('<div class="fl-nd"><span class="fl-ndl">%s</span><span class="fl-ndv"><span class="fl-gap">%s</span></span></div>' % (esc(label), esc(gapw)))
        if f['pre']:
            out.append('<div class="fl-nd"><span class="fl-ndl">Already written</span><span class="fl-ndv">%s</span><span class="fl-gap">before the plan began, waiting for review</span></div>' % num(len(f['pre'])))
        return '<div class="fl-named">%s</div>' % ''.join(out)

    def held(self):
        rows = held_by_writer(self.plan, self.f)
        if not rows:
            return ''
        mid = middle([d for _k, d in rows])
        open_ = self.ctx.query.get('held') == 'writer'
        line = '<p class="fl-held"><b>%s of %s tasks</b> could start earlier than they do: the writer&#8217;s hands are full. The middle one waits %s. <a href="%s">%s</a></p>' % (num(len(rows)), num(len(self.f['tasks']) - len(self.f['pre'])), esc(_wd(mid)), self.link(held=None if open_ else 'writer'), 'Hide them' if open_ else 'See them')
        if not open_:
            return line
        items = ''.join(('<li>%s <span class="fl-by">waits %s for %s</span></li>' % ('<a href="%s">%s</a>' % (self.link(task=k, held='writer'), esc(k)), esc(_wd(d)), esc(self.f['tasks'][k]['by'] or 'a writer')) for k, d in rows[:SHOW_HELD]))
        more = '<p class="fl-by">The %s longest waits; %s more.</p>' % (num(SHOW_HELD), num(len(rows) - SHOW_HELD)) if len(rows) > SHOW_HELD else ''
        return '%s<ul class="fl-hl-list">%s</ul>%s' % (line, items, more)

    def controls(self):
        pos, last = (self.day, self.f['last'])
        prev_i = pos - 1 if pos > 0 else None
        next_i = pos + 1 if pos < last else None

        def step(i, word, rel):
            if i is None:
                return '<span class="btn fl-x" aria-disabled="true">%s</span>' % word
            return '<a class="btn fl-step" rel="%s" data-step="%s" href="%s">%s</a>' % (rel, '-1' if rel == 'prev' else '1', self.link(day=self.days[i].isoformat(), held=None), word)
        figs = '<div class="fl-figs" aria-live="polite"><p class="fl-when">By the end of <b id="fl-day">%s</b></p>%s</div>' % (esc(dtext(self.plan, self.f, self.day)), ''.join(('<p class="fl-fig"><span class="fl-fv" id="%s">%s</span> %s</p>' % (fid, num(n), esc(words)) for fid, n, words in self.figures(self.day))))
        bar = '<div class="fl-play">%s<button class="btn fl-go" id="fl-go" type="button" hidden aria-pressed="false">Play</button>%s<label class="vh" for="fl-slide">Day</label><input id="fl-slide" class="fl-slide" type="range" min="0" max="%d" value="%d" hidden></div>' % (step(prev_i, '&#8592; Day before', 'prev'), step(next_i, 'Day after &#8594;', 'next'), last, pos)
        return '<div class="fl-ctl">%s%s</div>' % (figs, bar)

    def _mine(self, pid, name, make):
        got = self._cache.setdefault(pid, {})
        if name not in got:
            got[name] = make()
        return got[name]

    def _work_of(self, pid):

        def make():
            s = self.plan.get('schedule') or {}
            parts = s.get('parts') or {}
            out = [('writes', p.get('task'), p) for p in ((s.get('developers') or {}).get(pid) or {}).get('pieces') or [] if _num_ok(p.get('start')) and _num_ok(p.get('end')) and (p['end'] > p['start'])]
            out += [('reviews', (parts.get(r.get('part')) or {}).get('task') or str(r.get('part', '')).split('#')[0], r) for r in ((s.get('reviewers') or {}).get(pid) or {}).get('reviews') or [] if _num_ok(r.get('start')) and _num_ok(r.get('end')) and (r['end'] > r['start'])]
            return sorted(out, key=lambda w: (w[2]['start'], w[2]['end'], w[0], str(w[1])))
        return self._mine(pid, 'work', make)

    def _work_by_day(self, pid):

        def make():
            out, pd = ({}, self.f['pd'])
            for w in self._work_of(pid):
                for d in range(int(w[2]['start'] // pd), int((w[2]['end'] - 1) // pd) + 1):
                    out.setdefault(d, []).append(w)
            return out
        return self._mine(pid, 'by day', make)

    def _hours(self, pid):
        return self.own.get(pid, (self.f['pd'], set()))

    def _worked(self, pid):

        def make():
            out = {}
            for kind, k, p in self._work_of(pid):
                if k not in self.f['tasks'] or (kind == 'writes' and (p.get('kind') or 'build') != 'build') or p.get('returned'):
                    continue
                days = worked_by_day(self.f['pd'], self._hours(pid), p['start'], p['end'])
                out.setdefault((kind, k), set()).update(days)
            return out
        return self._mine(pid, 'worked', make)

    def _in_progress(self, pid, role):

        def make():
            out, f = ({}, self.f)
            for (kind, k), days in self._worked(pid).items():
                if role != 'both' and kind != role:
                    continue
                t = f['tasks'][k]
                shown = (t['w'] if t['by'] == pid else None) if kind == 'writes' else t['rd'] if t['rv'] == pid else None
                for d in days:
                    if (shown is None or d < shown) and d <= f['last']:
                        out.setdefault(d, []).append((k, kind))
            for items in out.values():
                items.sort(key=lambda kk: (kk[1] != 'writes', natural_key(kk[0])))
            return out
        return self._mine(pid, 'progress:' + role, make)

    def _from_before(self, pid, kind, k, i):
        return any((d < i for d in self._worked(pid).get((kind, k), ())))

    def _stack(self, pid):

        def make():
            rows, ends = ({}, [])
            for _kind, _k, p in self._work_of(pid):
                n = next((i for i, e in enumerate(ends) if e <= p['start']), len(ends))
                if n == len(ends):
                    ends.append(p['end'])
                else:
                    ends[n] = p['end']
                rows[id(p)] = n
            return (rows, max(1, len(ends)))
        return self._mine(pid, 'stack', make)

    def _box_rows(self, lane, pid=None, role=None):
        if self.zoom == 'hours':
            return self._stack(pid)[1] if pid is not None else 1
        extra = self._in_progress(pid, role) if pid is not None else {}
        return max([1] + [int(math.ceil((len(lane.get(d, ())) + len(extra.get(d, ()))) / float(TPER))) for d in set(lane) | set(extra)])

    def _rows_for(self, lane, extra=None):
        extra = extra or {}
        most = max([len(lane.get(d, ())) + len(extra.get(d, ())) for d in set(lane) | set(extra)] + [1])
        return max(1, min(MAX_ROWS, int(math.ceil(most / PER_ROW))))

    def _kinds(self, pid, role):
        out = []
        if role != 'reviews':
            out.append(('writes', self.f['write'].get(pid) or {}))
        if role != 'writes':
            out.append(('reviews', self.f['review'].get(pid) or {}))
        return out

    def lanes(self):
        f, people = (self.f, self.ctx.people)
        writers = [p for p in people.devs if p in f['write'] or p in f['busy']]
        writers += sorted((p for p in f['write'] if p not in writers), key=natural_key)
        both = both_ways(self.plan)
        revs = sorted((r for r in f['review'] if f['review'][r] and r not in both), key=natural_key)
        lanes = [(p, 'both' if p in both else 'writes', joined_lane(f, p) if p in both else f['write'].get(p, {})) for p in writers]
        lanes += [(p, 'both', joined_lane(f, p)) for p in sorted(both, key=natural_key) if p not in writers]
        lanes += [(r, 'reviews', f['review'][r]) for r in revs]
        if self.only is not None:
            lanes = [ln for ln in lanes if ln[0] == self.only]
        self.week_max = 1
        if self.group:
            for pid, role, _lane in lanes:
                tot = {}
                for _kind, src in self._kinds(pid, role):
                    for d, keys in src.items():
                        tot[self.group_of.get(d)] = tot.get(self.group_of.get(d), 0) + len(keys)
                self.week_max = max([self.week_max] + list(tot.values()))
        y = self.head_h
        geo = []
        for n, (pid, role, lane) in enumerate(lanes):
            if role == 'reviews' and n and (lanes[n - 1][1] == 'writes'):
                y += 10
            if self.group:
                h = WEEK_LANE_H
            elif self.boxes:
                h = LANE_PAD * 2 + self._box_rows(lane, pid, role) * TSTEP_H + STRIP_H + 4
            else:
                h = LANE_PAD * 2 + self._rows_for(lane, self._in_progress(pid, role)) * SQ_STEP + STRIP_H + 4
            h = max(h, 96 if role == 'both' else 40)
            geo.append((pid, role, lane, y, h))
            y += h
        height = y + 4
        svg = [self._defs(), self._head(height)]
        names = []
        for pid, role, lane, y0, h in geo:
            svg.append(self._lane(pid, role, lane, y0, h))
            who = link_person(people, pid) if role != 'reviews' else '<a class="pl" href="%s">%s</a>' % (href_reviewer(pid), esc(pid))
            said = FIRST_WORDS.get(first_of(self.plan, pid), FIRST_WORDS['review']) if role == 'both' else role
            names.append('<li class="fl-nm" style="top:%dpx;height:%dpx">%s<span class="fl-role">%s</span></li>' % (y0, h, who, esc(said)))
        svg.append(self._arrows())
        svg.append('<rect id="fl-ph" class="fl-ph" x="%d" y="0" width="2" height="%d"/>' % (self.day_x(self.day), height))
        data = self._data(geo)
        by = {'months': 'month by month', 'weeks': 'week by week', 'hours': 'hour by hour'}.get(self.zoom, 'day by day')
        said = 'One lane a person; %s, with what is written and what is passed in it' % LEVEL_SAID[self.zoom] if self.group else 'One lane a person; a square a task in the %s it is written or passed' % ('hour' if self.zoom == 'hours' else 'day')
        pic = '<div class="fl-lanes"><ul class="fl-names" style="height:%dpx">%s</ul><div class="fl-box" id="fl-box" role="region" tabindex="0" aria-label="The team, %s"><svg id="fl-svg" width="%d" height="%d" viewBox="0 0 %d %d" role="group" aria-label="%s">%s</svg></div></div>' % (height, ''.join(names), by, self.width, height, self.width, height, said, ''.join(svg))
        panel = self.panel()
        return '<div class="fl-live" id="fl-live" data-zoom="%s"><div class="fl-top">%s%s</div><div class="fl-wrap">%s%s</div><script type="application/json" id="fl-data">%s</script></div>' % (self.zoom, self.zoom_ctl(), self.key(), '<div class="fl-left">%s</div>' % pic, panel, dumps(data).replace('<', '\\u003c'))

    def level_href(self, to, **over):
        return self.link(zoom=None if to == 'days' else to, **over)

    def zoom_ctl(self):
        n = LEVELS.index(self.zoom)

        def step(i, word, said):
            if not 0 <= i < len(LEVELS):
                return '<span class="btn fl-zb fl-x" aria-disabled="true">%s</span>' % word
            to = LEVELS[i]
            label = '%s: %s' % (said, LEVEL_SAID[to])
            return '<a class="btn fl-zb" data-zoom="%s" href="%s" title="%s" aria-label="%s">%s</a>' % (to, self.level_href(to), label, label, word)
        names = ''.join(('<li><a class="fl-zv%s" data-zoom="%s" href="%s" title="%s"%s>%s</a></li>' % (' fl-zon' if lv == self.zoom else '', lv, self.level_href(lv), LEVEL_SAID[lv], ' aria-current="true"' if lv == self.zoom else '', lv) for lv in LEVELS))
        return '<div class="fl-zoom" role="group" aria-label="Zoom">%s<div class="fl-zs"><label class="vh" for="fl-zr">Zoom level</label><input id="fl-zr" class="fl-zr" type="range" min="0" max="%d" step="1" value="%d" hidden><ol class="fl-zls">%s</ol></div>%s</div>' % (step(n - 1, '&#8722;', 'Zoom out'), len(LEVELS) - 1, n, names, step(n + 1, '+', 'Zoom in'))

    def key(self):
        m = self.marks
        sq_w, sq_r = (square('ready', 1, 1, 10), square('review', 1, 1, 10))
        out = []

        def one(cls, pic, words):
            out.append('<span class="%s">%s%s</span>' % (cls, pic, words))

        def svg(inner):
            return '<svg width="12" height="12" aria-hidden="true">%s</svg>' % inner
        if self.zoom == 'hours':
            if 'writes' in m:
                one('fl-k fl-w', svg(sq_w), 'writing, from its start to its end')
            if 'reviews' in m:
                one('fl-k fl-r', svg(sq_r), 'reviewing, from its start to its end')
            if m & {'writes', 'reviews'}:
                one('fl-k fl-w', svg(sq_w.replace('class="sq', 'class="fut sq')), 'after the day shown')
        elif not self.group:
            if 'writes' in m:
                one('fl-k fl-w', svg(sq_w), 'written')
            if 'reviews' in m:
                one('fl-k fl-r', svg(sq_r), 'passed review')
            if m & {'writes', 'reviews'}:
                one('fl-k fl-w', svg(sq_w.replace('class="sq', 'class="fut sq')), 'after the day shown')
            if 'prog' in m:
                one('', '<i class="fl-ki fl-kprog"></i>', 'worked on this day, handed in later')
            if 'more' in m:
                one('', '<b class="fl-kmore">+N</b>', 'more that day than fit')
        else:
            span = 'month' if self.zoom == 'months' else 'week'
            if 'writes' in m:
                one('', '<i class="fl-ki fl-kpw"></i>', 'written in the ' + span)
            if 'reviews' in m:
                one('', '<i class="fl-ki fl-kpr"></i>', 'passed in the ' + span)
            if m & {'writes', 'reviews'}:
                one('', '<i class="fl-ki fl-kfut"></i>', 'after the day shown')
        if 'cont' in m:
            one('', '<i class="fl-kcont">&#9656;</i>', 'one task over several days: on the side it carries on')
        if 'busy' in m:
            one('', '<i class="fl-ki fl-kw"></i>', 'bar: working' + (' (by the clock, in their own hours)' if 'clock' in m else ''))
        if 'wait' in m:
            one('', '<i class="fl-ki fl-kw fl-kwi"></i>', 'bar: waiting in their hours, nothing of theirs to do (point at a bar for the hours)')
        if 'idle' in m:
            one('', '<i class="fl-ki fl-kidle"></i>', 'waiting: none of theirs can start yet')
        if 'done' in m:
            one('', '<i class="fl-ki fl-kdone"></i>', 'no task left')
        if 'off' in m:
            one('', '<i class="fl-ki fl-koff"></i>', 'day off')
        return '<p class="fl-key">%s</p>' % ''.join(out)

    def _defs(self):
        return '<defs><pattern id="fl-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect class="fl-hb" width="6" height="6"/><line class="fl-hl" x1="0" y1="0" x2="0" y2="6"/></pattern><pattern id="fl-offp" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line class="fl-ol" x1="0" y1="0" x2="0" y2="4"/></pattern><pattern id="fl-pgw" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect class="fl-hb" width="4" height="4"/><line class="fl-pgl fl-pglw" x1="0" y1="0" x2="0" y2="4"/></pattern><pattern id="fl-pgr" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect class="fl-hb" width="4" height="4"/><line class="fl-pgl fl-pglr" x1="0" y1="0" x2="0" y2="4"/></pattern><marker id="fl-ah" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path class="fl-am" d="M0 0L8 4L0 8Z"/></marker></defs>'

    def _head(self, height):
        out, prev_week = ([], None)
        for c in self.cols:
            if c['kind'] == 'pre':
                out.append('<rect class="fl-pre" x="0" y="0" width="%d" height="%d"/><text class="fl-h1" x="4" y="14">Already</text><text class="fl-h2" x="4" y="32">written</text>' % (c['w'] - 2, height))
                continue
            if c['kind'] == 'off':
                out.append('<rect class="fl-off" x="%d" y="%d" width="%d" height="%d"/>' % (c['x'], self.head_h - 4, c['w'], height - self.head_h + 4))
                continue
            d = self.days[c['a']]
            new_year = c['a'] == 0 or d.year != self.days[c['a'] - 1].year
            if c['kind'] == 'week':
                month = self.zoom == 'months'
                name = '%s %d' % (_MONTHS[d.month - 1], d.year) if month else short(d)
                out.append('<a href="%s" class="fl-wk" data-zoom="%s" data-from="%s"><title>Zoom in on %s</title><rect class="fl-wkb" x="%d" y="0" width="%d" height="%d"/><text class="fl-h1" x="%d" y="14">%s</text><text class="fl-h2%s" x="%d" y="32">%s</text></a>' % (self.zoom_href(c['a']), self.inner(), d.isoformat(), esc(name if month else 'the week of ' + name), c['x'], c['w'], self.head_h - 2, c['x'] + 3, esc(_MONTHS[d.month - 1] if month else short(d)), ' fl-hd' if c['a'] <= self.day <= c['b'] else '', c['x'] + 3, d.year if month or new_year else 'week'))
                continue
            wk = self.week_of[c['a']]
            hd = ' fl-hd' if c['a'] == self.day else ''
            at = ' id="fl-at"' if c['a'] == self.at else ''
            name = '%s %d' % (WEEKDAY_NAMES[d.weekday()][:2], d.day)
            squeeze = ''
            if self.zoom == 'tasks' or (self.zoom == 'days' and (c is self._first_day_col or d.month != self.days[c['a'] - 1].month)):
                name += ' ' + _MONTHS[d.month - 1]
                if self.zoom == 'days':
                    squeeze = ' textLength="%d" lengthAdjust="spacingAndGlyphs"' % (DAY_W - 6)
            if self.zoom == 'hours':
                nw, nr = self.day_n.get(c['a'], (0, 0))
                out.append('<text class="fl-h1%s"%s x="%d" y="14">%s %s%s: %s</text>' % (hd, at, c['x'] + 3, name, _MONTHS[d.month - 1], ' %d' % d.year if new_year else '', self._nums(nw, nr)))
                for h in range(self.hours):
                    hx = c['x'] + h * HOUR_W
                    hw, hr = self.hour_n.get((c['a'], h), (0, 0))
                    out.append('<line class="fl-hr" x1="%d" y1="20" x2="%d" y2="%d"/><text class="fl-h2" x="%d" y="32">%s</text><text class="fl-h3" x="%d" y="50">%s</text>' % (hx, hx, height, hx + 3, esc(clock((self.plan.get('axis') or {}).get('day_start'), h * 60)), hx + 3, self._nums(hw, hr, short_=True)))
                continue
            if wk != prev_week:
                out.append('<text class="fl-h1" x="%d" y="14">Week of %s%s</text>' % (c['x'] + 3, esc(short(d)), ' %d' % d.year if wk == 0 or d.year != self.days[self.weeks[wk - 1][0]].year else ''))
                prev_week = wk
            out.append('<a href="%s" class="fl-dh" data-zoom="%s" data-from="%s"><title>Zoom in on %s</title><text class="fl-h2%s"%s x="%d" y="32"%s>%s</text></a>' % (self.zoom_href(c['a']), self.inner(), d.isoformat(), esc(short(d)), hd, at, c['x'] + 3, squeeze, name))
            if self.zoom == 'tasks':
                nw, nr = self.day_n.get(c['a'], (0, 0))
                out.append('<text class="fl-h3" x="%d" y="50">%s</text>' % (c['x'] + 3, self._nums(nw, nr)))
        return ''.join(out)

    @staticmethod
    def _nums(nw, nr, short_=False):
        if not (nw or nr):
            return '' if short_ else 'nothing'
        bits = []
        if nw:
            bits.append('<tspan class="fl-nw">%s%s</tspan>' % (num(nw), '' if short_ else ' written'))
        if nr:
            bits.append('<tspan class="fl-nr">%s%s</tspan>' % (num(nr), '' if short_ else ' passed'))
        return ' &#183; '.join(bits)

    def inner(self):
        n = LEVELS.index(self.zoom)
        return LEVELS[min(n + 1, len(LEVELS) - 1)]

    def zoom_href(self, a, to=None):
        return self.level_href(to or self.inner(), **{'from': self.days[a].isoformat()}) + '#fl-at'

    def week_href(self, a):
        return self.zoom_href(a)

    def _lane(self, pid, role, lane, y0, h):
        f = self.f
        out = ['<rect class="fl-lb" x="0" y="%d" width="%d" height="%d"/>' % (y0, self.width, h - 2)]
        strip_y = y0 + h - STRIP_H - 4
        busy = f['busy'].get(pid) or {}
        idle = idle_of(self.ctx, f, pid) if role in ('writes', 'both') else []
        idle_days = {}
        for a, b, label, _k in idle:
            for i in range(a, b + 1):
                idle_days[i] = label
        for c in self.cols:
            if c['kind'] == 'off':
                continue
            x = c['x']
            if c['kind'] == 'pre':
                n = self.pre_by.get(pid, 0) if role != 'reviews' else 0
                if n:
                    out.append('<a href="%s"><title>%s written before the plan began, waiting for review</title><text class="fl-pn" x="%d" y="%d">%s</text><text class="fl-h2" x="%d" y="%d">waiting</text></a>' % (href('/tasks', state='review', who=pid), num(n), x + 4, y0 + 18, num(n), x + 4, y0 + 31))
                continue
            if c['kind'] == 'week':
                share_idle = sum((1 for i in range(c['a'], c['b'] + 1) if i in idle_days and idle_days[i] != 'no task left'))
                if share_idle * 2 >= c['b'] - c['a'] + 1 and share_idle:
                    out.append('<rect class="fl-idle" x="%d" y="%d" width="%d" height="%d"/>' % (x + 2, y0 + 3, c['w'] - 4, h - STRIP_H - 10))
                    self.marks.add('idle')
                if any((i in busy for i in range(c['a'], c['b'] + 1))):
                    out.append('<rect class="fl-busy" x="%d" y="%d" width="%d" height="%d"/>' % (x + 1, strip_y, c['w'] - 2, STRIP_H))
                    self.marks.add('busy')
                out.append(self._week_parts(pid, role, c, y0, h))
                continue
            i = c['a']
            if i in idle_days and (not busy.get(i)):
                out.append('<rect class="fl-strip-idle" x="%d" y="%d" width="%d" height="%d"/>' % (x, strip_y, c['w'], STRIP_H))
                self.marks.add('idle')
            elif busy.get(i):
                out.append(self._day_strip(pid, role, i, x, c['w'], strip_y))
            keys = lane.get(i, [])
            if self.boxes:
                out.append(self._boxes(pid, role, keys, i, x, y0))
                continue
            room = MAX_ROWS * PER_ROW
            wrote = set((f['write'].get(pid) or {}).get(i, [])) if role != 'reviews' else ()
            items = [(k, 'writes' if k in wrote else 'reviews', False) for k in keys]
            items += [(k, kind, True) for k, kind in self._in_progress(pid, role).get(i, ())]
            shown = items if len(items) <= room else items[:room - PER_ROW]
            for n, (k, kind, prog) in enumerate(shown):
                sx = x + 2 + n % PER_ROW * SQ_STEP
                sy = y0 + LANE_PAD + n // PER_ROW * SQ_STEP
                self.marks.add('prog' if prog else kind)
                out.append(self._sq(k, sx, sy, i, kind, pid, prog=prog, cont=(self._from_before(pid, kind, k, i), False)))
            hid = [(k, kind) for k, kind, prog in items[len(shown):] if not prog]
            if hid:
                nw = sum((1 for _k, kind in hid if kind == 'writes'))
                out.append(self._more(nw, len(hid) - nw, x + 2, y0 + LANE_PAD + len(shown) // PER_ROW * SQ_STEP + SQ))
        for a, b, label, k in idle:
            ca = [c for c in self.cols if c['kind'] == 'day' and a <= c['a'] <= b]
            if not ca:
                continue
            x0, x1 = (ca[0]['x'], ca[-1]['x'] + ca[-1]['w'])
            cls = 'fl-done' if k is None and label == 'no task left' else 'fl-idle'
            self.marks.add('done' if cls == 'fl-done' else 'idle')
            out.append('<g class="fl-ib" data-who="%s"><title>%s</title><rect class="%s" x="%d" y="%d" width="%d" height="%d" rx="3"/>' % (esc(pid), esc(label), cls, x0 + 1, y0 + 3, x1 - x0 - 2, h - STRIP_H - 12))
            if x1 - x0 > 60:
                fit = max(4, int((x1 - x0 - 10) / 6.2))
                out.append('<text class="fl-it" x="%d" y="%d">%s</text>' % (x0 + 6, y0 + (h - STRIP_H) / 2 + 2, esc(clip(label, fit))))
            out.append('</g>')
        return ''.join(out)

    def _boxes(self, pid, role, keys, i, x, y0):
        if self.zoom == 'hours':
            return self._timeline(pid, role, i, x, y0)
        wrote = set((self.f['write'].get(pid) or {}).get(i, [])) if role != 'reviews' else set()
        items, seen = ([], set())
        for k in keys:
            items.append((k, 'reviews' if k in seen or k not in wrote else 'writes', False))
            seen.add(k)
        items += [(k, kind, True) for k, kind in self._in_progress(pid, role).get(i, ())]
        out = []
        for n, (k, kind, prog) in enumerate(items):
            sx = x + 3 + n % TPER * TSTEP_W
            sy = y0 + LANE_PAD + n // TPER * TSTEP_H
            self.marks.add('prog' if prog else kind)
            out.append(self._sq(k, sx, sy, i, kind, pid, TBOX_W, TBOX_H, prog=prog, cont=(self._from_before(pid, kind, k, i), False)))
        return ''.join(out)

    def _timeline(self, pid, role, i, x, y0):
        pd = self.f['pd']
        mine, off = self._hours(pid)
        if i in off:
            return ''
        lo, hi = (i * pd, i * pd + mine)
        rows = self._stack(pid)[0]
        out = []
        for kind, k, p in self._work_by_day(pid).get(i, ()):
            a, b = (max(p['start'], lo), min(p['end'], hi))
            if b <= a or k not in self.f['tasks'] or (role != 'both' and kind != role):
                continue
            w = max(2.0, (b - a) / 60.0 * HOUR_W - 1)
            self.marks.add(kind)
            out.append(self._sq(k, int(round(x + (a - lo) / 60.0 * HOUR_W)), y0 + LANE_PAD + rows.get(id(p), 0) * TSTEP_H, i, kind, pid, int(round(w)), TBOX_H, piece=p, cont=(p['start'] < a, p['end'] > b)))
        return ''.join(out)

    def _last_end(self, pid):

        def make():
            work = self._work_of(pid)
            return max((p['end'] for _kind, _k, p in work)) if work else None
        return self._mine(pid, 'last', make)

    def _day_spans(self, pid, i, lo, hi):
        out = []
        for a, b in sorted(((p['start'], p['end']) for _kind, _k, p in self._work_by_day(pid).get(i, ()))):
            a, b = (max(a, lo), min(b, hi))
            if b <= a:
                continue
            if out and a <= out[-1][1]:
                out[-1][1] = max(out[-1][1], b)
            else:
                out.append([a, b])
        return out

    def _day_strip(self, pid, role, i, x, w, y):
        pd, t0 = (self.f['pd'], self.f['t0'])
        mine, _off = self._hours(pid)
        day0 = i * pd
        lo, hi = (day0 + (t0 if i == 0 else 0), day0 + mine)
        end = self._last_end(pid)
        if end is not None and lo < end < hi:
            hi = end
        spans = self._day_spans(pid, i, lo, hi)
        if not spans:
            return ''
        waits, at = ([], lo)
        for a, b in spans:
            if a > at:
                waits.append((at, a))
            at = b
        if hi > at:
            waits.append((at, hi))
        x0, per = (x, HOUR_W / 60.0) if self.zoom == 'hours' else (x + 1, (w - 2) / float(pd))
        rects = []
        for cls, parts in (('fl-strip-idle', waits), ('fl-busy', spans)):
            for a, b in parts:
                sx, sw = (x0 + (a - day0) * per, (b - a) * per)
                if cls == 'fl-busy' and sw < 2:
                    sw = 2.0
                    sx = min(sx, x0 + (hi - day0) * per - sw)
                elif sw < 0.5:
                    continue
                rects.append('<rect class="%s" x="%.1f" y="%d" width="%.1f" height="%d"/>' % (cls, sx, y, sw, STRIP_H))
        self.marks.update(('busy', 'clock'))
        if not waits:
            return ''.join(rects)
        self.marks.add('wait')
        start = (self.plan.get('axis') or {}).get('day_start')
        shown = ', '.join((clock_span(start, a - day0, b - day0) for a, b in spans[:6]))
        if len(spans) > 6:
            shown += ' and %s more' % num(len(spans) - 6)
        why = {'writes': 'none of theirs could start', 'reviews': 'no review waited for them'}.get(role, 'nothing to write or review')
        said = '%s: worked %s (%s), waited %s: %s' % (dtext(self.plan, self.f, i), hm(sum((b - a for a, b in spans))), shown, hm(sum((b - a for a, b in waits))), why)
        return '<g class="fl-ds" data-who="%s"><title>%s</title>%s</g>' % (esc(pid), esc(said), ''.join(rects))

    def _more(self, nw, nr, x, y):
        self.marks.add('more')
        said = ' and '.join((p for p in ('%s written' % num(nw) if nw else '', '%s passed' % num(nr) if nr else '') if p))
        bits = []
        if nw:
            bits.append('<tspan class="fl-mw">+%s</tspan>' % num(nw))
        if nr:
            bits.append('<tspan class="fl-mr"%s>+%s</tspan>' % (' dx="4"' if nw else '', num(nr)))
        return '<text class="fl-more" x="%d" y="%d"><title>%s more that day</title>%s</text>' % (x, y, said, ''.join(bits))

    def _week_parts(self, pid, role, c, y0, h):
        a, b, x = (c['a'], c['b'], c['x'])
        bw = MONTH_BAR if self.zoom == 'months' else BAR_W
        base = y0 + h - STRIP_H - 8
        scale = (base - (y0 + 6)) / float(self.week_max)
        out, said, labels, cum = ([], [], [], 0)
        for kind, src in self._kinds(pid, role):
            per = [(i, len(src.get(i, []))) for i in range(a, b + 1) if src.get(i)]
            n = sum((v for _i, v in per))
            if not n:
                continue
            done = sum((v for i, v in per if i <= self.day))
            k = kind[0]
            top, hgt = (base - (cum + n) * scale, n * scale)
            fh = done * scale
            out.append('<rect class="fl-po fl-p%s" x="%d" y="%.1f" width="%d" height="%.1f"/><rect class="fl-pf fl-p%s" data-k="%s" data-n="%d" data-of="%d" data-days="%s" data-base="%.1f" data-s="%.4f" x="%d" y="%.1f" width="%d" height="%.1f"/>' % (k, x + 4, top, bw, hgt, k, k, done, n, ' '.join(('%d:%d' % p for p in per)), base - cum * scale, scale, x + 4, base - cum * scale - fh, bw, fh))
            labels.append((k, n))
            said.append('%s %s' % (num(n), 'written' if kind == 'writes' else 'passed'))
            self.marks.add(kind)
            cum += n
        if not out:
            return ''
        month = self.zoom == 'months'
        for row, (k, n) in enumerate(reversed(labels)):
            out.append('<text class="fl-wn fl-n%s" x="%d" y="%d">%s%s</text>' % (k, x + bw + 7, y0 + 16 + row * 14, num(n), (' written' if k == 'w' else ' passed') if month else ''))
        d = self.days[a]
        return '<a class="fl-wkl" href="%s" data-zoom="%s" data-from="%s" data-who="%s"><title>%s: %s. Press to zoom in on it.</title>%s</a>' % (self.week_href(a), self.inner(), d.isoformat(), esc(pid), esc('%s %d' % (_MONTHS[d.month - 1], d.year) if month else 'Week of ' + short(d)), esc(' and '.join(said)), ''.join(out))

    def _said(self, k, role, piece, prog, cont):
        t = self.f['tasks'][k]
        done = t['rt'] if role == 'reviews' else t['wt']
        if piece is not None:
            if role == 'reviews':
                what = 'review, sent back' if piece.get('returned') else 'reviewing'
            else:
                what = 'writing' if (piece.get('kind') or 'build') == 'build' else 'fixing'
            if piece.get('start_text') and piece.get('end_text'):
                return '%s, %s %s' % (k, what, _span_text(piece['start_text'], piece['end_text']))
            return '%s, %s' % (k, what)
        if prog:
            return '%s, worked on this day; %s %s' % (k, 'passed' if role == 'reviews' else 'written', done or 'later')
        return '%s, %s %s' % (k, 'passed' if role == 'reviews' else 'written', done)

    def _sq(self, k, x, y, i, role, pid, w=SQ, h=SQ, piece=None, cont=(False, False), prog=False):
        t = self.f['tasks'][k]
        state = 'review' if role == 'reviews' else 'ready'
        said = self._said(k, role, piece, prog, cont)
        if not prog:
            self.pos.setdefault(k, {})[role] = (x, y, w, h)
        ring = ''
        if k == self.sel:
            ring = '<rect class="fl-ring" x="%d" y="%d" width="%d" height="%d" rx="2"/>' % (x - 2, y - 2, w + 4, h + 4)
            if not prog and (not self._sel_drawn) and (role == 'writes' or t['w'] is None):
                ring = ring.replace('<rect ', '<rect id="fl-sel" ', 1)
                self._sel_drawn = True
        if w == SQ:
            pic = square(state, x, y, SQ, label=said)
        else:
            fit = int((w - 6) / 6.0)
            key = '' if fit < 4 else k if len(k) <= fit else '…' + k[-(fit - 1):]
            pic = '<rect class="sq" x="%d" y="%d" width="%d" height="%d" rx="2"><title>%s</title></rect>%s' % (x, y, w, h, esc(said), '<text class="fl-kt" x="%d" y="%d">%s</text>' % (x + 3, y + h - 4, esc(key)) if key else '')
        tip = 5 if w != SQ else 3
        if cont[0]:
            pic += '<path class="fl-cont" d="M%d %dl-%d %.1fl%d %.1f"/>' % (x, y, tip, h / 2.0, tip, h / 2.0)
        if cont[1]:
            pic += '<path class="fl-cont" d="M%d %dl%d %.1fl-%d %.1f"/>' % (x + w, y, tip, h / 2.0, tip, h / 2.0)
        if any(cont):
            self.marks.add('cont')
        return '<a class="fl-k fl-%s%s%s" href="%s" data-key="%s" data-who="%s" data-d="%d">%s%s</a>' % (role[0], ' fl-prog' if prog else '', ' fut' if i > self.day else '', self.link(task=k) + '#fl-sel', esc(k), esc(pid), i, pic, ring)

    def _arrows(self):
        k = self.sel
        if not k or k not in self.pos:
            return '<g id="fl-arrows"></g>'
        out = []
        me = self.pos[k].get('writes') or self.pos[k].get('reviews')

        def line(a, b, cls):
            out.append('<line class="%s" x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" marker-end="url(#fl-ah)"/>' % (cls, a[0] + a[2] / 2.0, a[1] + a[3] / 2.0, b[0] + b[2] / 2.0, b[1] + b[3] / 2.0))
        src = opener(self.plan, self.f, k)
        if src and src in self.pos:
            p = self.pos[src].get('writes') or self.pos[src].get('reviews')
            line(p, me, 'fl-a1')
        for s in lets_start(self.plan, self.f, k):
            if s in self.pos and 'writes' in self.pos[s]:
                line(me, self.pos[s]['writes'], 'fl-a2')
        if 'reviews' in self.pos[k] and 'writes' in self.pos[k]:
            line(me, self.pos[k]['reviews'], 'fl-a3')
        rv = self.pos[k].get('reviews')
        if rv:
            out.append('<rect class="fl-ring" x="%d" y="%d" width="%d" height="%d" rx="2"/>' % (rv[0] - 2, rv[1] - 2, rv[2] + 4, rv[3] + 4))
        return '<g id="fl-arrows">%s</g>' % ''.join(out)

    def _data(self, geo):
        cols, ids = ([], [fid for fid, _n, _w in self.figures(0)])
        for i in range(self.f['last'] + 1):
            cols.append([i, self.day_x(i), dtext(self.plan, self.f, i), self.days[i].isoformat(), [n for _fid, n, _w in self.figures(i)]])
        at = self.at
        if at is None and self.sel:
            t = self.f['tasks'][self.sel]
            at = t['w'] if t['w'] is not None else t['rd']
        return {'cols': cols, 'ids': ids, 'at': at if at is not None else self.day}

    def panel(self):
        k = self.sel
        if not k:
            return '<aside class="fl-panel" id="fl-panel" aria-live="polite"><p class="fl-hint">Press a square to see why it starts on its day.</p></aside>'
        plan, f = (self.plan, self.f)
        t = f['tasks'][k]
        title = ((plan.get('graph') or {}).get('tasks') or {}).get(k, {}).get('title') or ''
        who = t.get('by') or ((plan.get('schedule') or {}).get('tasks') or {}).get(k, {}).get('owner')
        lines = []
        if who and t['st']:
            lines.append('<p class="fl-say">%s starts %s %s.</p>' % (esc(who), link_task(k), esc(t['st'])))
        elif t['w'] is None and t['rd'] is not None:
            lines.append('<p class="fl-say">%s is written already; it waits for review.</p>' % link_task(k))
        wait = review_wait(f, k)
        why = why_sentence(plan, f, k)
        if why:
            lines.append('<p class="fl-why">%s</p>' % esc(why))
        else:
            graph = (plan.get('graph') or {}).get('tasks') or {}
            before = [q for q in (graph.get(k) or {}).get('preds') or [] if q in f['tasks']]
            if before:
                last = opener(plan, f, k)
                lines.append('<p class="fl-why">Before it: %s, the last merged %s.</p>' % (', '.join((link_task(q) for q in sorted(before, key=natural_key)[:6])) + (' and %s more' % num(len(before) - 6) if len(before) > 6 else ''), esc(f['tasks'][last]['mt']) if last and f['tasks'][last]['mt'] else 'on a day the plan does not hold'))
            lines.append('<p class="fl-note">The plan does not yet record what let it start; planning again with the new start rule adds it.</p>')
        other = web_core.review_by_another(plan, k)
        if other:
            lines.append('<p class="fl-why">%s</p>' % esc(other))
        if wait is not None and wait > 1:
            lines.append('<p class="fl-rw">Then it waits <b>%s</b> for review.</p>' % esc(_wd(wait)))
        moments = task_moments(plan, k)
        if moments:

            def by(label, who):
                if not who:
                    return ''
                return ', by ' + (link_person(self.ctx.people, who) if label == 'Writing' else '<a href="%s">%s</a>' % (href_reviewer(who), esc(who)))
            lines.append('<dl class="fl-times">%s</dl>' % ''.join(('<dt>%s</dt><dd>%s%s</dd>' % (esc(label), esc(text), by(label, who)) for label, text, who in moments)))
        elif t['wt'] or t['rt'] or t['mt']:
            facts = []
            if t['wt']:
                facts.append('written %s' % esc(t['wt']))
            if t['rt']:
                facts.append('reviewed %s by <a href="%s">%s</a>' % (esc(t['rt']), href_reviewer(t['rv']), esc(t['rv'])))
            if t['mt']:
                facts.append('merged %s' % esc(t['mt']))
            said = '; '.join(facts)
            lines.append('<p class="fl-facts">%s.</p>' % (said[0].upper() + said[1:]))
        back = opener(plan, f, k)
        fwd = lets_start(plan, f, k)
        fwd = fwd[0] if fwd else None

        def walk(to, word, rel):
            if not to:
                return '<span class="btn fl-x" aria-disabled="true">%s</span>' % word
            return '<a class="btn fl-walk" rel="%s" href="%s">%s</a>' % (rel, self.link(task=to) + '#fl-sel', word)
        lines.append('<p class="fl-btns">%s%s</p>' % (walk(back, '&#8592; Why', 'prev'), walk(fwd, 'Then &#8594;', 'next')))
        lines.append('<p class="fl-links"><a href="%s">Open the task&#8217;s page</a> %s <a href="%s">Close</a></p>' % (href_task(k), copy_button(k, 'Copy key', 'Copied %s' % k), self.link(task=None)))
        return '<aside class="fl-panel" id="fl-panel" aria-live="polite"><p class="fl-pk">%s</p><p class="fl-pt">%s</p>%s</aside>' % (link_task(k), esc(clip(title, 120)), ''.join(lines))
CSS = '\n.fl-named{display:flex;gap:var(--sp-md) var(--sp-2xl);flex-wrap:wrap;align-items:baseline}\n.fl-nd{display:flex;flex-direction:column;gap:var(--sp-hair)}\n.fl-ndl{font:var(--w-mid) var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink2)}\n.fl-ndv{font:var(--w-bold) var(--type-panel)/var(--lh-title) var(--sans);color:var(--ink)}\n.fl-gap{font:var(--w-body) var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink2)}\n.fl-ctl{display:flex;gap:var(--sp-md) var(--sp-xl);flex-wrap:wrap;align-items:center;justify-content:space-between;\n  background:var(--card);border:var(--bw-hair) solid var(--rule);border-radius:var(--r-box);padding:var(--sp-m) var(--sp-lg)}\n.fl-figs{display:flex;gap:var(--sp-xs) var(--sp-xl);flex-wrap:wrap;align-items:baseline}\n.fl-figs p{margin:0}\n.fl-when{font-size:var(--type-floor);color:var(--ink2);flex:1 1 100%}\n.fl-when b{color:var(--ink)}\n.fl-fig{font-size:var(--type-floor);color:var(--ink2)}\n.fl-fv{font:var(--w-bold) var(--type-panel)/1.1 var(--sans);color:var(--ink);font-variant-numeric:tabular-nums;margin-right:var(--sp-xs)}\n.fl-play{display:flex;gap:var(--sp-sm);align-items:center;flex-wrap:wrap;flex:1 1 22rem;justify-content:flex-end}\n.fl-slide{flex:1 1 12rem;min-width:10rem;accent-color:var(--accent)}\n.fl-x{opacity:.45;cursor:default}\n.fl-key{display:flex;gap:var(--sp-xs) var(--sp-lg);flex-wrap:wrap;margin:0 0 var(--sp-sm);font-size:var(--type-floor);color:var(--ink2)}\n.fl-key span{display:inline-flex;gap:var(--sp-xs);align-items:center}\n.fl-ki{display:inline-block;width:1.1rem;height:.7rem;border-radius:2px}\n.fl-kw{background:var(--good);height:.35rem}\n.fl-kw.fl-kwi{background:var(--warn)}\n.fl-cont{fill:var(--ink)}\n.fl-kcont{font-style:normal;font-weight:700;color:var(--ink)}\n.fl-pgl{stroke-width:2.5}\n.fl-pglw{stroke:color-mix(in srgb,var(--accent) 55%,var(--card))}\n.fl-pglr{stroke:color-mix(in srgb,var(--warn) 60%,var(--card))}\n.fl-k.fl-w.fl-prog .sq{fill:url(#fl-pgw);stroke:var(--accent);stroke-width:1;stroke-dasharray:3 2}\n.fl-k.fl-r.fl-prog .sq{fill:url(#fl-pgr);stroke:var(--warn);stroke-width:1;stroke-dasharray:3 2}\n.fl-prog .fl-kt{fill:var(--ink)}\n.fl-kprog{background:repeating-linear-gradient(135deg,color-mix(in srgb,var(--accent) 55%,var(--card)) 0 2px,var(--card) 2px 4px);\n  border:1px dashed var(--accent)}\n.fl-k.fl-same .sq{stroke:var(--ink);stroke-width:2.5;stroke-dasharray:none}\n.fl-times{display:grid;grid-template-columns:auto 1fr;gap:var(--sp-xs) var(--sp-sm);margin:0}\n.fl-times dt{color:var(--ink2)}\n.fl-times dd{margin:0}\n.fl-kidle{background:repeating-linear-gradient(135deg,color-mix(in srgb,var(--warn) 35%,var(--card)) 0 3px,var(--card) 3px 6px);\n  border:var(--bw-hair) solid var(--warn)}\n.fl-koff{background:repeating-linear-gradient(135deg,var(--rule2) 0 1px,transparent 1px 4px);border:var(--bw-hair) solid var(--rule)}\n.fl-wrap{display:flex;gap:var(--sp-lg);align-items:flex-start;flex-wrap:wrap}\n.fl-left{flex:1 1 100%;min-width:0}\n.fl-lanes{display:flex;border:var(--bw-hair) solid var(--rule);border-radius:var(--r-box);background:var(--card);overflow:hidden}\n.fl-names{position:relative;list-style:none;margin:0;padding:0;flex:none;width:9.5rem;\n  border-right:var(--bw-hair) solid var(--rule2)}\n.fl-nm{position:absolute;left:0;right:0;display:flex;flex-direction:column;justify-content:center;\n  padding:0 var(--sp-sm);font-size:var(--type-floor);line-height:1.25;overflow:hidden}\n.fl-nm a{overflow:hidden;text-overflow:ellipsis}\n.fl-role{color:var(--ink2)}\n.fl-box{flex:1 1 auto;min-width:0;overflow-x:auto;overflow-y:hidden;cursor:grab}\n.fl-box.fl-drag{cursor:grabbing;user-select:none}\n.fl-box svg{display:block}\n.fl-h1{font:var(--w-bold) 11px var(--sans);fill:var(--ink)}\n.fl-h2{font:11px var(--sans);fill:var(--ink2)}\n.fl-hd{fill:var(--accent);font-weight:700}\n.fl-lb{fill:none;stroke:var(--rule);stroke-width:1}\n.fl-off{fill:url(#fl-offp)}\n.fl-ol{stroke:var(--rule2);stroke-width:1}\n.fl-wkb{fill:var(--sunk);opacity:.5}\n.fl-wk:hover .fl-wkb,.fl-wk:focus .fl-wkb{fill:var(--accent);opacity:.12}\n.fl-wkl{cursor:zoom-in}\n.fl-wkl:hover .fl-po,.fl-wkl:focus-visible .fl-po{stroke-width:2}\n.fl-po{stroke-width:1.2}\n.fl-po.fl-pw{fill:var(--card);stroke:var(--accent)}\n.fl-po.fl-pr{fill:var(--card);stroke:var(--warn)}\n.fl-pf.fl-pw{fill:var(--accent)}\n.fl-pf.fl-pr{fill:var(--warn)}\n.fl-wn{font:var(--w-bold) 11px var(--sans)}\n.fl-nw,.fl-mw{fill:var(--accent)}\n.fl-nr,.fl-mr{fill:color-mix(in srgb,var(--warn) 70%,var(--ink))}\n.fl-top{display:flex;gap:var(--sp-sm) var(--sp-lg);flex-wrap:wrap;align-items:center;margin:0 0 var(--sp-sm)}\n.fl-top .fl-key{margin:0}\n.fl-zoom{display:flex;align-items:center;gap:var(--sp-sm);flex:1 1 24rem;max-width:40rem;\n  background:var(--card);border:var(--bw-hair) solid var(--rule);border-radius:var(--r-box);padding:var(--sp-sm) var(--sp-m)}\n.fl-zb{min-width:2.6rem;justify-content:center;font-weight:700;font-size:var(--type-panel)}\n.fl-zs{flex:1 1 auto;min-width:0;display:flex;flex-direction:column;gap:2px}\n.fl-zr{width:100%;margin:0;accent-color:var(--accent)}\n.fl-zls{list-style:none;margin:0;padding:0;display:flex;justify-content:space-between;gap:var(--sp-xs)}\n.fl-zv{font-size:var(--type-floor);color:var(--ink2);text-decoration:none;padding:2px 0;border-bottom:2px solid transparent}\n.fl-zv:hover{color:var(--ink)}\n.fl-zv.fl-zon{color:var(--ink);font-weight:700;border-bottom-color:var(--accent)}\n.fl-kt{font:600 10px ui-monospace,SFMono-Regular,Consolas,monospace;fill:var(--card);pointer-events:none}\n.fl-k.fut .fl-kt{fill:var(--ink)}\n.fl-h3{font:11px var(--sans);fill:var(--ink2)}\n.fl-hr{stroke:var(--rule);stroke-width:1}\n.fl-dh{cursor:zoom-in}\n.fl-dh:hover text,.fl-dh:focus-visible text{fill:var(--accent)}\n.fl-kpw{background:var(--accent)}\n.fl-kpr{background:var(--warn)}\n.fl-kfut{background:var(--card);border:1.5px solid var(--accent)}\n.fl-kdone{background:var(--sunk);border:1px dashed var(--rule2)}\n.fl-kmore{font:var(--w-bold) 10px var(--sans);color:var(--accent)}\n.fl-busy{fill:var(--good)}\n.fl-strip-idle{fill:var(--warn)}\n.fl-idle{fill:url(#fl-hatch);stroke:var(--warn);stroke-width:1}\n.fl-done{fill:var(--sunk);stroke:var(--rule2);stroke-width:1;stroke-dasharray:3 3}\n.fl-hb{fill:var(--card)}\n.fl-hl{stroke:color-mix(in srgb,var(--warn) 45%,var(--card));stroke-width:3}\n.fl-it{font:var(--w-mid) 11px var(--sans);fill:var(--ink);paint-order:stroke;stroke:var(--card);stroke-width:3px}\n.fl-more{font:var(--w-bold) 10px var(--sans);fill:var(--ink)}\n.fl-k{cursor:pointer}\n.fl-key .sq,.fl-w .sq{fill:var(--accent)}\n.fl-r .sq{fill:var(--warn)}\n.fl-key .sq.fut,.fl-k.fut .sq{fill:var(--card);stroke:var(--accent);stroke-width:1.2}\n.fl-r.fut .sq{stroke:var(--warn)}\n.fl-k:focus-visible .sq,.fl-k:hover .sq{stroke:var(--accent);stroke-width:2}\n.fl-ring{fill:none;stroke:var(--accent);stroke-width:2.5}\n.fl-ph{fill:var(--accent);opacity:.8}\n.fl-a1{stroke:var(--accent);stroke-width:2.5}\n.fl-a2{stroke:var(--accent);stroke-width:1;opacity:.8}\n.fl-a3{stroke:var(--ink2);stroke-width:1;stroke-dasharray:3 3}\n.fl-am{fill:var(--accent)}\n.fl-panel{flex:1 1 18rem;max-width:40rem;background:var(--card);border:var(--bw-hair) solid var(--rule);\n  border-radius:var(--r-box);padding:var(--sp-m) var(--sp-lg);font-size:var(--type-floor)}\n.fl-panel p{margin:0}\n.fl-panel > * + *{margin-top:var(--sp-sm)}\n.fl-pt{color:var(--ink2);overflow-wrap:anywhere}\n.fl-say{font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink)}\n.fl-why{font:var(--w-body) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink);\n  border-left:var(--bw-item) solid var(--accent);padding-left:var(--sp-sm)}\n.fl-note,.fl-hint{color:var(--ink2)}\n.fl-pre{fill:var(--sunk)}\n.fl-pn{font:var(--w-bold) 15px var(--sans);fill:var(--warn)}\n.fl-held{margin:var(--sp-sm) 0 0;font-size:var(--type-mid);color:var(--ink)}\n.fl-held b{font-weight:700}\n.fl-hl-list{list-style:none;margin:0;padding:0;columns:16rem;font-size:var(--type-floor)}\n.fl-by{color:var(--ink2);font-size:var(--type-floor)}\n.fl-rw{font:var(--w-body) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink);\n  border-left:var(--bw-item) solid var(--warn);padding-left:var(--sp-sm)}\n.fl-btns{display:flex;gap:var(--sp-sm);flex-wrap:wrap}\n.fl-links{display:flex;gap:var(--sp-sm);flex-wrap:wrap;align-items:center}\n@media (max-width:759px){.fl-names{width:6.5rem}.fl-panel{max-width:none}}\n'
JS = '\n(function(){\n/* pointing at a square lights every square of the same task: the days it is worked on, its\n   review; the squares of a key are found once and kept */\nvar by=null,lit=[];\ndocument.addEventListener("mouseover",function(e){\n  var a=e.target&&e.target.closest?e.target.closest("a.fl-k"):null,k=a?a.getAttribute("data-key"):null,i;\n  if(k&&lit.length&&lit[0].getAttribute("data-key")===k){return;}\n  for(i=0;i<lit.length;i++){lit[i].classList.remove("fl-same");}\n  lit=[];if(!k){return;}\n  if(!by||!document.contains(a)||!by[k]||by[k].indexOf(a)<0){by={};\n    var all=document.querySelectorAll("a.fl-k[data-key]");\n    for(i=0;i<all.length;i++){var q=all[i].getAttribute("data-key");(by[q]=by[q]||[]).push(all[i]);}}\n  lit=by[k]||[];\n  for(i=0;i<lit.length;i++){lit[i].classList.add("fl-same");}\n});\n})();\n(function(){\ndocument.addEventListener("DOMContentLoaded",function(){\n  if(!document.getElementById("fl-data")){return;}\n  var D,slide,go,timer=null;\n  function $(i){return document.getElementById(i);}\n  function fmt(n){return String(n).replace(/\\B(?=(\\d{3})+(?!\\d))/g,",");}\n  function load(){D=JSON.parse($("fl-data").textContent);}\n  function at(){return +slide.value;}\n  function fill(d){\n    var el=$("fl-svg").querySelectorAll(".fl-pf"),i,j;\n    for(i=0;i<el.length;i++){\n      var p=el[i];\n      if(!p._days){p._days=p.getAttribute("data-days").split(" ").map(function(s){var b=s.split(":");return [+b[0],+b[1]];});}\n      var n=0;for(j=0;j<p._days.length;j++){if(p._days[j][0]<=d){n+=p._days[j][1];}}\n      var h=n*(+p.getAttribute("data-s")),base=+p.getAttribute("data-base");\n      p.setAttribute("data-n",n);p.setAttribute("height",h.toFixed(1));p.setAttribute("y",(base-h).toFixed(1));\n    }\n  }\n  function paint(){\n    var c=D.cols[at()];if(!c){return;}\n    var d=c[0],i,el=$("fl-svg").querySelectorAll("[data-d]");\n    for(i=0;i<el.length;i++){el[i].classList.toggle("fut",+el[i].getAttribute("data-d")>d);}\n    fill(d);\n    $("fl-ph").setAttribute("x",c[1]);\n    $("fl-day").textContent=c[2];\n    for(i=0;i<D.ids.length;i++){var fe=$(D.ids[i]);if(fe){fe.textContent=fmt(c[4][i]);}}\n    try{var u=new URL(location.href);u.searchParams.set("day",c[3]);history.replaceState(null,"",u.toString());}catch(e){}\n  }\n  function stop(){if(timer){clearInterval(timer);timer=null;}go.textContent="Play";go.setAttribute("aria-pressed","false");}\n  function wire(){\n    load();slide=$("fl-slide");go=$("fl-go");\n    slide.hidden=false;go.hidden=false;\n    slide.max=D.cols.length-1;\n    slide.addEventListener("input",function(){paint();});\n    var zr=$("fl-zr");\n    if(zr){zr.hidden=false;zr.addEventListener("change",function(){\n      var b=box();zoom(LV[+zr.value],dayAt(b?b.scrollLeft+b.clientWidth/2:0),null);});}\n    go.addEventListener("click",function(){\n      if(timer){stop();return;}\n      if(at()>=D.cols.length-1){slide.value=0;}\n      go.textContent="Pause";go.setAttribute("aria-pressed","true");\n      timer=setInterval(function(){if(at()>=D.cols.length-1){stop();return;}slide.value=at()+1;paint();follow();},450);\n    });\n    lanes();\n  }\n  /* the lanes: dragged with the mouse, the wheel turns them sideways, Ctrl and the wheel zoom */\n  function box(){return $("fl-box");}\n  function show(x,smooth){var b=box();if(!b){return;}var to=Math.max(0,x-b.clientWidth/2);\n    if(smooth){try{b.scrollTo({left:to,behavior:"smooth"});return;}catch(e){}}b.scrollLeft=to;}\n  function follow(){var b=box(),x=D.cols[at()][1];if(b&&(x<b.scrollLeft+40||x>b.scrollLeft+b.clientWidth-40)){show(x,false);}}\n  function dayAt(cx){var i,best=0,bd=1e9;for(i=0;i<D.cols.length;i++){var v=Math.abs(D.cols[i][1]-cx);if(v<bd){bd=v;best=i;}}return best;}\n  var moved=false,zooming=false,lastZoom=0,LV=["months","weeks","days","tasks","hours"];\n  function lanes(){\n    var b=box();if(!b){return;}\n    var down=false,x0=0,s0=0;\n    b.addEventListener("pointerdown",function(e){\n      if(e.pointerType!=="mouse"||e.button!==0){return;}\n      down=true;moved=false;x0=e.clientX;s0=b.scrollLeft;});\n    b.addEventListener("pointermove",function(e){\n      if(!down){return;}if(Math.abs(e.clientX-x0)>4){moved=true;b.classList.add("fl-drag");}\n      if(moved){b.scrollLeft=s0-(e.clientX-x0);}});\n    function up(){down=false;b.classList.remove("fl-drag");}\n    b.addEventListener("pointerup",up);b.addEventListener("pointerleave",up);\n    b.addEventListener("dragstart",function(e){e.preventDefault();});\n    b.addEventListener("click",function(e){if(moved){e.preventDefault();e.stopPropagation();moved=false;}},true);\n    b.addEventListener("wheel",function(e){\n      if(e.ctrlKey||e.metaKey){e.preventDefault();\n        var now=Date.now();if(zooming||now-lastZoom<400||!e.deltaY){return;}\n        var r=b.getBoundingClientRect(),off=e.clientX-r.left;\n        var n=Math.max(0,Math.min(LV.length-1,LV.indexOf(level())+(e.deltaY<0?1:-1)));\n        lastZoom=now;zoom(LV[n],dayAt(b.scrollLeft+off),off);return;}\n      if(Math.abs(e.deltaY)>Math.abs(e.deltaX)){var s=b.scrollLeft;b.scrollLeft+=e.deltaY;if(b.scrollLeft!==s){e.preventDefault();}}\n    },{passive:false});\n  }\n  function level(){var l=$("fl-live");return l?l.getAttribute("data-zoom"):"days";}\n  function zoom(to,day,off){\n    if(zooming||to===level()){return;}\n    var u=new URL(location.href);u.hash="";u.searchParams.delete("from");\n    if(to!=="days"){u.searchParams.set("zoom",to);}else{u.searchParams.delete("zoom");}\n    zooming=true;\n    swap(u,function(){var b=box();if(b){b.scrollLeft=Math.max(0,D.cols[day][1]-(off==null?b.clientWidth/2:off));}zooming=false;lastZoom=Date.now();},\n         function(){zooming=false;});\n  }\n  function swap(u,after,failed){\n    var c=D.cols[at()];if(c){u.searchParams.set("day",c[3]);}\n    u.hash="";\n    fetch(u.toString(),{credentials:"same-origin"}).then(function(r){return r.text();}).then(function(t){\n      var doc=new DOMParser().parseFromString(t,"text/html");\n      var fresh=doc.getElementById("fl-live"),ctl=doc.querySelector(".fl-ctl");\n      if(!fresh){location.href=u.toString();return;}\n      $("fl-live").replaceWith(fresh);\n      var oc=document.querySelector(".fl-ctl");if(ctl&&oc){oc.replaceWith(ctl);}\n      history.replaceState(null,"",u.toString());\n      stop();wire();paint();\n      var cps=document.querySelectorAll(".cp[hidden]");for(var i=0;i<cps.length;i++){cps[i].removeAttribute("hidden");}\n      after();\n    },function(){if(failed){failed();}location.href=u.toString();});\n  }\n  wire();\n  (function(){var s=$("fl-sel");show(s?+s.getAttribute("x"):(D.cols[D.at]||D.cols[0])[1],false);})();\n  document.addEventListener("click",function(e){\n    var a=e.target&&e.target.closest?e.target.closest("a.fl-step,a.fl-k,a.fl-walk,a.fl-zb,a.fl-zv,a.fl-wk,a.fl-wkl,a.fl-dh,.fl-links a[href^=\'/flow\']"):null;\n    if(!a||e.ctrlKey||e.metaKey||e.shiftKey){return;}\n    if(a.classList.contains("fl-step")){\n      var n=at()+(+a.getAttribute("data-step"));\n      if(n>=0&&n<D.cols.length){e.preventDefault();stop();slide.value=n;paint();follow();}\n      return;\n    }\n    var to=a.getAttribute("data-zoom");\n    if(to){e.preventDefault();\n      var b=box(),from=a.getAttribute("data-from"),day=dayAt(b?b.scrollLeft+b.clientWidth/2:0);\n      var span={months:10,weeks:2}[level()]||0;\n      if(from){for(var i=0;i<D.cols.length;i++){if(D.cols[i][3]>=from){day=Math.min(D.cols.length-1,i+span);break;}}}\n      zoom(to,day,null);return;}\n    e.preventDefault();\n    var u;try{u=new URL(a.getAttribute("href"),location.href);}catch(x){location.href=a.href;return;}\n    var walk=a.classList.contains("fl-walk"),nb=box(),sl=nb?nb.scrollLeft:0;\n    swap(u,function(){\n      var b=box();if(b){b.scrollLeft=sl;}\n      var s=$("fl-sel");\n      if(s&&b&&walk){var x=+s.getAttribute("x");if(x<b.scrollLeft+20||x>b.scrollLeft+b.clientWidth-20){show(x,true);}}\n      var p=$("fl-panel");if(p){var r=p.getBoundingClientRect();if(r.top>innerHeight||r.bottom<0){p.scrollIntoView({block:"nearest"});}}\n    });\n  });\n});\n})();\n'

def person_lanes(ctx, pid, base, tab):
    if not ctx.plan.get('ok'):
        return ''
    f = facts_of(ctx)
    if f is None or not (f['write'].get(pid) or f['review'].get(pid) or f['busy'].get(pid)):
        return '<p class="fl-hint">The plan gives them no work to draw hour by hour.</p>'
    days = dates(ctx, f)
    q = ctx.query
    sel = q.get('task') if q.get('task') in f['tasks'] else None
    zoom = q.get('zoom') if q.get('zoom') in LEVELS else 'days'
    day = min(_day_from_iso(days, q.get('day'), 0), f['last'])
    at = _day_from_iso(days, q.get('from'), None) if q.get('from') else None
    view = _View(ctx, f, days, weeks_of(ctx.plan, days), day, sel, zoom, at, only=pid, base=base, extra={'tab': tab})
    return view.controls() + view.lanes()
ROUTES = [('/flow', flow_page)]
