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
import re
from fractions import Fraction
from . import address_text, credit_text, design
from .calendar_core import make_axis, round_half_up
from .shapes import natural_key, parse_date
from .text_core import date_text, hours_text, plural
GAP = 'Not kept in this plan'
MAP_LIMIT = 400
FLOW_LIMIT = 400
PANE_LIMIT = 400
PATH_KEYS = 40
SEARCH_FROM = 30
CHAR = 0.6
READING_PX = 938
STATE_WORDS = {'waiting': 'not started', 'mine': 'being built', 'returned': 'back from review', 'with_reviewer': 'with a reviewer', 'accepted': 'accepted, waiting for the merge', 'closed': 'already merged', 'outside': 'from outside the team'}
ORDER_WORDS = {'started': 'work already started', 'float': 'how little room it has to slip', 'float_band': 'how little room it has to slip', 'unlock_hours': 'the hours of work it frees', 'unlock_now': 'how many tasks can start right after it', 'importance': 'importance', 'due_slack': 'how close its promised day is', 'age': 'how long it has waited', 'size': 'the smaller task first', 'key': 'the key', 'freed': 'the tasks it frees', 'float_hours': 'how little room it has to slip'}
STOP_HEADS = {'W_STARTED_BEFORE_BLOCKER': ('stop', False), 'W_DUE_AT_RISK': ('late', True)}
PLAIN_WORDS = (('\\bfloat\\b', 'spare time'), ('\\bcritical path\\b', 'longest chain'), ('\\bcritical\\b', 'on the longest chain'), ('\\bp80\\b', '80 runs in every 100'))
_PLAIN = tuple(((re.compile(a), b) for a, b in PLAIN_WORDS))

def _say(text):
    text = str(text)
    for pattern, words in _PLAIN:
        text = pattern.sub(words, text)
    return esc(text)

def esc(text):
    return str(text).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;').replace("'", '&#39;')

def text_width(text, size):
    return len(str(text)) * size * CHAR

