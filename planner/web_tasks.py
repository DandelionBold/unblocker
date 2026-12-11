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
from . import brief
from .report import esc
from .shapes import natural_key
from .web_core import Page, card, copy_button, crumbs, empty, href, href_task, jira_search, key_run, keys_text, link_person, link_task, num, pager, review_by_another, square, state_pill, state_word, table
CSS = '\n.tf{display:flex;flex-wrap:wrap;gap:var(--sp-sm) var(--sp-md);align-items:flex-end;margin:0}\n.tf label{display:flex;flex-direction:column;gap:var(--sp-xs);font:var(--w-mid) var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink2)}\n.tf input,.tf select{font:var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-s) var(--sp-sm)}\n.tf .tf-q{flex:1 1 14rem}\n.tf .tf-q input{width:100%}\n.tsaid{margin:0;font-size:var(--type-mid);color:var(--ink)}\n.tsaid a{margin-left:var(--sp-sm);font-size:var(--type-floor)}\n.why{margin:0;font-size:var(--type-mid);max-width:var(--measure-lead);color:var(--ink)}\n.ttl{margin:0;font:var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink);max-width:var(--measure-lead)}\n.facts{display:grid;grid-template-columns:max-content 1fr;gap:var(--sp-sm) var(--sp-xl);margin:0}\n.facts dt{color:var(--ink2);font-size:var(--type-floor)}\n.facts dd{margin:0}\n.facts .note{color:var(--ink2);font-size:var(--type-floor);margin-left:var(--sp-sm)}\n.tgrid{display:grid;gap:var(--sp-lg);grid-template-columns:repeat(auto-fit,minmax(min(100%,26rem),1fr));align-items:start}\n.tl td:first-child{min-width:24rem}\n.muted{color:var(--ink2);font-size:var(--type-floor)}\n.tc{display:flex;flex-direction:row;flex-wrap:wrap;justify-content:flex-start;gap:var(--sp-xs) var(--sp-sm);\n  align-items:center;margin:var(--sp-sm) 0}\n.tc details.cp-x{flex:0 1 auto}\n.tc-l{color:var(--ink2);font-size:var(--type-floor)}\n.tl td:first-child .cpw{margin-left:var(--sp-xs)}\n.nbw{overflow-x:auto}\n.nb{display:block;width:min(100%,32rem);height:auto;font:12px var(--mono)}\n.nb text{fill:var(--ink)}\n.nb .nb-more{fill:var(--ink2);font-family:var(--sans)}\n.nb .nb-k{font-weight:700}\n.nb-ln{stroke:var(--rule2);stroke-width:1}\n.nb-a:hover text,.nb-a:focus text{text-decoration:underline}\n.nb-a:focus-visible{outline:var(--bw-strong) solid var(--accent)}\n@media (max-width:759px){.tl td:first-child{min-width:15rem}}\n@media (max-width:759px){.facts{grid-template-columns:1fr;gap:var(--sp-xs)}.facts dd{margin-bottom:var(--sp-sm)}}\n'
JS = ''
PER_PAGE = 50
STATES = ('ready', 'doing', 'review', 'waiting')
SORTS = [('plan', "the plan's order"), ('start', 'plan start'), ('size', 'size, biggest first'), ('waits', 'most waited on first'), ('opens', 'opens the most first'), ('key', 'key')]
SORT_WORDS = dict(SORTS)
SORT_WORDS.update({'-start': 'plan start, latest first', '-size': 'size, smallest first', '-waits': 'fewest waited on first', '-opens': 'opens the fewest first', '-key': 'key, last first'})
SORT_WAY = {'key': 'up', '-key': 'down', 'start': 'up', '-start': 'down', 'size': 'down', '-size': 'up', 'waits': 'down', '-waits': 'up', 'opens': 'down', '-opens': 'up'}
COPY_ALL = 500
BIG = 1 << 40

def _open_list(keys, open_):
    return sorted((k for k in keys or [] if k in open_), key=natural_key)

