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
from datetime import date
from .report import esc
from .shapes import natural_key
from .web_people import full_bar, full_how, fullness, is_joker, joker_words, pace_line, review_part
from .web_core import Page, card, copy_button, crumbs, date_of, empty, href, href_person, href_reviewer, href_task, tabs, jira_search, keys_text, link_person, link_task, meter, month_calendar, num, order_line, pager, square, stat, stats, table, week_groups
PER_PAGE = 30
MAP_LIMIT = 60
WEEKS_SHOWN = 12
NOT_STARTED = ('ready', 'waiting')
_MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
_DAYS = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')

def reviewers_of(plan):
    return (plan.get('schedule') or {}).get('reviewers') or {}

def _merged(plan):
    at, by = ({}, {})
    for part in ((plan.get('schedule') or {}).get('parts') or {}).values():
        k, m = (part.get('task'), part.get('merged'))
        if k is None or not isinstance(m, (int, float)):
            continue
        if k not in at or m >= at[k]:
            at[k] = m
            by[k] = part.get('merge_cause')
    return (at, by)

def review_facts(plan, states, open_):
    graph = plan['graph']['tasks']
    sched = plan['schedule']
    parts = sched.get('parts') or {}
    at, by = _merged(plan)
    out = {}
    for rid in sorted(reviewers_of(plan), key=natural_key):
        rows = []
        for r in reviewers_of(plan)[rid].get('reviews') or []:
            k = (parts.get(r.get('part')) or {}).get('task') or str(r.get('part', '')).split('#')[0]
            holds = sorted((s for s in (graph.get(k) or {}).get('succs') or [] if s in open_), key=natural_key)
            frees = []
            if by.get(k) == r.get('id') and k in at:
                for s in holds:
                    if states.get(s) not in NOT_STARTED:
                        continue
                    other = [p for p in graph[s].get('preds') or [] if p in open_ and p != k]
                    if all((at.get(p, float('inf')) <= at[k] for p in other)):
                        frees.append(s)
            rows.append({'key': k, 'id': r.get('id'), 'start': r.get('start'), 'end': r.get('end'), 'start_text': r.get('start_text') or '', 'end_text': r.get('end_text') or '', 'minutes': r.get('minutes'), 'author': (sched['tasks'].get(k) or {}).get('owner'), 'holds': holds, 'frees': frees, 'freed': r.get('freed'), 'late': r.get('waited_past_limit')})
        rows.sort(key=lambda x: (x['start'] if isinstance(x['start'], (int, float)) else float('inf'), natural_key(x['key'])))
        out[rid] = rows
    return out

def _facts(ctx):
    return ctx.memo('reviewers.facts', lambda: review_facts(ctx.plan, ctx.states, ctx.open))

def day_text(plan, minute):
    iso = date_of(plan, minute)
    if iso is None:
        return None
    for d in (plan.get('axis') or {}).get('days') or []:
        if d['date'] == iso:
            return d['text']
    d = date.fromisoformat(iso)
    text = '%s %d %s' % (_DAYS[d.weekday()], d.day, _MONTHS[d.month - 1])
    base = (plan.get('axis') or {}).get('base_year')
    return text + (' %d' % d.year if base and d.year != base else '')

def _time_of(text):
    bits = str(text).split()
    return ' '.join(bits[-2:]) if len(bits) >= 2 and bits[-1] in ('AM', 'PM') else ''

def how_long(minutes):
    if not isinstance(minutes, (int, float)):
        return None
    m = int(round(minutes))
    h, m = divmod(m, 60)
    if not h:
        return '%d min' % m
    return '%d h' % h + (' %d min' % m if m else '')

def _load(rv):
    if isinstance(rv.get('load'), (int, float)):
        return int(rv['load'])
    busy, avail = (rv.get('busy'), rv.get('available'))
    if isinstance(busy, (int, float)) and avail:
        return int(round(100 * busy / avail))
    return None

def _week_of(plan):
    days = (plan.get('axis') or {}).get('days') or []
    week, label = ({}, [])
    for w, group in enumerate(week_groups(plan)):
        label.append(days[group[0]]['text'])
        for i in group:
            week[days[i]['date']] = w
    return (week, label)

