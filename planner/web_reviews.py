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
import heapq
from fractions import Fraction
from . import plan as plan_mod
from . import web_core
from .report import esc
from .shapes import natural_key
from .text_core import plural
from .web_core import MONTH_NAMES, Page, card, clip, copy_button, dumps, empty, href, jira_search, keys_text, link_person, link_task, num, pager, stat, stats, table
from .web_flow import dates as flow_dates
from .web_flow import both_ways, dtext, facts_of, idle_of, weeks_of
from .web_reviewers import day_text, link_reviewer, review_facts, reviewers_of
CSS = '\n.rv-lead{margin:0 0 var(--sp-l);max-width:72ch}\n.rv-best{font-weight:600}\n.bn-say{margin:0;max-width:var(--measure-lead);font:var(--w-mid) var(--type-panel)/var(--lh-title) var(--serif);color:var(--ink)}\n.bn-box{overflow-x:auto;border:var(--bw-hair) solid var(--rule);border-radius:var(--r-box);background:var(--card);padding:var(--sp-sm) 0}\n.bn-svg{display:block;min-width:44rem;height:auto}\n.bn-svg text{font-family:var(--sans);font-size:12px;fill:var(--ink2)}\n.bn-key{display:flex;flex-wrap:wrap;gap:var(--sp-xs) var(--sp-lg);margin:var(--sp-sm) 0 0;font-size:var(--type-floor);color:var(--ink2)}\n.bn-key > span{display:inline-flex;align-items:center;gap:var(--sp-xs)}\n.bn-key svg,.bn-key .bn-bk{flex:none}\n.bn-kt{display:inline}\n.bn-key b{color:var(--ink)}\n.bn-key .bn-mgk{stroke-width:4}\n.bn-bk{display:inline-block;width:1.2rem;height:.7rem;background:var(--warn);opacity:.3;border-radius:2px}\n.bn-tgs{margin:var(--sp-xs) 0 var(--sp-sm);font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--accent)}\n.bn-wk rect{fill:transparent;cursor:pointer}\n.bn-wk:hover rect,.bn-wk:focus rect{fill:var(--accent);fill-opacity:.1}\n.bn-wk.on rect{fill:var(--accent);fill-opacity:.16}\n.bn-tick,.bn-axis{stroke:var(--rule2);stroke-width:1}\n.bn-topl{stroke:var(--ink2);stroke-width:1;stroke-dasharray:4 3}\n.bn-svg .bn-tt{fill:var(--ink);font-weight:600}\n.bn-band{fill:var(--warn);fill-opacity:.16;stroke:none}\n.bn-w{fill:none;stroke:var(--ink);stroke-width:1.75;stroke-linejoin:round}\n.bn-mg{fill:none;stroke:var(--good);stroke-width:5;stroke-linejoin:round}\n.bn-past{margin:var(--sp-md) 0}\n.bn-past svg{display:block;max-width:100%;height:auto}\n.bn-pc{fill:var(--warn)}.bn-pr{fill:var(--ink)}.bn-pm{fill:var(--good)}\n.bn-pt{font:var(--w-body) 11px/1 var(--sans);fill:var(--ink2)}\n.bn-pv{font:var(--w-mid) 10px/1 var(--mono);fill:var(--ink2)}\n.bn-pk{display:flex;flex-wrap:wrap;gap:var(--sp-hair) var(--sp-md);margin:0 0 var(--sp-sm);color:var(--ink2)}\n.bn-pk i{display:inline-block;width:10px;height:10px;margin-right:6px;vertical-align:-1px;border-radius:2px}\n.bn-pk .c{background:var(--warn)}.bn-pk .w{background:var(--ink)}.bn-pk .m{background:var(--good)}\n.bn-tg{stroke:var(--accent);stroke-width:1.5;stroke-dasharray:6 4}\n.bn-svg .bn-tgl{fill:var(--accent);font-weight:600}\n.bn-svg .bn-r{font-weight:600}\n.bn-svg .bn-rw{fill:var(--ink)}\n.bn-svg .bn-rm{fill:var(--good)}\n.bn-wd{stroke:var(--warn);stroke-width:1.5;stroke-dasharray:2 2}\n.bn-svg .bn-bl{fill:var(--warn);font-weight:700;font-size:13px}\n.bn-svg .bn-wl{fill:var(--ink)}\n.bn-svg .bn-bl,.bn-svg .bn-wl,.bn-svg .bn-bt{paint-order:stroke;stroke:var(--card);stroke-width:4px;stroke-linejoin:round}\n.bn-dot{stroke:var(--card);stroke-width:2}\n.bn-dw{fill:var(--ink)}.bn-dm{fill:var(--good)}\n.bn-svg .bn-dl{fill:var(--ink)}\n.bn-svg .bn-dw{font-weight:700}\n.bn-br{fill:none;stroke:var(--ink2);stroke-width:1}\n.bn-svg .bn-bt{fill:var(--ink)}\n.bn-svg .bn-m{fill:var(--ink2)}\n.bn-pb{fill:var(--sunk)}\n.bn-pw{fill:var(--good)}\n.bn-pi{fill:url(#bn-hatch);stroke:var(--warn);stroke-width:.75}\n.bn-hb{fill:var(--card)}\n.bn-hl{stroke:var(--warn);stroke-width:2.5}\n.bn-week{margin:0;font-size:var(--type-mid);color:var(--ink)}\n.bn-gw,.bn-gm{fill:none;stroke:var(--ink2);stroke-opacity:.45;stroke-linejoin:round}\n.bn-gw{stroke-width:1.5;stroke-dasharray:3 3}.bn-gm{stroke-width:4}\n.bn-gd{fill:var(--card);stroke:var(--ink2);stroke-width:1.5}.bn-levers{margin:var(--sp-sm) 0 var(--sp-md)}\n.bn-lvh{margin:0;font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink)}\n.bn-lvs{margin:var(--sp-xs) 0 var(--sp-sm);font-size:var(--type-floor);color:var(--ink2);max-width:72ch}\n.bn-lvl{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:var(--sp-sm)}\n.bn-lvl li{display:flex;flex-direction:column;gap:var(--sp-xs);flex:1 1 13rem;max-width:20rem}\n.bn-th{font-size:var(--type-floor);color:var(--ink2)}\n.bn-try{white-space:normal;text-align:left}\n.bn-try[aria-busy="true"]{opacity:.7;cursor:progress}\n.bn-tried{margin:0 0 var(--sp-sm);padding:var(--sp-sm) var(--sp-md);border-left:3px solid var(--accent);background:var(--card)}\n.bn-tried p{margin:0}.bn-tried p + p{margin-top:var(--sp-xs)}\n.bn-tt1{color:var(--ink)}.bn-tt2{font:var(--w-mid) var(--type-panel)/var(--lh-title) var(--serif);color:var(--ink)}\n.bn-tt3{color:var(--ink2)}\n.bn-num summary{cursor:pointer;color:var(--accent);font-size:var(--type-floor)}\n.bn-num .tbl{margin-top:var(--sp-sm)}\n'
JS = '\n(function(){\ndocument.addEventListener("click",function(e){\n  var t=e.target&&e.target.closest?e.target.closest(".bn-try"):null;\n  if(!t||e.ctrlKey||e.metaKey||e.shiftKey||t.getAttribute("aria-current")){return;}\n  t.setAttribute("aria-busy","true");t.textContent="Planning it again…";\n});\ndocument.addEventListener("DOMContentLoaded",function(){\n  var el=document.getElementById("bn-data"),line=document.getElementById("bn-week");\n  if(!el||!line){return;}\n  var D=JSON.parse(el.textContent);\n  function fmt(n){return String(n).replace(/\\B(?=(\\d{3})+(?!\\d))/g,",");}\n  function esc(t){return String(t).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;"}[c];});}\n  document.addEventListener("click",function(e){\n    var a=e.target&&e.target.closest?e.target.closest(".bn-wk"):null;\n    if(!a||e.ctrlKey||e.metaKey||e.shiftKey){return;}\n    e.preventDefault();\n    var w=D[+a.getAttribute("data-w")];if(!w){return;}\n    line.innerHTML="<b>Week of "+esc(w[0])+":</b> "+fmt(w[2])+" written, "+fmt(w[3])+" merged, "+fmt(w[4])+\n      " waiting for review at its end. <a href=\\""+esc(w[5])+"\\">See it day by day</a>";\n    var ws=document.querySelectorAll(".bn-wk");\n    for(var i=0;i<ws.length;i++){ws[i].classList.toggle("on",ws[i]===a);}\n    try{var u=new URL(location.href);u.searchParams.set("week",w[1]);u.hash="";history.replaceState(null,"",u.toString());}catch(x){}\n  });\n});\n})();\n'
PER_PAGE = 50
WEEKS = 8
NOT_STARTED = ('ready', 'waiting')