def _rows(ctx):

    def make():
        plan, states, open_ = (ctx.plan, ctx.states, ctx.open)
        graph = plan['graph']['tasks']
        sched = (plan.get('schedule') or {}).get('tasks') or {}
        out = []
        for k in open_:
            g, s = (graph[k], sched.get(k) or {})
            hours = g.get('estimate_hours')
            out.append({'key': k, 'title': g.get('title') or '', 'low': (k + ' ' + (g.get('title') or '')).lower(), 'state': states[k], 'who': s.get('owner') or None, 'hours': hours, 'start': s.get('start'), 'start_text': s.get('start_text'), 'done_text': s.get('done_text'), 'waits': len(_open_list(g.get('preds'), open_)), 'opens': len(_open_list(g.get('succs'), open_)), 'rank': g.get('rank') if isinstance(g.get('rank'), int) else s.get('rank')})
        out.sort(key=lambda r: (r['rank'] if isinstance(r['rank'], int) else BIG, natural_key(r['key'])))
        for i, r in enumerate(out):
            r['i'] = i
        return out
    return ctx.memo('tasks.rows', make)
SORT_KEYS = {'plan': lambda r: r['i'], 'start': lambda r: (r['start'] if isinstance(r['start'], (int, float)) else BIG, r['i']), 'size': lambda r: (-(r['hours'] or 0), r['hours'] is None, r['i']), 'waits': lambda r: (-r['waits'], r['i']), 'opens': lambda r: (-r['opens'], r['i']), 'key': lambda r: natural_key(r['key']), '-start': lambda r: (not isinstance(r['start'], (int, float)), -(r['start'] if isinstance(r['start'], (int, float)) else 0), r['i']), '-size': lambda r: (r['hours'] is None, r['hours'] or 0, r['i']), '-waits': lambda r: (r['waits'], r['i']), '-opens': lambda r: (r['opens'], r['i'])}

def _sorted(rows, sort):
    if sort == '-key':
        return sorted(rows, key=lambda r: natural_key(r['key']), reverse=True)
    return sorted(rows, key=SORT_KEYS[sort])

def _hours(h):
    if h is None:
        return None
    if isinstance(h, float) and h.is_integer():
        h = int(h)
    return h if isinstance(h, int) else '%g' % h

def _filters(ctx):
    q = ' '.join(str(ctx.query.get('q', '')).split())
    state = ctx.query.get('state')
    state = state if state in STATES else ''
    who = ctx.query.get('who') or ''
    if who != 'none' and who not in ctx.people.order:
        who = ''
    sort = ctx.query.get('sort')
    sort = sort if sort in SORT_KEYS or sort == '-key' else 'plan'
    try:
        page = int(ctx.query.get('page', '1'))
    except ValueError:
        page = 1
    return (q, state, who, sort, page)

def _match(rows, q, state, who):
    words = q.lower().split()
    out = []
    for r in rows:
        if state and r['state'] != state:
            continue
        if who == 'none' and r['who']:
            continue
        if who and who != 'none' and (r['who'] != who):
            continue
        if words and (not all((w in r['low'] for w in words))):
            continue
        out.append(r)
    return out

def _said(n, q, state, who, sort):
    parts = ['%s %s' % (num(n), 'task' if n == 1 else 'tasks')]
    if state:
        parts.append({'ready': 'that can start', 'doing': 'started', 'review': 'in review', 'waiting': 'blocked'}[state])
    if q:
        parts.append('matching “%s”' % esc(q))
    if who == 'none':
        parts.append('held by nobody yet')
    elif who:
        parts.append('held by %s' % esc(who))
    return ' '.join(parts) + ', by %s' % SORT_WORDS[sort]

def _form(ctx, q, state, who, sort):

    def opts(items, cur):
        return ''.join(('<option value="%s"%s>%s</option>' % (esc(v), ' selected' if v == cur else '', esc(w)) for v, w in items))
    st = [('', 'Any state')] + [(s, state_word(s)) for s in STATES]
    people = [('', 'Anyone'), ('none', 'Nobody yet')] + [(p, p) for p in ctx.people.order]
    return '<form class="tf" method="get" action="/tasks" role="search" aria-label="Filter tasks"><label class="tf-q">Words in the key or title<input name="q" type="search" value="%s"></label><label>State<select name="state">%s</select></label><label>Who<select name="who">%s</select></label><label>Order<select name="sort">%s</select></label><button class="btn" type="submit">Show</button></form>' % (esc(q), opts(st, state), opts(people, who), opts([(v, w[0].upper() + w[1:]) for v, w in SORTS + ([(sort, SORT_WORDS[sort])] if sort.startswith('-') else [])], sort))

def _head(sort, keep):

    def h(word, col):
        if sort == col:
            to = '-' + col
        elif sort == '-' + col:
            to = col
        else:
            to = col
        way = SORT_WAY[sort] if sort in (col, '-' + col) else None
        return (word, href('/tasks', sort=to, **keep), way)
    return [h('Task', 'key'), 'State', 'Who', h('Size (h)', 'size'), h('Plan starts', 'start'), 'Plan finishes', h('Waits on', 'waits'), h('Opens', 'opens')]