def link_reviewer(rid):
    return '<a class="rvw" href="%s">%s</a>' % (href_reviewer(rid), esc(rid))

def reviewers_page(ctx):
    title, sub = ('Reviewers', 'Who reviews, and how loaded they are.')
    if not ctx.plan.get('ok'):
        return Page(title, empty('No plan yet', 'Read a board from Data to see the reviewers.'), subtitle=sub, active='reviewers')
    if not reviewers_of(ctx.plan):
        return Page(title, _invitation(), subtitle=sub, active='reviewers')
    facts = _facts(ctx)
    plan = ctx.plan
    in_review = [k for k in sorted(ctx.open, key=natural_key) if ctx.states.get(k) == 'review']
    every = [r for rows in facts.values() for r in rows]
    ends_now = [r['end'] for r in every if r['key'] in set(in_review) and isinstance(r['end'], (int, float))]
    cleared = day_text(plan, max(ends_now)) if ends_now else None
    week, _label = _week_of(plan)
    weeks_used = sorted({week.get(date_of(plan, r['start'])) for r in every} - {None})
    per_week = None
    if weeks_used:
        span = weeks_used[-1] - weeks_used[0] + 1
        per_week = int(round(len(every) / span))
    top = stats([stat('In review now', len(in_review), 'written, waiting for a reviewer', link=href('/reviews')), stat('Reviews a week', per_week, 'what the plan gives the reviewers on average'), stat("Today's queue cleared", cleared, 'the day the last task in review today is reviewed' if cleared else 'nothing is in review today')])
    n = len(facts)
    busiest = sorted(facts, key=lambda r: (-len(facts[r]), natural_key(r)))[0]
    lead = '%s %s share %s reviews. %s has the most: %s.' % (num(n), 'reviewer' if n == 1 else 'reviewers', num(len(every)), esc(busiest), num(len(facts[busiest]))) if n > 1 else 'One reviewer takes all %s reviews the plan holds.' % num(len(every))
    cells = []
    for rid in sorted(facts, key=natural_key):
        rows = facts[rid]
        f = fullness(plan, rid)
        cells.append([link_reviewer(rid), num(len(rows)), esc(day_text(plan, rows[0]['start']) or '') or num(None) if rows else num(None), esc(day_text(plan, rows[-1]['end']) or '') or num(None) if rows else num(None), '<div class="rvw-bar">%s</div>' % full_bar(f) if f is not None else num(None)])
    tbl = table('One row a reviewer', ['Reviewer', 'Reviews', 'First review', 'Last review done', 'How full their time is'], cells, num=(1,), hide_caption=True)
    how = '<p class="pp-note pp-pad">%s <a href="%s#full">Everyone, on People</a></p>' % (esc(full_how(plan)), href('/people'))
    body = ['<p class="rvw-lead">%s</p>' % lead, order_line(plan), top, card('The reviewers', how + tbl, flush=True)]
    return Page(title, ''.join(body), subtitle=sub, active='reviewers')

def _invitation():
    return empty('Reviews are not being planned yet', "Name how many reviewers the team has and how long one review takes, and the plan schedules them like developers: who reviews what and when, each reviewer's own path, map and month, and which tasks each review frees to start.", '<a class="btn" href="%s">Turn on reviews in Settings</a>' % href('/settings'))