def review_order(plan, states, open_):
    graph = plan['graph']['tasks']
    queue = sorted((k for k in open_ if states.get(k) == 'review'), key=natural_key)
    in_queue = set(queue)
    waiting, waiters = ({}, {r: [] for r in queue})
    ready = held = 0
    for k in sorted(open_, key=natural_key):
        if states.get(k) not in NOT_STARTED:
            continue
        before = {q for q in graph[k].get('preds') or [] if q in open_}
        if not before:
            ready += 1
            continue
        waiting[k] = before
        if before <= in_queue:
            held += 1
        for q in before:
            if q in in_queue:
                waiters[q].append(k)
    down = _downstream(graph, open_, in_queue)

    def key(r):
        alone, share = (0, Fraction(0))
        for k in waiters[r]:
            w = waiting[k]
            if r in w:
                share += Fraction(1, len(w))
                if len(w) == 1:
                    alone += 1
        return (-alone, -share, -len(waiters[r]), -down[r], natural_key(r))
    current = {r: key(r) for r in queue}
    heap = [(current[r], r) for r in queue]
    heapq.heapify(heap)
    done, rows, can_start = (set(), [], ready)
    while heap:
        k_, r = heapq.heappop(heap)
        if r in done or current[r] != k_:
            continue
        done.add(r)
        frees, touched = (0, set())
        for k in waiters[r]:
            w = waiting[k]
            if r not in w:
                continue
            if len(w) == 1:
                frees += 1
            w.discard(r)
            touched.update((q for q in w if q in in_queue and q not in done))
        can_start += frees
        rows.append({'key': r, 'frees': frees, 'can_start': can_start, 'waits': len(waiters[r]), 'downstream': down[r]})
        for q in sorted(touched, key=natural_key):
            current[q] = key(q)
            heapq.heappush(heap, (current[q], q))
    return {'rows': rows, 'ready': ready, 'held': held}

def _downstream(graph, open_, wanted):
    index = {k: i for i, k in enumerate(sorted(open_, key=natural_key))}
    succ = {k: [s for s in graph[k].get('succs') or [] if s in open_] for k in open_}
    bits, out = ({}, {})
    order, seen = ([], set())
    for start in sorted(open_, key=natural_key):
        if start in seen:
            continue
        seen.add(start)
        stack = [(start, iter(succ[start]))]
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                stack.pop()
                order.append(node)
            elif nxt not in seen:
                seen.add(nxt)
                stack.append((nxt, iter(succ[nxt])))
    for k in order:
        b = 0
        for s in succ[k]:
            b |= bits[s] | 1 << index[s]
        bits[k] = b
    for k in wanted:
        out[k] = bin(bits.get(k, 0)).count('1')
    return out

