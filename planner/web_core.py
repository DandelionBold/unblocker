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
from datetime import date, timedelta
from . import PRODUCT, brief, design
from .plan import plan_json
from .report import GAP, People, esc
from .shapes import WEEKDAY_NAMES, natural_key
_SAFE = frozenset(b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~')
_HEX = '0123456789abcdefABCDEF'

def quote(text):
    out = []
    for byte in str(text).encode('utf-8'):
        out.append(chr(byte) if byte in _SAFE else '%%%02X' % byte)
    return ''.join(out)

def unquote(text, plus=False):
    raw = str(text).encode('utf-8')
    if plus:
        raw = raw.replace(b'+', b' ')
    out = bytearray()
    i = 0
    while i < len(raw):
        if raw[i] == 37 and i + 2 < len(raw) and (chr(raw[i + 1]) in _HEX) and (chr(raw[i + 2]) in _HEX):
            out.append(int(raw[i + 1:i + 3].decode('ascii'), 16))
            i += 3
        else:
            out.append(raw[i])
            i += 1
    return out.decode('utf-8', 'replace')

def href(address, /, **query):
    pieces = [quote(p) if p else '' for p in str(address).split('/')]
    out = '/'.join(pieces) or '/'
    pairs = ['%s=%s' % (quote(k), quote(v)) for k, v in sorted(query.items()) if v is not None and v != '']
    return out + ('?' + '&amp;'.join(pairs) if pairs else '')

def href_task(key):
    return '/tasks/' + quote(key)

def href_person(pid):
    return '/people/' + quote(pid)

def parse_query(query):
    if isinstance(query, dict):
        return {str(k): str(v) for k, v in query.items()}
    out = {}
    for part in str(query or '').split('&'):
        if not part:
            continue
        name, _, value = part.partition('=')
        out[unquote(name, plus=True)] = unquote(value, plus=True)
    return out

class Page:

    def __init__(self, title, body, subtitle='', actions='', active='', crumbs='', status=200):
        self.title, self.body, self.subtitle = (title, body, subtitle)
        self.actions, self.active, self.crumbs, self.status = (actions, active, crumbs, status)

class Ctx:

    def __init__(self, state, query=None, params=None):
        self._state = state
        self.plan = state['plan']
        self.meta = state.get('meta') or {}
        self.busy = state.get('busy')
        self.query = query or {}
        self.params = params or {}
        cache = state.setdefault('cache', {})
        if cache.get('__plan__') is not self.plan:
            cache.clear()
            cache['__plan__'] = self.plan
        self._cache = cache
        ok = bool(self.plan.get('ok'))
        self.people = self.memo('people', lambda: People(self.plan)) if ok else People({})
        if ok:
            self.states, self.open = self.memo('states', lambda: brief.task_states(self.plan))
        else:
            self.states, self.open = ({}, set())

    def memo(self, name, make):
        if name not in self._cache:
            self._cache[name] = make()
        return self._cache[name]
STATE_WORDS = {'ready': 'Can start', 'doing': 'Started', 'review': 'In review', 'waiting': 'Blocked'}
STATE_SHAPES = {'ready': 'solid', 'doing': 'ring', 'review': 'cut', 'waiting': 'hollow'}

def state_list():
    out, seen = ([], set())
    for state, said in brief.STATES:
        out.append((state, state_word(state), said))
        seen.add(state)
    for state in ('ready', 'doing', 'review', 'waiting'):
        if state not in seen:
            out.append((state, STATE_WORDS[state], STATE_WORDS[state].lower()))
    return out

def state_word(state):
    return STATE_WORDS.get(state) or str(state or 'Unknown').replace('_', ' ').capitalize()

def state_pill(state):
    shape = STATE_SHAPES.get(state, 'none')
    return '<span class="sp sp-%s"><i class="shp shp-%s" aria-hidden="true"></i>%s</span>' % (esc(state if state in STATE_SHAPES else 'other'), shape, esc(state_word(state)))

def num(n):
    if n is None or n == '':
        return gap()
    if isinstance(n, int) and (not isinstance(n, bool)):
        return '{:,}'.format(n)
    return esc(n)

def gap():
    return '<span class="gapv" aria-label="%s">—</span>' % GAP

def stat(label, value, note='', link=None):
    val = num(value)
    inner = '<span class="stat-l">%s</span><span class="stat-v">%s</span>%s' % (esc(label), val, '<span class="stat-n">%s</span>' % esc(note) if note else '')
    if link:
        return '<a class="stat stat-link" href="%s">%s</a>' % (link, inner)
    return '<div class="stat">%s</div>' % inner

def week_groups(plan, limit=None):
    first = _first_weekday(plan)
    out, last = ([], None)
    for i, d in enumerate((plan.get('axis') or {}).get('days') or []):
        day = date.fromisoformat(d['date'])
        start = day - timedelta(days=(day.weekday() - first) % 7)
        if start != last:
            if limit is not None and len(out) == limit:
                break
            out.append([])
            last = start
        out[-1].append(i)
    return out

def stats(items):
    return '<div class="stats">%s</div>' % ''.join(items)

def card(title, body, actions='', foot='', flush=False):
    head = '<div class="pn-h"><h2 class="pn-t">%s</h2>%s</div>' % (esc(title), '<div class="pn-a">%s</div>' % actions if actions else '')
    return '<section class="pn">%s<div class="pn-b%s">%s</div>%s</section>' % (head, ' flush' if flush else '', body, '<div class="pn-f">%s</div>' % foot if foot else '')
CALLOUT_HEADS = {'info': 'Note', 'good': 'Done', 'warn': 'Look'}

def callout(kind, text, title='', html=''):
    kind = kind if kind in CALLOUT_HEADS else 'info'
    return '<div class="co co-%s" role="%s"><b>%s</b><p>%s</p></div>' % (kind, 'alert' if kind == 'warn' else 'status', esc(title or CALLOUT_HEADS[kind]), html or esc(text))

def table(caption, head, rows, num=(), wrap=(), hide_caption=False, empty_html=''):
    if not rows and empty_html:
        return empty_html

    def cls(i):
        names = (['num'] if i in num else []) + (['wrapcell'] if i in wrap else [])
        return ' class="%s"' % ' '.join(names) if names else ''

    def head_cell(i, h):
        if isinstance(h, tuple):
            word, link, way = (tuple(h) + (None, None))[:3]
            sort = {'up': 'ascending', 'down': 'descending'}.get(way, 'none')
            mark = {'up': '&#9650;', 'down': '&#9660;'}.get(way, '&#8693;')
            return '<th scope="col"%s aria-sort="%s"><a class="th-s" href="%s">%s<span class="th-m" aria-hidden="true">%s</span></a></th>' % (cls(i), sort, link, esc(word), mark)
        return '<th scope="col"%s>%s</th>' % (cls(i), esc(h))
    th = ''.join((head_cell(i, h) for i, h in enumerate(head)))
    body = ''.join(('<tr>%s</tr>' % ''.join(('<td%s>%s</td>' % (cls(i), c) for i, c in enumerate(r))) for r in rows))
    return '<div class="tbl" role="region" aria-label="%s" tabindex="0"><table><caption%s>%s</caption><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (esc(caption), ' class="vh"' if hide_caption else '', esc(caption), th, body)

def tabs(items, current, label='Views'):
    out = []
    for tid, word, link in items:
        cur = ' aria-current="page"' if tid == current else ''
        out.append('<a class="tab" href="%s"%s>%s</a>' % (link, cur, esc(word)))
    return '<nav class="tabs" aria-label="%s">%s</nav>' % (esc(label), ''.join(out))
METER_SLOTS = 12

def meter(value, total, label):
    if not total:
        return '<div class="mtr"><p class="mtr-l">%s</p></div>' % esc(label)
    value = max(0, min(value, total))
    if total <= METER_SLOTS:
        bar = '<span class="mtr-s">%s</span>' % ''.join(('<i class="on"></i>' if i < value else '<i></i>' for i in range(total)))
    else:
        share = value * 1000 // total
        bar = '<span class="mtr-t"><span class="mtr-f" style="width:%d.%d%%"></span></span>' % (share // 10, share % 10)
    return '<div class="mtr" role="img" aria-label="%s">%s<p class="mtr-l">%s</p></div>' % (esc(label), bar, esc(label))

def pager(page, pages, path, total=None, word='tasks', **query):
    if pages <= 1:
        return ''

    def to(n, text, rel):
        if n < 1 or n > pages:
            return '<span class="pg-x" aria-disabled="true">%s</span>' % text
        return '<a class="pg-a" rel="%s" href="%s">%s</a>' % (rel, href(path, page=str(n), **query), text)
    said = 'Page %s of %s' % (num(page), num(pages))
    if total is not None:
        said += ' · %s %s' % (num(total), esc(word))
    return '<nav class="pg" aria-label="Pages">%s<span class="pg-n">%s</span>%s</nav>' % (to(page - 1, 'Previous', 'prev'), said, to(page + 1, 'Next', 'next'))

def empty(title, text, action=''):
    return '<div class="emp"><p class="emp-t">%s</p><p class="emp-x">%s</p>%s</div>' % (esc(title), esc(text), '<p class="emp-a">%s</p>' % action if action else '')
TITLE_LIMIT = 90

def clip(text, limit=TITLE_LIMIT):
    text = ' '.join(str(text or '').split())
    if limit is None or len(text) <= limit:
        return text
    cut = text[:limit].rsplit(' ', 1)[0] if ' ' in text[:limit] else text[:limit]
    return cut.rstrip(' ,;:-—·') + ' …'

def link_task(key, title=None, limit=TITLE_LIMIT):
    out = '<a class="tk" href="%s">%s</a>' % (href_task(key), esc(key))
    return out + (' <span class="tk-t">%s</span>' % esc(clip(title, limit)) if title else '')

def link_person(people, pid):
    if not pid:
        return gap()
    return '<a class="pl" href="%s" style="%s"><span class="gl" aria-hidden="true">%s</span>%s</a>' % (href_person(pid), people.style(pid), esc(people.glyph(pid)), esc(pid))

def key_run(keys, states=None, limit=12):
    states = states or {}
    keys = list(keys)
    out = []
    for k in keys[:limit]:
        st = states.get(k)
        shape = '<i class="shp shp-%s" title="%s" aria-label="%s"></i>' % (STATE_SHAPES.get(st, 'none'), esc(state_word(st)), esc(state_word(st))) if st else ''
        out.append('<li>%s<a class="tk" href="%s">%s</a></li>' % (shape, href_task(k), esc(k)))
    more = '<li class="kr-more">and %s more</li>' % num(len(keys) - limit) if len(keys) > limit else ''
    return '<ol class="kr">%s%s</ol>' % (''.join(out), more)

def crumbs(items):
    out = []
    for i, (word, link) in enumerate(items):
        last = i == len(items) - 1
        if link and (not last):
            out.append('<li><a href="%s">%s</a></li>' % (link, esc(word)))
        else:
            out.append('<li%s>%s</li>' % (' aria-current="page"' if last else '', esc(word)))
    return '<nav class="crumbs" aria-label="Where this page is"><ol>%s</ol></nav>' % ''.join(out)

def href_reviewer(rid):
    return '/reviewers/' + quote(rid)
SQUARE_STATES = ('ready', 'doing', 'review', 'waiting')

def square(state, x, y, size, attrs='', label=None):
    st = state if state in SQUARE_STATES else 'other'
    s = float(size)

    def n(v):
        return ('%.2f' % v).rstrip('0').rstrip('.')
    x0, y0, x1, y1 = (float(x), float(y), float(x) + s, float(y) + s)
    if st == 'ready':
        shape = '<rect x="%s" y="%s" width="%s" height="%s" rx="%s"/>' % (n(x0), n(y0), n(s), n(s), n(s / 8))
    elif st == 'doing':
        h = s * 0.3
        shape = '<path fill-rule="evenodd" d="M%s %sH%sV%sH%sZM%s %sH%sV%sH%sZ"/>' % (n(x0), n(y0), n(x1), n(y1), n(x0), n(x0 + h), n(y0 + h), n(x1 - h), n(y1 - h), n(x0 + h))
    elif st == 'review':
        c = s * 0.4
        shape = '<path d="M%s %sH%sL%s %sV%sH%sZ"/>' % (n(x0), n(y0), n(x1 - c), n(x1), n(y0 + c), n(y1), n(x0))
    else:
        w = max(1.0, s / 7)
        shape = '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" stroke-width="%s"/>' % (n(x0 + w / 2), n(y0 + w / 2), n(s - w), n(s - w), n(s / 10), n(w))
    title = '<title>%s</title>' % esc(label) if label else ''
    extra = ' ' + attrs.strip() if attrs and attrs.strip() else ''
    return '<g class="sq sq-%s"%s>%s%s</g>' % (st, extra, title, shape)

def _first_weekday(plan):
    names = list(WEEKDAY_NAMES)
    working = (plan.get('parameters') or {}).get('working_days') or (plan.get('axis') or {}).get('working_days') or ['Mon']
    idx = [names.index(d) for d in working if d in names] or [0]
    return next((i for i in idx if (i - 1) % 7 not in idx), idx[0])

def _working(plan):
    names = list(WEEKDAY_NAMES)
    working = (plan.get('parameters') or {}).get('working_days') or (plan.get('axis') or {}).get('working_days') or list(names[:5])
    days = {names.index(d) for d in working if d in names} or {0, 1, 2, 3, 4}
    holidays = {str(h)[:10] for h in (plan.get('parameters') or {}).get('holidays') or []}
    return (days, holidays)

def date_of(plan, minute):
    axis = plan.get('axis') or {}
    days, per_day = (axis.get('days') or [], axis.get('minutes_per_day'))
    if not days or not per_day or (not isinstance(minute, (int, float))):
        return None
    i = int(minute // per_day)
    if i < 0:
        return days[0]['date']
    if i < len(days):
        return days[i]['date']
    weekdays, holidays = _working(plan)
    day = date.fromisoformat(days[-1]['date'])
    for _ in range(i - len(days) + 1):
        day += timedelta(days=1)
        while day.weekday() not in weekdays or day.isoformat() in holidays:
            day += timedelta(days=1)
    return day.isoformat()

def plan_months(plan):
    axis = plan.get('axis') or {}
    if not axis.get('days'):
        return []
    sched = plan.get('schedule') or {}
    ends = [(sched.get('end') or {}).get('minute')] if isinstance(sched.get('end'), dict) else []
    for dev in (sched.get('developers') or {}).values():
        ends += [p.get('end') for p in dev.get('pieces') or []]
    for rev in (sched.get('reviewers') or {}).values():
        ends += [r.get('end') for r in rev.get('reviews') or []]
    ends = [e for e in ends if isinstance(e, (int, float))]
    first = axis['days'][0]['date'][:7]
    last = (date_of(plan, max(ends)) if ends else axis['days'][-1]['date'])[:7]
    out, (y, m) = ([], (int(first[:4]), int(first[5:7])))
    while '%04d-%02d' % (y, m) <= last:
        out.append('%04d-%02d' % (y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out

def idle_stretches(plan, pid):
    axis = plan.get('axis') or {}
    per_day = axis.get('minutes_per_day')
    dev = ((plan.get('schedule') or {}).get('developers') or {}).get(pid) or {}
    if not per_day:
        return []
    rev = ((plan.get('schedule') or {}).get('reviewers') or {}).get(pid) or {}
    pieces = sorted((p for p in list(dev.get('pieces') or []) + list(rev.get('reviews') or []) if isinstance(p.get('start'), int) and isinstance(p.get('end'), int)), key=lambda p: (p['start'], p['end']))
    out, prev = ([], axis.get('t0') or 0)
    for p in pieces:
        if p['start'] - prev >= per_day:
            out.append((prev, p['start']))
        prev = max(prev, p['end'])
    return out
MONTH_NAMES = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')
CAL_ITEMS = 4
CAL_KINDS = {'work': '', 'wait': 'Waiting for review', 'off': 'Day off', '': ''}

def _month_step(y, m, step):
    m += step
    return (y + (m - 1) // 12, (m - 1) % 12 + 1)

def month_calendar(month, days, base, selected=None, *, plan=None, label='', **query):
    y, m = (int(month[:4]), int(month[5:7]))
    first = _first_weekday(plan) if plan else 0
    weekdays, holidays = _working(plan) if plan else (None, set())
    start = date(y, m, 1)
    start -= timedelta(days=(start.weekday() - first) % 7)
    ny, nm = _month_step(y, m, 1)
    last = date(ny, nm, 1) - timedelta(days=1)
    end = last + timedelta(days=(first + 6 - last.weekday()) % 7)
    py, pm = _month_step(y, m, -1)
    name = '%s %d' % (MONTH_NAMES[m - 1], y)
    head = ''.join(('<th scope="col"><abbr title="%s">%s</abbr></th>' % (w, w[:2]) for w in (WEEKDAY_NAMES[(first + i) % 7] for i in range(7))))
    rows, week, day = ([], [], start)
    while day <= end:
        iso = day.isoformat()
        info = days.get(iso) or {}
        kind = info.get('kind') or ''
        if not kind and plan and (day.weekday() not in weekdays or iso in holidays):
            kind = 'off'
        kind = kind if kind in CAL_KINDS else ''
        if day.month != m:
            week.append('<td class="mc-d mc-out"><span class="mc-n">%d</span></td>' % day.day)
        else:
            items = list(info.get('items') or [])
            link = href(base, month=month, day=iso, **query)
            note = info.get('note') or CAL_KINDS[kind]
            said = '%s %d %s' % (WEEKDAY_NAMES[day.weekday()], day.day, MONTH_NAMES[m - 1][:3])
            if items:
                said += ', %s item%s' % (num(len(items)), '' if len(items) == 1 else 's')
            if note:
                said += ', ' + note
            sel = iso == selected
            lis = ''.join(('<li>%s</li>' % i for i in items[:CAL_ITEMS]))
            if len(items) > CAL_ITEMS:
                lis += '<li class="mc-more"><a href="%s">+%s more</a></li>' % (link, num(len(items) - CAL_ITEMS))
            week.append('<td class="mc-d%s%s"><a class="mc-n" href="%s" aria-label="%s"%s>%d</a>%s%s</td>' % (' mc-' + kind if kind else '', ' mc-sel' if sel else '', link, esc(said), ' aria-current="true"' if sel else '', day.day, '<span class="mc-note">%s</span>' % esc(note) if note else '', '<ul class="mc-i">%s</ul>' % lis if lis else ''))
        if len(week) == 7:
            rows.append('<tr>%s</tr>' % ''.join(week))
            week = []
        day += timedelta(days=1)
    nav = '<div class="mc-h"><a class="btn" rel="prev" href="%s"><span aria-hidden="true">&#8592; </span>%s</a><p class="mc-m">%s</p><a class="btn" rel="next" href="%s">%s<span aria-hidden="true"> &#8594;</span></a></div>' % (href(base, month='%04d-%02d' % (py, pm), **query), MONTH_NAMES[pm - 1], esc(name), href(base, month='%04d-%02d' % (ny, nm), **query), MONTH_NAMES[nm - 1])
    return '<div class="mc">%s<div class="mc-box" role="region" aria-label="%s" tabindex="0"><table class="mc-t"><caption class="vh">%s</caption><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div></div>' % (nav, esc(label or name), esc(label or name), head, ''.join(rows))

def copy_button(text, label='Copy', said='Copied', show=False):
    text = str(text)
    box = ''
    if show or '\n' in text:
        box = '<details class="cp-x"><summary>Show text</summary><textarea readonly rows="%d" aria-label="%s">%s</textarea></details>' % (min(8, text.count('\n') + 1), esc(label), esc(text))
    return '<span class="cpw"><button class="cp" type="button" data-copy="%s" data-said="%s" hidden>%s</button><span class="vh" role="status" aria-live="polite"></span>%s</span>' % (esc(text), esc(said), esc(label), box)

def _title_of(plan, key):
    t = ((plan.get('graph') or {}).get('tasks') or {}).get(key)
    if t and t.get('title'):
        return t['title']
    for row in plan.get('tasks_in') or []:
        if row.get('key') == key:
            return row.get('title') or ''
    return ''

def keys_text(plan, keys):
    return '\n'.join((('%s  %s' % (k, ' '.join(str(_title_of(plan, k)).split()))).rstrip() for k in keys))

def jira_search(keys):
    keys = list(keys)
    return 'key in (%s)' % ', '.join(keys) if keys else ''

def _day_only(text):
    bits = str(text or '').split()
    if len(bits) >= 2 and bits[-1] in ('AM', 'PM'):
        bits = bits[:-2]
    return ' '.join(bits)

def _pair_text(rec):
    rec = rec if isinstance(rec, dict) else {}
    out = []
    for name, word in (('all_written', 'all code written'), ('all_merged', 'all merged')):
        day = rec.get(name)
        if isinstance(day, dict) and day.get('text'):
            out.append('%s <b>%s</b>' % (word, esc(_day_only(day['text']))))
    return ', '.join(out)

def _tenths(v):
    r = round(float(v), 1)
    return num(int(r)) if r == int(r) else '%.1f' % r

def pace_days(plan):
    sched = plan.get('schedule') or {}
    rng = plan.get('range') if isinstance(plan.get('range'), dict) else None
    own = rng.get('plan') if rng and isinstance(rng.get('plan'), dict) else sched
    main = _pair_text(own)
    if not main:
        end = (sched.get('end') or {}).get('text')
        return '<div class="pd"><p class="pd-m">The plan ends <b>%s</b>, with nothing going wrong.</p></div>' % esc(_day_only(end)) if end else ''
    if not rng:
        return '<div class="pd"><p class="pd-m"><span class="pd-k">The plan&#8217;s own days, with nothing going wrong:</span> %s.</p><p class="pd-o">No pace was measured, so there is no second reading. A pace history in Settings gives one.</p></div>' % main
    out = ['<p class="pd-m"><span class="pd-k">If last week&#8217;s pace holds:</span> %s.</p>' % main]
    avg = _pair_text(rng.get('average'))
    weeks = rng.get('weeks')
    if avg:
        out.append('<p class="pd-o">At the average of the %s measured: %s.</p>' % ('%s weeks' % num(weeks) if isinstance(weeks, int) and weeks != 1 else 'week' if weeks == 1 else 'weeks', avg))
    held = rng.get('held')
    if isinstance(held, int) and (not isinstance(held, bool)):
        out.append('<p class="pd-o">%s</p>' % ('This pace has held for %s.' % ('1 week' if held == 1 else '%s weeks' % num(held)) if held > 0 else 'This pace has not held in any recent week measured.'))
    return '<div class="pd">%s</div>' % ''.join(out)

def growth_line(plan):
    g = plan.get('growth') if isinstance(plan.get('growth'), dict) else {}
    vals = [g.get(k) for k in ('created_a_week', 'written_a_week', 'net_a_week')]
    if not all((isinstance(v, (int, float)) and (not isinstance(v, bool)) for v in vals)) or vals[2] <= 0:
        return ''
    return '<p class="pd-grow" role="note"><b>The list is growing:</b> %s tasks were created a week over the last four weeks and the plan writes %s a week, so it grows by %s a week. The plan assumes no new task arrives: no end day means anything unless that stops.</p>' % tuple((_tenths(v) for v in vals))
ORDER_HEAD = 'Order of the work, searched.'

def order_line(plan):
    o = plan.get('order_search')
    if not isinstance(o, dict) or not o.get('text'):
        return ''
    text = str(o['text'])
    rest = text[len(ORDER_HEAD):].strip() if text.startswith(ORDER_HEAD) else text
    bound = ''
    if o.get('bound_text'):
        bound = '<span>That earliest day comes from %s.</span>' % esc(o['bound_text'])
    return '<p class="ol" role="note"><b>%s</b> %s%s</p>' % (esc(ORDER_HEAD), esc(rest), bound)

def review_by_another(plan, key):
    task = ((plan.get('schedule') or {}).get('tasks') or {}).get(key)
    why = task.get('why') if isinstance(task, dict) else None
    rec = why.get('review_by_another') if isinstance(why, dict) else None
    return str(rec.get('text') or '') if isinstance(rec, dict) else ''
NAV = [('Plan', [('flow', 'How it will go', '/flow'), ('overview', 'Overview', '/'), ('bottlenecks', 'Bottlenecks', '/bottlenecks'), ('forecast', 'Forecast', '/forecast')]), ('Work', [('people', 'People', '/people'), ('reviewers', 'Reviewers', '/reviewers'), ('reviews', 'Reviews', '/reviews'), ('tasks', 'Tasks', '/tasks'), ('paths', 'Paths', '/paths'), ('map', 'Map', '/map')]), ('', [('settings', 'Settings', '/settings'), ('data', 'Data', '/data')])]

def _check_module():
    try:
        from . import web_check
    except ModuleNotFoundError as e:
        if (e.name or '').endswith('web_check'):
            return None
        raise
    return web_check if callable(getattr(web_check, 'check_page', None)) else None

def nav():
    if _check_module() is None:
        return NAV
    return [(g, items + [('check', 'Was it right?', '/check')] if g == 'Plan' else items) for g, items in NAV]

def _side(meta, active):
    groups = []
    for name, items in nav():
        links = ''.join(('<li><a href="%s"%s>%s</a></li>' % (href(path), ' aria-current="page"' if nid == active else '', esc(word)) for nid, word, path in items))
        if name:
            groups.append('<div class="nv-g"><p class="nv-h">%s</p><ul>%s</ul></div>' % (esc(name), links))
        else:
            groups.append('<div class="nv-g nv-foot"><ul>%s</ul></div>' % links)
    return '<aside class="side" id="side"><div class="brand"><a class="brand-p" href="/">%s</a><p class="brand-n">%s</p></div><nav class="nv" aria-label="Pages">%s</nav></aside>' % (esc(PRODUCT), esc(meta.get('title') or 'Plan'), ''.join(groups))

def _top(meta, query):
    read = meta.get('read_text')
    said = 'Read %s' % esc(read) if read else 'Not read from a file'
    reread = '<form class="rr" method="post" action="/reread"><button class="btn" type="submit">Re-read</button></form>' if meta.get('can_change') else ''
    who = '' if meta.get('can_change') else '<span class="ro">View only</span>'
    return '<header class="top"><button class="btn menu" id="menu" type="button" aria-controls="side" aria-expanded="false">Menu</button><form class="find" method="get" action="/tasks" role="search"><label class="vh" for="find-q">Search tasks</label><input id="find-q" name="q" type="search" value="%s" placeholder="Search tasks by key or title" autocomplete="off"></form><div class="top-r"><span class="when">%s</span>%s%s<button class="btn" id="theme" type="button">Dark theme</button></div></header>' % (esc(query.get('q', '')), said, reread, who)

def shell(meta, page, query=None):
    query = query or {}
    said = meta.get('said')
    note = callout('good', said, 'Done') if said else ''
    head = '<div class="ph"><div class="ph-w"><h1 class="ph-t">%s</h1>%s</div>%s</div>' % (esc(page.title), '<p class="ph-s">%s</p>' % esc(page.subtitle) if page.subtitle else '', '<div class="ph-a">%s</div>' % page.actions if page.actions else '')
    return '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>%s · %s</title>\n<link rel="stylesheet" href="/assets/app.css">\n<script src="/assets/app.js"></script>\n</head>\n<body>\n<a class="skip" href="#main">Skip to the page</a>\n<div class="app">\n%s\n<div class="frame">\n%s\n<main class="main" id="main" tabindex="-1">\n%s%s%s\n%s\n</main>\n</div>\n</div>\n</body>\n</html>\n' % (esc(page.title), esc(meta.get('title') or 'Plan'), _side(meta, page.active), _top(meta, query), note, page.crumbs, head, page.body)

def parts_page(ctx):
    plan, people = (ctx.plan, ctx.people)
    keys = sorted(ctx.open, key=natural_key)
    by_state = {}
    for k in keys:
        by_state.setdefault(ctx.states[k], []).append(k)
    titles = {k: v.get('title') or '' for k, v in plan['graph']['tasks'].items()}
    owners = {k: (v or {}).get('owner') for k, v in (plan.get('schedule') or {}).get('tasks', {}).items()}
    sample = []
    for state, _w, _s in state_list():
        sample += by_state.get(state, [])[:2]
    pids = list(people.order)
    sec = []

    def part(name, call, html):
        sec.append(card(name, '<p class="call mono">%s</p>%s' % (esc(call), html)))
    part('stat and stats', 'stats([stat(label, value, note, link), ...])', stats([stat(state_word(s), len(by_state.get(s, [])), 'of %s open tasks' % '{:,}'.format(len(keys)), href('/tasks', state=s)) for s, _w, _said in state_list()] + [stat('Open tasks', len(keys)), stat('Ends (80%)', None, 'Run the forecast to see it')]))
    part('state_pill', 'state_pill(state)', '<p class="row">%s</p>' % ' '.join((state_pill(s) for s, _w, _s in state_list())))
    part('link_task and link_person', 'link_task(key, title) / link_person(people, pid)', '<ul class="plain">%s</ul><p class="row">%s</p>' % (''.join(('<li>%s</li>' % link_task(k, titles.get(k)) for k in sample[:3])), ' '.join((link_person(people, p) for p in pids[:6]))))
    rows = [[link_task(k), '<span class="wrapcell">%s</span>' % esc(titles.get(k)), state_pill(ctx.states[k]), link_person(people, owners.get(k)), num(len(plan['graph']['tasks'][k].get('preds') or []))] for k in sample]
    part('table', 'table(caption, head, rows, num=(4,), wrap=(1,))', table('A few open tasks, one or two of each state', ['Key', 'Title', 'State', 'Who', 'Waits on (tasks)'], rows, num=(4,), wrap=(1,)))
    part('tabs', 'tabs([(id, word, address)], current)', tabs([('now', 'Now', href('/parts', tab='now')), ('next', 'Next', href('/parts', tab='next')), ('waiting', 'Waiting', href('/parts', tab='waiting'))], ctx.query.get('tab', 'now')))
    part('meter', 'meter(value, total, label)', meter(len(by_state.get('doing', [])), max(1, len(people.devs)) or 1, '%s started of %s people' % (len(by_state.get('doing', [])), len(people.devs))) + meter(len(by_state.get('ready', [])), max(len(keys), 13), '%s of %s open tasks can start' % ('{:,}'.format(len(by_state.get('ready', []))), '{:,}'.format(len(keys)))))
    part('pager', 'pager(page, pages, path, total, word, **query)', pager(2, max(3, (len(keys) + 49) // 50), '/parts', total=len(keys), word='tasks'))
    part('callout', 'callout(kind, text, title)', callout('info', "Times are the team's own clock.") + callout('good', 'The plan was made again with the new team.') + callout('warn', 'A task is started before the task it waits for is finished.'))
    part('key_run', 'key_run(keys, states, limit)', key_run(keys[:16], ctx.states, limit=8))
    part('crumbs', 'crumbs([(word, address)])', crumbs([('Tasks', href('/tasks')), (keys[0] if keys else 'A task', None)]))
    part('empty', 'empty(title, text, action)', empty('Nothing is in review', 'When a task is written and waits for a reviewer it shows here. Tasks that can start now are on the tasks page.', '<a class="btn" href="%s">See what can start</a>' % href('/tasks', state='ready')))
    part('square', 'square(state, x, y, size, attrs="", label=None)  inside your own <svg>', '<svg class="sq-row" viewBox="0 0 260 40" width="260" height="40" role="img" aria-label="The four task shapes">%s</svg><p class="row">%s</p>' % (''.join((square(s, 8 + i * 64, 8, 24, label=w) for i, (s, w, _x) in enumerate(state_list()[:4]))), ' '.join((state_pill(s) for s, _w, _x in state_list()[:4]))))
    pid = next((p for p in sorted((plan.get('schedule') or {}).get('developers') or {}, key=natural_key)), None)
    cal_days, listed = ({}, {})
    if pid:
        dev = plan['schedule']['developers'][pid]
        for p in sorted(dev.get('pieces') or [], key=lambda p: (p.get('start') or 0, str(p.get('task')))):
            iso = date_of(plan, p.get('start'))
            if iso and p.get('task') and (p['task'] not in listed.get(iso, [])):
                listed.setdefault(iso, []).append(p['task'])
        for iso, ks in listed.items():
            cal_days[iso] = {'items': [link_task(k) for k in ks], 'kind': 'work', 'note': '%s starts' % num(len(ks))}
        per_day = (plan.get('axis') or {}).get('minutes_per_day') or 0
        for a, b in idle_stretches(plan, pid):
            m = a
            while per_day and m < b:
                iso = date_of(plan, m)
                if iso and iso not in cal_days:
                    cal_days[iso] = {'kind': 'wait'}
                m += per_day
    months = plan_months(plan)
    month = ctx.query.get('month') if ctx.query.get('month') in months else months[0] if months else None
    sel = ctx.query.get('day')
    if month:
        below = ''
        if sel and cal_days.get(sel, {}).get('items'):
            below = '<p class="call">All of %s:</p><ul class="plain">%s</ul>' % (esc(sel), ''.join(('<li>%s</li>' % link_task(k, titles.get(k)) for k in listed.get(sel, []))))
        part('month_calendar', 'month_calendar(month, days, base, selected, plan=plan, label="", **query)  with plan_months(plan), date_of(plan, minute), idle_stretches(plan, pid)', month_calendar(month, cal_days, '/parts', sel, plan=plan, label="%s's month" % pid if pid else '') + below)
    path = keys[:6]
    text = keys_text(plan, path)
    part('copy_button, keys_text, jira_search', 'copy_button(text, label="Copy", said="Copied", show=False)', '<p class="row">%s</p><p class="row">%s %s</p>' % (''.join(('<span>%s %s</span>' % (link_task(k), copy_button(k, 'Copy', 'Copied %s' % k)) for k in path[:3])), copy_button(text, 'Copy these %s tasks' % num(len(path))), copy_button(jira_search(path), 'Copy as a tracker search', show=True)))
    way = ctx.query.get('sort', 'key')
    rank = {s: i for i, (s, _w, _x) in enumerate(state_list())}
    if way == 'state':
        order = sorted(sample, key=lambda k: (rank.get(ctx.states[k], 9), natural_key(k)))
    else:
        order = sorted(sample, key=natural_key, reverse=way == '-key')
    part('table with sort heads', 'table(caption, [("Key", href(..., sort=...), "up" | "down" | None), "Title", ...], rows)', table('The same tasks, sorted by %s' % ('state' if way == 'state' else 'key'), [('Key', href('/parts', sort='-key' if way == 'key' else 'key'), {'key': 'up', '-key': 'down'}.get(way)), ('State', href('/parts', sort='state'), 'up' if way == 'state' else None), 'Title'], [[link_task(k), state_pill(ctx.states[k]), '<span class="wrapcell">%s</span>' % esc(clip(titles.get(k), 60))] for k in order], wrap=(2,)))
    part('card', 'card(title, body, actions, foot)', '<p class="prose">A card holds one block of a page: a title, what is in it, and at most one action. This list is made of cards.</p>')
    return Page('Parts', '<div class="parts">%s</div>' % ''.join(sec), subtitle='Every shared part once, as a page is checked against it.', crumbs=crumbs([('Overview', '/'), ('Parts', None)]))

def _not_found(path):
    return Page('Not found', empty('There is no page at this address', 'It may have been typed by hand, or the task or person it named is not in this plan. Search the tasks, or start from the overview.', '<a class="btn" href="/">Go to the overview</a>'), subtitle=path, status=404)

def _refused(plan):
    items = ''.join(('<li>%s</li>' % esc(p.get('text', '')) for p in plan.get('problems') or []))
    return Page('The plan was not made', callout('warn', 'The input was refused, so there is no date, no queue and no page of numbers.') + card('Why', '<ul class="plain">%s</ul>' % items), active='data')

def _modules():
    from . import web_flow, web_map, web_overview, web_people, web_reviewers, web_reviews, web_settings, web_tasks
    return [web_flow, web_overview, web_people, web_reviewers, web_reviews, web_map, web_tasks, web_settings]
CORE_ROUTES = [('/parts', parts_page)]

def _specific(route):
    pieces = route[0].strip('/').split('/')
    return (sum((1 for p in pieces if p.startswith('<'))), -len(pieces), route[0])

def routes():
    out = list(CORE_ROUTES)
    for mod in _modules():
        out += list(mod.ROUTES)
    check = _check_module()
    if check is not None:
        out += [r for r in getattr(check, 'ROUTES', []) if r[0] != '/check']
        out.append(('/check', check.check_page))
    return sorted(out, key=_specific)

def __getattr__(name):
    if name == 'ROUTES':
        return routes()
    raise AttributeError(name)

def match(path, table=None):
    got = [unquote(p) for p in path.strip('/').split('/')] if path.strip('/') else []
    for pattern, handler in table if table is not None else routes():
        want = pattern.strip('/').split('/') if pattern.strip('/') else []
        if len(want) != len(got):
            continue
        params = {}
        for w, g in zip(want, got):
            if w.startswith('<') and w.endswith('>'):
                if not g:
                    break
                params[w[1:-1]] = g
            elif w != g:
                break
        else:
            return (handler, params)
    return (None, {})
CSS = '\n:root{--side-w:232px;--top-h:56px;--main-max:76rem}\nbody{min-height:100vh}\n.vh{position:absolute !important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}\n.app{display:grid;grid-template-columns:var(--side-w) minmax(0,1fr);min-height:100vh}\n.frame{min-width:0;display:flex;flex-direction:column}\n/* the side bar */\n.side{position:sticky;top:0;height:100vh;overflow-y:auto;background:var(--card);\n  border-right:var(--bw-hair) solid var(--rule);display:flex;flex-direction:column;\n  padding:var(--sp-xl) var(--sp-md) var(--sp-lg)}\n.brand{padding:0 var(--sp-m) var(--sp-xl);border-bottom:var(--bw-hair) solid var(--rule);margin-bottom:var(--sp-lg)}\n.brand-p{display:block;font:var(--w-bold) var(--type-floor)/var(--lh-title) var(--sans);\n  letter-spacing:var(--track-name);text-transform:uppercase;color:var(--accent);text-decoration:none}\n.brand-n{margin:var(--sp-s) 0 0;font:var(--w-mid) var(--type-panel)/var(--lh-title) var(--serif);color:var(--ink);\n  overflow-wrap:anywhere}\n.side nav.nv{position:static;background:none;border:0;padding:0;display:flex;flex-direction:column;flex:1 1 auto}\n.nv-g{margin:0 0 var(--sp-xl)}\n.nv-g ul{list-style:none;margin:0;padding:0}\n.nv-h{margin:0 0 var(--sp-xs);padding:0 var(--sp-m);font:var(--w-mid) var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink2)}\n.side nav.nv a{display:block;border:0;border-radius:var(--r-ctl);background:none;white-space:normal;\n  padding:var(--sp-s) var(--sp-m);margin:var(--sp-hair) 0;font:var(--w-body) var(--type-mid)/var(--lh-head) var(--sans);\n  color:var(--ink);text-decoration:none}\n.side nav.nv a:hover{background:var(--sunk)}\n.side nav.nv a[aria-current="page"]{background:var(--sunk);font-weight:var(--w-bold);\n  box-shadow:inset 3px 0 0 var(--accent)}\n.nv-foot{margin-top:auto;margin-bottom:0;padding-top:var(--sp-md);border-top:var(--bw-hair) solid var(--rule)}\n/* the top bar */\n.top{position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:var(--sp-md);flex-wrap:wrap;\n  min-height:var(--top-h);padding:var(--sp-sm) var(--sp-3xl);background:var(--paper);\n  border-bottom:var(--bw-hair) solid var(--rule)}\n.find{flex:1 1 16rem;max-width:30rem;margin:0}\n.find input{width:100%;font:var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-s) var(--sp-md)}\n.top-r{display:flex;align-items:center;gap:var(--sp-sm);margin-left:auto;flex-wrap:wrap}\n.when{font-size:var(--type-floor);color:var(--ink2);white-space:nowrap}\n.ro{font-size:var(--type-floor);color:var(--ink2);border:var(--bw-hair) solid var(--rule2);\n  border-radius:var(--r-pill);padding:var(--sp-hair) var(--sp-sm)}\n.rr{margin:0}\n.btn{display:inline-block;font:var(--w-mid) var(--type-floor)/1.2 var(--sans);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-s) var(--sp-md);\n  text-decoration:none;cursor:pointer;white-space:nowrap}\n.btn:hover{background:var(--sunk)}\n.menu{display:none}\n/* the page */\n.main{flex:1 1 auto;width:100%;max-width:calc(var(--main-max) + 2 * var(--sp-3xl));\n  padding:var(--sp-2xl) var(--sp-3xl) var(--sp-4xl)}\n.main:focus{outline:0}\n.main section{padding:0;border-top:0;scroll-margin-top:calc(var(--top-h) + var(--sp-md))}\n.main nav{position:static;z-index:auto;background:none;border:0;padding:0}\n.main nav a{font:inherit;color:inherit;background:none;border:0;border-radius:0;padding:0;white-space:normal}\n.main nav a:hover{background:none}\n.ph{display:flex;align-items:flex-end;justify-content:space-between;gap:var(--sp-lg);flex-wrap:wrap;\n  margin:0 0 var(--sp-xl)}\n.ph-w{min-width:0}\n.ph-t{margin:0;font:var(--w-mid) var(--type-question)/var(--lh-title) var(--serif);color:var(--ink);\n  letter-spacing:var(--track-answer)}\n.ph-s{margin:var(--sp-xs) 0 0;color:var(--ink2);font-size:var(--type-mid);max-width:var(--measure-lead)}\n.ph-a{display:flex;gap:var(--sp-sm);flex-wrap:wrap}\n.main > * + *{margin-top:var(--sp-lg)}\n.main > .ph + *{margin-top:0}\n/* crumbs */\n.crumbs ol{list-style:none;margin:0 0 var(--sp-sm);padding:0;display:flex;flex-wrap:wrap;\n  font-size:var(--type-floor);color:var(--ink2)}\n.crumbs li+li::before{content:"/";margin:0 var(--sp-sm);color:var(--rule2)}\n.crumbs a{color:var(--ink2)}\n.crumbs [aria-current]{color:var(--ink)}\n/* stat */\n.stats{display:grid;gap:var(--gap-grid);grid-template-columns:repeat(2,minmax(0,1fr))}\n@media (min-width:760px){.stats{grid-template-columns:repeat(auto-fit,minmax(11rem,1fr))}}\n.stat{display:flex;flex-direction:column;gap:var(--sp-xs);background:var(--card);\n  border:var(--bw-hair) solid var(--rule);border-radius:var(--r-box);padding:var(--sp-md) var(--sp-lg);\n  color:var(--ink);text-decoration:none;min-width:0}\na.stat:hover{border-color:var(--rule2);background:var(--sunk)}\n.stat-l{font:var(--w-mid) var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink2)}\n.stat-v{font:var(--w-bold) var(--type-question)/1.15 var(--sans);font-variant-numeric:tabular-nums lining-nums;color:var(--ink)}\n.stat-n{font-size:var(--type-floor);line-height:var(--lh-head);color:var(--ink2)}\na.stat .stat-l{color:var(--accent)}\n/* card */\n.pn{background:var(--card);border:var(--bw-hair) solid var(--rule);border-radius:var(--r-box);min-width:0}\n.pn-h{display:flex;align-items:center;justify-content:space-between;gap:var(--sp-md);flex-wrap:wrap;\n  padding:var(--sp-md) var(--sp-lg);border-bottom:var(--bw-hair) solid var(--rule)}\n.pn-t{margin:0;font:var(--w-bold) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink)}\n.pn-a{display:flex;gap:var(--sp-sm);flex-wrap:wrap}\n.pn-b{padding:var(--sp-lg)}\n.pn-b.flush{padding:0}\n.pn-b.flush .tbl{border:0;border-radius:0 0 var(--r-box) var(--r-box)}\n.pn-b > :first-child{margin-top:0}\n.pn-b > :last-child{margin-bottom:0}\n.pn-f{padding:var(--sp-sm) var(--sp-lg);border-top:var(--bw-hair) solid var(--rule);font-size:var(--type-floor);color:var(--ink2)}\n/* callout */\n.co{border:var(--bw-hair) solid var(--rule);border-left:var(--bw-item) solid var(--line-mark);\n  border-radius:var(--r-ctl);background:var(--card);padding:var(--sp-m) var(--sp-lg);font-size:var(--type-floor)}\n.co b{display:block;font:var(--w-bold) var(--type-floor)/var(--lh-head) var(--sans)}\n.co p{margin:var(--sp-hair) 0 0;max-width:var(--measure-lead)}\n.co-good{border-left-color:var(--good);background:var(--good-bg)}\n.co-good b{color:var(--good)}\n.co-warn{border-left-color:var(--warn);background:var(--warn-bg)}\n.co-warn b{color:var(--warn)}\n.co + .co{margin-top:var(--sp-sm)}\n/* table */\n.tbl{overflow-x:auto;border:var(--bw-hair) solid var(--rule);border-radius:var(--r-box);background:var(--card)}\n.tbl table{background:transparent}\n.tbl caption{padding:var(--sp-md) var(--sp-lg) var(--sp-sm);font-size:var(--type-floor);color:var(--ink2)}\n.tbl th{font:var(--w-mid) var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink2);\n  padding:var(--sp-sm) var(--sp-lg);border-bottom:var(--bw-hair) solid var(--rule2);position:static}\n.tbl td{padding:var(--sp-sm) var(--sp-lg);line-height:var(--lh-head);vertical-align:middle}\n.tbl tbody tr:hover td{background:var(--sunk)}\n/* tabs */\n.tabs{display:flex;gap:var(--sp-xs);flex-wrap:wrap;border-bottom:var(--bw-hair) solid var(--rule)}\n.tabs a.tab{padding:var(--sp-sm) var(--sp-md);font:var(--w-body) var(--type-mid)/var(--lh-head) var(--sans);\n  color:var(--ink2);text-decoration:none;border-bottom:var(--bw-strong) solid transparent}\n.tabs a.tab:hover{color:var(--ink)}\n.tabs a.tab[aria-current="page"]{color:var(--ink);font-weight:var(--w-bold);border-bottom-color:var(--accent)}\n/* meter */\n.mtr + .mtr{margin-top:var(--sp-md)}\n.mtr-s{display:flex;gap:var(--sp-xs);max-width:24rem}\n.mtr-s i{display:block;height:var(--sp-m);flex:1 1 0;border:var(--bw-hair) solid var(--line-mark);\n  border-radius:var(--r-bar);background:var(--sunk)}\n.mtr-s i.on{background:var(--accent);border-color:var(--accent)}\n.mtr-t{display:block;max-width:24rem;height:var(--sp-m);border:var(--bw-hair) solid var(--line-mark);\n  border-radius:var(--r-bar);background:var(--sunk);overflow:hidden}\n.mtr-f{display:block;height:100%;background:var(--accent)}\n.mtr-l{margin:var(--sp-xs) 0 0;font-size:var(--type-floor);color:var(--ink2);font-variant-numeric:tabular-nums}\n/* pager */\n.pg{display:flex;align-items:center;gap:var(--sp-md);flex-wrap:wrap;font-size:var(--type-floor)}\n.pg .pg-a,.pg .pg-x{border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-xs) var(--sp-md);\n  background:var(--card);color:var(--ink);text-decoration:none}\n.pg .pg-a:hover{background:var(--sunk)}\n.pg .pg-x{color:var(--ink2);border-color:var(--rule);background:transparent}\n.pg-n{color:var(--ink2);font-variant-numeric:tabular-nums}\n/* empty */\n.emp{border:var(--bw-hair) dashed var(--rule2);border-radius:var(--r-box);padding:var(--sp-2xl) var(--sp-xl);\n  text-align:center;background:var(--card)}\n.emp-t{margin:0;font:var(--w-mid) var(--type-panel)/var(--lh-title) var(--serif)}\n.emp-x{margin:var(--sp-s) auto 0;max-width:var(--measure-prose);color:var(--ink2);font-size:var(--type-mid)}\n.emp-a{margin:var(--sp-lg) 0 0}\n/* state: a shape and a word */\n.sp{display:inline-flex;align-items:center;gap:var(--sp-s);font:var(--w-mid) var(--type-floor)/1.5 var(--sans);\n  color:var(--ink);border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-pill);\n  padding:0 var(--sp-sm) 0 var(--sp-s);white-space:nowrap;background:var(--card)}\n.shp{display:inline-block;flex:none;width:11px;height:11px;border-radius:var(--sp-hair);\n  color:var(--ink2);background:currentColor;vertical-align:middle}\n.shp-solid{color:var(--good)}\n.shp-ring{color:var(--ink);background:radial-gradient(transparent 0 2px,currentColor 2.6px)}\n.shp-cut{color:var(--warn);background:linear-gradient(225deg,transparent 0 3.5px,currentColor 3.5px)}\n.shp-hollow{color:var(--ink2);background:transparent;border:var(--bw-mark) solid currentColor}\n.shp-none{background:transparent;border:var(--bw-mark) dashed currentColor}\n/* a task key, a person */\na.tk{font-family:var(--mono);letter-spacing:var(--track-key);color:var(--accent);text-decoration:none;white-space:nowrap}\na.tk:hover{text-decoration:underline}\n.tk-t{color:var(--ink)}\na.pl{color:var(--ink);text-decoration:none;white-space:nowrap}\na.pl:hover{text-decoration:underline}\na.pl .gl{color:var(--who,var(--ink2))}\n/* a path: a row of keys */\n.kr{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;align-items:center;gap:var(--sp-xs) 0;\n  font-size:var(--type-floor)}\n.kr li{display:inline-flex;align-items:center;gap:var(--sp-xs)}\n.kr li+li::before{content:"\\2192";color:var(--ink2);margin:0 var(--sp-s)}\n.kr .kr-more{color:var(--ink2)}\n/* small helpers a page may use */\n.plain{list-style:none;margin:0;padding:0}\n.plain li{padding:var(--sp-xs) 0}\n.row{display:flex;flex-wrap:wrap;gap:var(--sp-sm) var(--sp-lg);align-items:center;margin:0}\n.parts{display:grid;gap:var(--sp-lg);align-items:start;grid-template-columns:repeat(auto-fit,minmax(min(100%,30rem),1fr))}\n.parts > .pn:has(.tbl),.parts > .pn:has(.mc){grid-column:1 / -1}\n.call{margin:0 0 var(--sp-md);font-size:var(--type-floor);color:var(--ink2);overflow-wrap:anywhere}\n/* a task as a square in a picture */\n.sq{fill:var(--ink2);stroke:none}\n.sq-ready{fill:var(--good)}\n.sq-doing{fill:var(--ink)}\n.sq-review{fill:var(--warn)}\n.sq-waiting{fill:none;stroke:var(--ink2)}\n.sq-other{fill:none;stroke:var(--ink2);stroke-dasharray:2 2}\n.sq-row{display:block;max-width:100%;height:auto}\n/* a sort head */\n.tbl th[aria-sort] a.th-s{color:inherit;text-decoration:none;display:inline-flex;gap:var(--sp-xs);align-items:center}\n.tbl th[aria-sort] a.th-s:hover{color:var(--ink);text-decoration:underline}\n.tbl th[aria-sort="none"] .th-m{opacity:.45}\n.tbl th[aria-sort="ascending"],.tbl th[aria-sort="descending"]{color:var(--ink)}\n/* the month grid */\n.mc-h{display:flex;align-items:center;justify-content:space-between;gap:var(--sp-sm);margin:0 0 var(--sp-sm)}\n.mc-m{margin:0;font:var(--w-bold) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink);text-align:center}\n.mc-box{overflow-x:auto;border:var(--bw-hair) solid var(--rule);border-radius:var(--r-box);background:var(--card)}\n.mc-t{width:100%;min-width:42rem;table-layout:fixed;border-collapse:collapse;background:transparent}\n.mc-t th{padding:var(--sp-xs) var(--sp-s);font:var(--w-mid) var(--type-floor)/var(--lh-head) var(--sans);\n  color:var(--ink2);text-align:left;border-bottom:var(--bw-hair) solid var(--rule2)}\n.mc-t abbr{text-decoration:none}\n.mc-d{vertical-align:top;height:6.5rem;padding:var(--sp-xs) var(--sp-s);border:var(--bw-hair) solid var(--rule);\n  font-size:var(--type-floor);line-height:var(--lh-head);overflow:hidden}\n.mc-t tr > .mc-d:first-child{border-left:0}\n.mc-t tr > .mc-d:last-child{border-right:0}\n.mc-t tbody tr:last-child .mc-d{border-bottom:0}\n.mc-n{display:inline-block;min-width:1.6em;font-weight:var(--w-bold);color:var(--ink);text-decoration:none;\n  border-radius:var(--r-ctl);padding:0 var(--sp-xs)}\na.mc-n:hover{background:var(--sunk);text-decoration:underline}\n.mc-note{display:block;color:var(--ink2);overflow-wrap:anywhere}\n.mc-i{list-style:none;margin:var(--sp-xs) 0 0;padding:0}\n.mc-i li{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n.mc-more a{color:var(--ink2)}\n.mc-out{background:var(--sunk)}\n.mc-out .mc-n{color:var(--ink2);font-weight:var(--w-body)}\n.mc-off{background:repeating-linear-gradient(135deg,var(--sunk) 0 6px,transparent 6px 12px)}\n.mc-off .mc-n{color:var(--ink2)}\n.mc-wait{box-shadow:inset 3px 0 0 var(--warn)}\n.mc-work{box-shadow:inset 3px 0 0 var(--good)}\n.mc-sel{outline:var(--bw-strong) solid var(--accent);outline-offset:calc(-1 * var(--bw-strong))}\n.mc-sel .mc-n{background:var(--accent);color:var(--card)}\n/* copy */\n.cpw{display:inline-flex;align-items:center;gap:var(--sp-xs);vertical-align:middle;flex-wrap:wrap}\n.cp{font:var(--w-mid) var(--type-floor)/1.2 var(--sans);color:var(--ink2);background:transparent;\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-hair) var(--sp-s);cursor:pointer}\n.cp:hover{color:var(--ink);background:var(--sunk)}\n.cp[data-done]{color:var(--good);border-color:var(--good)}\ndetails.cp-x{display:block;flex:1 1 100%;margin:0;padding:0;border:0;border-radius:0;background:none;box-shadow:none}\n.cp-x summary{display:inline;padding:0;margin:0;font:var(--w-body) var(--type-floor)/var(--lh-head) var(--sans);\n  color:var(--ink2);cursor:pointer;background:none;border:0;text-decoration:underline}\n.cp-x summary::before,.cp-x summary::after{content:none}\n.cp-x textarea{display:block;width:min(36rem,100%);margin-top:var(--sp-xs);font:var(--type-floor)/var(--lh-head) var(--mono);\n  color:var(--ink);background:var(--paper);border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);\n  padding:var(--sp-s)}\n:focus-visible{outline:var(--bw-strong) solid var(--accent);outline-offset:2px}\n/* the narrow screen: the side bar becomes a menu */\n@media (max-width:759px){\n  .app{grid-template-columns:minmax(0,1fr)}\n  .side{position:fixed;left:0;top:0;bottom:0;z-index:40;width:min(var(--side-w),86vw);\n    transform:translateX(-100%);visibility:hidden;box-shadow:var(--shadow)}\n  .side.open{transform:none;visibility:visible}\n  .menu{display:inline-block;order:1}\n  .top{padding:var(--sp-sm) var(--gutter);gap:var(--sp-sm)}\n  .top-r{display:contents}\n  .rr{order:2;margin-left:auto}\n  .ro{order:2;margin-left:auto}\n  #theme{order:3}\n  .find{order:4;flex:1 1 100%;max-width:none}\n  .when{order:5;flex:1 1 100%;white-space:normal}\n  .main{padding:var(--sp-xl) var(--gutter) var(--sp-3xl)}\n  .ph-t{font-size:var(--type-sub)}\n}\n@media print{.side,.top{display:none}.app{display:block}}\n.pd{display:flex;flex-direction:column;gap:var(--sp-hair);margin:0 0 var(--sp-md)}\n.pd p{margin:0}\n.pd-m{font:var(--w-body) var(--type-panel)/var(--lh-title) var(--sans);color:var(--ink)}\n.pd-m b{font-weight:var(--w-bold)}\n.pd-k{color:var(--ink2);font-weight:var(--w-mid)}\n.pd-o{font:var(--w-body) var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink2)}\n.pd-o b{color:var(--ink);font-weight:var(--w-mid)}\n.pd-grow{margin:0 0 var(--sp-md);padding:var(--sp-sm) var(--sp-md);border-left:3px solid var(--warn);\n  background:var(--warn-bg);color:var(--ink);border-radius:var(--r-box)}\n.ol{margin:0 0 var(--sp-md);padding:var(--sp-sm) var(--sp-md);border-left:3px solid var(--rule2);\n  font-size:var(--type-floor);color:var(--ink);max-width:var(--measure-lead)}\n.ol b{font-weight:var(--w-mid)}\n.ol span{display:block;color:var(--ink2);margin-top:var(--sp-hair)}\n.rba{margin:var(--sp-xs) 0 0;font-size:var(--type-floor);color:var(--ink)}\n'
JS = '\n(function(){\n  var d=document.documentElement;\n  try{\n    var m=/[?&]theme=(dark|light)/.exec(location.search);\n    var t=m?m[1]:window.localStorage.getItem("planner-theme");\n    if(t==="dark"||t==="light"){d.setAttribute("data-theme",t);}\n  }catch(e){}\n  function now(){\n    var t=d.getAttribute("data-theme");\n    if(t){return t;}\n    return window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";\n  }\n  document.addEventListener("DOMContentLoaded",function(){\n    var b=document.getElementById("theme");\n    function say(){if(!b){return;}var dark=now()==="dark";\n      b.textContent=dark?"Light theme":"Dark theme";b.setAttribute("aria-pressed",dark?"true":"false");}\n    say();\n    if(b){b.addEventListener("click",function(){\n      var next=now()==="dark"?"light":"dark";d.setAttribute("data-theme",next);\n      try{window.localStorage.setItem("planner-theme",next);}catch(e){}\n      say();});}\n    var menu=document.getElementById("menu"),side=document.getElementById("side");\n    function shut(){if(side.classList.contains("open")){side.classList.remove("open");\n      menu.setAttribute("aria-expanded","false");menu.focus();}}\n    if(menu&&side){\n      menu.addEventListener("click",function(){\n        var open=!side.classList.contains("open");side.classList.toggle("open",open);\n        menu.setAttribute("aria-expanded",open?"true":"false");\n        if(open){var a=side.querySelector("a");if(a){a.focus();}}});\n      document.addEventListener("keydown",function(e){if(e.key==="Escape"){shut();}});\n      document.addEventListener("click",function(e){\n        if(side.classList.contains("open")&&!side.contains(e.target)&&e.target!==menu){shut();}});\n    }\n    var cps=document.querySelectorAll(".cp[hidden]");\n    for(var i=0;i<cps.length;i++){cps[i].removeAttribute("hidden");}\n  });\n  /* copy: the clipboard where the page is a secure one, a hidden textarea everywhere else */\n  function byHand(t){\n    var a=document.createElement("textarea"),ok=false;\n    a.value=t;a.setAttribute("readonly","");\n    a.style.position="fixed";a.style.top="0";a.style.left="0";a.style.opacity="0";\n    document.body.appendChild(a);a.select();\n    try{a.setSelectionRange(0,t.length);}catch(e){}\n    try{ok=document.execCommand("copy");}catch(e){ok=false;}\n    document.body.removeChild(a);\n    return ok;\n  }\n  function copyText(t,done){\n    if(navigator.clipboard&&window.isSecureContext){\n      navigator.clipboard.writeText(t).then(function(){done(true);},function(){done(byHand(t));});\n    }else{done(byHand(t));}\n  }\n  document.addEventListener("click",function(e){\n    var b=e.target&&e.target.closest?e.target.closest(".cp"):null;\n    if(!b){return;}\n    var t=b.getAttribute("data-copy")||"",live=b.nextElementSibling;\n    var word=b.getAttribute("data-word");\n    if(word===null){word=b.textContent;b.setAttribute("data-word",word);}\n    copyText(t,function(ok){\n      b.focus();\n      var said=ok?(b.getAttribute("data-said")||"Copied"):"Could not copy: select the text and press Ctrl+C";\n      b.textContent=ok?"Copied":"Not copied";\n      if(ok){b.setAttribute("data-done","");}\n      if(live){live.textContent="";setTimeout(function(){live.textContent=said;},50);}\n      if(!ok){var x=b.parentNode.querySelector(".cp-x");if(x){x.open=true;}}\n      clearTimeout(b._cpT);\n      b._cpT=setTimeout(function(){b.textContent=word;b.removeAttribute("data-done");\n        if(live){live.textContent="";}},2000);\n    });\n  });\n})();\n'

def _all_modules():
    check = _check_module()
    return _modules() + ([check] if check is not None else [])

def app_css():
    return '\n'.join([design.style_sheet(), CSS] + [getattr(m, 'CSS', '') for m in _all_modules() if getattr(m, 'CSS', '')])

def app_js():
    return '\n'.join([JS] + [getattr(m, 'JS', '') for m in _all_modules() if getattr(m, 'JS', '')])
HTML = 'text/html; charset=utf-8'

def _answer(status, kind, text):
    body = text.encode('utf-8')
    return (status, [('Content-Type', kind), ('Content-Length', str(len(body))), ('Cache-Control', 'no-cache')], body)

def respond(state, method, path, query):
    path = path or '/'
    q = parse_query(query)
    meta = state.get('meta') or {}
    if path == '/assets/app.css':
        return _answer(200, 'text/css; charset=utf-8', app_css())
    if path == '/assets/app.js':
        return _answer(200, 'text/javascript; charset=utf-8', app_js())
    if path == '/export/plan.json':
        return _answer(200, 'application/json; charset=utf-8', plan_json(state['plan']) + '\n')
    if path == '/export/brief.html':
        return _answer(200, HTML, brief.render_brief(state['plan'], meta.get('title') or 'Plan'))
    handler, params = match(path)
    ctx = Ctx(state, q, params)
    if handler is None:
        page = _not_found(unquote(path))
    elif not ctx.plan.get('ok') and handler is not parts_page:
        page = _refused(ctx.plan)
    else:
        try:
            page = handler(ctx)
        except Exception as e:
            page = Page('This page could not be drawn', callout('warn', '%s: %s' % (type(e).__name__, e), 'Something broke'), status=500)
        if page is None:
            page = _not_found(unquote(path))
        elif isinstance(page, tuple):
            return page
    return _answer(page.status, HTML, shell(meta, page, q))

def dumps(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