def reviewer_page(ctx):
    rid = ctx.params.get('id', '')
    if not ctx.plan.get('ok') or rid not in reviewers_of(ctx.plan):
        return None
    plan = ctx.plan
    rows = _facts(ctx)[rid]
    path = '/reviewers/' + rid
    crumb = crumbs([('Reviewers', href('/reviewers')), (rid, None)])
    if not rows:
        body = empty('The plan gives %s no reviews' % rid, 'The other reviewers take every review in this plan. With fewer reviewers, or more tasks reaching review at once, some would come here.', '<a class="btn" href="%s">All reviewers</a>' % href('/reviewers'))
        return Page(rid, body, subtitle='Reviewer', active='reviewers', crumbs=crumb)
    load = _load(reviewers_of(plan)[rid])
    places = reviewers_of(plan)[rid].get('places')
    full_of = 'of %d sessions at once: their working time counted %d times' % (places, places) if isinstance(places, int) and places > 1 else 'of their working time'
    last = day_text(plan, rows[-1]['end'])
    frees = sum((len(r['frees']) for r in rows))
    held = held_reviews(plan, rows)
    if (plan.get('parameters') or {}).get('start_when') == 'written':
        freed = stat('Reviews let in', lets_in(ctx, rid), 'reviews that wait for one of their merges')
    else:
        freed = stat('Tasks freed', frees, 'can start the moment a review merges')
    top = stats([stat('Reviews queued', len(rows), 'in the order the plan gives them'), stat('First review', day_text(plan, rows[0]['start']), _time_of(rows[0]['start_text'])), stat('Last review done', last, _time_of(rows[-1]['end_text'])), stat('Time full', '%s%%' % load if load is not None else None, full_of), freed])
    lead = "They have %s %s queued; at the plan's pace the last is done %s." % (num(len(rows)), 'review' if len(rows) == 1 else 'reviews', esc(last or ''))
    tab = ctx.query.get('tab')
    tab = tab if tab in dict(TABS) else 'now'
    items = [(t, w if t != 'held' else '%s (%s)' % (w, num(len(held))), href(path, tab=t, zoom='hours' if t == 'hours' else None)) for t, w in TABS]
    joker = is_joker(ctx.people, rid) and rid in ctx.people.devs
    if joker:
        items.append(('writing', 'Their writing', href_person(rid)))
    bar = tabs(items, tab, label='Their views')
    selected = _selected(ctx, rows)
    if tab == 'now':
        inner = _tab_now(ctx, rid, rows, path)
    elif tab == 'queue':
        inner = _review_map(ctx, rid, rows, selected) + _review_path(ctx, rid, rows, path)
    elif tab == 'held':
        inner = _tab_held(ctx, rid, held)
    elif tab == 'hours':
        from .web_flow import person_lanes
        inner = person_lanes(ctx, rid, path, 'hours')
    elif tab == 'calendar':
        inner = _calendar(ctx, rid, rows, path, selected)
    else:
        inner = review_part(plan, ctx.people, ctx.states, rid, zoom=ctx.query.get('zoom') or 'days', link=lambda level: href(href_reviewer(rid), tab='pace', zoom=None if level == 'days' else level)) + _weeks(ctx, rows)
    body = [top, pace_line(ctx, rid), '<p class="rvw-lead">%s</p>' % lead, bar, inner]
    sub = 'Reviewer, and %s' % joker_words(ctx.people, rid) if joker else 'Reviewer: what they review today, next, and why some wait'
    return Page(rid, ''.join(body), subtitle=sub, active='reviewers', crumbs=crumb)
TABS = [('now', 'Now'), ('queue', 'Queue'), ('held', 'Held'), ('hours', 'Hour by hour'), ('calendar', 'Calendar'), ('pace', 'Pace')]
NOW_SHOWN = 40

def _tab_now(ctx, rid, rows, path):
    plan = ctx.plan
    graph = plan['graph']['tasks']
    days = (plan.get('axis') or {}).get('days') or []
    today = days[0]['date'] if days else None
    todays = [r for r in rows if date_of(plan, r['start']) == today]
    if todays:
        said = 'Today, %s, they review %s, in this order.' % (days[0]['text'], '%s %s' % (num(len(todays)), 'task' if len(todays) == 1 else 'tasks'))
        shown = todays
    else:
        first = date_of(plan, rows[0]['start'])
        shown = [r for r in rows if date_of(plan, r['start']) == first]
        said = 'Nothing to review today. Their first reviews are on %s: %s.' % (day_text(plan, rows[0]['start']) or '', num(len(shown)))
    cells = [[num(i), esc(_time_of(r['start_text'])) or num(None), link_task(r['key'], (graph.get(r['key']) or {}).get('title')), link_person(ctx.people, r['author']) if r['author'] else 'nobody named', esc(how_long(r['minutes']) or '') or num(None), num(len(r['frees']))] for i, r in enumerate(shown[:NOW_SHOWN], 1)]
    tbl = table('What they review, in order', ['Order', 'Starts', 'Task', 'Whose code', 'How long', 'Frees'], cells, num=(0, 4, 5), wrap=(2,), hide_caption=True)
    keys = [r['key'] for r in shown]
    more = '<a href="%s">Their whole queue</a>' % href(path, tab='queue')
    acts = copy_button(keys_text(plan, keys), 'Copy keys', 'Keys copied') + ' ' + more
    return '<section id="rv-now"><p class="rvw-say">%s</p>%s</section>' % (esc(said), card('Their reviews in order', tbl, actions=acts, flush=True))