def reviews_page(ctx):
    title, sub = ('Reviews', 'What should be reviewed first.')
    if not ctx.plan.get('ok'):
        return Page(title, empty('No plan yet', 'Read a board from Data to see the review queue.'), subtitle=sub, active='reviews')
    order = ctx.memo('reviews.order', lambda: review_order(ctx.plan, ctx.states, ctx.open))
    rows = order['rows']
    if not rows:
        body = empty('Nothing is waiting for review', 'Every task written so far is merged or still being built. If your tracker has a status for code in review, say which one in Settings and the queue will show here.', '<a href="%s">Open Settings</a>' % href('/settings'))
        return Page(title, body, subtitle=sub, active='reviews')
    n, ready, held = (len(rows), order['ready'], order['held'])
    planned = _planned(ctx)
    if planned:
        info = {row['key']: row for row in rows}
        rows = sorted(rows, key=lambda row: (planned[row['key']]['start'] if row['key'] in planned else float('inf'), natural_key(row['key'])))
        whom = sorted({planned[k]['reviewer'] for k in planned}, key=natural_key)
        last = max((p['end'] for p in planned.values() if isinstance(p['end'], (int, float))), default=None)
        lead = '%s %s in review. This is the order the plan really reviews them in, with who reviews each and when; %s %s share them and the last is done %s. %s not-started %s can start now; %s more wait only for code in review.' % (num(n), 'task is' if n == 1 else 'tasks are', num(len(whom)), 'reviewer' if len(whom) == 1 else 'reviewers', esc(day_text(ctx.plan, last) or "when the plan's calendar ends"), num(ready), 'task' if ready == 1 else 'tasks', num(held))
        title_q = 'The review queue, in the order the plan reviews it'
    else:
        info = None
        lead = '%s %s in review. Only %s not-started %s can start now; %s more wait only for code in review, so reviewing in this order frees them soonest. Turn reviewers on in Settings and the plan gives each review a reviewer and a date.' % (num(n), 'task is' if n == 1 else 'tasks are', num(ready), 'task' if ready == 1 else 'tasks', num(held))
        title_q = 'The review queue, in the order that frees the most work soonest'
    top = stats([stat('In review', n, 'written, not merged'), stat('Can start now', ready, 'nothing open before them'), stat('Held by review alone', held, 'start once the review merges')])
    pages = (n + PER_PAGE - 1) // PER_PAGE
    try:
        page = max(1, min(pages, int(ctx.query.get('page', '1'))))
    except ValueError:
        page = 1
    graph, sched = (ctx.plan['graph']['tasks'], ctx.plan['schedule']['tasks'])
    shown = rows[(page - 1) * PER_PAGE:page * PER_PAGE]
    cells = []
    for i, row in enumerate(shown, (page - 1) * PER_PAGE + 1):
        r = row['key']
        who = (sched.get(r) or {}).get('owner')
        cell = [num(i), link_task(r, (graph.get(r) or {}).get('title'))]
        if info is not None:
            p = planned.get(r)
            cell += [link_reviewer(p['reviewer']) if p else 'not planned', esc(p['start_text']) if p else num(None)]
        cell += [link_person(ctx.people, who) if who else 'nobody named', num(row['frees']), num(row['waits']), num(row['downstream'])]
        cells.append(cell)
    head = ['Place', 'Task'] + (['Reviewer', 'Review starts'] if info is not None else []) + ['Who wrote it', 'Frees now', 'Wait on it', 'Downstream']
    k = len(head)
    queue = table(title_q, head, cells, num=(0, k - 3, k - 2, k - 1), wrap=(1,), hide_caption=True)
    keys = [row['key'] for row in shown]
    acts = copy_button(keys_text(ctx.plan, keys), 'Copy keys', 'Keys copied') + copy_button(jira_search(keys), 'Copy tracker search', 'Tracker search copied')
    foot = pager(page, pages, '/reviews', total=n, word='tasks in review')
    body = ['<p class="rv-lead">%s</p>' % lead, web_core.order_line(ctx.plan), top, card('Review in this order', queue, actions=acts, foot=foot, flush=True), card('In review, by who wrote it', _by_author(ctx, rows), flush=True)]
    return Page(title, ''.join(body), subtitle=sub, active='reviews')

def _planned(ctx):

    def make():
        out = {}
        facts = review_facts(ctx.plan, ctx.states, ctx.open)
        for rid in sorted(facts, key=natural_key):
            for r in facts[rid]:
                if ctx.states.get(r['key']) != 'review' or not isinstance(r['start'], (int, float)):
                    continue
                if r['key'] not in out or r['start'] < out[r['key']]['start']:
                    out[r['key']] = {'reviewer': rid, 'start': r['start'], 'start_text': r['start_text'], 'end': r['end']}
        return out
    if not reviewers_of(ctx.plan):
        return {}
    return ctx.memo('reviews.planned', make)

def _by_author(ctx, rows):
    sched = ctx.plan['schedule']['tasks']
    per = {}
    for row in rows:
        who = (sched.get(row['key']) or {}).get('owner') or ''
        n, frees = per.get(who, (0, 0))
        per[who] = (n + 1, frees + row['frees'])
    order = sorted(per, key=lambda w: (-per[w][0], w == '', natural_key(w)))
    cells = [[link_person(ctx.people, w) if w else 'nobody named', num(per[w][0]), num(per[w][1])] for w in order]
    return table('Tasks in review by who wrote them', ['Who wrote it', 'In review', 'Frees now'], cells, num=(1, 2), hide_caption=True)
VW, VH = (960, 360)
CL, CR, CT, CB = (112, 200, 46, 34)
BAR_H, BAR_GAP = (9, 6)
NEAR_WEEKS = 4

def bottlenecks_page(ctx):
    title, sub = ('Bottlenecks', 'Written against merged, week by week.')
    if not ctx.plan.get('ok'):
        return Page(title, empty('No plan yet', 'Read a board from Data to see what holds it.'), subtitle=sub, active='bottlenecks')
    f = facts_of(ctx)
    if f is None or not (f['write'] or f['review']):
        return Page(title, empty('The plan holds no days', 'Give the board a start date and working hours in Settings to see written against merged.'), subtitle=sub, active='bottlenecks')
    ch = ctx.memo('bottlenecks.chart', lambda: _chart_facts(ctx, f))
    tried = _tried(ctx)
    ghost = None
    say = '<p class="bn-say">%s</p>' % _sentence(ctx, f, ch)
    if tried and tried.get('ctx'):
        tc = tried['ctx']
        tf = facts_of(tc)
        if tf is not None and (tf['write'] or tf['review']):
            ghost = (f, ch)
            f, ch = (tf, tc.memo('bottlenecks.chart', lambda: _chart_facts(tc, tf)))
            say = _tried_say(tried, ghost, f, ch, '')
    elif tried:
        say += _tried_failed(tried)
    ctx_draw = tried['ctx'] if ghost else ctx
    body = [web_core.growth_line(ctx.plan), web_core.pace_days(ctx.plan), web_core.order_line(ctx.plan), say, _levers(ctx), _past(ctx.plan), _key(ch, ghost), '<div class="bn-box" role="region" tabindex="0" aria-label="Written against merged">%s</div>' % ctx.memo('bottlenecks.svg:%s:%s' % (ctx.query.get('week'), tried['name'] if ghost else ''), lambda: _chart(ctx_draw, f, ch, ghost)), _week_line(ctx, ch), _numbers(ch), '<script type="application/json" id="bn-data">%s</script>' % dumps([[w['label'], w['iso'], w['wrote'], w['merged'], w['waiting'], href('/flow', **{'from': w['iso']})] for w in ch['weeks']]).replace('<', '\\u003c')]
    return Page(title, ''.join(body), subtitle=sub, active='bottlenecks')