def _copies(plan, shown, got):
    keys = [r['key'] for r in shown]
    every = [r['key'] for r in got[:COPY_ALL]]
    parts = ['<span class="tc-l">Copy</span>', copy_button(keys_text(plan, keys), 'These %s' % num(len(keys)), 'Copied the %s tasks on this page' % num(len(keys))), copy_button(jira_search(keys), 'As a tracker search', 'Copied a tracker search for the tasks on this page')]
    if len(got) > len(shown):
        parts += [copy_button(keys_text(plan, every), 'All %s that match' % num(len(every)), 'Copied %s matching tasks' % num(len(every))), copy_button(jira_search(every), 'All as a tracker search', 'Copied a tracker search for the matching tasks')]
        if len(got) > COPY_ALL:
            parts.append('<span class="muted">the first %s of %s; narrow the filter for the rest</span>' % (num(COPY_ALL), num(len(got))))
    return '<div class="tc" role="group" aria-label="Copy the tasks">%s</div>' % ''.join(parts)

def tasks_page(ctx):
    rows = _rows(ctx)
    q, state, who, sort, page = _filters(ctx)
    got = _match(rows, q, state, who)
    got = _sorted(got, sort)
    exact = q.upper()
    if q:
        hit = [r for r in got if r['key'].upper() == exact]
        if hit:
            got = hit + [r for r in got if r['key'].upper() != exact]
    pages = max(1, (len(got) + PER_PAGE - 1) // PER_PAGE)
    page = min(max(1, page), pages)
    cut = got[(page - 1) * PER_PAGE:page * PER_PAGE]
    keep = {'q': q, 'state': state, 'who': who, 'sort': '' if sort == 'plan' else sort}
    filtered = bool(q or state or who)
    clear = ' <a href="%s">Clear the filters</a>' % href('/tasks') if filtered else ''
    if sort != 'plan':
        clear += ' <a href="%s">Back to the plan’s order</a>' % href('/tasks', **dict(keep, sort=''))
    head = _form(ctx, q, state, who, sort) + '<p class="tsaid" role="status">%s.%s</p>' % (_said(len(got), q, state, who, sort), clear)
    if not got:
        ways = []
        if state and (q or who):
            ways.append('<a class="btn" href="%s">Same search in any state</a>' % href('/tasks', q=q, who=who))
        ways.append('<a class="btn" href="%s">Clear the filters</a>' % href('/tasks'))
        text = 'No open task has every word in its key or title, with these filters. Fewer words or another state may find it; a finished task is not in this list.'
        body = head + empty('Nothing found', text, ' '.join(ways))
    else:
        trs = [[link_task(r['key'], r['title'], limit=72) + copy_button(r['key'], 'Copy', 'Copied %s' % r['key']), state_pill(r['state']), link_person(ctx.people, r['who']) if r['who'] else '<span class="tk-t">nobody yet</span>', num(_hours(r['hours'])), esc(r['start_text']) if r['start_text'] else '<span class="muted">already written</span>' if r['state'] == 'review' else num(None), esc(r['done_text']) if r['done_text'] else num(None), num(r['waits']), num(r['opens'])] for r in cut]
        filt = {'q': q, 'state': state, 'who': who}
        tbl = table('Open tasks, page %d of %d' % (page, pages), _head(sort, filt), trs, num=(3, 6, 7), wrap=(0,), hide_caption=True)
        body = head + _copies(ctx.plan, cut, got) + '<div class="tl">%s</div>' % tbl + pager(page, pages, '/tasks', total=len(got), word='tasks', **keep)
    return Page('Tasks', body, subtitle='Find any open task: search, filter by state or person, and sort.', active='tasks')

def _why(state, waits, review_held, opens):
    if state == 'ready':
        return 'It can start: nothing open is before it.'
    if state == 'doing':
        return 'It is started: someone is working on it.'
    if state == 'review':
        return 'It is in review, so what waits for it cannot start until it is merged (%s %s).' % (num(opens), 'task' if opens == 1 else 'tasks')
    if waits and len(review_held) == len(waits):
        return 'It is held only by code in review: %s must be merged first.' % ', '.join(review_held)
    return 'It is blocked: %s open %s must finish first.' % (num(len(waits)), 'task' if len(waits) == 1 else 'tasks')

def _small(ctx, keys, caption, empty_text):
    graph = ctx.plan['graph']['tasks']
    sched = (ctx.plan.get('schedule') or {}).get('tasks') or {}
    rows = []
    for k in keys:
        who = (sched.get(k) or {}).get('owner')
        rows.append([link_task(k, graph[k].get('title'), limit=60), state_pill(ctx.states.get(k)), link_person(ctx.people, who) if who else '<span class="tk-t">nobody yet</span>'])
    return table(caption, ['Task', 'State', 'Who'], rows, wrap=(0,), hide_caption=True, empty_html='<p class="why">%s</p>' % esc(empty_text))
SIDE = 12

def _around(ctx, key, waits, opens):
    graph = ctx.plan['graph']['tasks']
    left, right = (waits[:SIDE], opens[:SIDE])
    rows = max(len(left) + (len(waits) > SIDE), len(right) + (len(opens) > SIDE), 1)
    step, sq, big, w = (26, 14, 30, 360)
    hgt = max(rows * step + 8, big + 30)
    mid = (hgt - 14) / 2.0
    lx, cx, rx = (92, w / 2.0 - big / 2.0, w - 92 - sq)
    out = []

    def label(k):
        return '%s, %s: %s' % (k, state_word(ctx.states.get(k)).lower(), ' '.join(str(graph[k].get('title') or '').split())[:120])

    def col(keys, total, x, side):
        y0 = mid - (len(keys) + (total > len(keys))) * step / 2.0 + (step - sq) / 2.0
        for j, k in enumerate(keys):
            y = y0 + j * step
            ex, tx = (x + sq, x - 6) if side == 'l' else (x, x + sq + 6)
            out.append('<line class="nb-ln" x1="%g" y1="%g" x2="%g" y2="%g"/>' % (ex, y + sq / 2.0, cx if side == 'l' else cx + big, mid))
            out.append('<a href="%s" class="nb-a">%s<text x="%g" y="%g" text-anchor="%s">%s</text></a>' % (href_task(k), square(ctx.states.get(k), x, y, sq, 'data-key="%s"' % esc(k), label(k)), tx, y + sq - 3, 'end' if side == 'l' else 'start', esc(k)))
        if total > len(keys):
            y = y0 + len(keys) * step
            out.append('<text class="nb-more" x="%g" y="%g" text-anchor="%s">and %s more</text>' % (x + sq if side == 'l' else x, y + sq - 3, 'end' if side == 'l' else 'start', num(total - len(keys))))
    col(left, len(waits), lx, 'l')
    col(right, len(opens), rx, 'r')
    out.append('<g class="nb-me">%s</g>' % square(ctx.states[key], cx, mid - big / 2.0, big, label=label(key)))
    out.append('<text class="nb-k" x="%g" y="%g" text-anchor="middle">%s</text>' % (w / 2.0, mid + big / 2.0 + 13, esc(key)))
    if not waits:
        out.append('<text class="nb-more" x="%g" y="%g" text-anchor="end">nothing before it</text>' % (cx - 8, mid + 4))
    if not opens:
        out.append('<text class="nb-more" x="%g" y="%g">nothing after it</text>' % (cx + big + 8, mid + 4))
    said = '%s, with the %s open %s before it on the left and the %s after it on the right' % (key, num(len(waits)), 'task' if len(waits) == 1 else 'tasks', num(len(opens)))
    return '<svg class="nb" viewBox="0 0 %d %g" width="%d" height="%g" role="group" aria-label="%s">%s</svg>' % (w, hgt, w, hgt, esc(said), ''.join(out))

def _given(ctx, key):
    for t in ctx.plan.get('tasks_in') or []:
        if t.get('key') == key:
            return t
    return None

def task_page(ctx):
    key = ctx.params['key']
    plan = ctx.plan
    back = crumbs([('Tasks', href('/tasks')), (key, None)])
    if key not in ctx.open:
        t = _given(ctx, key)
        if t is None:
            return None
        st = str(t.get('state') or 'closed').replace('_', ' ')
        body = card('Not open', '<p class="ttl">%s</p><p class="why">This task is not open (it reads “%s”), so the plan does not place it and nothing waits for it.</p>' % (esc(t.get('title') or ''), esc(st))) + '<p><a class="btn" href="%s">Back to the tasks</a></p>' % href('/tasks')
        return Page(key, body, subtitle='Finished or cancelled.', active='tasks', crumbs=back)
    g = plan['graph']['tasks'][key]
    s = ((plan.get('schedule') or {}).get('tasks') or {}).get(key) or {}
    state = ctx.states[key]
    waits = _open_list(g.get('preds'), ctx.open)
    opens = _open_list(g.get('succs'), ctx.open)
    review_held = [k for k in waits if ctx.states.get(k) == 'review']
    why = _why(state, waits, review_held, len(opens))
    owner, named = (s.get('owner'), g.get('assignee'))
    if named:
        whotext = link_person(ctx.people, named) + '<span class="note">named in the tracker</span>'
    elif owner:
        whotext = link_person(ctx.people, owner) + '<span class="note">given by the plan</span>'
    else:
        whotext = '<span class="tk-t">Nobody yet</span>'
    hours = _hours(g.get('estimate_hours'))
    size = '%s hours' % num(hours) if hours is not None else 'No size: an estimate in the tracker would give one'
    if hours is not None and g.get('estimate_filled'):
        size += '<span class="note">the plan’s guess: the tracker gives no estimate</span>'
    facts = [('Who', whotext), ('Size', esc(size) if hours is None else size), ('Plan starts', esc(s.get('start_text') or ('Already written' if ctx.states.get(key) == 'review' else 'Not placed by the plan'))), ('Plan finishes', esc(s.get('done_text') or 'Not placed by the plan'))]
    chain = set(((plan.get('cpm') or {}).get('critical_paths') or [[]])[0] or [])
    facts.append(('Longest chain', "On the plan's longest chain: a day lost here moves the end." if key in chain else "Not on the plan's longest chain."))
    dl = ''.join(('<dt>%s</dt><dd>%s</dd>' % (esc(a), b) for a, b in facts))
    paths = ctx.memo('tasks.paths', lambda: brief.team_paths(plan, ctx.people))
    on = [(i, pid, p) for i, (pid, p) in enumerate(paths) if key in p]
    path_keys = on[0][2] if on else []
    if on:
        i, pid, p = on[0]
        path_html = '<p class="why">Step %s of %s on a path of %s.</p>%s<p><a href="%s">All paths of %s</a></p>' % (num(p.index(key) + 1), num(len(p)), esc(pid), key_run(p, ctx.states, limit=16), href('/paths', who=pid), esc(pid))
    else:
        path_html = '<p class="why">Not on anyone’s path: no task of the same person waits for it or before it.</p>'
    acts = '<a class="btn" href="%s">Show on the map</a><a class="btn" href="%s">Back to the list</a>' % (href('/map', task=key), href('/tasks'))

    def lst(keys, word):
        if not keys:
            return ''
        return copy_button(keys_text(plan, keys), '%s (%s)' % (word, num(len(keys))), 'Copied %s' % word.lower()) + copy_button(jira_search(keys), '%s as a tracker search' % word, 'Copied %s as a tracker search' % word.lower())
    copies = '<div class="tc" role="group" aria-label="Copy"><span class="tc-l">Copy</span>%s%s%s%s%s</div>' % (copy_button(key, 'Key', 'Copied %s' % key), copy_button(keys_text(plan, [key]), 'Key and title', 'Copied the key and title'), lst(waits, 'What it waits for'), lst(opens, 'What it opens'), copy_button(keys_text(plan, path_keys), 'Its path (%s)' % num(len(path_keys)), 'Copied its path') if path_keys else '')
    picture = card('Its place', '<p class="muted">The task in the middle, the open tasks directly before it on the left and directly after it on the right. Press one to go to it.</p><div class="nbw">%s</div>' % _around(ctx, key, waits, opens))
    other = review_by_another(plan, key)
    if other:
        why += ' ' + other
    body = '<p class="ttl">%s</p><p>%s</p><p class="why">%s</p>' % (esc(g.get('title') or ''), state_pill(state), esc(why)) + copies + picture + card('Facts', '<dl class="facts">%s</dl>' % dl) + '<div class="tgrid">%s%s</div>' % (card('Waits for (%s)' % len(waits), _small(ctx, waits, 'Open tasks before it', 'Nothing open is before it.'), flush=bool(waits)), card('Opens when it is done (%s)' % len(opens), _small(ctx, opens, 'Open tasks after it', 'Nothing open waits for it.'), flush=bool(opens))) + card('Path', path_html)
    return Page(key, body, actions=acts, active='tasks', crumbs=back)
ROUTES = [('/tasks', tasks_page), ('/tasks/<key>', task_page)]