def held_reviews(plan, rows):
    tasks = (plan.get('schedule') or {}).get('tasks') or {}
    graph = plan['graph']['tasks']
    out, seen = ([], set())
    for r in rows:
        k = r['key']
        if k in seen:
            continue
        seen.add(k)
        w = (tasks.get(k) or {}).get('written')
        if not isinstance(w, (int, float)):
            continue
        best = None
        for p in (graph.get(k) or {}).get('preds') or []:
            m = (tasks.get(p) or {}).get('merged')
            if isinstance(m, (int, float)) and m > w and (best is None or m > best[1]):
                best = (p, m, (tasks.get(p) or {}).get('merged_text') or '')
        if best:
            out.append((r,) + best)
    return out

def lets_in(ctx, rid):

    def make():
        facts = _facts(ctx)
        mine = {r['key'] for r in facts.get(rid) or []}
        every = [r for x in sorted(facts, key=natural_key) for r in facts[x]]
        return sum((1 for _r, p, _m, _t in held_reviews(ctx.plan, every) if p in mine))
    return ctx.memo('reviewers.lets_in:' + rid, make)

def _tab_held(ctx, rid, held):
    plan = ctx.plan
    graph = plan['graph']['tasks']
    if not held:
        return empty('No review of theirs waits for a merge', 'Every task they review is written after what it stands on is merged, so each review can start as soon as the code is written.', '<a class="btn" href="%s">See their queue</a>' % href('/reviewers/' + rid, tab='queue'))
    per = (plan.get('axis') or {}).get('minutes_per_day') or 0
    try:
        page = max(1, int(ctx.query.get('page', '1')))
    except ValueError:
        page = 1
    pages = max(1, -(-len(held) // PER_PAGE))
    page = min(page, pages)
    shown = held[(page - 1) * PER_PAGE:page * PER_PAGE]
    cells = []
    for r, p, m, mt in shown:
        w = (plan['schedule']['tasks'].get(r['key']) or {}).get('written')
        lost = (m - w) / per if per else None
        cells.append([link_task(r['key'], (graph.get(r['key']) or {}).get('title')), esc(day_text(plan, w) or ''), link_task(p), esc(mt) or num(None), esc(lost and ('%.1f' % lost).rstrip('0').rstrip('.') or '0'), esc(r['start_text']) or num(None)])
    said = '%s of their reviews are written before the work they stand on is merged, so each waits for that merge first.' % num(len(held))
    tbl = table('Reviews that wait for a merge before them', ['Task', 'Written', 'Waits for the merge of', 'Merged', 'Working days held', 'Review starts'], cells, num=(4,), wrap=(0,), hide_caption=True)
    foot = pager(page, pages, '/reviewers/' + rid, total=len(held), word='reviews', tab='held')
    return '<section id="rv-held"><p class="rvw-say">%s</p>%s</section>' % (esc(said), card('Held for a merge', tbl, actions=copy_button(keys_text(plan, [x[0]['key'] for x in shown]), 'Copy keys', 'Keys copied'), foot=foot, flush=True))

def _selected(ctx, rows):
    want = ctx.query.get('review')
    keys = [r['key'] for r in rows]
    return want if want in keys else keys[0]

def _chosen(r):
    if r.get('late'):
        return 'Went first: waited past the limit'
    if isinstance(r.get('freed'), int):
        return 'Chosen to free %s' % num(r['freed'])
    return ''

def _review_path(ctx, rid, rows, path):
    plan = ctx.plan
    pages = (len(rows) + PER_PAGE - 1) // PER_PAGE
    try:
        page = max(1, min(pages, int(ctx.query.get('page', '1'))))
    except ValueError:
        page = 1
    shown = rows[(page - 1) * PER_PAGE:page * PER_PAGE]
    graph = plan['graph']['tasks']
    chosen = any((r.get('freed') is not None or r.get('late') is not None for r in rows))
    head = ['Place', 'Starts', 'Task', 'Whose code', 'How long', 'Wait on it', 'Frees']
    if chosen:
        head.append('Why now')
    cells = []
    for i, r in enumerate(shown, (page - 1) * PER_PAGE + 1):
        row = [num(i), esc(r['start_text']) or num(None), link_task(r['key'], (graph.get(r['key']) or {}).get('title')), link_person(ctx.people, r['author']) if r['author'] else 'nobody named', esc(how_long(r['minutes']) or '') or num(None), num(len(r['holds'])), '<a href="%s#rv-map">%s</a>' % (href(path, tab='queue', review=r['key']), num(len(r['frees'])))]
        if chosen:
            row.append(esc(_chosen(r)) or num(None))
        cells.append(row)
    tbl = table("Their review path, in the plan's order", head, cells, num=(0, 4, 5, 6), wrap=(2,), hide_caption=True)
    keys = [r['key'] for r in shown]
    acts = copy_button(keys_text(plan, keys), 'Copy keys', 'Keys copied') + copy_button(jira_search(keys), 'Copy tracker search', 'Tracker search copied')
    foot = pager(page, pages, path, total=len(rows), word='reviews', tab='queue', review=ctx.query.get('review'), month=ctx.query.get('month'), day=ctx.query.get('day'))
    note = '<p class="rvw-note">Frees: the tasks that can start the moment the review merges. Press a number to see them on the review map.</p>'
    return '<section id="rv-path">%s</section>' % card('Their review path', note + tbl, actions=acts, foot=foot, flush=True)

def _holds_panel(ctx, r, hidden):
    plan = ctx.plan
    graph = plan['graph']['tasks']
    frees = set(r['frees'])
    items = []
    for s in r['holds']:
        if s in frees:
            st, word = ('ready', 'can start when merged')
        elif ctx.states.get(s) in NOT_STARTED:
            st, word = ('waiting', 'still waits on something else')
        else:
            st, word = (ctx.states.get(s), 'already started')
        items.append('<li><svg class="rvm-s" viewBox="0 0 16 16" aria-hidden="true">%s</svg>%s<span class="rvm-w">%s</span></li>' % (square(st, 1, 1, 14), link_task(s, (graph.get(s) or {}).get('title'), 48), esc(word)))
    n, f = (len(r['holds']), len(r['frees']))
    if n:
        said = '%s holds %s %s; %s can start the moment it is merged.' % (r['key'], num(n), 'task' if n == 1 else 'tasks', num(f))
    else:
        said = '%s holds no open task: nothing waits on it.' % r['key']
    when = 'Review starts %s, %s, for %s.' % (r['start_text'], how_long(r['minutes']) or '', r['author'] or 'nobody named')
    return '<div class="rvm-p" data-review="%s"%s><p class="rvm-said"><strong>%s</strong> %s <a href="%s">Open %s</a></p>%s</div>' % (esc(r['key']), ' hidden' if hidden else '', esc(said), esc(when), href_task(r['key']), esc(r['key']), '<ul class="rvm-h">%s</ul>' % ''.join(items) if items else '')

def _review_map(ctx, rid, rows, selected):
    path = '/reviewers/' + rid
    first = rows[:MAP_LIMIT]
    buttons = []
    for i, r in enumerate(first, 1):
        cur = r['key'] == selected
        label = '%d. %s, starts %s, holds %s' % (i, r['key'], r['start_text'], len(r['holds']))
        buttons.append('<li><a class="rvm-b%s" href="%s#rv-map" data-review="%s" aria-label="%s"%s><svg viewBox="0 0 16 16" aria-hidden="true">%s</svg></a></li>' % (' rvm-free' if r['frees'] else '', href(path, tab='queue', review=r['key']), esc(r['key']), esc(label), ' aria-current="true"' if cur else '', square('review', 1, 1, 14)))
    more = '<li class="rvm-more">and %s more on the path</li>' % num(len(rows) - MAP_LIMIT) if len(rows) > MAP_LIMIT else ''
    shown = [r for r in first]
    if selected not in {r['key'] for r in first}:
        shown += [r for r in rows if r['key'] == selected][:1]
    panels = ''.join((_holds_panel(ctx, r, r['key'] != selected) for r in shown))
    intro = '<p class="rvw-note">Their coming reviews in the plan\'s order. Press one to see the tasks it holds: solid can start the moment it merges, hollow still waits on something else. An underlined review frees at least one task.</p>'
    return '<section id="rv-map">%s</section>' % card('Their review map', intro + '<ol class="rvm-row">%s%s</ol>' % (''.join(buttons), more) + '<div class="rvm-ps" aria-live="polite">%s</div>' % panels)

def _calendar(ctx, rid, rows, path, selected):
    plan = ctx.plan
    graph = plan['graph']['tasks']
    by_day = {}
    for r in rows:
        iso = date_of(plan, r['start'])
        if iso:
            by_day.setdefault(iso, []).append(r)
    months = sorted({d[:7] for d in by_day})
    want = ctx.query.get('month', '')
    month = want if len(want) == 7 and want[4:5] == '-' and want[:4].isdigit() and want[5:].isdigit() and (1 <= int(want[5:]) <= 12) else months[0]
    day = ctx.query.get('day')
    if not (day and day[:7] == month):
        day = next((d for d in sorted(by_day) if d[:7] == month), None)
    days = {}
    for iso, rs in by_day.items():
        if iso[:7] != month:
            continue
        days[iso] = {'kind': 'work', 'note': '', 'items': ['%s <span class="rvw-t">%s</span>' % (link_task(x['key']), esc(_time_of(x['start_text']))) for x in rs]}
    grid = month_calendar(month, days, path, day, plan=plan, label='Their reviews by day', tab='calendar', review=selected if ctx.query.get('review') else None)
    if day and day in by_day:
        rs = by_day[day]
        cells = [[esc(_time_of(x['start_text'])), link_task(x['key'], (graph.get(x['key']) or {}).get('title')), link_person(ctx.people, x['author']) if x['author'] else 'nobody named', esc(how_long(x['minutes']) or ''), num(len(x['frees']))] for x in rs]
        listing = '<h3>%s: %s %s</h3>' % (esc(day_text(plan, rs[0]['start']) or day), num(len(rs)), 'review' if len(rs) == 1 else 'reviews') + table('Their reviews that day', ['Starts', 'Task', 'Whose code', 'How long', 'Frees'], cells, num=(4,), wrap=(1,), hide_caption=True)
    elif day:
        listing = '<p class="rvw-note">No review starts that day.</p>'
    else:
        listing = '<p class="rvw-note">No review starts this month. The plan gives them reviews in %s.</p>' % esc(', '.join((_month_word(m) for m in months[:6])))
    return '<section id="rv-cal">%s</section>' % card('Their calendar', grid + listing)

def _month_word(m):
    return '%s %s' % (_MONTHS[int(m[5:]) - 1], m[:4])

def _weeks(ctx, rows):
    plan = ctx.plan
    week, label = _week_of(plan)
    count = {}
    for r in rows:
        w = week.get(date_of(plan, r['start']))
        if w is not None:
            count[w] = count.get(w, 0) + 1
    if not count:
        return card('Their weeks', empty('No week to show', "The plan's calendar does not reach their reviews."))
    ws = list(range(min(count), max(count) + 1))
    top = max(count.values())
    cells = [[esc(label[w]), num(count.get(w, 0)), '<div class="rvw-bar">%s</div>' % meter(count.get(w, 0), top, '%s of the busiest week' % num(count.get(w, 0)))] for w in ws[:WEEKS_SHOWN]]
    more = '<p class="rvw-note">The first %s weeks of %s.</p>' % (num(WEEKS_SHOWN), num(len(ws))) if len(ws) > WEEKS_SHOWN else ''
    return '<section id="rv-weeks">%s</section>' % card('Their weeks', table('Reviews a week', ['Week of', 'Reviews', 'Load'], cells, num=(1,), hide_caption=True) + more, flush=not more)
ROUTES = [('/reviewers', reviewers_page), ('/reviewers/<id>', reviewer_page)]
CSS = '\n.rvw-lead{margin:var(--sp-sm) 0 var(--sp-lg);max-width:72ch}\n.rvw-say{margin:var(--sp-md) 0;font:var(--w-mid) var(--type-panel)/var(--lh-title) var(--serif);color:var(--ink);\n  max-width:72ch}\n.rvw-note{margin:0 0 var(--sp-sm);color:var(--ink2);max-width:72ch}\n.card .rvw-note{padding:var(--sp-sm) var(--sp-md) 0}\n.rvw-bar{min-width:9rem}\n.rvw-t{color:var(--ink2);font-size:var(--type-floor)}\n.rvm-row{list-style:none;margin:0 0 var(--sp-md);padding:0;display:flex;flex-wrap:wrap;gap:var(--sp-xs)}\n.rvm-row li{display:flex}\n.rvm-b{display:block;width:28px;height:28px;padding:3px;border:var(--bw-hair) solid transparent;\n  border-radius:var(--r-ctl)}\n.rvm-b svg{display:block;width:100%;height:100%}\n.rvm-free{border-bottom:var(--bw-strong) solid var(--good)}\n.rvm-b:hover{border-color:var(--rule2)}\n.rvm-b[aria-current="true"]{border:var(--bw-strong) solid var(--ink);background:var(--sunk)}\n.rvm-more{align-self:center;color:var(--ink2);font-size:var(--type-floor);padding-left:var(--sp-xs)}\n.rvm-p{border-top:var(--bw-hair) solid var(--rule);padding-top:var(--sp-sm)}\n.rvm-said{margin:0 0 var(--sp-sm);max-width:72ch}\n.rvm-h{list-style:none;margin:0;padding:0;display:grid;\n  grid-template-columns:repeat(auto-fill,minmax(16rem,1fr));gap:var(--sp-xs) var(--sp-md)}\n.rvm-h li{display:flex;align-items:baseline;gap:var(--sp-xs);flex-wrap:wrap;min-width:0}\n.rvm-s{width:14px;height:14px;flex:none;align-self:center}\n.rvm-h .tk-t{overflow-wrap:anywhere}\n.rvm-w{color:var(--ink2);font-size:var(--type-floor);width:100%;padding-left:calc(14px + var(--sp-xs))}\n'
JS = '\n(function(){\n  document.addEventListener("click",function(e){\n    var b=e.target&&e.target.closest?e.target.closest(".rvm-b"):null;\n    if(!b||e.ctrlKey||e.metaKey||e.shiftKey){return;}\n    var box=b.closest("#rv-map");if(!box){return;}\n    var key=b.getAttribute("data-review"),ps=box.querySelectorAll(".rvm-p"),hit=null;\n    for(var i=0;i<ps.length;i++){if(ps[i].getAttribute("data-review")===key){hit=ps[i];}}\n    if(!hit){return;}\n    e.preventDefault();\n    for(i=0;i<ps.length;i++){ps[i].hidden=ps[i]!==hit;}\n    var bs=box.querySelectorAll(".rvm-b");\n    for(i=0;i<bs.length;i++){if(bs[i]===b){bs[i].setAttribute("aria-current","true");}\n      else{bs[i].removeAttribute("aria-current");}}\n    try{history.replaceState(null,"",b.getAttribute("href"));}catch(err){}\n  });\n})();\n'