def _chart_facts(ctx, f):
    plan = ctx.plan
    days = flow_dates(ctx, f)
    pre = len(f['pre'])
    weeks = []
    for a, b in weeks_of(plan, days):
        wa = f['written'][a - 1] if a else 0
        ma = f['merged'][a - 1] if a else 0
        weeks.append({'a': a, 'b': b, 'iso': days[a].isoformat(), 'label': dtext(plan, f, a), 'date': days[a], 'wrote': f['written'][b] - wa, 'merged': f['merged'][b] - ma, 'W': pre + f['written'][b], 'M': f['merged'][b], 'waiting': pre + f['written'][b] - f['merged'][b]})
    total = pre + f['written'][-1]
    has_merge = f['merged'][-1] > 0
    wd = len((plan.get('parameters') or {}).get('working_days') or (plan.get('axis') or {}).get('working_days') or []) or 5
    rate_w = _rate_over(weeks, 'wrote', wd, (f['all_written'] or {}).get('day'))
    rate_m = _rate_over(weeks, 'merged', wd, (f['all_merged'] or {}).get('day'))
    widest = max(weeks, key=lambda w: (w['waiting'], -w['a'])) if weeks else None
    target = (plan.get('parameters') or {}).get('target_per_week')
    target = target if isinstance(target, (int, float)) and (not isinstance(target, bool)) and (target > 0) else None
    writers = _writers(plan)
    rtarget = (plan.get('parameters') or {}).get('review_target_per_week')
    rtarget = rtarget if isinstance(rtarget, (int, float)) and (not isinstance(rtarget, bool)) and (rtarget > 0) else None
    return {'writers': writers, 'team': target * max(1, writers) if target else None, 'review_target': rtarget, 'reviewers': _reviewers(plan), 'weeks': weeks, 'total': total, 'pre': pre, 'has_merge': has_merge, 'rate_w': rate_w, 'rate_m': rate_m, 'widest': widest, 'wd': wd, 'target': target, 'days': days, 'review_pace': _review_pace(plan), 'review_sessions': review_sessions(plan), 'free_writers': _free_writers(plan)}

def _rate_over(weeks, field, wd, last_day):
    whole = [w for w in weeks if w['b'] - w['a'] + 1 >= wd and (last_day is None or w['b'] <= last_day)][:NEAR_WEEKS]
    if not whole:
        whole = weeks[:NEAR_WEEKS]
        if not whole:
            return Fraction(0)
        days = sum((w['b'] - w['a'] + 1 for w in whole))
        return Fraction(sum((w[field] for w in whole)) * wd, max(1, days))
    return Fraction(sum((w[field] for w in whole)), len(whole))

def _writers(plan):
    devs = (plan.get('schedule') or {}).get('developers') or {}
    return sum((1 for d in devs.values() if isinstance(d, dict) and d.get('path')))

def _reviewers(plan):
    return sum((1 for row in (plan.get('team') or {}).get('people') or [] if row.get('role') in ('reviewer', 'joker') and (not row.get('reviews_when_free'))))

def _free_writers(plan):
    return sum((1 for row in (plan.get('team') or {}).get('people') or [] if row.get('reviews_when_free')))

def _review_pace(plan):
    out = []
    for row in (plan.get('team') or {}).get('people') or []:
        role = row.get('role')
        if row.get('reviews_when_free'):
            continue
        used = ((row.get('pace') or {}).get('reviews') or {}).get('used') if isinstance(row.get('pace'), dict) else None
        v = row.get('review_velocity') if role == 'joker' else row.get('velocity') if role == 'reviewer' else None
        if role in ('joker', 'reviewer') and isinstance(used, (int, float)):
            v = used
        if isinstance(v, (int, float)) and (not isinstance(v, bool)) and (v > 0):
            out.append((str(row.get('id')), v))
    return sorted(out, key=lambda r: (-r[1], natural_key(r[0])))

def review_sessions(plan):
    out = {}
    for row in (plan.get('team') or {}).get('people') or []:
        role = row.get('role')
        if row.get('reviews_when_free') or role not in ('joker', 'reviewer'):
            continue
        n = row.get('review_parallel') if role == 'joker' else row.get('parallel')
        if isinstance(n, int) and (not isinstance(n, bool)) and (n > 1):
            out[str(row.get('id'))] = n
    return out

def _pace_part(v, n):
    one = _one(Fraction(v).limit_denominator(1000))
    return one if n <= 1 else '%s × %d' % (one, n)

def _swatch(cls):
    return '<svg width="22" height="10" aria-hidden="true"><line class="%s" x1="1" y1="5" x2="21" y2="5"/></svg>' % cls

def _key(ch, ghost=None):
    items = ['<span>%swritten: <b>%s a week</b> now</span>' % (_swatch('bn-w'), _rate(ch['rate_w']))]
    if ghost:
        f0, ch0 = ghost
        end = f0['all_merged'] if ch0['has_merge'] else f0['all_written']
        items.insert(0, '<span>%s<svg width="12" height="12" aria-hidden="true"><circle class="bn-gd" cx="6" cy="6" r="4"/></svg>today&#8217;s plan, without the change%s</span>' % (_swatch('bn-gm'), ': %s <b>%s</b>' % ('all merged' if ch0['has_merge'] else 'all written', esc(end['text'])) if end else ''))
    if ch['has_merge']:
        items.append('<span>%smerged: <b>%s a week</b> now</span>' % (_swatch('bn-mg bn-mgk'), _rate(ch['rate_m'])))
        wide = ch['widest']
        items.append('<span><i class="bn-bk"></i>waiting for review%s</span>' % (': most %s, week of %s (the dotted line)' % (num(wide['waiting']), esc(_short(wide['date']))) if wide and wide['waiting'] > 0 else ''))
    if ch['target']:
        items.append('<span>%sthe target: <b>%s merged a week</b> (%s each)</span>' % (_swatch('bn-tg'), num(_one(ch['team'])), num(ch['target'])))

    def split(item):
        inner = item[len('<span>'):-len('</span>')]
        cut = max(inner.rfind('</svg>') + 6 if '</svg>' in inner else 0, inner.rfind('</i>') + 4 if '</i>' in inner else 0)
        return '<span>%s<span class="bn-kt">%s</span></span>' % (inner[:cut], inner[cut:])
    out = '<p class="bn-key">%s</p>' % ''.join((split(i) for i in items))
    said = target_sentence(ch)
    if said:
        out += '<p class="bn-tgs">%s</p>' % esc(said)
    return out