def fit(text, width, size):
    text = str(text)
    room = int(width // (size * CHAR))
    if len(text) <= room:
        return text
    if room < 2:
        return ''
    return text[:room - 1].rstrip() + '…'

def percent(share):
    return round_half_up(Fraction(str(share)) * 100)

def number(value):
    text = ('%.4f' % float(value)).rstrip('0').rstrip('.')
    return text or '0'

def _one(x):
    tenths = round_half_up(Fraction(str(x)) * 10)
    text = '%s%d.%d' % ('-' if tenths < 0 else '', abs(tenths) // 10, abs(tenths) % 10)
    return text[:-2] if text.endswith('.0') else text

def _num(n):
    return '{:,}'.format(n)

def _people_word(n):
    return '%s %s' % (_num(n), 'person' if n == 1 else 'people')

def _days_word(text):
    return '%s %s' % (text, 'day' if text in ('1', '-1') else 'days')

def _work_minutes(plan, part_id):
    part = (plan.get('cpm') or {}).get('parts', {}).get(part_id) or {}
    return part.get('duration')

def _gap():
    return '<span class="gapv" aria-label="%s">—</span>' % GAP

def _or_gap(value, suffix=''):
    if value is None or value == '':
        return _gap()
    return esc('%s%s' % (value, suffix))

def _split_when(text):
    parts = str(text).rsplit(' ', 2)
    return (parts[0], parts[1] + ' ' + parts[2]) if len(parts) == 3 else (str(text), '')

def _day_of(text):
    return _split_when(text)[0]

def _and_list(items):
    items = [str(x) for x in items]
    if not items:
        return ''
    if len(items) == 1:
        return items[0]
    return '%s and %s' % (', '.join(items[:-1]), items[-1])

def _key(k):
    return '<span class="mono">%s</span>' % esc(k)

def _chain_badge():
    return '<span class="b b-chain">longest chain</span>'

def dev_slot(plan):
    people = (plan.get('team') or {}).get('people') or []
    ids = [p['id'] for p in people]
    if not ids:
        ids = sorted((plan.get('team') or {}).get('developers') or [], key=natural_key)
    return {pid: i % design.SLOTS for i, pid in enumerate(ids)}

class People:

    def __init__(self, plan):
        self.plan = plan
        self.slots = dev_slot(plan)
        self.rows = {p['id']: p for p in (plan.get('team') or {}).get('people') or []}
        self.order = [p['id'] for p in (plan.get('team') or {}).get('people') or []]
        if not self.order:
            self.order = sorted(self.slots, key=natural_key)
        self.devs = sorted((plan.get('team') or {}).get('developers') or [], key=natural_key)
        self.revs = sorted((plan.get('team') or {}).get('reviewers') or [], key=natural_key)

    def slot(self, pid):
        return self.slots.get(pid)

    def row(self, pid):
        return self.rows.get(pid) or {}

    def role(self, pid):
        return self.row(pid).get('role') or ('reviewer' if pid in self.revs else 'developer')

    def glyph(self, pid):
        s = self.slot(pid)
        return design.GLYPHS[s] if s is not None else ''

    def shape(self, pid):
        s = self.slot(pid)
        return design.SHAPES[s] if s is not None else GAP

    def style(self, pid):
        s = self.slot(pid)
        return design.who_style(s) if s is not None else '--who:var(--line-mark)'

    def fill(self, pid):
        s = self.slot(pid)
        return 'var(--who-%d)' % (s + 1) if s is not None else 'var(--line-mark)'

    def soft(self, pid):
        s = self.slot(pid)
        return 'var(--who-%d-soft)' % (s + 1) if s is not None else 'var(--sunk)'

    def mark(self, pid):
        if not pid:
            return _gap()
        return '<span class="who-name" style="%s"><span class="gl" aria-hidden="true">%s</span>%s</span>' % (self.style(pid), esc(self.glyph(pid)), esc(pid))

def _legend(plan, people, counts):
    out = []
    for pid in people.order:
        tasks = counts.get(pid, 0)
        bits = '%s — %s, %s' % (pid, people.shape(pid), people.role(pid))
        if people.role(pid) == 'developer':
            bits += ' (%s)' % plural(tasks, 'task')
        out.append('<li style="%s"><span class="gl" aria-hidden="true">%s</span>%s</li>' % (people.style(pid), esc(people.glyph(pid)), esc(bits)))
    out.append('<li><span class="swatch" aria-hidden="true"></span>on the longest chain — a rule in the colour of the text laid along the bar, never a person’s colour, and the words “longest chain” wherever the task is listed</li>')
    return '<ul class="legend">%s</ul>' % ''.join(out)
DRAWN_DAYS_LIMIT = 20000

def axis_days(plan, n_days=0, through_date=None):
    days = plan['axis']['days']
    params = plan.get('parameters')

    def enough(rows):
        return bool(rows) and len(rows) >= n_days and (through_date is None or rows[-1]['date'] >= through_date)
    if enough(days) or not params:
        return days
    axis = make_axis(params)
    base = plan['axis']['base_year']
    out = list(days)
    while not enough(out) and len(out) < DRAWN_DAYS_LIMIT:
        day = axis.date_of(len(out))
        out.append({'day': len(out), 'date': day.isoformat(), 'text': date_text(day, base), 'weekday': day.weekday()})
    return out

class Scale:

    def __init__(self, plan, last, left=0, gutter=6):
        self.D = plan['axis']['minutes_per_day']
        self.t0 = plan['axis']['t0']
        n_days = max(1, -(-last // self.D))
        self.days = axis_days(plan, n_days + 1)
        self.n_days = n_days
        room = READING_PX - left
        self.px_day = float(max(design.DAY_MIN, min(design.DAY_MAX, room // n_days)))
        self.left = left
        self.width = int(left + self.n_days * self.px_day + gutter)
        self.down = float(design.DAY_DOWN)
        self.height_down = int(self.n_days * self.down + gutter)

    def x(self, t):
        return self.left + t / self.D * self.px_day

    def y(self, t):
        return t / self.D * self.down

    def mondays(self):
        rows = self.days[:self.n_days + 1]
        out = [d for d in rows if d['weekday'] == 0]
        if rows and (not out or out[0]['day'] != 0):
            out.insert(0, rows[0])
        return out

def _axis_across(scale, top, height):
    base = top + design.AXIS_H - 1
    out = ['<line x1="%.1f" y1="%d" x2="%d" y2="%d" stroke="var(--chart-axis)" stroke-width="1"/>' % (scale.left, base, scale.width, base)]
    last_right = None
    for d in scale.mondays():
        x = scale.x(d['day'] * scale.D)
        out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="var(--chart-grid)" stroke-width="1"/>' % (x, base, x, base + height))
        half = text_width(d['text'], design.LABEL) / 2
        if last_right is not None and x - half <= last_right + 8:
            continue
        over = x + half > scale.width
        if over and scale.width - 2 * half <= last_right + 8:
            continue
        out.append('<text class="axlabel" x="%.1f" y="%d" font-size="%d" fill="var(--ink2)" text-anchor="%s">%s</text>' % (scale.width if over else x, base - 8, design.LABEL, 'end' if over else 'middle', esc(d['text'])))
        last_right = scale.width if over else x + half
    return ''.join(out)

def _axis_down(scale, left, width):
    out = ['<line x1="%d" y1="0" x2="%d" y2="%d" stroke="var(--chart-axis)" stroke-width="1"/>' % (left - 1, left - 1, scale.height_down)]
    last_bottom = None
    for d in scale.mondays():
        y = scale.y(d['day'] * scale.D)
        out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="var(--chart-grid)" stroke-width="1"/>' % (left - 1, y, left + width, y))
        if last_bottom is None or y - design.LABEL > last_bottom + 4:
            out.append('<text class="axlabel" x="0" y="%.1f" font-size="%d" fill="var(--ink2)">%s</text>' % (y + design.LABEL, design.LABEL, esc(d['text'])))
            last_bottom = y + design.LABEL
    return ''.join(out)

def _svg(width, height, label, body, css_class=''):
    return '<svg%s width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">%s</svg>' % (' class="%s"' % css_class if css_class else '', width, height, width, height, esc(label), body)

def _chart(label, svg, width, note=''):
    return '<div class="chart"><div class="scroller" tabindex="0" role="group" aria-label="%s">%s</div><p class="chartnote" data-w="%d"%s></p></div>' % (esc('%s. Scrolls sideways; the left and right arrow keys work.' % label), svg, width, ' data-note="%s"' % esc(note) if note else '')

def _cell(value, num=False, wrap=False, head=False, mono=False, node=None):
    classes = []
    if num:
        classes.append('num')
    if wrap:
        classes.append('wrapcell')
    if mono:
        classes.append('mono')
    tag = 'th' if head else 'td'
    inner = node if node is not None else _gap() if value is None or value == '' else esc(value)
    return '<%s%s%s>%s</%s>' % (tag, ' class="%s"' % ' '.join(classes) if classes else '', ' scope="col"' if head else '', inner, tag)

def _table(label, head, rows, caption='', gaps=False, search=False):
    out = []
    searchable = search and len(rows) > SEARCH_FROM
    name = label.lower().replace(' ', '-')
    if searchable:
        out.append('<div class="srch"><label for="find-%s">Search this list</label><input type="search" id="find-%s" data-find-in="rows-%s" placeholder="a task, a name, a day"></div><p class="count" id="count-%s" data-rows="%d"></p>' % (name, name, name, name, len(rows)))
    cells = ''.join((_cell(w, num=n, wrap=p, head=True) for w, n, p in head))
    body = []
    for row_cells, on_chain, find in rows:
        body.append('<tr%s%s>%s</tr>' % (' class="is-chain"' if on_chain else '', ' data-find="%s"' % esc(str(find).lower()) if searchable else '', row_cells))
    out.append('<div class="scroller" tabindex="0" role="group" aria-label="%s"><table%s>%s<thead><tr>%s</tr></thead><tbody%s>%s</tbody></table></div><p class="note tablenote" hidden></p>' % (esc('%s, scrolls sideways; the left and right arrow keys work.' % label), '', '<caption>%s</caption>' % esc(caption) if caption else '', cells, ' id="rows-%s" data-count="count-%s"' % (name, name) if searchable else '', ''.join(body)))
    if gaps:
        out.append('<p class="note">A dash in this table means: %s.</p>' % GAP)
    return ''.join(out)

def _fold(fold_id, what, hint, body, open_now=False):
    return '<details id="%s"%s><summary><span class="what">%s<span class="hint">%s</span></span></summary><div class="fold-body">%s</div></details>' % (fold_id, ' open' if open_now else '', what, esc(hint), body)

def _folds_head():
    return '<p class="folds-head">Open what you doubt</p>'

def _stop(head, words, warn=True):
    return '<div class="stop%s"><b>%s</b>%s</div>' % (' warnstop' if warn else '', esc(head), _say(words))

def render(plan, title='Plan'):
    if not plan.get('ok'):
        body = '<section id="s1" aria-labelledby="q1"><p class="eyebrow">The plan</p><h1 class="q" id="q1">Can this plan be made?</h1><p class="a small">No.</p><p class="because">The plan was not made, so there is no date, no map and no order. Every reason the input was refused is listed below, in the words of the thing that refused it.</p>%s</section>' % _problems_list(plan.get('problems') or [])
        return _page(title, '', '', body, _foot(plan))
    people = People(plan)
    body = '\n'.join([_screen_plan(plan, people), _screen_next(plan, people), _screen_task(plan, people), _screen_stuck(plan, people)])
    return _page(title, _mast(plan, people), _nav(), body, _foot(plan))
SCREENS = (('s1', '1', 'Lands', 'The plan'), ('s2', '2', 'Next', 'The queue'), ('s3', '3', 'One task', 'One task'), ('s4', '4', 'Stuck', 'The flow'))

def _page(title, mast, nav, body, foot):
    return '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>%s</title>\n<style>%s</style>\n</head>\n<body>\n<a class="skip" href="#s1">Skip to the answer</a>\n%s\n%s\n<main class="wrap" id="main">\n%s\n</main>\n%s\n<script>%s</script>\n</body>\n</html>\n' % (esc(title), design.style_sheet(), mast, nav, body, foot, SCRIPT)

def _mast(plan, people):
    counts = plan['counts']
    tracks = sorted({t['track'] for t in plan['graph']['tasks'].values() if t.get('track')})
    bits = ['%s in, %s still open, %s h of work left' % (plural(counts['input'], 'task'), _num(counts['open']), hours_text(counts['work_minutes']))]
    if tracks:
        bits.append('%s of work: %s' % (plural(len(tracks), 'kind'), _and_list(tracks)))
    bits.append('%s and %s' % (plural(len(people.devs), 'developer'), plural(len(people.revs), 'reviewer')))
    bits.append('planned from %s' % plan['axis']['start'])
    return '<header class="mast wrap"><p class="name">Unblocker</p><p class="sub">%s</p></header>' % esc(' · '.join(bits))

def _nav():
    links = ''.join(('<a href="#%s"><span class="n">%s</span>%s</a>' % (i, n, word) for i, n, word, _ in SCREENS))
    return '<nav aria-label="The four questions"><div class="wrap navrow">%s<span class="spacer"></span><button class="btn" type="button" id="allfolds" aria-pressed="false">Open every fold</button><button class="btn" type="button" id="theme">Dark</button></div></nav>' % links

def _foot(plan):
    if not plan.get('ok'):
        return '<footer class="wrap"><p><b>%s</b></p><p>%s</p><p>The plan was refused, so this page carries no numbers at all. It loads nothing from anywhere and works with the machine offline.</p></footer>' % (esc(credit_text()), esc(address_text()))
    counts, axis = (plan['counts'], plan['axis'])
    fc = plan.get('forecast')
    runs = '%s %s' % (_num(fc['runs']), 'run' if fc['runs'] == 1 else 'runs') if fc else 'no runs'
    chains = plural(plan['cpm']['critical_paths_count'], 'longest chain') if plan['cpm']['critical_paths_count'] == 1 else '%s longest chains' % _num(plan['cpm']['critical_paths_count'])
    zone = axis.get('time_zone_label')
    return '<footer class="wrap"><p><b>%s</b></p><p>%s</p><p>%s</p></footer>' % (esc(credit_text()), esc(address_text()), esc('Every word and number above is drawn from one run of the planner over %s: %s, %s, %s of work. Times are this team’s own clock%s. Where the plan holds no number the page prints a dash and says so. This page loads nothing from anywhere and works with the machine offline.' % (plural(counts['input'], 'task'), runs, chains, plural(counts['parts'], 'piece'), ' (%s)' % zone if zone else '; no time zone is kept in this plan')))

def _section(index, question, rungs):
    sid, _, _, eyebrow = SCREENS[index]
    tag = 'h1' if index == 0 else 'h2'
    return '<section id="%s" aria-labelledby="q%d"><p class="eyebrow">%s</p><%s class="q" id="q%d">%s</%s>%s' % (sid, index + 1, esc(eyebrow), tag, index + 1, esc(question), tag, rungs)

def _written_rule(plan):
    return (plan.get('parameters') or {}).get('start_when', 'merged') == 'written'

def _plain_date_words(plan):
    fc = plan.get('forecast')
    plain = plan['schedule']['end']['text']
    floor = plan['cpm']['end']['text']
    tail = 'Nothing can end before <strong>%s</strong>: that is the longest chain of work, and no team size beats it.' % esc(floor)
    if fc and fc['end']['earliest']['minute'] < plan['cpm']['end']['minute']:
        tail = 'On the estimates as they were given, no team size ends before <strong>%s</strong>: that is the longest chain of work. The earliest of the %s runs ended <strong>%s</strong>: a run can end sooner than that when its work or its waiting comes in under the figures the plan was given.' % (esc(floor), _num(fc['runs']), esc(fc['end']['earliest']['text']))
    if _written_rule(plan):
        tail = 'Tasks here start on written code, before what they build on is merged, so the longest chain is no floor under the end: the plan may end before it or after it.'
    if not fc:
        return 'With nothing at all going wrong the plan ends <strong>%s</strong>. The simulation was not run for this plan, so there is no number for how likely that is. %s' % (esc(plain), tail)
    runs = fc['runs']
    reached = round_half_up(Fraction(str(fc['end']['on_or_before_plain'])) * runs)
    if reached == 0:
        share_words = '<strong>no run of %s</strong> came in that early, so that date is not the promise' % _num(runs)
    elif Fraction(str(fc['end']['on_or_before_plain'])) >= Fraction(1, 2):
        share_words = '<strong>%s of the %s runs</strong> came in that early, so that date is a fair bet, though still not a promise' % (_num(reached), _num(runs))
    else:
        share_words = '<strong>%s of the %s runs</strong> came in that early, so that date is not the promise' % (_num(reached), _num(runs))
    return 'With nothing at all going wrong the plan ends <strong>%s</strong> — but %s. %s' % (esc(plain), share_words, tail)

def _busy_words(plan):
    rows = (plan['bottlenecks']['people'] or {}).get('developers') or []
    if not rows:
        return ('', None)
    top = max((r['load'] for r in rows))
    low = min((r['load'] for r in rows))
    best = _developer_tried(plan)
    if best is None:
        measured = None
    elif (best.get('gain') or 0) > 0:
        measured = '%s ends the plan %s sooner' % (best['change_text'], _days_word(best['gain_days']))
    else:
        measured = '%s did not end the plan sooner when the plan tried it' % best['change_text']
    if top >= 85:
        full = 'everybody is near full' if low >= 85 else 'not everybody is near full, the least busy is %d%%' % low
        if measured:
            return ('the busiest is %d%% — %s, and %s' % (top, full, measured), top)
        if low >= 85:
            return ('the busiest is %d%% — %s, so more hands may well help' % (top, full), top)
        return ('the busiest is %d%% — %s' % (top, full), top)
    if best is not None and (best.get('gain') or 0) > 0:
        return ('the busiest is %d%% — nobody is full, yet %s' % (top, measured), top)
    return ('the busiest is %d%% — nobody is full, so the end date is not a headcount problem' % top, top)

def _developer_tried(plan):
    tried = (plan['bottlenecks'].get('fix') or {}).get('tried') or []
    rows = [x for x in tried if 'add_developer' in (x.get('change') or {})]
    if not rows:
        return None
    return sorted(rows, key=lambda x: (-(x.get('gain') or 0), x['change_text']))[0]

def _worst_words(plan):
    stages = plan['bottlenecks']['stages']
    if not stages:
        return GAP
    worst, rest = (stages[0], stages[1:])
    if not rest:
        return 'There is one kind of waiting in this plan: %s, %s on the chain that decides the end.' % (worst['label'].lower(), _days_word(worst['cost_days']))
    rest_sum = sum((Fraction(str(x['cost_days'])) for x in rest))
    if Fraction(str(worst['cost_days'])) > rest_sum:
        return 'Of the %s of waiting in this plan, one is bigger than the other %s put together: %s, %s on the chain that decides the end.' % (plural(len(stages), 'kind'), plural(len(rest), 'kind'), worst['label'].lower(), _days_word(worst['cost_days']))
    return 'Of the %s of waiting in this plan, this is the biggest: %s, %s on the chain that decides the end, more than any other single kind.' % (plural(len(stages), 'kind'), worst['label'].lower(), _days_word(worst['cost_days']))

def _task_rows(plan):
    graph = plan['graph']['tasks']
    sched = plan['schedule']['tasks']
    parts = plan['schedule']['parts']
    fc = (plan.get('forecast') or {}).get('tasks') or {}
    order = {e['key']: e for e in plan['order']}
    chain = set((plan['cpm']['critical_paths'] or [[]])[0])
    frees = {r['key']: r for r in plan['bottlenecks']['tasks']}
    out = {}
    for k, g in graph.items():
        s = sched.get(k) or {}
        own = [dict(parts[pk], id=pk) for pk in g.get('parts') or [] if pk in parts]
        wait = None
        if s.get('ready') is not None and s.get('start') is not None:
            wait = max(0, s['start'] - s['ready'])
        out[k] = {'k': k, 'g': g, 's': s, 'parts': own, 'order': order.get(k), 'fc': fc.get(k), 'frees': frees.get(k), 'chain': k in chain, 'wait': wait, 'owner': g.get('scheduled_owner') or g.get('assignee') or s.get('owner'), 'float_hours': None if g.get('total_float') is None else hours_text(g['total_float'])}
    return out

def _cause_words(plan, tasks, cause):
    if not cause:
        return None
    bits = str(cause).split(':')
    parts = plan['schedule']['parts']
    if bits[0] == 'start':
        return 'nothing — it can start on the first day'
    if bits[0] == 'merge':
        pk = bits[1] if len(bits) > 1 else ''
        task = pk.split('#')[0]
        part = parts.get(pk) or {}
        when = part.get('merged_text')
        return '%s to be merged%s' % (task, ' (%s)' % when if when else '')
    if bits[0] == 'release':
        key = bits[1] if len(bits) > 1 else ''
        g = plan['graph']['tasks'].get(key) or {}
        return '%s from outside the team%s' % (key, ' (%s)' % g['release_text'] if g.get('release_text') else '')
    if bits[0] == 'review':
        return 'its review to finish'
    if bits[0] == 'build':
        pk = bits[1] if len(bits) > 1 else ''
        return '%s to be built' % pk.split('#')[0]
    return str(cause)

def _waits_for(plan, tasks, row):
    if not row['parts']:
        return 'it comes from outside the team' if row['g']['kind'] == 'outside' else GAP
    out = []
    words = _cause_words(plan, tasks, row['parts'][0].get('ready_cause'))
    if words:
        out.append(words)
    if row['wait']:
        out.append('then a free developer, from the day it could start to the day it does')
    if not out:
        return GAP
    text = ', '.join(out)
    return text[0].upper() + text[1:]
STRIP_W, STRIP_L, STRIP_R, STRIP_Y = (760, 70, 70, 112)
STRIP_DATE = 14
STRIP_SHAPES = ('circle', 'square', 'triangle')

def _strip_tier(i):
    above = i % 2 == 0
    step = i // 2
    if above:
        date_y = STRIP_Y - 26 - 42 * step
        return (date_y, date_y - 19, STRIP_Y - 58 - 42 * step if step else None)
    date_y = STRIP_Y + 40 + 42 * step
    return (date_y, date_y + 19, STRIP_Y + 68 + 42 * step if step else None)

def _percentiles(plan):
    return sorted(set(plan['parameters']['percentiles']) | {80})

def _strip_mark(shape, x, y):
    if shape == 'diamond':
        return '<path d="M%.1f %dl10 10-10 10-10-10z" fill="var(--paper)" stroke="var(--accent)" stroke-width="2.5"/>' % (x, y - 10)
    if shape == 'circle':
        return '<circle cx="%.1f" cy="%d" r="7.5" fill="var(--ink)"/>' % (x, y)
    if shape == 'square':
        return '<rect x="%.1f" y="%d" width="14" height="14" fill="var(--paper)" stroke="var(--ink)" stroke-width="2.5"/>' % (x - 7, y - 7)
    if shape == 'triangle':
        return '<path d="M%.1f %dl9 15h-18z" fill="var(--ink)"/>' % (x, y - 9)
    return '<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="var(--ink2)" stroke-width="2"/>' % (x, y - 12, x, y + 12)

def _forecast_strip(plan):
    fc = plan['forecast']
    runs = _num(fc['runs'])
    marks = [(fc['plain_end']['minute'], fc['plain_end']['text'], 'The plain plan', 'diamond'), (fc['end']['earliest']['minute'], fc['end']['earliest']['text'], 'Earliest of the %s runs' % runs, 'tick')]
    for i, p in enumerate(_percentiles(plan)):
        e = fc['end'].get('p%d' % p)
        if e:
            marks.append((e['minute'], e['text'], '%d runs in every 100' % p, STRIP_SHAPES[i % len(STRIP_SHAPES)]))
    marks.append((fc['end']['latest']['minute'], fc['end']['latest']['text'], 'Latest of the %s runs' % runs, 'tick'))
    marks.sort(key=lambda m: (m[0], m[2]))
    low = min((m[0] for m in marks))
    high = max((m[0] for m in marks))
    span = max(1, high - low)

    def x_of(minute):
        return STRIP_L + float(minute - low) / span * (STRIP_W - STRIP_L - STRIP_R)
    placed = []
    rows = []
    for i, (minute, when, words, shape) in enumerate(marks):
        x = x_of(minute)
        wide = max(text_width(when, STRIP_DATE), text_width(words, design.LABEL))
        anchor = 'start' if i == 0 else 'end' if i == len(marks) - 1 else 'middle'
        left = x if anchor == 'start' else x - wide if anchor == 'end' else x - wide / 2
        row = 0
        while row < len(rows) and rows[row] + 8 > left:
            row += 1
        if row == len(rows):
            rows.append(-1000000000.0)
        rows[row] = left + wide
        placed.append((x, when, words, shape, anchor, row))
    tiers = [_strip_tier(r) for r in range(len(rows))]
    top = min([t[1] for t in tiers] + [STRIP_Y]) - design.LABEL
    shift = max(0.0, 4.0 - top)
    height = int(max([t[1] for t in tiers] + [STRIP_Y]) + shift + 12)
    width = int(max([STRIP_W] + [left + 4 for left in rows]))
    line_y = int(STRIP_Y + shift)
    out = ['<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="var(--chart-axis)" stroke-width="1"/>' % (STRIP_L - 10, line_y, STRIP_W - STRIP_R + 10, line_y), '<rect x="%.1f" y="%d" width="%.1f" height="16" fill="var(--chart-ghost)" stroke="var(--chart-ghost-edge)" stroke-width="1"/>' % (x_of(fc['end']['earliest']['minute']), line_y - 8, max(1.0, x_of(fc['end']['latest']['minute']) - x_of(fc['end']['earliest']['minute'])))]
    for x, when, words, shape, anchor, row in placed:
        date_y, label_y, lead = tiers[row]
        out.append(_strip_mark(shape, x, line_y))
        if lead is not None:
            out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="var(--chart-grid)" stroke-width="1"/>' % (x, line_y - 13 if lead < STRIP_Y else line_y + 13, x, lead + shift))
        out.append('<text class="axlabel" x="%.1f" y="%d" font-size="%d" font-weight="600" fill="var(--ink)" text-anchor="%s">%s</text>' % (x, date_y + shift, STRIP_DATE, anchor, esc(when)))
        out.append('<text class="axlabel" x="%.1f" y="%d" font-size="%d" fill="var(--ink2)" text-anchor="%s">%s</text>' % (x, label_y + shift, design.LABEL, anchor, esc(words)))
    label = 'The plan’s end date: the plain plan lands %s, and the %s runs land between %s and %s.' % (fc['plain_end']['text'], runs, fc['end']['earliest']['text'], fc['end']['latest']['text'])
    note = 'The shapes on this one chart mark dates, not people: a diamond is the plain plan, and the %s are the %s marks. Each one is named in words beside it.' % (_and_list(STRIP_SHAPES[:len(_percentiles(plan))]), _and_list(['%d' % p for p in _percentiles(plan)]))
    return _chart('The end date on one line', _svg(width, height, label, ''.join(out), 'strip'), width, note)
NODE_W, NODE_H, COL_GAP, ROW_GAP, MAP_L, MAP_T = (116, 44, 26, 22, 10, 10)

def _map(plan, people, tasks):
    graph = plan['graph']
    rows_by_level = {}
    for k in sorted(graph['tasks'], key=natural_key):
        t = graph['tasks'][k]
        rows_by_level.setdefault(t['level'], []).append(k)
    levels = sorted(rows_by_level)
    for level in levels:
        rows_by_level[level].sort(key=lambda k: (graph['tasks'][k]['order_in_level'], natural_key(k)))
    rows = max((len(v) for v in rows_by_level.values()))
    width = MAP_L * 2 + len(levels) * NODE_W + (len(levels) - 1) * COL_GAP
    height = MAP_T * 2 + 22 + rows * (NODE_H + ROW_GAP)
    place = {}
    for i, level in enumerate(levels):
        for j, k in enumerate(rows_by_level[level]):
            place[k] = (MAP_L + i * (NODE_W + COL_GAP), MAP_T + 22 + j * (NODE_H + ROW_GAP))
    out = []
    for i, level in enumerate(levels):
        out.append('<text class="axlabel" x="%d" y="%d" font-size="%d" fill="var(--ink2)">%s</text>' % (MAP_L + i * (NODE_W + COL_GAP), MAP_T + 12, design.LABEL, 'Step %d' % (level + 1)))
    arrows = []
    for a, b in graph['drawing_links']:
        if a not in place or b not in place:
            continue
        on_chain = tasks[a]['chain'] and tasks[b]['chain']
        xa, ya = place[a]
        xb, yb = place[b]
        x1, y1, x2, y2 = (xa + NODE_W, ya + NODE_H / 2, xb, yb + NODE_H / 2)
        mid = (x1 + x2) / 2
        stroke = 'var(--chain)' if on_chain else 'var(--line-mark)'
        wide = 2.2 if on_chain else 1.5
        arrows.append('<g class="lk%s"><path d="M%d %.1f C%.1f %.1f %.1f %.1f %.1f %.1f" fill="none" stroke="%s" stroke-width="%s"/><path d="M%.1f %.1f l6 3.4 -6 3.4z" fill="%s"/></g>' % (' on-chain' if on_chain else '', x1, y1, mid, y1, mid, y2, x2 - 6.0, y2, stroke, wide, x2 - 6.0, y2 - 3.4, stroke))
    out.append(''.join(arrows))
    for k in sorted(graph['tasks'], key=natural_key):
        t = graph['tasks'][k]
        row = tasks[k]
        x, y = place[k]
        owner = row['owner']
        fill = people.soft(owner) if owner else 'var(--sunk)'
        stroke = 'var(--chain)' if row['chain'] else people.fill(owner) if owner else 'var(--line-mark)'
        out.append('<g><rect x="%d" y="%d" width="%d" height="%d" rx="7" fill="%s" stroke="%s" stroke-width="%s"/>' % (x, y, NODE_W, NODE_H, fill, stroke, '2.6' if row['chain'] else '1.5'))
        out.append('<text class="key" x="%d" y="%d" font-size="%d" font-weight="700" fill="var(--ink)">%s</text>' % (x + 8, y + 17, design.LABEL, esc(fit(k, NODE_W - 48, design.LABEL))))
        if owner:
            who = '%s %s' % (people.glyph(owner), owner)
        elif t['kind'] == 'outside':
            who = 'outside the team'
        else:
            who = 'nobody yet'
        out.append('<text x="%d" y="%d" font-size="%d" fill="var(--ink2)">%s</text>' % (x + 8, y + 32, design.LABEL, esc(fit(who, NODE_W - 16, design.LABEL))))
        if row['chain']:
            out.append('<text x="%d" y="%d" font-size="%d" fill="var(--ink)" font-weight="700" text-anchor="end">chain</text>' % (x + NODE_W - 7, y + 17, design.LABEL))
        out.append('<title>%s</title></g>' % esc('%s %s' % (k, t['title'] or '')))
    label = 'The map of the work: %s in %s, %s through, the longest chain outlined in the colour of the text.' % (plural(plan['counts']['open'], 'open task'), plural(graph['levels'], 'step'), plural(graph['paths_total'], 'way'))
    return (_svg(width, height, label, ''.join(out), 'map only-chain'), width)

def _map_fold(plan, people, tasks, counts):
    graph = plan['graph']
    if not graph['tasks']:
        body = '<p class="prose">There are no open tasks, so there is nothing to draw.</p>'
        return _fold('f-map', 'The map of the work', 'no tasks', body)
    if len(graph['tasks']) > MAP_LIMIT:
        body = '<p class="prose">%s</p>' % esc('The map is drawn for up to %d tasks and this plan has %s, so it is left out rather than drawn too small to read. Every task is still in the table above.' % (MAP_LIMIT, _num(len(graph['tasks']))))
        return _fold('f-map', 'The map of the work', 'not drawn: %s is past the %d this picture can hold' % (plural(len(graph['tasks']), 'task'), MAP_LIMIT), body)
    svg, width = _map(plan, people, tasks)
    control = '<div class="ctl"><div class="grp"><span>Arrows</span><div class="seg" role="group" aria-label="Arrows" data-seg="map"><button type="button" aria-pressed="true" data-map="only-chain">Longest chain</button><button type="button" aria-pressed="false" data-map="">All</button><button type="button" aria-pressed="false" data-map="only-none">None</button></div></div></div>'
    tip = '<p class="tip">%s</p>' % esc('The arrows start on the longest chain alone; the set above shows all %s of them, or none. A thick outline in the colour of the text marks a box on the longest chain, and the word “chain” is written inside it. Every other box carries its owner’s shape and colour.' % plural(len(graph['drawing_links']), 'arrow'))
    body = control + tip + _chart('The map of the work', svg, width) + _legend(plan, people, counts)
    hint = '%s in %s, %s through, the longest chain outlined' % (plural(plan['counts']['open'], 'open task'), plural(graph['levels'], 'step'), plural(graph['paths_total'], 'way'))
    return _fold('f-map', 'The map of the work', hint, body)

def _person_items(plan, people, tasks, pid):
    items = []
    if people.role(pid) == 'reviewer':
        for pk, part in sorted(plan['schedule']['parts'].items()):
            if part.get('reviewer') == pid and part.get('review_start') is not None and (part.get('review_end') is not None):
                items.append({'k': part['task'], 'wait': None, 'a': part['review_start'], 'b': part['review_end'], 'part': None, 'chain': tasks[part['task']]['chain']})
    else:
        for k in sorted(tasks, key=natural_key):
            row = tasks[k]
            if row['owner'] != pid:
                continue
            for part in row['parts']:
                if part.get('start') is None:
                    continue
                ready = part.get('ready')
                wait = [ready, part['start']] if ready is not None and part['start'] > ready else None
                items.append({'k': k, 'wait': wait, 'a': part['start'], 'part': part['id'], 'b': part['handover'] if part.get('handover') is not None else part['start'], 'chain': row['chain']})
    items.sort(key=lambda it: (it['a'], it['k']))
    reached = 0
    for it in items:
        if it['wait']:
            start = max(it['wait'][0], reached)
            it['wait'] = [start, it['a']] if start < it['a'] - 1 else None
        reached = max(reached, it['b'])
    return items

def _chain_rule(x, y, width, height, down=False):
    if down:
        return '<rect x="%.1f" y="%.1f" width="3" height="%.1f" rx="1.5" fill="var(--chain)"/>' % (x - 5, y, max(3.0, height))
    return '<rect x="%.1f" y="%.1f" width="%.1f" height="3" rx="1.5" fill="var(--chain)"/>' % (x, y + height + 1.5, max(3.0, width))

def _timeline_across(plan, people, tasks, scale):
    gutter = 62
    rows = people.order
    height = design.AXIS_H + len(rows) * design.ROW_PERSON + 14
    out = [_axis_across(scale, 0, len(rows) * design.ROW_PERSON)]
    for i, pid in enumerate(rows):
        y = design.AXIS_H + i * design.ROW_PERSON
        out.append('<text x="0" y="%d" font-size="%d" fill="var(--ink)" font-weight="600">%s</text>' % (y + 21, design.LABEL, esc(fit('%s %s' % (people.glyph(pid), pid), gutter - 4, design.LABEL))))
        items = _person_items(plan, people, tasks, pid)
        for j, it in enumerate(items):
            top = y + 7
            if it['wait']:
                wx = scale.x(it['wait'][0])
                ww = max(2.0, scale.x(it['wait'][1]) - wx)
                out.append('<rect x="%.1f" y="%d" width="%.1f" height="%d" rx="3" fill="%s" stroke="%s" stroke-width="1.5"/>' % (wx, top, ww, design.BAR_PERSON, people.soft(pid), people.fill(pid)))
            bx = scale.x(it['a'])
            bw = max(2.5, scale.x(it['b']) - bx)
            work = _work_minutes(plan, it.get('part'))
            tip = '%s — %s' % (it['k'], '%s h of work' % hours_text(work) if work is not None else 'worked on here')
            if it['wait']:
                tip += ', after standing still from the day it could start'
            out.append('<rect x="%.1f" y="%d" width="%.1f" height="%d" rx="3" fill="%s"><title>%s</title></rect>' % (bx, top, bw, design.BAR_PERSON, people.fill(pid), esc(tip)))
            if it['chain']:
                out.append(_chain_rule(bx, top, bw, design.BAR_PERSON))
            nxt = items[j + 1] if j + 1 < len(items) else None
            edge = scale.x(nxt['wait'][0] if nxt and nxt['wait'] else nxt['a']) if nxt else scale.width
            if edge - (bx + bw) - 6 >= text_width(it['k'], design.LABEL) + 4:
                out.append('<text class="key" x="%.1f" y="%d" font-size="%d" fill="var(--ink)">%s</text>' % (bx + bw + 5, y + 20, design.LABEL, esc(it['k'])))
    label = 'The timeline: one row per person, a hollow bar where a task waits and a solid bar where it is worked on.'
    return (_svg(scale.width, height, label, ''.join(out), 'tl'), scale.width)

def _timeline_down(plan, people, tasks, scale):
    gutter, col_w, col_gap = (104, 60, 5)
    cols = people.order
    width = gutter + len(cols) * (col_w + col_gap)
    height = scale.height_down + 26
    out = []
    for i, pid in enumerate(cols):
        out.append('<text x="%d" y="14" font-size="%d" fill="var(--ink)" font-weight="600">%s</text>' % (gutter + i * (col_w + col_gap), design.LABEL, esc(fit('%s %s' % (people.glyph(pid), pid), col_w + col_gap, design.LABEL))))
    body = [_axis_down(scale, gutter, len(cols) * (col_w + col_gap))]
    for i, pid in enumerate(cols):
        x = gutter + i * (col_w + col_gap)
        for it in _person_items(plan, people, tasks, pid):
            if it['wait']:
                wy = scale.y(it['wait'][0])
                wh = max(2.0, scale.y(it['wait'][1]) - wy)
                body.append('<rect x="%d" y="%.1f" width="%d" height="%.1f" rx="3" fill="%s" stroke="%s" stroke-width="1.5"/>' % (x, wy, col_w, wh, people.soft(pid), people.fill(pid)))
            by = scale.y(it['a'])
            bh = max(3.0, scale.y(it['b']) - by)
            body.append('<rect x="%d" y="%.1f" width="%d" height="%.1f" rx="3" fill="%s"><title>%s</title></rect>' % (x, by, col_w, bh, people.fill(pid), esc('%s — %s' % (it['k'], '%s h of work' % hours_text(_work_minutes(plan, it.get('part'))) if _work_minutes(plan, it.get('part')) is not None else 'worked on here'))))
            if it['chain']:
                body.append(_chain_rule(x, by, col_w, bh, down=True))
            if bh >= 15:
                body.append('<text class="key" x="%d" y="%.1f" font-size="%d" fill="var(--paper)">%s</text>' % (x + 4, by + 12, design.LABEL, esc(fit(it['k'], col_w - 8, design.LABEL))))
            elif it['wait'] and scale.y(it['wait'][1]) - scale.y(it['wait'][0]) >= 15:
                body.append('<text class="key" x="%d" y="%.1f" font-size="%d" fill="var(--ink)">%s</text>' % (x + 4, scale.y(it['wait'][0]) + 12, design.LABEL, esc(fit(it['k'], col_w - 8, design.LABEL))))
    out.append('<g transform="translate(0,22)">%s</g>' % ''.join(body))
    label = 'The timeline turned down the page: one column per person, time running downwards, a hollow bar where a task waits and a solid bar where it is worked on.'
    return (_svg(width, height, label, ''.join(out), 'tl'), width)

def _timeline_fold(plan, people, tasks, scale, counts):
    wide, wide_w = _timeline_across(plan, people, tasks, scale)
    down, down_w = _timeline_down(plan, people, tasks, scale)
    holidays = plan['parameters'].get('holidays') or []
    by_date = {d['date']: d['text'] for d in scale.days}
    offs = []
    for pid in people.order:
        for d in people.row(pid).get('days_off') or []:
            offs.append('%s on %s' % (pid, by_date.get(d) or date_text(parse_date(d), plan['axis']['base_year'])))
    note = 'Holidays in this plan: %s. Days off: %s. Neither is on the axis at all, so no bar can cross a day nobody works.' % (plural(len(holidays), 'day') if holidays else 'none', '; '.join(offs) if offs else 'none')
    tip = '<p class="tip">%s</p>' % esc('One row per person, left to right, on the same dates as every other chart on this page — and on a narrow screen the same chart turned down the page, one column per person, so nothing is squeezed. A hollow bar is the task waiting for a free hand; the solid bar beside it is the work itself.')
    body = tip + '<div class="tl-wide">%s</div>' % _chart('The timeline', wide, wide_w) + '<div class="tl-down">%s</div>' % _chart('The timeline, turned down the page', down, down_w, 'Scroll the page down to follow the dates.') + _legend(plan, people, counts) + '<p class="note">%s</p>' % esc(note)
    hint = 'one row per person — or one column per person on a phone — %s to %s' % (scale.days[0]['text'], _day_of(plan['schedule']['end']['text']))
    return _fold('f-time', 'The timeline', hint, body)

def _screen_plan(plan, people):
    tasks = _task_rows(plan)
    counts = {}
    for row in tasks.values():
        if row['owner']:
            counts[row['owner']] = counts.get(row['owner'], 0) + 1
    fc = plan.get('forecast')
    pcs = _percentiles(plan)
    said = pcs[1] if len(pcs) > 1 else pcs[0]
    if fc:
        answer = _day_of(fc['end']['p%d' % said]['text'])
        because = '<strong>%d runs in every 100</strong> end by that day. The plan was run <strong>%s</strong>, and the same tasks always give the same answer on any machine.' % (said, plural(fc['runs'], 'time'))
    else:
        answer = _day_of(plan['schedule']['end']['text'])
        because = 'That is the plain plan: the estimates as they were given, with nothing going wrong. The simulation was not run for this plan, so there is no range around it — %s.' % GAP
    rungs = ['<p class="a">%s</p>' % esc(answer), '<p class="because">%s</p>' % because]
    chips = []
    if fc:
        for p in pcs:
            e = fc['end'].get('p%d' % p)
            if not e:
                continue
            chips.append('<li%s><span class="tag">%s</span><b>%s</b></li>' % (' class="pick"' if p == said else '', esc('%d runs in every 100%s' % (p, ' — shown above' if p == said else '')), esc(e['text'])))
    else:
        chips.append('<li class="pick"><span class="tag">The plain plan</span><b>%s</b></li>' % esc(plan['schedule']['end']['text']))
    if not _written_rule(plan):
        chips.append('<li><span class="tag">The floor no team size beats</span><b>%s</b></li>' % esc(plan['cpm']['end']['text']))
    rungs.append('<ul class="chips">%s</ul>' % ''.join(chips))
    if fc:
        rungs.append(_forecast_strip(plan))
    rungs.append('<p class="because quiet">%s</p>' % _plain_date_words(plan))
    rungs.append(_warnings(plan, tasks))
    rungs.append(_folds_head())
    scale = Scale(plan, max(plan['schedule']['end']['minute'], plan['cpm']['end']['minute']) + 1, left=62)
    folds = [_map_fold(plan, people, tasks, counts), _timeline_fold(plan, people, tasks, scale, counts), _chain_fold(plan, tasks), _every_task_fold(plan, people, tasks), _settings_fold(plan, people)]
    rungs.append(''.join(folds))
    return _section(0, 'When does it land?', ''.join(rungs))

def _warnings(plan, tasks):
    problems = [p for p in plan['problems'] if p['level'] != 'error']
    errors = [p for p in plan['problems'] if p['level'] == 'error']
    if not problems and (not errors):
        return ''
    out = []
    for p in errors:
        out.append(_stop('needs an answer', p['text'], warn=False))
    if problems:
        heads = [STOP_HEADS.get(p['code'], ('look', True)) for p in problems]
        if any((not warn for _w, warn in heads)):
            head, warn = ('stop', False)
        elif all((w == 'late' for w, _ in heads)):
            head, warn = ('late', True)
        else:
            head, warn = ('look', True)
        out.append(_stop(head, 'The plan found %s by itself, on %s, and made the plan anyway. Each one names its own tasks, and every one of those tasks can be opened on the screen below.' % (plural(len(problems), 'thing'), _and_list(sorted({k for p in problems for k in p.get('keys') or []}))), warn=warn))
        out.append('<ul class="qa">%s</ul>' % ''.join(('<li><b>%s</b></li>' % _say(p['text']) for p in problems)))
    return ''.join(out)

def _chain_fold(plan, tasks):
    paths = plan['cpm']['critical_paths']
    if not paths:
        body = '<p class="prose">This plan has no chain of tasks that decides its end: nothing waits for anything else.</p>'
        return _fold('f-chain', 'The longest chain, written out', 'no chain in this plan', body)
    first = paths[0]
    shown = first if len(first) <= PATH_KEYS else first[:PATH_KEYS - 1] + ['…', first[-1]]
    chain = ' → '.join(('…' if k == '…' else _key(k) for k in shown))
    body = ['<p class="because">%s must happen one after another: %s. That chain alone reaches <strong>%s</strong>, and no team size beats it.</p>' % (esc(plural(len(first), 'task')), chain, esc(plan['cpm']['end']['text']))]
    if _written_rule(plan):
        body = ['<p class="because">%s follow one another: %s. Waiting for every merge, that chain would reach <strong>%s</strong>; here tasks start on written code, so it is no floor under the end.</p>' % (esc(plural(len(first), 'task')), chain, esc(plan['cpm']['end']['text']))]
    if len(first) > len(shown):
        body.append('<p class="note">%s</p>' % esc('The first %d and the last of the %s are written out above; the table of every task marks each one with “longest chain”.' % (PATH_KEYS - 1, plural(len(first), 'task'))))
    more = plan['cpm']['critical_paths_count']
    if more > 1:
        body.append('<p class="note">%s</p>' % esc('This plan has %s of %s through the map, all the same length.' % (plural(more, 'such chain'), plural(plan['graph']['paths_total'], 'way'))))
    return _fold('f-chain', 'The longest chain, written out', 'the %s that decide the end, in order' % plural(len(first), 'task'), ''.join(body))

def _every_task_fold(plan, people, tasks):
    graph = plan['graph']['tasks']
    rows = []
    keys = sorted(tasks, key=lambda k: (graph[k].get('rank') or 10 ** 9, natural_key(k)))
    for k in keys:
        row = tasks[k]
        t, s = (row['g'], row['s'])
        title = esc(t['title'] or '') + (' ' + _chain_badge() if row['chain'] else '')
        frees = row['frees']
        cells = _cell(k, mono=True) + _cell(None, wrap=True, node=title or None) + _cell(None, node=people.mark(row['owner'])) + _cell(t.get('track')) + _cell(s.get('start_text') or t.get('release_text')) + _cell(s.get('done_text') or t.get('done_text')) + _cell(row['float_hours'], num=True) + _cell(None if t.get('estimate_hours') is None else number(t['estimate_hours']), num=True) + _cell(None if not frees else _num(frees['freed']), num=True) + _cell(None if t.get('paths_through') is None else _num(t['paths_through']), num=True) + _cell(_due_text(plan, k))
        find = ' '.join((str(x) for x in (k, t['title'] or '', row['owner'] or '', t.get('track') or '', s.get('done_text') or '')))
        rows.append((cells, row['chain'], find))
    head = (('Task', False, False), ('Title', False, True), ('Held by', False, False), ('Kind', False, False), ('Starts', False, False), ('Done', False, False), ('Spare time (h)', True, False), ('Estimate (h)', True, False), ('Frees (tasks)', True, False), ('Ways through', True, False), ('Promised day', False, False))
    noted = sorted((k for k in tasks if (tasks[k]['g'] or {}).get('float_note')))
    body = _table('Every task', head, rows, gaps=True, search=True)
    if noted:
        body += '<p class="note">%s</p>' % esc('The spare time of %s does not say it can slip: a task that waits for it is already started, so the plan no longer waits. The screen below says so on each of them.' % _and_list(noted))
    hint = 'all %s, in the team’s order — “spare time” is the hours a task can slip without moving the end' % plural(len(rows), 'task')
    return _fold('f-tasks', 'Every task, with its day and its spare time', hint, body)

def _due_text(plan, key):
    for t in plan['tasks_in']:
        if t['key'] == key and t.get('due'):
            for d in axis_days(plan, through_date=t['due']):
                if d['date'] == t['due']:
                    return d['text']
            return date_text(parse_date(t['due']), plan['axis']['base_year'])
    return None

def _lines_chip(plan, key):
    d = ((plan.get('splits') or {}).get('tasks') or {}).get(key) or {}
    if d.get('lines') is None:
        return _gap()
    where = 'as the task states it' if d.get('lines_from') == 'stated' else 'worked out from its hours and the team’s own merged work'
    return esc('%s lines, %s' % (_num(d['lines']), where))

def _split_words(plan):
    return (plan.get('splits') or {}).get('text') or 'Splitting is not kept in this plan.'

def _settings_fold(plan, people):
    p = plan['parameters']

    def three(name, unit):
        v = p[name]
        return '%s / %s / %s%s' % (number(v['low']), number(v['typical']), number(v['high']), unit)
    rows = [('Working days', '%s, %s h from %s' % (_and_list(p['working_days']), number(p['hours_per_day']), p['day_start'])), ('Days nobody works', _date_words(plan, p['holidays']) or 'none'), ('Tasks each developer holds at a time', str(p['in_hand'])), ('Estimate factor (low / typical / high)', three('estimate_factor', '')), ('Review time per round (h)', three('review_hours', '')), ('Wait for the merge (h)', three('merge_wait_hours', '')), ('Chance a review sends it back', '%d%%' % percent(p['return_chance'])), ('Chance of coming back again, per later round', '%s times the chance above' % number(p['return_again'])), ('Fix size, share of the task', three('fix_share', '')), ('Chance a task waits for an answer', '%d%%' % percent(p['answer_chance'])), ('Unplanned day off, per person per day', '%s%%' % number(p['unplanned_off_chance'] * 100)), ('Next piece starts', 'after the piece before it is merged' if p['parts_start'] == 'after_merge' else 'after the piece before it is handed over'), ('Review starts', 'when every part of the task is up (a rule of the team; these dates still review each part as it is ready)' if p.get('review_needs_whole') else 'when a part is up, part by part'), ('One pull request, lines at most', None if p.get('split_above_lines') is None else str(p['split_above_lines'])), ('Parts a task may be split into, at most', None if p.get('max_parts') is None else str(p['max_parts'])), ('Lines a build hour changes (low / typical / high)', three('lines_per_hour', '') if p.get('lines_per_hour') else None), ('Splitting a task into parts', _split_words(plan)), ('Dates asked for', _and_list(['%d runs in every 100' % x for x in _percentiles(plan)])), ('Seed', str(p['seed']))]
    table = _table('The settings used', (('Setting', False, True), ('As it was given', False, True)), [(_cell(a, wrap=True) + _cell(b, wrap=True), False, a) for a, b in rows])
    body = [table, _people_table(plan, people), _problems_list(plan['problems']), '<p class="subhead">How the numbers are made</p>', '<ul class="qa"><li><b>The longest chain</b>It is the longest run of work, review and merge waits that must happen one after another; %s. Spare time is how long a task can slip before it moves that end.</li><li><b>The order</b>The plan hands the next task that could start, in the order shown on the screen below, to the free developer who would finish it first. A task somebody has already started stays with them.</li><li><b>The ranges</b>They come from the seeded simulation: the same input and the same seed give the same page, on any machine, with no network.</li><li><b>What this page keeps</b>Nothing about the plan. The only thing it remembers is whether you chose light or dark.</li></ul>' % ('with tasks starting on written code it is no floor under the end' if _written_rule(plan) else 'its end is the limit no team size beats')]
    return _fold('f-settings', 'The settings the plan was given', 'every setting it was given, and the calendar of each of the %s' % _people_word(len(people.order)), ''.join(body))

def _date_words(plan, dates):
    base = plan['axis']['base_year']
    return _and_list([date_text(parse_date(d), base) for d in sorted(dates)])

def _people_table(plan, people):
    if not people.order:
        return ''
    rows = []
    for pid in people.order:
        person = people.row(pid)
        cells = _cell(None, node=people.mark(pid)) + _cell(people.role(pid)) + _cell(people.shape(pid)) + _cell(None if person.get('hours_per_day') is None else number(person['hours_per_day']), num=True) + _cell(_and_list(person.get('tracks') or []) or 'every kind', wrap=True) + _cell(_date_words(plan, person.get('days_off') or []) or 'none', wrap=True) + _cell(None if person.get('in_hand') is None else str(person['in_hand']), num=True)
        rows.append((cells, False, pid))
    head = (('Person', False, False), ('Seat', False, False), ('Shape', False, False), ('Their day (h)', True, False), ('Kinds of work they take', False, True), ('Days they are away', False, True), ('Tasks they hold at a time', True, False))
    return '<p class="subhead">The people and their calendars</p>%s' % _table('The people and their calendars', head, rows, gaps=True)

def _problems_list(problems):
    if not problems:
        return '<p class="subhead">What the plan found in the input</p><p class="prose">Nothing. Every task and every setting was read as it was given.</p>'
    rows = []
    for p in problems:
        word = 'error' if p['level'] == 'error' else 'note'
        rows.append('<li><b>%s</b>%s</li>' % (esc(word), _say(p['text'])))
    return '<p class="subhead">What the plan found in the input</p><ul class="qa">%s</ul>' % ''.join(rows)

def _screen_next(plan, people):
    tasks = _task_rows(plan)
    in_hand = [people.row(d).get('in_hand') for d in people.devs]
    known = [x for x in in_hand if x is not None]
    carry = len([d for d in people.devs if (((tasks.get((plan['next_up'].get(d) or [{}])[0].get('key')) or {}).get('order') or {}).get('terms') or {}).get('started')])
    held = '<strong>%s of the %s</strong> %s on with what they already hold.' % (_num(carry), esc(plural(len(people.devs), 'developer')), 'carries' if carry == 1 else 'carry')
    if not known:
        answer = None
        because = 'How many tasks one person may hold at a time is not kept in this plan, so this screen cannot say how much each of them is carrying. %s Every reason below is the plan’s own arithmetic, not an opinion.' % held
    else:
        most = max(known)
        answer = 'One task each.' if all((x == 1 for x in known)) else 'At most %s each.' % plural(most, 'task')
        because = 'Nobody is given more than %s at a time%s. %s Every reason below is the plan’s own arithmetic, not an opinion.' % (esc('one task' if most == 1 else plural(most, 'task')), ', so nobody has to choose' if most == 1 else ', and each card shows the one that comes first', held)
    rungs = ['<p class="a small">%s</p>' % (esc(answer) if answer else _gap()), '<p class="because">%s</p>' % because, _cards(plan, people, tasks), _states_note(plan), _folds_head(), _waiting_fold(plan, people, tasks), _rules_fold(plan), _order_fold(plan)]
    return _section(1, 'What do I do next?', ''.join(rungs))

def _cards(plan, people, tasks):
    out = []
    for pid in people.devs:
        items = plan['next_up'].get(pid) or []
        first = items[0] if items else None
        body = ['<p class="who"><span class="gl" aria-hidden="true">%s</span>%s</p>' % (esc(people.glyph(pid)), esc('%s · %s' % (pid, _and_list(people.row(pid).get('tracks') or []) or 'every kind of work')))]
        if not first or first.get('nothing_to_do'):
            body.append('<p class="task">Nothing to do</p>')
            body.append('<p class="why">%s</p>' % (_say(first['note']) if first and first.get('note') else _gap()))
        else:
            row = tasks.get(first['key']) or {}
            title = (row.get('g') or {}).get('title') or ''
            body.append('<p class="task"><span class="key">%s</span>%s</p>' % (esc(first['key']), esc(title)))
            reason = first['text']
            if reason.startswith(first['key'] + ' '):
                reason = reason[len(first['key']) + 1:]
            body.append('<p class="why">%s</p>' % _say(reason[0].upper() + reason[1:]))
            if first.get('note'):
                body.append('<p class="why">%s</p>' % _say(first['note']))
            if first.get('start_text') and first.get('start') == first.get('ready'):
                when = 'Starts %s' % first['start_text']
            elif first.get('start_text'):
                when = 'Ready %s, starts %s' % (first.get('ready_text') or GAP, first['start_text'])
            else:
                when = 'Ready %s' % (first.get('ready_text') or GAP)
            badge = _chain_badge() if row.get('chain') else '<span class="b b-flat">%s h spare</span>' % esc(row['float_hours']) if row.get('float_hours') is not None else '<span class="b b-flat">%s</span>' % GAP
            body.append('<p class="when">%s · %s</p>' % (esc(when), badge))
            if len(items) > 1:
                rows = []
                for item in items[1:]:
                    other = tasks.get(item['key']) or {}
                    rows.append('<li><strong class="mono">%s</strong> %s — %s</li>' % (esc(item['key']), esc((other.get('g') or {}).get('title') or ''), _say(item['text'])))
                body.append('<details><summary>The %s after that</summary><div class="fold-body"><ol class="ol">%s</ol></div></details>' % (_num(len(items) - 1), ''.join(rows)))
        out.append('<div class="card" style="%s">%s</div>' % (people.style(pid), ''.join(body)))
    for pid in people.revs:
        mine = sorted(((pk, part) for pk, part in plan['schedule']['parts'].items() if part.get('reviewer') == pid and part.get('review_start') is not None), key=lambda x: (x[1]['review_start'], x[0]))
        body = ['<p class="who"><span class="gl" aria-hidden="true">%s</span>%s</p>' % (esc(people.glyph(pid)), esc('%s · %s' % (pid, people.role(pid))))]
        if not mine:
            body.append('<p class="task">Nothing to review</p>')
            body.append('<p class="why">%s</p>' % esc('The plan gives them no review to do, so their queue is empty.'))
        else:
            pk, part = mine[0]
            row = tasks.get(part['task']) or {}
            body.append('<p class="task"><span class="key">%s</span>%s</p>' % (esc(part['task']), esc((row.get('g') or {}).get('title') or '')))
            hours = people.row(pid).get('hours_per_day')
            body.append('<p class="why">%s</p>' % esc('It is the first piece in their queue. Their day is %s, and they are %s.' % ('%s hours' % number(hours) if hours is not None else GAP, 'the only reviewer, so their queue is the whole team’s queue' if len(people.revs) == 1 else 'one of %s' % plural(len(people.revs), 'reviewer'))))
            body.append('<p class="when">%s</p>' % esc('Review %s to %s · %s in their queue' % (part['review_start_text'], _split_when(part.get('review_end_text') or '')[1] or GAP, plural(len(mine), 'piece'))))
            rows = []
            for other_pk, other in mine[:4]:
                if other.get('handover') is not None and other['review_start'] > other['handover']:
                    queue = 'It waits: handed over %s.' % (other.get('handover_text') or GAP)
                else:
                    queue = 'No queue.'
                rows.append('<li><strong class="mono">%s</strong> — %s to %s. %s</li>' % (esc(other_pk.replace('#', ' piece ')), esc(other['review_start_text']), esc(_split_when(other.get('review_end_text') or '')[1] or GAP), esc(queue)))
            body.append('<details><summary>The first %s in their queue</summary><div class="fold-body"><ol class="ol">%s</ol></div></details>' % (_num(min(4, len(mine))), ''.join(rows)))
        out.append('<div class="card" style="%s">%s</div>' % (people.style(pid), ''.join(body)))
    return '<div class="cards">%s</div>' % ''.join(out)

def _states_note(plan):
    by_state = plan['counts'].get('by_state') or {}
    bits = ['%s %s' % (_num(by_state[k]), STATE_WORDS.get(k, k)) for k in sorted(by_state)]
    return '<p class="note">%s</p>' % esc('Of the %s the plan was given: %s.' % (plural(plan['counts']['input'], 'task'), _and_list(bits)))

def _waiting_fold(plan, people, tasks):
    rows = []
    waiting = [k for k in tasks if (tasks[k]['s'] or {}).get('state') == 'waiting']
    for k in sorted(waiting, key=lambda k: (-(tasks[k]['wait'] or 0), natural_key(k))):
        row = tasks[k]
        cells = _cell(k, mono=True) + _cell(row['g']['title'], wrap=True) + _cell(None, node=people.mark(row['owner'])) + _cell(_waits_for(plan, tasks, row), wrap=True) + _cell(row['s'].get('ready_text')) + _cell(row['s'].get('start_text'))
        rows.append((cells, row['chain'], '%s %s %s' % (k, row['g']['title'] or '', row['owner'] or '')))
    head = (('Task', False, False), ('Title', False, True), ('Will be held by', False, False), ('Waits for', False, True), ('Could start', False, False), ('Does start', False, False))
    if not rows:
        body = '<p class="prose">Nothing is waiting: every task in this plan is under way or done.</p>'
    else:
        body = _table('What each waiting task waits for', head, rows, gaps=True, search=True, caption='The longest standing still first: the gap between the day a task could start and the day it does.')
    return _fold('f-waits', 'What each waiting task waits for', '%s, each with one named reason — never “sitting”' % plural(len(rows), 'task'), body)

def _order_words(terms):
    out = []
    for term in terms:
        name = term[1:] if term.startswith('-') else term
        words = ORDER_WORDS.get(name, name.replace('_', ' '))
        if term.startswith('-'):
            words = 'the larger task first' if name == 'size' else words + ' (the other way round)'
        out.append(words)
    return ', then '.join(out)

def _order_fold(plan):
    rows = []
    for e in plan['order']:
        rows.append((_cell(e['rank'], num=True) + _cell(e['key'], mono=True) + _cell(None, wrap=True, node=_say(e.get('team_text') or e.get('text'))), False, '%s %s' % (e['key'], e.get('text') or '')))
    body = '<p class="prose">%s</p>%s' % (esc('The order compares, in turn: %s. The first term that differs decides.' % _order_words(plan['parameters']['order'])), _table('The team’s whole order', (('Place', True, False), ('Task', False, False), ('Because', False, True)), rows, search=True))
    return _fold('f-order', 'The team’s whole order, and why each task is where it is', 'all %s, with the reason for each place' % plural(len(rows), 'task'), body)

def _rules_fold(plan):
    r = plan.get('rules')
    if not r or not r.get('rules'):
        return ''
    rows = [(_cell(x['label'], wrap=True) + _cell(x['end_text']) + _cell(x['p80_text']), x['rule'] == r['best'], x['label']) for x in r['rules']]
    body = '<p class="prose">%s</p>%s' % (_say(r['text']), _table('Which order rule ends earliest', (('Rule', False, True), ('Plain end', False, False), ('80 runs in every 100', False, False)), rows))
    return _fold('f-rules', 'Whether another order would end sooner', '%s, each one planned again from the start' % plural(len(rows), 'rule'), body)

def _screen_task(plan, people):
    tasks = _task_rows(plan)
    graph = plan['graph']['tasks']
    needs = []
    for p in plan['problems']:
        for k in (p.get('keys') or [])[:1]:
            if k in tasks and k not in needs:
                needs.append(k)
    pickable = sorted([k for k in tasks if graph[k]['kind'] != 'outside'], key=lambda k: (graph[k].get('rank') or 10 ** 9, natural_key(k)))
    if not pickable:
        return _section(2, 'Can this one wait?', '<p class="a small">%s</p><p class="because">%s</p>' % (_gap(), esc('This plan has no open task to pick, so there is nothing to answer that question about.')))
    chain = (plan['cpm']['critical_paths'] or [[]])[0]
    picked = needs[0] if needs else chain[0] if chain else pickable[0]
    asks = any((p['code'] in STOP_HEADS for p in plan['problems']))
    needs_word = 'Needs an answer' if asks else 'The plan has a note on'
    shown = pickable[:PANE_LIMIT]
    if picked not in shown:
        shown = [picked] + shown[:PANE_LIMIT - 1]
    options = []
    if needs:
        options.append('<optgroup label="%s">%s</optgroup>' % (esc('%s (%d)' % (needs_word, len(needs))), ''.join(('<option value="%s">%s</option>' % (esc(k), esc('%s — %s' % (k, graph[k]['title'] or ''))) for k in needs))))
    options.append('<optgroup label="%s">%s</optgroup>' % (esc('Every open task, in the team’s order (%d)' % len(shown)), ''.join(('<option value="%s"%s>%s</option>' % (esc(k), ' selected' if k == picked else '', esc('%s. %s — %s%s' % (graph[k].get('rank') or 0, k, graph[k]['title'] or '', ' (longest chain)' if tasks[k]['chain'] else ''))) for k in shown))))
    quick = ''
    if needs:
        quick = '<ul class="quick"><li class="lab">%s:</li>%s</ul>' % (esc(needs_word), ''.join(('<li><button type="button" data-pick="%s">%s</button></li>' % (esc(k), esc(k)) for k in needs)))
    note = 'The list is in the team’s own order, and the %s the plan has a warning about %s at the top.' % (plural(len(needs), 'task'), 'sits' if len(needs) == 1 else 'sit') if needs else 'The list is in the team’s own order. The plan raised nothing about any of them.'
    if len(pickable) > len(shown):
        note += ' The picker opens the first %s; the table of every task on the screen above has them all.' % plural(len(shown), 'task')
    picker = '<div class="picker"><label for="task-pick">Pick a task</label><select id="task-pick">%s</select>%s<p class="note">%s</p></div>' % (''.join(options), quick, esc(note))
    panes = ''.join((_task_pane(plan, people, tasks, k, k == picked) for k in shown))
    return _section(2, 'Can this one wait?', picker + panes)

def _task_pane(plan, people, tasks, k, is_picked):
    row = tasks[k]
    t = row['g']
    spare = t.get('total_float')
    can = spare is not None and spare > 0
    answer = 'Yes, %s.' % plural(row['float_hours'], 'hour') if can else 'No.'
    frees = row['frees']
    bits = []
    if can:
        bits.append('It can slip <strong>%s</strong> before the end date moves.' % esc(plural(row['float_hours'], 'hour')))
    else:
        bits.append('Not by one hour. It has <strong>no spare time at all</strong>.')
    if t.get('paths_through') is not None:
        bits.append('It sits on <strong>%s of the %s</strong> through the map.' % (esc(_num(t['paths_through'])), esc(plural(plan['graph']['paths_total'], 'way'))))
    else:
        bits.append('How many ways through the map it sits on is %s.' % _gap())
    if frees:
        bits.append('<strong>%s — %s hours of work —</strong> cannot start until it is merged.' % (esc(plural(frees['freed'], 'task')), esc(_one(frees['unlock_hours']))))
    if row['fc']:
        bits.append('In <strong>%s of the %s</strong> it was on the chain that decided the end date.' % (esc(_num(row['fc']['critical_runs'])), esc(plural(plan['forecast']['runs'], 'run'))))
    chips = []
    chips.append('<li><span class="tag">Held by</span><b>%s</b></li>' % (people.mark(row['owner']) if row['owner'] else _gap()))
    chips.append('<li><span class="tag">Kind of work</span><b>%s</b></li>' % _or_gap(t.get('track')))
    chips.append('<li><span class="tag">Size</span><b>%s</b></li>' % (esc('%s h, in %s' % (number(t['estimate_hours']), plural(len(row['parts']), 'piece'))) if t.get('estimate_hours') is not None else _gap()))
    chips.append('<li><span class="tag">Expected change</span><b>%s</b></li>' % _lines_chip(plan, k))
    chips.append('<li class="pick"><span class="tag">Spare time — shown above</span><b>%s</b></li>' % (esc(plural(row['float_hours'], 'hour')) if row['float_hours'] is not None else _gap()))
    chips.append('<li><span class="tag">Place in the team’s order</span><b>%s</b></li>' % (esc('%s of %s' % (t['rank'], _num(len(plan['order'])))) if t.get('rank') is not None else _gap()))
    due = _due_text(plan, k)
    chips.append('<li><span class="tag">Promised day</span><b>%s</b></li>' % (esc(due) if due else '<span aria-hidden="true">—</span> %s' % esc(GAP)))
    out = ['<p class="a">%s</p>' % esc(answer), '<p class="because">%s</p>' % ' '.join(bits)]
    if t.get('float_note'):
        out.append('<p class="because quiet">%s</p>' % esc(t['float_note']))
    out.append('<ul class="chips">%s</ul>' % ''.join(chips))
    for p in plan['problems']:
        if (p.get('keys') or [None])[0] != k:
            continue
        head, warn = STOP_HEADS.get(p['code'], ('look', True))
        out.append(_stop(head, p['text'], warn=warn))
        asks = _questions_for(plan, tasks, p)
        if asks:
            out.append('<ul class="qa">%s</ul>' % ''.join(('<li><b>%s</b>%s</li>' % (_say(q), _say(why)) for q, why in asks)))
    out.append(_folds_head())
    out.append(_life_fold(plan, people, tasks, row))
    out.append(_before_fold(plan, people, tasks, row))
    out.append(_after_fold(plan, people, tasks, row))
    out.append(_why_order_fold(plan, row))
    return '<div class="taskpane" data-task="%s"%s>%s</div>' % (esc(k), '' if is_picked else ' hidden', ''.join(out))

def _questions_for(plan, tasks, p):
    keys = p.get('keys') or []
    a = keys[0] if keys else ''
    b = keys[1] if len(keys) > 1 else ''
    if p['code'] == 'W_STARTED_BEFORE_BLOCKER' and b:
        other = tasks.get(b) or {}
        spare = other.get('float_hours')
        return [('Is %s really finished?' % b, 'The plan was given %s as already under way, and %s as not done. One of the two is wrong.' % (a, b)), ('Or should %s go back and wait for %s?' % (a, b), 'If it waits, %s’s spare time of %s stops meaning what it says, and %s moves.' % (b, '%s h' % spare if spare is not None else GAP, a))]
    if p['code'] == 'W_DUE_AT_RISK':
        row = tasks.get(a) or {}
        done = (row.get('s') or {}).get('done_text')
        preds = (row.get('g') or {}).get('preds') or []
        tail = 'Those are what it waits for.'
        if row.get('fc'):
            tail = 'Those are what it waits for, and 80 runs in every 100 put it at %s.' % row['fc']['p80']['text']
        return [('Can the promised day move to %s?' % (_day_of(done) if done else GAP), 'That is the day the plain plan gives, with nothing going wrong.'), ('Or can it go out before %s %s done?' % (_and_list(preds) if preds else GAP, 'is' if len(preds) == 1 else 'are'), tail)]
    return []

def _task_strip(plan, people, row, scale):
    gutter, rh = (74, 26)
    parts = row['parts'] or [{}]
    height = design.AXIS_H + len(parts) * rh + 12
    owner = row['owner']
    out = [_axis_across(scale, 0, len(parts) * rh)]
    for i, part in enumerate(parts):
        y = design.AXIS_H + i * rh
        out.append('<text x="0" y="%d" font-size="%d" fill="var(--ink2)">%s</text>' % (y + 16, design.LABEL, esc('Piece %d' % (i + 1))))
        top = y + 4
        if part.get('ready') is not None and part.get('start') is not None and (part['start'] > part['ready']):
            wx = scale.x(part['ready'])
            out.append('<rect x="%.1f" y="%d" width="%.1f" height="15" rx="3" fill="%s" stroke="%s" stroke-width="1.5"><title>%s</title></rect>' % (wx, top, max(2.0, scale.x(part['start']) - wx), people.soft(owner), people.fill(owner), esc('waits for a free hand, from %s to %s' % (part.get('ready_text') or GAP, part.get('start_text') or GAP))))
        if part.get('start') is not None and part.get('handover') is not None:
            bx = scale.x(part['start'])
            bw = max(2.5, scale.x(part['handover']) - bx)
            work = _work_minutes(plan, part.get('id'))
            out.append('<rect x="%.1f" y="%d" width="%.1f" height="15" rx="3" fill="%s"><title>%s</title></rect>' % (bx, top, bw, people.fill(owner), esc('%s h of work' % hours_text(work) if work is not None else 'the work itself')))
            if row['chain']:
                out.append(_chain_rule(bx, top, bw, 15))
        if part.get('review_start') is not None and part.get('review_end') is not None:
            rx = scale.x(part['review_start'])
            out.append('<rect x="%.1f" y="%d" width="%.1f" height="15" rx="3" fill="%s"><title>%s</title></rect>' % (rx, top, max(2.5, scale.x(part['review_end']) - rx), people.fill(part.get('reviewer')), esc('read by %s' % (part.get('reviewer') or GAP))))
        if part.get('review_end') is not None and part.get('merged') is not None:
            mx = scale.x(part['review_end'])
            out.append('<rect x="%.1f" y="%d" width="%.1f" height="15" rx="3" fill="var(--chart-ghost)" stroke="var(--chart-ghost-edge)" stroke-width="1.5"><title>waiting for the merge — time no person holds</title></rect>' % (mx, top, max(2.0, scale.x(part['merged']) - mx)))
    label = '%s on the same dates as the rest of the plan.' % row['k']
    return (_svg(scale.width, height, label, ''.join(out), 'strip'), scale.width)

def _life_fold(plan, people, tasks, row):
    scale = Scale(plan, max(plan['schedule']['end']['minute'], plan['cpm']['end']['minute']) + 1, left=74)
    svg, width = _task_strip(plan, people, row, scale)
    tip = '<p class="tip">%s</p>' % esc('The same dates as every other chart on this page, so you can see where this task falls in the whole plan. A hollow bar is waiting for a free hand, a solid bar is the work, the reviewer’s own colour is the reading, and the pale box at the end is the wait for the merge — time no person holds.')
    steps = []
    if row['s'].get('ready_text'):
        steps.append('<li class="pale"><b>Ready</b><span class="t">%s</span>%s</li>' % (esc(row['s']['ready_text']), esc(_waits_for(plan, tasks, row) + '.')))
    for i, part in enumerate(row['parts']):
        word = 'Piece %d' % (i + 1) if len(row['parts']) > 1 else 'The work'
        if part.get('start') is not None and part.get('handover') is not None:
            work = _work_minutes(plan, part.get('id'))
            steps.append('<li><b>%s</b><span class="t">%s</span>%s</li>' % (esc('%s built by %s' % (word, part.get('owner') or GAP)), esc('%s → %s' % (part['start_text'], part['handover_text'])), esc('%s hours of work.' % hours_text(work)) if work is not None else 'The hours of work in it are %s.' % _gap()))
        if part.get('review_start') is not None:
            if part.get('handover') is not None and part['review_start'] > part['handover']:
                queue = 'It waited for the reviewer: handed over %s, read from %s.' % (part.get('handover_text') or GAP, part['review_start_text'])
            else:
                queue = 'No queue: the reviewer took it as it was handed over.'
            if part.get('returns'):
                queue += ' Sent back %s.' % plural(part['returns'], 'time')
            steps.append('<li><b>%s</b><span class="t">%s</span>%s</li>' % (esc('%s read by %s' % (word, part.get('reviewer') or GAP)), esc('%s → %s' % (part['review_start_text'], _split_when(part.get('review_end_text') or '')[1] or GAP)), esc(queue)))
        if part.get('merged') is not None:
            tail = 'Read %s, in %s.' % (part.get('review_end_text') or GAP, part['merged_text']) if part.get('review_end') is not None else ''
            steps.append('<li class="pale"><b>%s</b><span class="t">%s</span>%s</li>' % (esc('%s merged' % word), esc(part['merged_text']), esc(tail)))
    if row['s'].get('done_text'):
        if row['g'].get('estimate_hours') is not None:
            tail = esc('It was estimated at %s hours, in %s.' % (number(row['g']['estimate_hours']), plural(len(row['parts']), 'piece')))
        else:
            tail = 'Its estimate is %s.' % _gap()
        steps.append('<li><b>Done</b><span class="t">%s</span>%s</li>' % (esc(row['s']['done_text']), tail))
    body = [tip, _chart('%s on the plan’s dates' % row['k'], svg, width), '<ul class="life">%s</ul>' % ''.join(steps) if steps else '<p class="prose">The plan records no moment in this task’s life.</p>']
    if row['fc']:
        fc = row['fc']
        days = _and_list(['%s in %d runs of every 100' % (fc['p%d' % p]['text'], p) for p in _percentiles(plan) if 'p%d' % p in fc])
        body.append('<p class="note">%s</p>' % esc('Allowing for what could happen, %s is done by %s. Earliest seen %s, latest %s.' % (row['k'], days, fc['earliest']['text'], fc['latest']['text'])))
    return _fold('f-life-%s' % row['k'], 'Its whole life, piece by piece', '%s, each built, read and merged on its own' % plural(len(row['parts']), 'piece'), ''.join(body))

def _before_fold(plan, people, tasks, row):
    preds = row['g'].get('preds') or []
    if not preds:
        body = '<p class="prose">%s</p>' % esc('Nothing. %s can start on the first day of the plan.' % row['k'])
    else:
        rows = []
        for pk in preds:
            other = tasks.get(pk) or {}
            g = other.get('g') or {}
            done = (other.get('s') or {}).get('done')
            when = (other.get('s') or {}).get('done_text') or g.get('release_text')
            ready = row['s'].get('ready')
            release = g.get('release')
            sets = done is not None and ready is not None and (done == ready) or (release is not None and ready is not None and (release == ready))
            if sets:
                answer = '<strong>Yes</strong> — %s could start that minute' % esc(row['k'])
            elif row['s'].get('ready_text'):
                answer = esc('No — %s could start only at %s' % (row['k'], row['s']['ready_text']))
            else:
                answer = 'No'
            rows.append((_cell(pk, mono=True) + _cell(g.get('title'), wrap=True) + _cell(when) + _cell(None, wrap=True, node=answer), sets, pk))
        body = _table('What %s waited for' % row['k'], (('Task', False, False), ('Title', False, True), ('Merged', False, False), ('Did it set the day?', False, True)), rows, gaps=True)
    return _fold('f-before-%s' % row['k'], 'What it waited for', '%s, and which of them set the day' % plural(len(preds), 'task'), body)

def _after_fold(plan, people, tasks, row):
    succs = row['g'].get('succs') or []
    frees = row['frees']
    if not succs:
        body = '<p class="prose">%s</p>' % esc('Nothing waits for %s.' % row['k'])
    else:
        rows = []
        for sk in succs:
            other = tasks.get(sk) or {}
            g = other.get('g') or {}
            title = esc(g.get('title') or '') + (' ' + _chain_badge() if other.get('chain') else '')
            rows.append((_cell(sk, mono=True) + _cell(None, wrap=True, node=title or None) + _cell(None, node=people.mark(other.get('owner'))) + _cell((other.get('s') or {}).get('start_text')) + _cell(other.get('float_hours'), num=True), bool(other.get('chain')), sk))
        body = _table('What %s blocks' % row['k'], (('Task', False, False), ('Title', False, True), ('Held by', False, False), ('Starts', False, False), ('Spare time (h)', True, False)), rows, gaps=True)
    hint = '%s straight away' % plural(len(succs), 'task')
    if frees:
        hint += ', %s in all' % plural(frees['freed'], 'task')
    return _fold('f-after-%s' % row['k'], 'What it blocks', hint, body)

def _why_order_fold(plan, row):
    order = row['order']
    terms = plan['parameters']['order']
    rows = []
    for i, name in enumerate(terms):
        bare = name[1:] if name.startswith('-') else name
        value = (order or {}).get('terms', {}).get(bare)
        if bare == 'key':
            shown = row['k']
        elif value is None:
            shown = None
        elif bare == 'started':
            shown = 'yes' if value else 'no'
        elif bare == 'float_band':
            hours = (order or {}).get('terms', {}).get('float_hours')
            shown = '%s h' % _one(hours) if hours is not None else None
        elif bare == 'unlock_hours':
            shown = '%s h' % _one(value)
        elif bare == 'size':
            shown = '%s h of work' % hours_text(value)
        elif bare == 'age':
            shown = plural(value, 'day')
        elif bare == 'due_slack':
            shown = '%s h' % hours_text(value)
        elif bare == 'float':
            shown = '%s h' % hours_text(value)
        else:
            shown = _num(value) if isinstance(value, int) else _one(value)
        rows.append((_cell('%d. %s' % (i + 1, _order_words([name])), wrap=True) + _cell(shown, wrap=True), False, bare))
    body = [_table('The terms that decided where %s sits' % row['k'], (('Compared, in this order', False, True), (row['k'], False, True)), rows, gaps=True)]
    if order and order.get('ahead_of_next'):
        body.append('<p class="note">%s</p>' % _say('The first term that differs decides. %s' % order['ahead_of_next']))
    rank = row['g'].get('rank')
    return _fold('f-why-%s' % row['k'], 'Why it is number %s and not the next one' % (rank if rank is not None else '—'), 'the terms that are compared, in the order they are compared', ''.join(body))

def _screen_stuck(plan, people):
    tasks = _task_rows(plan)
    counts = {}
    for row in tasks.values():
        if row['owner']:
            counts[row['owner']] = counts.get(row['owner'], 0) + 1
    stages = plan['bottlenecks']['stages']
    worst = stages[0] if stages else None
    rungs = ['<p class="a small">%s</p>' % (esc(worst['label']) if worst else _gap()), '<p class="because">%s</p>' % esc(_worst_words(plan)), '<p class="a">%s <span class="unit">%s</span></p>' % (esc(worst['cost_days']) if worst else _gap(), 'days lost' if not worst or worst['cost_days'] != '1' else 'day lost')]
    if worst:
        tail = ''
        if worst.get('largest'):
            big = tasks.get(worst['largest']['key']) or {}
            where = ''
            if worst.get('stage') == 'developers' and big and (big.get('s') or {}).get('ready_text') and big['s'].get('start_text'):
                where = ', %s: ready <strong>%s</strong>, started <strong>%s</strong>' % (esc(big['g']['title'] or ''), esc(big['s']['ready_text']), esc(big['s']['start_text']))
            elif big and (big.get('g') or {}).get('title'):
                where = ', %s' % esc(big['g']['title'])
            tail = ' The longest single wait is <strong class="mono">%s</strong>%s — <strong>%s %s</strong> of standing still.' % (esc(worst['largest']['key']), where, esc(worst['largest']['hours']), 'hour' if worst['largest']['hours'] == '1' else 'hours')
        rungs.append('<p class="because">That is the %s that falls on the chain which decides the end date. Over the whole plan there are <strong>%s hours</strong> of it%s.%s</p>' % (esc(worst['label'].lower()), esc(worst['total_hours']), esc(', over %s %s' % (_num(worst['parts_waited']), 'piece of work' if worst['parts_waited'] == 1 else 'pieces of work')) if worst.get('parts_waited') is not None else '', tail))
    rungs.append(_fixes(plan))
    rungs.append(_hands_words(plan, people))
    rungs.append('<p class="note">%s</p>' % esc('Only the changes the plan actually ran again from the start are shown. Anything the plan did not try has no number here, and no number is guessed for it.'))
    rungs.append(_folds_head())
    rungs.append(_flow_fold(plan, people, tasks, counts))
    rungs.append(_other_waits_fold(plan))
    rungs.append(_tried_fold(plan))
    rungs.append(_whatif_fold(plan))
    rungs.append(_busy_fold(plan, people))
    rungs.append(_late_fold(plan))
    rungs.append(_outside_fold(plan, tasks))
    return _section(3, 'What is stuck?', ''.join(rungs))

def _fixes(plan):
    fix = plan['bottlenecks'].get('fix') or {}
    tried = sorted(fix.get('tried') or [], key=lambda x: (-(x.get('gain') or 0), x['change_text']))
    if not tried:
        return '<p class="note">%s %s.</p>' % (esc('The plan tried no change to this, so what a change would gain is'), _gap())
    if not any(((x.get('gain') or 0) > 0 for x in tried)):
        return '<p class="because">The plan tried %s again from the start: %s. <strong>%s</strong> than %s.</p>' % (esc(plural(len(tried), 'change')), esc(_and_list([x['change_text'] for x in tried])), 'It does not end the plan sooner' if len(tried) == 1 else 'None of them ends the plan sooner', esc(tried[0]['end_text']))
    out = []
    for i, row in enumerate([x for x in tried if (x.get('gain') or 0) > 0][:2]):
        change = row.get('change') or {}
        if change.get('add_developer'):
            price = 'One more person who takes %s.' % change['add_developer']
        elif 'add_developer' in change:
            price = 'One more developer.'
        elif change.get('add_reviewer'):
            price = 'One more reviewer.'
        elif change.get('slip_blocker'):
            price = 'Nothing to buy — it is somebody else’s date.'
        else:
            price = GAP
        out.append('<div class="fix%s"><h3>%s</h3><p class="price">%s</p><p>The plan then ends <strong>%s</strong> — <strong>%s sooner</strong>.</p></div>' % (' best' if i == 0 else '', esc('%s%s' % ('Helps most: ' if i == 0 else 'Next best: ', row['change_text'])), esc(price), esc(row['end_text']), esc(_days_word(row['gain_days']))))
    return '<div class="fixes">%s</div>' % ''.join(out)

def _hands_words(plan, people):
    rows = (plan['bottlenecks']['people'] or {}).get('developers') or []
    if not rows:
        return ''
    loads = [r['load'] for r in rows]
    top = max(loads)
    spread = _and_list(['%d%%' % x for x in loads])
    best = _developer_tried(plan)
    gained = best is not None and (best.get('gain') or 0) > 0
    if top >= 85:
        if best is not None and (not gained):
            words = 'The busiest developer is <strong>%d%% busy</strong> (%s), but more hands are not the answer here: %s did not end the plan sooner when the plan tried it.' % (top, esc(spread), esc(best['change_text']))
        elif gained:
            words = 'More hands are part of the answer here: the busiest developer is <strong>%d%% busy</strong> (%s), and %s ends the plan %s sooner.' % (top, esc(spread), esc(best['change_text']), esc(_days_word(best['gain_days'])))
        elif min(loads) >= 85:
            words = 'More hands may well be the answer here: the busiest developer is <strong>%d%% busy</strong> (%s), so the hands really are close to full.' % (top, esc(spread))
        else:
            words = 'The busiest developer is <strong>%d%% busy</strong> (%s), which is close to full, but not everybody is. The plan did not try one more developer, so whether more hands would help is %s.' % (top, esc(spread), _gap())
    else:
        holds = [people.row(d).get('in_hand') for d in people.devs]
        how = 'one task at a time' if all((x == 1 for x in holds if x is not None)) else 'with few tasks in hand'
        stages = plan['bottlenecks']['stages']
        each = ' They are waiting on each other, %s.' % esc(how) if stages and stages[0].get('stage') == 'developers' else ''
        words = 'Why more hands is not the whole answer: the busiest developer on this team is <strong>%d%% busy</strong> (%s). The hands are not full.%s' % (top, esc(spread), each)
    return '<p class="because quiet">%s</p>' % words

def _flow_fold(plan, people, tasks, counts):
    rows = [k for k in tasks if tasks[k]['g']['kind'] != 'outside']
    rows.sort(key=lambda k: (-(tasks[k]['wait'] or 0), natural_key(k)))
    note = ''
    if len(rows) > FLOW_LIMIT:
        note = 'The %s that stand still longest are drawn; the table of every task above has them all.' % plural(FLOW_LIMIT, 'task')
        rows = rows[:FLOW_LIMIT]
    gutter, rh = (76, design.ROW_TASK)
    scale = Scale(plan, max(plan['schedule']['end']['minute'], plan['cpm']['end']['minute']) + 1, left=gutter)
    height = design.AXIS_H + len(rows) * rh + 10
    out = [_axis_across(scale, 0, len(rows) * rh)]
    for i, k in enumerate(rows):
        row = tasks[k]
        y = design.AXIS_H + i * rh
        owner = row['owner']
        out.append('<text class="key" x="0" y="%d" font-size="%d" fill="var(--ink)">%s</text>' % (y + 12, design.LABEL, esc(fit(k, gutter - 4, design.LABEL))))
        ready = row['s'].get('ready')
        start = row['s'].get('start')
        done = row['s'].get('done')
        if ready is not None and start is not None and (start > ready):
            wx = scale.x(ready)
            out.append('<rect x="%.1f" y="%d" width="%.1f" height="%d" rx="2" fill="%s" stroke="%s" stroke-width="1.5"><title>%s</title></rect>' % (wx, y + 3, max(2.0, scale.x(start) - wx), design.BAR_TASK, people.soft(owner), people.fill(owner), esc('%s stands still, from %s to %s' % (k, row['s'].get('ready_text') or GAP, row['s'].get('start_text') or GAP))))
        if start is not None and done is not None:
            bx = scale.x(start)
            bw = max(2.5, scale.x(done) - bx)
            out.append('<rect x="%.1f" y="%d" width="%.1f" height="%d" rx="2" fill="%s"><title>%s</title></rect>' % (bx, y + 3, bw, design.BAR_TASK, people.fill(owner), esc('%s %s' % (k, row['g']['title'] or ''))))
            if row['chain']:
                out.append(_chain_rule(bx, y + 3, bw, design.BAR_TASK))
    label = 'Every open task on one chart, the longest standing still at the top; a hollow bar is waiting and a solid bar is work.'
    svg = _svg(scale.width, height, label, ''.join(out), 'flow')
    tip = '<p class="tip">%s</p>' % esc('One row per open task, the longest standing still at the top. A hollow bar is the task waiting; the solid bar beside it is the work. The rows at the top are the jam.')
    body = tip + _chart('Every task’s waiting and working', svg, scale.width, note) + _legend(plan, people, counts)
    return _fold('f-jam', 'The whole line at once', 'all %s, the waiting drawn beside the work' % plural(len(rows), 'open task'), body)

def _other_waits_fold(plan):
    stages = plan['bottlenecks']['stages']
    rest = stages[1:]
    if not rest:
        return ''
    rows = []
    for x in rest:
        rows.append((_cell(x['label'], wrap=True) + _cell(x['cost_days'], num=True) + _cell(x['total_hours'], num=True) + _cell(None if x.get('parts_waited') is None else _num(x['parts_waited']), num=True) + _cell('%s, %s h' % (x['largest']['key'], x['largest']['hours']) if x.get('largest') else None, wrap=True), False, x['label']))
    body = _table('The other kinds of waiting', (('Wait', False, True), ('Days on the chain', True, False), ('Hours in all', True, False), ('Pieces', True, False), ('Longest single wait', False, True)), rows, gaps=True, caption='Counted once each, so no kind of waiting can be longer than the plan itself.') + '<p class="note">%s</p>' % esc('“Days on the chain” is what the chain that decides the end waits for that one thing. “Hours in all” adds up the waiting of every piece, which is a count of queueing, not of lost days.')
    hint = _and_list(['%s %s' % (x['label'].lower(), _days_word(x['cost_days'])) for x in rest])
    return _fold('f-other', 'The other kinds of waiting', hint, body)

def _tried_fold(plan):
    fix = plan['bottlenecks'].get('fix') or {}
    tried = sorted(fix.get('tried') or [], key=lambda x: (-(x.get('gain') or 0), x['change_text']))
    if not tried:
        return ''
    rows = []
    for i, row in enumerate(tried):
        name = esc(row['change_text']) + (' <span class="b b-ok">best of the %d</span>' % len(tried) if i == 0 else '')
        rows.append((_cell(None, wrap=True, node=name) + _cell(row['end_text']) + _cell(row['gain_days'], num=True), i == 0, row['change_text']))
    body = _table('Every change the plan tried', (('Change', False, True), ('Plan then ends', False, False), ('Days sooner', True, False)), rows, gaps=True)
    return _fold('f-tried', 'Every change the plan tried', '%s, each one planned again from the start' % plural(len(tried), 'change'), body)

def _whatif_fold(plan):
    tt = plan.get('team_table')
    if not tt or not tt.get('curves'):
        return ''
    body = []
    for curve in tt['curves']:
        if curve.get('track'):
            body.append('<p class="subhead">%s</p>' % esc('People who take %s' % curve['track']))
        body.append('<p class="tip">%s</p>' % _say(curve['text']))
        rows = []
        for r in curve['rows']:
            if r.get('end') is None:
                rows.append((_cell(r['n'], num=True) + _cell(None, num=True) + _cell(None, wrap=True, node='The plan has errors with this many people.') + _cell(None) + _cell(None, num=True) + _cell(None, wrap=True), False, str(r['n'])))
                continue
            badges = []
            if r.get('current'):
                badges.append('<span class="b b-flat">now</span>')
            if r['n'] == curve.get('best'):
                badges.append('<span class="b b-ok">best</span>')
            if r.get('later'):
                badges.append('<span class="b b-warn">later than one fewer</span>')
            who = []
            if (r.get('who') or {}).get('new'):
                who.append('%s more on %s' % (_num(len(r['who']['new'])), curve.get('track') or 'the team'))
            if (r.get('who') or {}).get('left'):
                who.append('without %s' % _and_list(r['who']['left']))
            rows.append((_cell(None, num=True, node=esc(r['n']) + (' ' + ' '.join(badges) if badges else '')) + _cell(None if r.get('change_from_now') in (None, '0', '-0') else r['change_from_now'], num=True) + _cell(r['end_text']) + _cell(r.get('p80_text')) + _cell(None if r.get('p80_change_from_now') in (None, '0', '-0') else r['p80_change_from_now'], num=True) + _cell(_and_list(who) or 'nobody', wrap=True), r['n'] == curve.get('best'), str(r['n'])))
        body.append(_table('Team sizes for %s' % (curve.get('track') or 'the team'), (('People', True, False), ('Against now (days)', True, False), ('Plain end', False, False), ('80 runs in every 100', False, False), ('Against now, 80 in 100 (days)', True, False), ('Who changes', False, True)), rows, gaps=True))
        for note in curve.get('notes') or []:
            body.append('<p class="note">%s</p>' % _say(note))
    if tt.get('runs'):
        body.append('<p class="note">%s</p>' % esc('Each row is the whole plan built again with that many people; the 80-in-100 date comes from %s with the same seed.' % plural(tt['runs'], 'run')))
    hint = _and_list(['%s best at %s' % (c.get('track') or 'the team', c.get('best')) for c in tt['curves']])
    if tt.get('floor') and (not _written_rule(plan)):
        hint = '%s — and the floor nobody beats is %s' % (hint, tt['floor']['text'])
    return _fold('f-whatif', 'If the team were bigger or smaller', hint, ''.join(body))

def _busy_fold(plan, people):
    bp = plan['bottlenecks']['people'] or {}
    rows = (bp.get('developers') or []) + (bp.get('reviewers') or [])
    if not rows:
        return ''
    bars = []
    for r in rows:
        pid = r['id']
        bars.append('<div class="load" style="%s"><p><span class="gl" aria-hidden="true">%s</span>%s</p><div class="track"><span class="fill" style="width:%d%%"></span></div></div>' % (people.style(pid), esc(people.glyph(pid)), esc('%s · %s · %d%% busy' % (pid, people.role(pid), r['load'])), min(100, r['load'])))
    table_rows = []
    for r in rows:
        pid = r['id']
        person = people.row(pid)
        away = _date_words(plan, person.get('days_off') or [])
        table_rows.append((_cell(None, node=people.mark(pid)) + _cell(people.role(pid)) + _cell('%s%s' % (_and_list(person.get('tracks') or []) or 'every kind of work', ', away %s' % away if away else ''), wrap=True) + _cell('%d%%' % r['load'], num=True) + _cell(r['hours'], num=True) + _cell(None if person.get('hours_per_day') is None else number(person['hours_per_day']), num=True) + _cell(None if person.get('in_hand') is None else str(person['in_hand']), num=True), False, pid))
    head = (('Person', False, False), ('Seat', False, False), ('Takes', False, True), ('Busy', True, False), ('Hours of work', True, False), ('Their day (h)', True, False), ('Tasks at a time', True, False))
    body = '<div class="loads">%s</div>%s' % (''.join(bars), _table('How busy each person is', head, table_rows, gaps=True))
    hint, _top = _busy_words(plan)
    return _fold('f-busy', 'How busy each person is', hint, body)

def _late_fold(plan):
    fc = plan.get('forecast')
    if not fc:
        return _fold('f-late', 'What makes it late', 'the simulation was not run for this plan, so there are no causes', '<p class="prose">%s</p>' % esc('The simulation was not run, so the hours each cause adds are %s. The plain plan above is the estimates as they were given.' % GAP))
    rows = []
    for r in fc['drivers']:
        rows.append((_cell(r['label'], wrap=True) + _cell(_one(r['mean_minutes'] / 60.0), num=True) + _cell('%d%%' % percent(r['share']), num=True), False, r['label']))
    body = [_table('What makes it late', (('Cause', False, True), ('Hours added, on average', True, False), ('Share of the runs', True, False)), rows, gaps=True)]
    if fc.get('size_tasks'):
        body.append('<p class="note">%s</p>' % esc('The tasks that most often grow past their estimate, counted only where it falls on the chain that decides the end: %s.' % _and_list(['%s (%s h)' % (r['key'], _one(r['mean_minutes'] / 60.0)) for r in fc['size_tasks']])))
    body.append('<p class="note">%s</p>' % esc('Each cause shows the hours it adds, on average, on the chain of tasks that decides that run’s end; a wait that covers the same minutes as another is counted once, so no cause can be larger than the plan itself.'))
    return _fold('f-late', 'What makes it late', '%s, in hours added on average over the %s' % (plural(len(rows), 'cause'), plural(fc['runs'], 'run')), ''.join(body))

def _outside_fold(plan, tasks):
    blockers = plan['bottlenecks'].get('blockers') or []
    if not blockers:
        return ''
    body = []
    for b in blockers:
        g = (tasks.get(b['key']) or {}).get('g') or {}
        body.append('<p class="because">%s %s %s</p>' % ('<strong class="mono">%s</strong> — %s, expected <strong>%s</strong>.' % (esc(b['key']), esc(g.get('title') or GAP), esc(b['release_text'])), esc('It holds up %s.' % _and_list(b.get('blocks') or [])), 'It has <strong>%s h of room</strong>: one day late moves the end by %s, and five days late by %s.' % (esc(b['slack_text']), esc(_days_word(b['cost_1_days'])), esc(_days_word(b['cost_5_days'])))))
    return _fold('f-outside', 'What the team is waiting on from outside', '%s, %s on the board' % (plural(len(blockers), 'thing'), plural(plan['counts']['outside'], 'task')), ''.join(body))
SCRIPT = '\n(function(){\n"use strict";\nvar root=document.documentElement;\nfunction isDark(){var a=root.getAttribute(\'data-theme\');\n  if(a)return a===\'dark\';\n  return window.matchMedia&&window.matchMedia(\'(prefers-color-scheme:dark)\').matches;}\nvar theme=document.getElementById(\'theme\');\ntry{var saved=localStorage.getItem(\'plan-theme\');if(saved)root.setAttribute(\'data-theme\',saved);}catch(e){}\nfunction label(){if(theme)theme.textContent=isDark()?\'Light\':\'Dark\';}\nif(theme)theme.addEventListener(\'click\',function(){\n  var next=isDark()?\'light\':\'dark\';root.setAttribute(\'data-theme\',next);\n  try{localStorage.setItem(\'plan-theme\',next);}catch(e){}\n  label();});\nlabel();\nvar all=document.getElementById(\'allfolds\');\nif(all)all.addEventListener(\'click\',function(){\n  var on=all.getAttribute(\'aria-pressed\')!==\'true\';\n  [].forEach.call(document.querySelectorAll(\'main details\'),function(d){d.open=on;});\n  all.setAttribute(\'aria-pressed\',on?\'true\':\'false\');\n  all.textContent=on?\'Close every fold\':\'Open every fold\';});\nfunction say(){\n  [].forEach.call(document.querySelectorAll(\'.chartnote\'),function(p){\n    var box=p.parentNode.querySelector(\'.scroller\');if(!box)return;\n    var over=box.scrollWidth>box.clientWidth+1;\n    p.textContent=\'This chart is \'+p.getAttribute(\'data-w\')+\' pixels wide and is never shrunk, so no label on it falls below 12 pixels. \'+\n      (over?\'It is wider than its box here, so it scrolls sideways inside it; the left and right arrow keys work.\'\n           :\'It fits in its box at this width, so there is nothing to scroll.\')+\n      (p.getAttribute(\'data-note\')?\' \'+p.getAttribute(\'data-note\'):\'\');});\n  [].forEach.call(document.querySelectorAll(\'.tablenote\'),function(p){\n    var box=p.previousElementSibling;if(!box||!box.classList.contains(\'scroller\'))return;\n    var over=box.scrollWidth>box.clientWidth+1;\n    p.textContent=over?\'This table is wider than its box here, so it scrolls sideways inside it; the left and right arrow keys work.\':\'\';\n    p.hidden=!over;});\n}\nfunction count(body){\n  var p=document.getElementById(body.getAttribute(\'data-count\'));if(!p)return;\n  var all=body.getAttribute(\'data-rows\')||body.children.length;\n  var shown=0,q=\'\';\n  [].forEach.call(body.children,function(tr){if(!tr.hidden)shown++;});\n  var box=document.querySelector(\'[data-find-in="\'+body.id+\'"]\');\n  if(box)q=box.value.trim();\n  p.textContent=\'Showing \'+shown+\' of \'+all+\' \'+(all===\'1\'?\'row\':\'rows\')+(q?\' that match “\'+q+\'”\':\'\')+\'.\';\n}\n[].forEach.call(document.querySelectorAll(\'[data-find-in]\'),function(box){\n  var body=document.getElementById(box.getAttribute(\'data-find-in\'));\n  if(!body)return;\n  count(body);\n  box.addEventListener(\'input\',function(){\n    var q=box.value.trim().toLowerCase();\n    [].forEach.call(body.children,function(tr){\n      tr.hidden=!!q&&(tr.getAttribute(\'data-find\')||\'\').indexOf(q)<0;});\n    count(body);say();});});\n[].forEach.call(document.querySelectorAll(\'[data-seg="map"] button\'),function(b){\n  b.addEventListener(\'click\',function(){\n    var map=document.querySelector(\'svg.map\');if(!map)return;\n    map.setAttribute(\'class\',\'map \'+b.getAttribute(\'data-map\'));\n    [].forEach.call(b.parentNode.children,function(o){\n      o.setAttribute(\'aria-pressed\',o===b?\'true\':\'false\');});});});\nvar pick=document.getElementById(\'task-pick\');\nfunction showTask(k){\n  [].forEach.call(document.querySelectorAll(\'.taskpane\'),function(d){\n    d.hidden=d.getAttribute(\'data-task\')!==k;});\n  if(pick)pick.value=k;\n  say();\n}\nif(pick)pick.addEventListener(\'change\',function(){showTask(pick.value);});\n[].forEach.call(document.querySelectorAll(\'[data-pick]\'),function(b){\n  b.addEventListener(\'click\',function(){showTask(b.getAttribute(\'data-pick\'));});});\nif(window.requestAnimationFrame)window.requestAnimationFrame(say);else setTimeout(say,0);\nwindow.addEventListener(\'resize\',function(){setTimeout(say,0);});\ndocument.addEventListener(\'toggle\',function(){setTimeout(say,0);},true);\n})();\n'