def target_sentence(ch):
    t = ch['target']
    sessions = ch.get('review_sessions') or {}
    pace = [(r, v, sessions.get(r, 1)) for r, v in ch['review_pace']]
    total = sum((Fraction(v).limit_denominator(1000) * n for _r, v, n in pace))
    per_day = None
    out = ''
    if t:
        n = ch.get('writers') or 0
        team = Fraction(t).limit_denominator(1000) * max(1, n)
        per_day = team / ch['wd']
        out = 'The target is %s a week each: %s a week for %s, %s reviews a day.' % (num(t), _one(team), plural(n, 'writer') if n else 'the team', _one(per_day))
        if pace:
            parts = ' + '.join((_pace_part(v, n) for _r, v, n in pace))
            out += ' The team reviews %s a day%s.' % (_one(total), ' (%s)' % parts if len(pace) > 1 or pace[0][2] > 1 else '')
            if any((n > 1 for _r, _v, n in pace)):
                out += ' A × N is N sessions at once: forced, above the 1 each pace was measured with.'
            if total < per_day:
                out += ' That is %s a day short.' % _one(per_day - total)
            if ch.get('free_writers'):
                out += ' The writers review too when they have nothing to write; that is not counted here.' if ch['free_writers'] > 1 else ' One writer reviews too when they have nothing to write; that is not counted here.'
        elif not ch['has_merge']:
            out += ' The plan merges nothing yet, so it cannot say how far off the team is.'
        else:
            out += ' The plan merges %s a week now.' % _rate(ch['rate_m'])
    return (out + ' ' + _review_target_sentence(ch, total if pace else None, per_day)).strip()

def _review_target_sentence(ch, passing, needed):
    rt = ch.get('review_target')
    if not rt:
        return ''
    n = ch.get('reviewers') or 0
    team = Fraction(rt).limit_denominator(1000) * max(1, n)
    per_day = team / ch['wd']
    out = "The reviewers' target is %s a week each: %s a week for %s, %s a day." % (num(rt), _one(team), plural(n, 'reviewer') if n else 'the reviewers', _one(per_day))
    if passing is not None:
        out += ' They pass %s a day.' % _one(passing)
    if needed is not None:
        if per_day >= needed:
            out += " Met, it would be enough for the writers' target, which needs %s reviews a day." % _one(needed)
        else:
            out += " Even met, it would not be enough for the writers' target: that needs %s reviews a day, %s more." % (_one(needed), _one(needed - per_day))
    return out

def _one(fr):
    v = round(float(fr), 1)
    return num(int(v)) if v == int(v) else '%.1f' % v

def _rate(fr):
    return num(int(round(fr)))

def _span(d0, d1):
    gap = (d1 - d0).days
    if gap >= 14:
        return '%s weeks' % num(int(round(gap / 7)))
    return '%s day%s' % (num(gap), '' if gap == 1 else 's')

def _sentence(ctx, f, ch):
    aw, am = (f['all_written'], f['all_merged'])
    weeks = ch['weeks']
    if not ch['has_merge']:
        return esc('The plan merges nothing, so it cannot say whether review keeps up: name the reviewers in Settings. All code is written %s.' % (aw['text'] if aw else 'on no day the plan holds'))
    month = weeks[min(len(weeks) - 1, NEAR_WEEKS)]
    trails = aw and am and (am['day'] is not None) and (aw['day'] is not None) and (am['day'] - aw['day'] >= ch['wd'])
    if trails and ch['rate_w'] > ch['rate_m']:
        return esc('Review is the bottleneck: about %s tasks are written a week and %s merged, so the pile waiting for review grows from %s today to %s by %s.' % (_rate(ch['rate_w']), _rate(ch['rate_m']), num(ch['pre']), num(month['waiting']), month['label']))
    first = None
    for pid in sorted(f['write'], key=natural_key):
        for a, _b, label, _k in idle_of(ctx, f, pid):
            if label != 'no task left' and (first is None or a < first[0]):
                first = (a, pid)
    if first:
        return esc('Writers run out of work they can start: the first from %s, waiting for reviews. Review keeps up otherwise.' % dtext(ctx.plan, f, first[0]))
    if trails:
        return esc('Review finishes %s after the last code is written: merging, not writing, sets the end.' % _span(ch['days'][aw['day']], ch['days'][am['day']]))
    return esc('There is no bottleneck: review keeps up with the writing and nobody runs out of work they can start.')

def _line_points(f, ch, X, Y):
    aw, am = (f['all_written'], f['all_merged'])
    wpts = [(X(-1), Y(ch['pre']))]
    mpts = [(X(-1), Y(0))]
    for w in ch['weeks']:
        if aw is None or aw['day'] is None or w['a'] <= aw['day']:
            b = w['b'] if aw is None or aw['day'] is None else min(w['b'], aw['day'])
            wpts.append((X(b), Y(ch['pre'] + f['written'][b])))
        if ch['has_merge'] and (am is None or am['day'] is None or w['a'] <= am['day']):
            b = w['b'] if am is None or am['day'] is None else min(w['b'], am['day'])
            mpts.append((X(b), Y(f['merged'][b])))
    return (wpts, mpts)

def _polyline_y(points):
    if len(points) < 2:
        return None

    def at(x):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            if x0 <= x <= x1:
                return y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        return None
    return at

def _chart(ctx, f, ch, ghost=None):
    weeks, days = (ch['weeks'], ch['days'])
    last = f['last']
    span = ch
    if ghost and ghost[0]['last'] > last:
        last, span = (ghost[0]['last'], ghost[1])
    keep = {'try': ctx.query.get('try')} if ghost else {}
    people = [p for p in ctx.people.devs if p in f['busy'] or p in f['write']]
    both = both_ways(ctx.plan)
    people += sorted((r for r in f['review'] if f['review'][r] and r not in people), key=natural_key)
    bars_h = len(people) * (BAR_H + BAR_GAP) + (BAR_GAP if people else 0)
    H = VH + bars_h
    pw, ph = (VW - CL - CR, VH - CT - CB)
    top = max(1, ch['total'])

    def X(i):
        return CL + (i + 1) * pw / (last + 1)

    def Y(v):
        return CT + ph - v * ph / top

    def pt(x, y):
        return '%.1f,%.1f' % (x, y)
    o = ['<svg class="bn-svg" viewBox="0 0 %d %d" width="100%%" role="img" aria-labelledby="bn-t"><title id="bn-t">Tasks written and tasks merged, added up week by week</title>' % (VW, H), '<defs><pattern id="bn-hatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect class="bn-hb" width="5" height="5"/><line class="bn-hl" x1="0" y1="0" x2="0" y2="5"/></pattern></defs>']
    seen = None
    for n, w in enumerate(weeks):
        x0, x1 = (X(w['a'] - 1), X(w['b']))
        o.append('<a class="bn-wk%s" href="%s#bn-week" data-w="%d"><title>Week of %s</title><rect x="%.1f" y="%d" width="%.1f" height="%d"/></a>' % (' on' if ctx.query.get('week') == w['iso'] else '', href('/bottlenecks', week=w['iso'], **keep), n, esc(w['label']), x0, CT, max(1.0, x1 - x0), ph))
    for w in span['weeks']:
        for i in range(w['a'], w['b'] + 1):
            ym = (span['days'][i].year, span['days'][i].month)
            if ym != seen:
                seen = ym
                xm = X(i - 1)
                o.append('<line class="bn-tick" x1="%.1f" y1="%d" x2="%.1f" y2="%d"/><text class="bn-m" x="%.1f" y="%d">%s</text>' % (xm, CT + ph, xm, CT + ph + 6, xm + 3, CT + ph + 20, esc(MONTH_NAMES[ym[1] - 1][:3] + (' %d' % ym[0] if ym[1] == 1 or xm == X(-1) else ''))))
    o.append('<line class="bn-axis" x1="%d" y1="%.1f" x2="%d" y2="%.1f"/>' % (CL, Y(0), CL + pw, Y(0)))
    o.append('<line class="bn-topl" x1="%d" y1="%.1f" x2="%d" y2="%.1f"/><text class="bn-tt" x="%d" y="%.1f" text-anchor="end">%s</text><text class="bn-tt" x="%d" y="%.1f" text-anchor="end">all tasks</text>' % (CL, Y(top), CL + pw, Y(top), CL - 8, Y(top) + 4, num(ch['total']), CL - 8, Y(top) + 17))
    o.append('<text class="bn-tt" x="%d" y="%.1f" text-anchor="end">0</text>' % (CL - 8, Y(0) + 4))
    aw, am = (f['all_written'], f['all_merged'])
    wpts, mpts = _line_points(f, ch, X, Y)
    if ch['has_merge']:
        band = wpts + [(X(f['last']), Y(top))] + list(reversed(mpts))
        o.append('<polygon class="bn-band" points="%s"/>' % ' '.join((pt(*p) for p in band)))
    if ghost:
        gw, gm = _line_points(ghost[0], ghost[1], X, Y)
        if ghost[1]['has_merge']:
            o.append('<polyline class="bn-gm" points="%s"><title>Merged, today&#8217;s plan</title></polyline>' % ' '.join((pt(*p) for p in gm)))
        o.append('<polyline class="bn-gw" points="%s"><title>Written, today&#8217;s plan</title></polyline>' % ' '.join((pt(*p) for p in gw)))
        g_end = ghost[0]['all_merged'] if ghost[1]['has_merge'] else ghost[0]['all_written']
        if g_end and g_end.get('day') is not None:
            gx = X(min(g_end['day'], last))
            o.append('<circle class="bn-gd" cx="%.1f" cy="%.1f" r="4"><title>Today&#8217;s plan: %s %s</title></circle>' % (gx, Y(top), 'all merged' if ghost[1]['has_merge'] else 'all written', esc(g_end['text'])))
    if ch['target']:
        per_day = ch['team'] / ch['wd']
        reach = top / per_day - 1
        xe = X(min(last, reach))
        ye = Y(min(top, per_day * (last + 1)))
        o.append('<line class="bn-tg" x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>' % (X(-1), Y(0), xe, ye))
    if ch['has_merge']:
        o.append('<polyline class="bn-mg" points="%s"/>' % ' '.join((pt(*p) for p in mpts)))
    o.append('<polyline class="bn-w" points="%s"/>' % ' '.join((pt(*p) for p in wpts)))
    wide = ch['widest']
    if ch['has_merge'] and wide and (wide['waiting'] > 0):
        xw = X(wide['b'])
        yw, ym = (Y(wide['W']), Y(wide['M']))
        o.append('<line class="bn-wd" x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>' % (xw, yw, xw, ym))
        lines = [lambda x: Y(ch['team'] / ch['wd'] * (x - CL) * (last + 1) / pw)] if ch['target'] else []
        lines += [g_ for g_ in (_polyline_y(wpts), _polyline_y(mpts)) if g_]
        if ghost:
            lines += [g for g in (_polyline_y(gw), _polyline_y(gm)) if g]
        spot = None
        if ym - yw > 40:
            for anchor in ('end', 'start') if xw > CL + pw * 0.55 else ('start', 'end'):
                dx = -8 if anchor == 'end' else 8
                xs = [xw + dx + s * (130 if anchor == 'start' else -130) / 4 for s in range(5)]

                def clear(c):
                    for line in lines:
                        ys = [line(x) for x in xs]
                        ys = [y for y in ys if y is not None]
                        if ys and (not (all((y < c - 18 for y in ys)) or all((y > c + 8 for y in ys)))):
                            return False
                    return True
                spots = [c for c in range(int(yw) + 18, int(ym) - 8, 4) if clear(c)]
                if spots:
                    spot = (anchor, dx, min(spots, key=lambda c: abs(c - (yw + ym) / 2)))
                    break
        if spot:
            o.append('<text class="bn-bl" x="%.1f" y="%.1f" text-anchor="%s">waiting for review</text>' % (xw + spot[1], spot[2], spot[0]))
    dots = []
    if aw and aw['day'] is not None:
        dots.append(('w', X(min(aw['day'], last)), 'all code written', aw['text']))
    if ch['has_merge'] and am and (am['day'] is not None):
        dots.append(('m', X(min(am['day'], last)), 'all merged', am['text']))
    yt = Y(top)
    if len(dots) == 2 and dots[1][1] - dots[0][1] < 60 and (dots[0][3] == dots[1][3]):
        dots = [('m', dots[1][1], 'all code written and all merged', dots[1][3])]
    for n, (cls, x, word, text) in enumerate(dots):
        right = n == len(dots) - 1
        tx = x + (8 if right else -8)
        o.append('<circle class="bn-dot bn-d%s" cx="%.1f" cy="%.1f" r="5"/>' % (cls, x, yt))
        o.append('<text class="bn-dl" x="%.1f" y="%.1f" text-anchor="%s"><tspan class="bn-dw">%s</tspan><tspan x="%.1f" dy="14">%s</tspan></text>' % (tx, yt - 24, 'start' if right else 'end', esc(word), tx, esc(text)))
    if len(dots) == 2 and dots[1][1] - dots[0][1] > 4:
        x0, x1, yb = (dots[0][1], dots[1][1], yt - 12)
        gap = _span(days[min(aw['day'], last)], days[min(am['day'], last)])
        o.append('<path class="bn-br" d="M%.1f %.1fV%.1fH%.1fV%.1f"/>' % (x0 + 8, yb + 6, yb, x1 - 8, yb + 6))
        word = 'merging goes on %s after the last code' % gap
        if len(word) * 6.6 > x1 - x0 - 20:
            word = '+' + gap
        if len(word) * 6.6 <= x1 - x0 - 20:
            o.append('<text class="bn-bt" x="%.1f" y="%.1f" text-anchor="middle">%s</text>' % ((x0 + x1) / 2, yb - 5, esc(word)))
    y = VH + BAR_GAP
    for pid in people:
        o.append('<text class="bn-pn" x="%d" y="%d" text-anchor="end">%s</text>' % (CL - 8, y + BAR_H - 1, esc(clip(pid, 16))))
        o.append('<rect class="bn-pb" x="%d" y="%d" width="%d" height="%d"/>' % (CL, y, pw, BAR_H))
        for a, b in _runs(sorted(f['busy'].get(pid, ()))):
            o.append('<rect class="bn-pw" x="%.1f" y="%d" width="%.1f" height="%d"/>' % (X(a - 1), y, X(b) - X(a - 1), BAR_H))
        for a, b, label, _k in idle_of(ctx, f, pid) if (pid in f['write'] or pid in ctx.people.devs) and pid not in both else []:
            if label == 'no task left':
                continue
            o.append('<rect class="bn-pi" x="%.1f" y="%d" width="%.1f" height="%d"><title>%s: %s</title></rect>' % (X(a - 1), y, X(b) - X(a - 1), BAR_H, esc(pid), esc(label)))
        y += BAR_H + BAR_GAP
    o.append('</svg>')
    return ''.join(o)

def _runs(days):
    out = []
    for d in days:
        if out and d == out[-1][1] + 1:
            out[-1][1] = d
        else:
            out.append([d, d])
    return out

def _short(d):
    return '%d %s' % (d.day, MONTH_NAMES[d.month - 1][:3])

def past_weeks(plan):
    weeks = [w for w in (plan.get('arrivals') or {}).get('weeks') or [] if isinstance(w, dict) and w.get('week')]
    if not weeks:
        return []
    done = {'writes': {}, 'reviews': {}}
    for row in (plan.get('team') or {}).get('people') or []:
        pace = row.get('pace') if isinstance(row.get('pace'), dict) else {}
        for kind, got in done.items():
            for item in (pace.get(kind) or {}).get('weeks') or []:
                if isinstance(item, (list, tuple)) and len(item) == 2 and isinstance(item[1], (int, float)) and (not isinstance(item[1], bool)):
                    got[item[0]] = got.get(item[0], 0) + item[1]
    out = []
    for w in sorted(weeks, key=lambda w: w['week']):
        c = w.get('created')
        out.append({'week': w['week'], 'created': c if isinstance(c, int) else None, 'written': done['writes'].get(w['week']), 'merged': done['reviews'].get(w['week'])})
    return out

def _past(plan):
    rows = past_weeks(plan)
    if not rows:
        return ''
    vals = [r[k] for r in rows for k in ('created', 'written', 'merged') if r[k] is not None]
    top = max(vals + [1])
    W, H, L, T, B = (480, 140, 8, 16, 22)
    gw = (W - 2 * L) / len(rows)
    bw = max(3.0, min(18.0, gw / 4.2))
    o = ['<svg viewBox="0 0 %d %d" width="%d" role="img" aria-labelledby="bn-pt"><title id="bn-pt">Tasks created, written and merged in each week measured</title>' % (W, H, W)]
    for i, r in enumerate(rows):
        x0 = L + i * gw + (gw - 3 * bw - 4) / 2
        for j, (k, cls) in enumerate((('created', 'bn-pc'), ('written', 'bn-pr'), ('merged', 'bn-pm'))):
            v = r[k]
            if v is None:
                continue
            h = (H - T - B) * v / top
            x = x0 + j * (bw + 2)
            o.append('<rect class="%s" x="%.1f" y="%.1f" width="%.1f" height="%.1f"><title>%s: %s %s</title></rect>' % (cls, x, H - B - h, bw, max(h, 0.5), esc(_iso_short(r['week'])), num(v), k))
            if gw >= 48:
                o.append('<text class="bn-pv" x="%.1f" y="%.1f" text-anchor="middle">%s</text>' % (x + bw / 2, H - B - h - 3, num(v)))
        o.append('<text class="bn-pt" x="%.1f" y="%d" text-anchor="middle">%s</text>' % (L + i * gw + gw / 2, H - 6, esc(_iso_short(r['week']))))
    o.append('</svg>')
    created = [r['created'] for r in rows if r['created'] is not None]
    cells = [[esc(_iso_short(r['week'])), num(r['created']), num(r['written']), num(r['merged'])] for r in rows]
    return '<section class="bn-past" aria-labelledby="bn-ph"><h2 class="bn-lvh" id="bn-ph">The weeks measured</h2><p class="bn-lvs">What the tracker counted a week: %s created in %s, beside what was written and merged. The plan below assumes no new task arrives.</p><p class="bn-pk"><span><i class="c"></i>created</span><span><i class="w"></i>written</span><span><i class="m"></i>merged</span></p>%s<details class="bn-num"><summary>The numbers</summary>%s</details></section>' % (num(sum(created)), plural(len(rows), 'week'), ''.join(o), table('The weeks measured', ['Week of', 'Created', 'Written', 'Merged'], cells, num=(1, 2, 3), hide_caption=True))

def _iso_short(iso):
    y, m, d = str(iso).split('-')[:3]
    return '%d %s' % (int(d), MONTH_NAMES[int(m) - 1][:3])

def _week_line(ctx, ch):
    pick = ctx.query.get('week')
    w = next((w for w in ch['weeks'] if w['iso'] == pick), None)
    if w is None:
        inner = 'Press a week on the chart to see what it writes and merges.'
    else:
        inner = '<b>Week of %s:</b> %s written, %s merged, %s waiting for review at its end. <a href="%s">See it day by day</a>' % (esc(w['label']), num(w['wrote']), num(w['merged']), num(w['waiting']), href('/flow', **{'from': w['iso']}))
    return '<p class="bn-week" id="bn-week" aria-live="polite">%s</p>' % inner

class _TriedCtx:

    def __init__(self, ctx, name, plan):
        self.plan, self.people, self.query, self.meta = (plan, ctx.people, ctx.query, ctx.meta)
        self._ctx, self._tag = (ctx, 'try:%s:' % name)

    def memo(self, name, make):
        return self._ctx.memo(self._tag + name, make)

def _changes(ctx):
    return ctx.memo('bottlenecks.changes', lambda: plan_mod.changes_for(ctx.plan))

def _tried(ctx):
    name = ctx.query.get('try')
    found = next((c for c in _changes(ctx) if c[0] == name), None) if name else None
    if not found:
        return None
    tp = ctx.memo('try:' + name, lambda: plan_mod.try_change(ctx.plan, name))
    ok = isinstance(tp, dict) and tp.get('ok')
    return {'name': name, 'label': found[1], 'help': found[2], 'plan': tp, 'ctx': _TriedCtx(ctx, name, tp) if ok else None}

def _date_of_day(ch, day):
    days = ch['days']
    return days[min(day, len(days) - 1)] if day is not None and days else None
REAL_DAYS = 3

def _moved(word, now, then, text, wd_gap=None):
    if now is None or then is None:
        return '%s %s' % (word, text)
    if wd_gap is not None and abs(wd_gap) < REAL_DAYS:
        return '%s: no real difference (%s), %s' % (word, 'the same day' if wd_gap == 0 else '%d working day%s %s' % (abs(wd_gap), '' if abs(wd_gap) == 1 else 's', 'earlier' if wd_gap < 0 else 'later'), text)
    gap = (then - now).days
    if gap == 0:
        return '%s on the same day, %s' % (word, text)
    return '%s %s %s: %s' % (word, _span(min(now, then), max(now, then)), 'earlier' if gap < 0 else 'later', text)

def _tried_say(tried, ghost, f, ch, sentence):
    f0, ch0 = ghost
    bits = []
    for name, word in (('all_written', 'all code written'), ('all_merged', 'all merged')):
        a, b = (f0[name], f[name])
        if not b:
            continue
        d0, d1 = ((a or {}).get('day'), b.get('day'))
        bits.append(_moved(word, _date_of_day(ch0, d0), _date_of_day(ch, d1), b['text'], d1 - d0 if isinstance(d0, int) and isinstance(d1, int) else None))
    moved = '; '.join(bits)
    return '<div class="bn-tried" role="status"><p class="bn-tt1">Tried: <b>%s</b>. %s</p><p class="bn-tt2">%s.</p><p class="bn-tt3">%s<a href="%s">Take it off</a></p></div>' % (esc(tried['label'].lower()), esc(tried['help']), esc(moved[:1].upper() + moved[1:]), esc(sentence) + ' ' if sentence else '', href('/bottlenecks'))

def _tried_failed(tried):
    probs = [p.get('message') or p.get('code') or '' for p in (tried['plan'] or {}).get('problems') or [] if isinstance(p, dict)]
    return '<p class="bn-tt3">%s could not be planned%s. <a href="%s">Take it off</a></p>' % (esc(tried['label']), esc(': ' + probs[0]) if probs else '', href('/bottlenecks'))

def _levers(ctx):
    changes = _changes(ctx)
    if not changes:
        return ''
    on = ctx.query.get('try')
    items = []
    for name, label, helptext in changes:
        cur = name == on
        items.append('<li><a class="btn bn-try%s" href="%s"%s>%s</a><span class="bn-th">%s</span></li>' % (' btn-primary' if cur else '', href('/bottlenecks') if cur else href('/bottlenecks', **{'try': name}), ' aria-current="true" title="Press to take it off"' if cur else '', esc(label) if not cur else '%s: on' % esc(label), esc(helptext)))
    return '<section class="bn-levers" aria-labelledby="bn-lv"><h2 class="bn-lvh" id="bn-lv">Try a change</h2><p class="bn-lvs">Each plans the board again with one change and draws it over today&#8217;s plan. The first press of each takes a moment on a big board.</p><ul class="bn-lvl">%s</ul></section>' % ''.join(items)

def _numbers(ch):
    cells = [[esc(w['label']), num(w['wrote']), num(w['merged']), num(w['waiting'])] for w in ch['weeks']]
    tbl = table('Week by week', ['Week of', 'Written', 'Merged', 'Waiting at its end'], cells, num=(1, 2, 3), hide_caption=True)
    return '<details class="bn-num"><summary>The numbers</summary>%s</details>' % tbl
ROUTES = [('/reviews', reviews_page), ('/bottlenecks', bottlenecks_page)]
