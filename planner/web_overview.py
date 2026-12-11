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
from datetime import date
from fractions import Fraction
from . import brief, simulate_core, web_core
from .report import _day_of as _report_day_of
from .report import esc
from .shapes import natural_key
from .text_core import plural
from .web_core import MONTH_NAMES, Page, callout, card, copy_button, date_of, empty, href, jira_search, keys_text, link_person, link_task, num, stat, stats, table
CSS = '\n.ov-when{margin:0 0 4px;font-size:1.9rem;font-weight:700;line-height:1.2}\n.ov-nds{display:flex;flex-wrap:wrap;gap:8px 40px;margin:0 0 8px}\n.ov-nd{display:flex;flex-direction:column}\n.ov-ndl{color:var(--ink2);font-size:var(--type-floor)}\n.ov-nd .ov-unit{margin:0}\n.ov-unit{margin:0 0 12px;color:var(--ink2)}\n.ov-line{margin:0 0 8px}\n.ov-sec{margin-top:20px}\n.fc-bar{display:flex;align-items:center;gap:8px;min-width:64px}\n.fc-bar i{display:block;height:12px;border-radius:3px;background:var(--rule2)}\n.fc-bar i.now{background:var(--accent)}\n.ov-list{list-style:none;margin:8px 0;padding:0;display:grid;gap:4px}\n.ov-list li{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n.ov-list .ov-by{color:var(--ink2);font-size:var(--type-floor)}\n.ov-cp{display:flex;flex-wrap:wrap;gap:4px 8px;align-items:center;margin:8px 0 0}\n.ov-cp details.cp-x{flex:0 1 auto}\n.ov-pic{display:flex;align-items:center;gap:8px;white-space:nowrap}\n.ov-pic svg{display:block;flex:none}\n.ov-pic .ov-b{fill:var(--rule)}\n.ov-pic .b-doing{fill:var(--ink)}\n.ov-pic .b-review{fill:var(--warn)}\n.ov-pic .b-ready{fill:var(--good)}\n.ov-pic .b-waiting{fill:none;stroke:var(--ink2);stroke-width:1}\n.main .fc-busy{border:2px solid var(--accent);background:color-mix(in srgb,var(--accent) 8%,var(--card));\n  border-radius:var(--r-box);padding:14px 20px;margin:0 0 20px}\n.fc-bt{margin:0 0 4px;font-size:1.35rem;font-weight:700;color:var(--ink)}\n.fc-meter{height:10px;border-radius:5px;background:var(--sunk);overflow:hidden;margin:8px 0 4px}\n.fc-meter i{display:block;height:100%;background:var(--accent)}\n.fc-spin i{width:30%;animation:fc-slide 1.4s ease-in-out infinite}\n@keyframes fc-slide{0%{margin-left:-30%}100%{margin-left:100%}}\n@media (prefers-reduced-motion:reduce){.fc-spin i{animation:none;width:100%;opacity:.5}}\n.fc-ax{display:block;height:auto;max-width:780px;min-width:34rem}\n.fc-ax text{font-family:var(--sans)}\n.fc-ownt{font-size:12px;fill:var(--ink);font-weight:700}\n.fc-sm{font-size:11px;fill:var(--ink2)}\n.fc-plan{fill:var(--sunk);stroke:var(--rule2)}\n.fc-run{fill:var(--rule2)}\n.fc-rd,.fc-hd{fill:var(--accent)}\n.fc-rd.fc-sel{fill:var(--ink);stroke:var(--card);stroke-width:1.5}\n.fc-hit{fill:transparent}\n.fc-dk:hover .fc-rd,.fc-dk:focus .fc-rd{fill:var(--ink)}\n.fc-box{overflow-x:auto}\n.fc-tk{stroke:var(--rule);stroke-width:1}\n.fc-base{stroke:var(--rule2);stroke-width:1}\n.fc-own{stroke:var(--ink);stroke-width:2.5}\n.fc-80{stroke:var(--warn);stroke-width:2;stroke-dasharray:4 3}\n.fc-80t{font-size:12px;fill:var(--warn);font-weight:700}\n.fc-pred{margin:0 0 10px;color:var(--ink)}\n.fc-form{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;margin:0 0 8px}\n.fc-sl{font-size:var(--type-floor);color:var(--ink2)}\n.fc-form input[type=range]{flex:1 1 16rem;min-width:12rem;max-width:34rem;accent-color:var(--accent)}\n.fc-qs{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 10px}\n.fc-q{border:1px solid var(--rule2);border-radius:var(--r-box);padding:4px 10px;color:var(--ink);\n  text-decoration:none;background:var(--card)}\n.fc-q span{color:var(--ink2);font-size:var(--type-floor)}\n.fc-q[aria-current]{border:2px solid var(--good);background:color-mix(in srgb,var(--good) 12%,var(--card));font-weight:700}\n.fc-qoff{color:var(--ink2)}\n.fc-word{margin:0 0 10px;font-size:1.1rem;color:var(--ink)}\n.fc-ans{display:grid;gap:10px}\n.fc-an p{margin:0}\n.fc-ab{font-size:1.5rem;line-height:1.25;color:var(--ink)}\n.fc-an2 .fc-ab{font-size:1.1rem}\n.fc-af{font-size:var(--type-floor);color:var(--ink2)}\n.fc-rd.fc-out{fill:var(--card);stroke:var(--accent);stroke-width:1.3}\n@media (max-width:599px){.fc-ab{font-size:1.2rem}}\n.fc-fut{margin:8px 0 0;padding:8px 12px;border-left:4px solid var(--ink);background:var(--sunk);color:var(--ink)}\n.fc-how{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:12px 28px}\n.fc-how li{display:flex;flex-direction:column;gap:4px;max-width:190px}\n.fc-how span{font-size:var(--type-floor);color:var(--ink)}\n.fc-say{margin:0 0 6px;font-size:1.35rem;font-weight:700;color:var(--ink)}\n.fc-drv{list-style:none;margin:8px 0 0;padding:0;display:grid;gap:6px}\n.fc-drv li{display:grid;grid-template-columns:minmax(8rem,14rem) 1fr auto;gap:8px;align-items:center}\n.fc-dl{font-size:var(--type-floor);color:var(--ink)}\n.fc-db{background:var(--sunk);height:12px;border-radius:3px;overflow:hidden}\n.fc-db i{display:block;height:100%;background:var(--warn)}\n.fc-dv{font-size:var(--type-floor);color:var(--ink2);font-variant-numeric:tabular-nums;white-space:nowrap}\n@media (max-width:599px){.fc-drv li{grid-template-columns:1fr auto}.fc-db{grid-column:1/-1;grid-row:2}}\n'
JS = '\n(function(){\ndocument.addEventListener("DOMContentLoaded",function(){\n  if(document.getElementById("fc-busy")){setTimeout(function(){location.reload();},4000);}\n  var form=document.getElementById("fc-sure"),range=document.getElementById("fc-range");\n  if(!form){return;}\n  var steps=JSON.parse(form.getAttribute("data-steps")||"{}"),pic=document.getElementById("fc-pic");\n  var cuts=pic?JSON.parse(pic.getAttribute("data-cuts")||"{}"):{};\n  var show=form.querySelector(".fc-show");if(show&&range){show.style.display="none";}\n  function link(a,p){var u=new URL(a.getAttribute("href"),location.href);\n    if(p===80){u.searchParams.delete("sure");}else{u.searchParams.set("sure",p);}\n    a.setAttribute("href",u.pathname+u.search+u.hash);}\n  function put(p){\n    var s=steps[p];if(!s){return;}\n    var w=document.getElementById("fc-word");\n    if(w){w.innerHTML="<b>"+s.s+" futures</b>: "+s.w;}\n    var ans=document.querySelectorAll("#fc-ans .fc-an");\n    for(var i=0;i<ans.length&&i<s.a.length;i++){\n      ans[i].querySelector(".fc-ab").innerHTML=s.a[i][0];\n      ans[i].querySelector(".fc-af").innerHTML=s.a[i][1];}\n    if(range){range.value=p;range.setAttribute("aria-valuetext",s.s+" futures, "+s.w);}\n    document.querySelectorAll(".fc-q").forEach(function(q){\n      var u=new URL(q.href,location.href);\n      if(u.searchParams.get("sure")===String(p)){q.setAttribute("aria-current","true");}\n      else{q.removeAttribute("aria-current");}});\n    var c=cuts[p];\n    if(c){\n      var ln=document.getElementById("fc-cut"),tx=document.getElementById("fc-cutt");\n      if(ln){ln.setAttribute("x1",c[0]);ln.setAttribute("x2",c[0]);}\n      if(tx){tx.setAttribute("x",c[2]);tx.setAttribute("text-anchor",c[3]);tx.textContent=c[4];}\n      document.querySelectorAll(".fc-rd[data-m]").forEach(function(d){\n        d.classList.toggle("fc-out",parseFloat(d.getAttribute("data-m"))>c[1]);});\n      var n=document.getElementById("fc-cnt");if(n){n.textContent=c[5];}\n      seen(c[0]);}\n    document.querySelectorAll("a.fc-dk").forEach(function(a){link(a,p);});\n    var u=new URL(location.href);\n    if(p===80){u.searchParams.delete("sure");}else{u.searchParams.set("sure",p);}\n    history.replaceState(null,"",u.pathname+u.search+u.hash);}\n  function seen(x){\n    var box=pic&&pic.querySelector("svg");\n    if(!box||pic.scrollWidth<=pic.clientWidth){return;}\n    var at=x*box.getBoundingClientRect().width/720;\n    if(at<pic.scrollLeft+20||at>pic.scrollLeft+pic.clientWidth-20){\n      pic.scrollLeft=Math.max(0,at-pic.clientWidth/2);}}\n  var ln0=document.getElementById("fc-cut");\n  if(ln0){seen(parseFloat(ln0.getAttribute("x1")));}\n  if(range){range.addEventListener("input",function(){put(parseInt(range.value,10));});}\n  document.querySelectorAll("a.fc-q").forEach(function(q){\n    q.addEventListener("click",function(e){\n      var p=parseInt(new URL(q.href,location.href).searchParams.get("sure"),10);\n      if(steps[p]){e.preventDefault();put(p);}});});\n});\n})();\n'
STATE_LINKS = [('ready', 'Can start now', 'nothing before them is open, nobody is on them'), ('doing', 'Started', 'somebody is working on them'), ('review', 'In review', 'written, waiting to be merged'), ('waiting', 'Blocked', 'something before them is still open')]

def _day_of(text):
    bits = str(text or '').split()
    if len(bits) >= 2 and bits[-1] in ('AM', 'PM'):
        return _report_day_of(text)
    return ' '.join(bits)

def _days(text):
    return '%s %s' % (text, 'day' if Fraction(str(text)) == 1 else 'days')

def _held_by_review(ctx):

    def make():
        graph = ctx.plan['graph']['tasks']
        out = []
        for k in ctx.open:
            if ctx.states.get(k) != 'waiting':
                continue
            before = [q for q in graph[k].get('preds') or [] if q in ctx.open]
            if before and all((ctx.states.get(q) == 'review' for q in before)):
                out.append(k)
        return sorted(out, key=natural_key)
    return ctx.memo('overview_held_by_review', make)

def _totals(ctx):
    out = {s: 0 for s, _w, _n in STATE_LINKS}
    for k in ctx.open:
        if ctx.states.get(k) in out:
            out[ctx.states[k]] += 1
    return out

def _named_days(plan):
    sched = plan.get('schedule') or {}
    fc = plan.get('forecast') or {}
    out = []
    for name, word in (('all_written', 'All code written'), ('all_merged', 'All merged')):
        rec = sched.get(name)
        if isinstance(rec, dict) and rec.get('text'):
            p80 = ((fc.get(name) or {}).get('p80') or {}).get('text')
            out.append((word, _day_of(rec['text']), _day_of(p80) if p80 else None))
    return out

def _when(ctx):
    plan = ctx.plan
    named = _named_days(plan)
    if named:
        sure = [(w, p) for w, _d, p in named if p]
        if sure:
            tail = 'The forecast: 8 futures in 10 have %s. <a href="%s">How sure they are</a>' % (' and '.join(('%s by %s' % (esc(w.lower()), esc(p)) for w, p in sure)), href('/forecast'))
        else:
            tail = 'No forecast was run, so there is no luck played on these days. <a href="%s">Run the forecast</a>' % href('/forecast')
        return '%s<p class="ov-unit">%s</p>' % (web_core.pace_days(plan), tail)
    p80 = ((plan.get('forecast') or {}).get('end') or {}).get('p80') or {}
    if p80.get('text'):
        return '<p class="ov-when">%s</p><p class="ov-unit">80 runs in every 100 end by this day. <a href="%s">How sure is that</a></p>' % (esc(_day_of(p80['text'])), href('/forecast'))
    return '<p class="ov-when">%s</p><p class="ov-unit">The plan with nothing going wrong. No forecast was run, so there is no range around it. <a href="%s">Run the forecast</a> to see how likely it is.</p>' % (esc(_day_of(plan['schedule']['end']['text'])), href('/forecast'))

def _wait(ctx):
    bn = ctx.plan.get('bottlenecks') or {}
    stages = [s for s in bn.get('stages') or [] if s.get('cost_days') is not None]
    if not stages or max((Fraction(str(s['cost_days'])) for s in stages)) <= 0:
        return '<p class="ov-line">Nothing is holding the end date: no kind of waiting costs it a day.</p>'
    worst = max(stages, key=lambda s: Fraction(str(s['cost_days'])))
    out = ['<p class="ov-line"><strong>%s</strong> costs the end date most: %s.</p>' % (esc(worst['label']), esc(_days(worst['cost_days'])))]
    fix = bn.get('fix') or {}
    if fix.get('change_text') and fix.get('end_text') and (Fraction(str(fix.get('gain_days') or 0)) > 0):
        out.append('<p class="ov-line">The change that helps most: %s. Then all is done %s, %s sooner.</p>' % (esc(fix['change_text']), esc(_day_of(fix['end_text'])), esc(_days(fix['gain_days']))))
    out.append('<p class="ov-line"><a href="%s">See what limits the end date</a></p>' % href('/bottlenecks'))
    return ''.join(out)
SHOW = 10

def _pic(c):
    top = max(1, max(c.values()))
    out = []
    for i, (s, word, _n) in enumerate(STATE_LINKS[1:2] + STATE_LINKS[2:3] + STATE_LINKS[0:1] + STATE_LINKS[3:]):
        w = 0 if not c[s] else max(2, round(60.0 * c[s] / top))
        y = 1 + i * 5
        out.append('<rect class="ov-b" x="0" y="%d" width="60" height="1"/>' % (y + 2))
        if w:
            out.append('<rect class="b-%s" x="0.5" y="%d" width="%d" height="4" rx="1"/>' % (s, y, w - 1 if s == 'waiting' else w))
    said = ', '.join(('%s %s' % (num(c[s]), w.lower()) for s, w in (('doing', 'started'), ('review', 'in review'), ('ready', 'can start'), ('waiting', 'blocked'))))
    return '<span class="ov-pic"><svg width="60" height="22" viewBox="0 0 60 22" role="img" aria-label="%s"><title>%s</title>%s</svg></span>' % (esc(said), esc(said), ''.join(out))

def _ready(ctx):

    def make():
        sched = ctx.plan['schedule']['tasks']
        big = 1 << 60
        keys = [k for k in ctx.open if ctx.states.get(k) == 'ready']
        return sorted(keys, key=lambda k: ((sched.get(k) or {}).get('start') if isinstance((sched.get(k) or {}).get('start'), int) else big, natural_key(k)))
    return ctx.memo('overview_ready', make)

def _copies(plan, keys, word):
    return '<div class="ov-cp">%s%s</div>' % (copy_button(keys_text(plan, keys), 'Copy all %s' % num(len(keys)), 'Copied %s' % word), copy_button(jira_search(keys), 'Copy as a tracker search', 'Copied %s as a tracker search' % word))

def _ready_card(ctx):
    keys = _ready(ctx)
    graph = ctx.plan['graph']['tasks']
    if not keys:
        return card('Can start now', '<p class="ov-line">Nothing can start now: every open task is started, in review or waits for another. <a href="%s">See what is blocked</a></p>' % href('/tasks', state='waiting'))
    items = ''.join(('<li>%s</li>' % link_task(k, graph[k].get('title'), limit=80) for k in keys[:SHOW]))
    more = ''
    if len(keys) > SHOW:
        more = '<p class="ov-line"><a href="%s">All %s that can start</a></p>' % (href('/tasks', state='ready'), num(len(keys)))
    lead = 'The first %s in the order the plan starts them.' % num(SHOW) if len(keys) > SHOW else 'In the order the plan starts them.'
    return card('Can start now (%s)' % num(len(keys)), '<p class="ov-unit">%s</p><ul class="ov-list" aria-label="Tasks that can start">%s</ul>%s%s' % (esc(lead), items, more, _copies(ctx.plan, keys, 'the tasks that can start')))

def _held_card(ctx, held):
    graph = ctx.plan['graph']['tasks']
    items = []
    for k in held[:SHOW]:
        by = [q for q in sorted(graph[k].get('preds') or [], key=natural_key) if q in ctx.open]
        items.append('<li>%s <span class="ov-by">waits for the review of %s</span></li>' % (link_task(k, graph[k].get('title'), limit=60), ', '.join((link_task(q) for q in by))))
    more = ''
    if len(held) > SHOW:
        more = '<p class="ov-line">and %s more.</p>' % num(len(held) - SHOW)
    return callout('warn', '', title='Held only by review', html='%s would be free to start if the code in review before them passed. <a href="%s">See what to review first</a><ul class="ov-list">%s</ul>%s%s' % (esc(plural(len(held), 'blocked task')), href('/reviews'), ''.join(items), more, _copies(ctx.plan, held, 'the tasks held by review')))

def _person_rows(ctx):
    plan = ctx.plan
    sched = plan['schedule']['tasks']
    devs = plan['schedule']['developers']
    per = {pid: {s: 0 for s, _w, _n in STATE_LINKS} for pid in ctx.people.devs}
    for k in ctx.open:
        who = (sched.get(k) or {}).get('owner')
        if who in per and ctx.states.get(k) in per[who]:
            per[who][ctx.states[k]] += 1
    rows = []
    for pid in ctx.people.devs:
        nxt = None
        for k in (devs.get(pid) or {}).get('path') or []:
            if k in ctx.open and ctx.states.get(k) in ('ready', 'waiting'):
                nxt = (sched.get(k) or {}).get('start_text')
                break
        c = per[pid]
        rows.append([link_person(ctx.people, pid), _pic(c), num(c['doing']), num(c['review']), num(c['ready']), num(c['waiting']), esc(nxt) if nxt else 'Nothing new on their path'])
    return rows

def overview_page(ctx):
    plan = ctx.plan
    totals = _totals(ctx)
    grow = web_core.growth_line(plan)
    body = ([grow] if grow else []) + [card('When it is done' if _named_days(plan) else 'When it ends', _when(ctx) + web_core.order_line(plan))]
    body.append('<div class="ov-sec">%s</div>' % stats([stat(word, totals[s], note, link=href('/tasks', state=s)) for s, word, note in STATE_LINKS]))
    held = _held_by_review(ctx)
    body.append('<div class="ov-sec">%s</div>' % _ready_card(ctx))
    if held:
        body.append('<div class="ov-sec">%s</div>' % _held_card(ctx, held))
    body.append('<div class="ov-sec">%s</div>' % card('The biggest wait', _wait(ctx)))
    reviewers = plan['schedule'].get('reviewers') or {}
    foot = ''
    if reviewers:
        foot = esc('%s; %s waiting for them.' % (plural(len(reviewers), 'reviewer'), plural(totals['review'], 'task')))
    body.append('<div class="ov-sec">%s</div>' % card('Each developer', table('Each developer today', ['Person', 'Their work', 'Started', 'In review', 'Can start', 'Blocked', 'Next new task starts'], _person_rows(ctx), num=(2, 3, 4, 5), wrap=(6,), hide_caption=True, empty_html=empty('No developers in the plan', 'Add the team on the Settings page.', '<a href="%s">Settings</a>' % href('/settings'))), foot=foot, flush=True))
    n = len(plan.get('problems') or [])
    body.append('<p class="ov-sec">%s <a href="%s">See what was read</a></p>' % (esc('The plan noticed nothing odd in the input.' if not n else 'The plan noticed %s in the input.' % plural(n, 'thing')), href('/data')))
    return Page('Overview', ''.join(body), subtitle='Where the team stands today.', active='overview')

def _sizes(plan):
    rows, _floor = brief._bar_rows(plan)
    rows = [r for r in rows if isinstance(r.get('end'), int)]
    if not rows:
        return ''
    t0 = plan['axis']['t0']
    longest = max(1, max((r['end'] for r in rows)) - t0)
    out = []
    for r in rows:
        wide = max(2, int(round(100.0 * (r['end'] - t0) / longest)))
        out.append(['%s%s' % (esc(plural(r['n'], 'developer')), ' (now)' if r.get('current') else ''), esc(_day_of(r['end_text'])), '<span class="fc-bar" aria-hidden="true"><i class="%s" style="width:%d%%"></i></span>' % ('now' if r.get('current') else '', wide)])
    said = ''
    if len(rows) > 1:
        last, before = (rows[-1], rows[-2])
        day = _day_of(last['end_text'])
        if last['end'] < before['end'] and _day_of(before['end_text']) != day:
            said = 'The largest size tried, %s, still ended it sooner than one fewer, so more people may still help.' % plural(last['n'], 'developer')
        else:
            flat = last['n']
            for r in reversed(rows[:-1]):
                if _day_of(r['end_text']) != day:
                    break
                flat = r['n']
            said = 'From %s on, more people do not end it any sooner.' % plural(flat, 'developer')
    return card('The end date for each team size', ('<p class="ov-line">%s</p>' % esc(said) if said else '') + table('The end date for each team size', ['Team', 'Ends', 'Length'], out, hide_caption=True), flush=False)

def _newer(plan):
    sched = plan.get('schedule') or {}
    return isinstance(sched.get('all_written'), dict) or isinstance(sched.get('all_merged'), dict)

def _tried(plan):
    if _newer(plan):
        return '<p class="ov-line">What a change would do (one more reviewer, writers who also review, another order): <a href="%s#bn-lv">Try a change on Bottlenecks</a>.</p>' % href('/bottlenecks')
    tried = ((plan.get('bottlenecks') or {}).get('fix') or {}).get('tried') or []
    rows = [[esc(t.get('change_text') or ''), esc(_day_of(t.get('end_text') or '')), esc(_days(t.get('gain_days') or '0'))] for t in tried if t.get('end_text')]
    if not rows:
        return ''
    return card('What each change would do', table('What each change the plan tried would do', ['Change', 'Ends', 'Saves'], rows, num=(2,), hide_caption=True), flush=True)

def forecast_page(ctx):
    plan = ctx.plan
    fc = plan.get('forecast')
    busy = ctx.busy == 'forecast'
    shape = forecast_shape(plan) if fc else None
    rows = shape or _plain_shape(plan)
    main = rows[-1]
    futures = _futures(fc, main['name']) if shape else []
    pick = _picked(ctx, futures)
    body = []
    if busy:
        body.append(_running(ctx))
    sure = _sure(ctx, rows)
    body.append(web_core.pace_days(plan))
    body.append(_control(ctx, rows, sure, pick))
    pic = _picture(ctx, main, futures, pick, sure)
    if shape and (main['runs'] or futures):
        said = 'Each dot is the whole project played once with different luck.%s' % (' Press a dot.' if futures else '')
    elif shape:
        said = 'This forecast kept no dot for each future, only where they land: the days above. Run it again for the dots.'
    else:
        said = 'Not run yet: the line is the plan&#8217;s own day. After a run, each dot is the whole project played once with different luck.'
    foot = ''
    if pick is not None:
        foot = '<p class="fc-fut" id="fc-fut">%s</p>' % esc(future_sentence(plan, futures, pick, main))
    reach = _reach(fc, main) if shape else ''
    form = ''
    if not busy:
        if ctx.meta.get('can_change'):
            last = ctx.meta.get('forecast_last') if isinstance(ctx.meta.get('forecast_last'), dict) else {}
            size = last.get('runs') if isinstance(last.get('runs'), int) and last['runs'] > 0 else 100
            form = '<form method="post" action="%s"><button class="btn btn-primary fc-go" type="submit">%s</button></form>' % (href('/forecast/run'), 'Run %s more' % num(size) if shape else 'Run the forecast')
        elif not shape:
            form = '<p class="ov-line">This view cannot start a run: whoever runs the planner can, from this page. On a big board it takes a few minutes.</p>'
    n = run_count(ctx, fc) if shape else None
    rests = '<p class="ov-line fc-rests">The answers rest on %s futures; more futures make them steadier.</p>' % num(n) if n else ''
    body.append('<div class="ov-sec">%s</div>' % card('Every future, as a dot', '<p class="ov-line">%s</p>%s%s%s%s%s%s' % (said, pic, foot, reach, _spread(fc, plan) if shape else '', rests, form)))
    body.append('<div class="ov-sec">%s</div>' % card('How it works', _how(ctx, fc)))
    if shape:
        bars = _drivers(plan, fc)
        if bars:
            body.append('<div class="ov-sec">%s</div>' % card('What moved the day most', bars))
    for part in (_sizes(plan), _tried(plan)):
        if part:
            body.append('<div class="ov-sec">%s</div>' % part)
    title = {'all_merged': 'When will everything be merged?', 'all_written': 'When will all the code be written?'}.get(main['name'], 'When will the work end?')
    return Page(title, ''.join(body), subtitle='The forecast: the plan played many times, each with its own luck.', active='forecast')

def _mark(e):
    return e.get('minute') if isinstance(e, dict) and isinstance(e.get('minute'), (int, float)) else None

def _plain_shape(plan):
    sched = plan.get('schedule') or {}
    rows = []
    for name, word in (('all_written', 'All code written'), ('all_merged', 'All merged')):
        rec = sched.get(name)
        if isinstance(rec, dict) and _mark(rec) is not None:
            rows.append({'name': name, 'word': word, 'plain': rec['minute'], 'plain_text': rec.get('text'), 'runs': [], 'marks': {}})
    if not rows:
        end = sched.get('end') or {}
        rows.append({'name': 'end', 'word': 'The work ends', 'plain': _mark(end), 'plain_text': end.get('text'), 'runs': [], 'marks': {}})
    return rows

def forecast_shape(plan):
    fc = plan.get('forecast')
    if not fc:
        return None
    sched = plan.get('schedule') or {}
    rows = []
    for name, word in (('all_written', 'All code written'), ('all_merged', 'All merged')):
        rec = fc.get(name)
        if isinstance(rec, dict):
            mine = sched.get(name) or {}
            rows.append({'name': name, 'word': word, 'plain': _mark(mine), 'plain_text': mine.get('text'), 'runs': [r for r in rec.get('runs') or [] if isinstance(r, (int, float))], 'marks': {k: rec.get(k) for k in MARKS if _mark(rec.get(k)) is not None}, 'between': _between(rec), 'n': fc.get('runs') if isinstance(fc.get('runs'), int) else None})
    if rows:
        return rows
    end = fc.get('end') or {}
    mine = sched.get('end') or {}
    return [{'name': 'end', 'word': 'The work ends', 'plain': _mark(mine), 'plain_text': mine.get('text'), 'runs': [], 'marks': {k: end.get(k) for k in MARKS if _mark(end.get(k)) is not None}}]
MARKS = ('earliest', 'p50', 'p80', 'p95', 'latest')
CHOICES = ((50, 'Likely'), (80, 'Safe'), (95, 'Almost certain'))
STEPS = tuple(range(10, 100, 5))
SURE = 80

def _between(rec):
    out = {}
    for p in (50, 80, 95):
        pair = rec.get('p%d_between' % p)
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            lo, hi = (_mark(pair[0]), _mark(pair[1]))
            if lo is not None and hi is not None:
                out[p] = (min(lo, hi), max(lo, hi))
    return out

def sure_word(p):
    return 'very lucky' if p <= 20 else 'lucky' if p <= 40 else 'a coin flip' if p <= 60 else 'likely' if p < 80 else 'safe to promise' if p < 95 else 'almost certain'

def sure_share(p):
    return '%d of 10' % (p // 10) if p % 10 == 0 else '%d of 20' % (p // 5)

def _steps(rows):
    if rows[0]['runs'] or not rows[0]['marks']:
        return STEPS
    return tuple((p for p, _w in CHOICES))

def _sure(ctx, rows):
    raw = str(ctx.query.get('sure') or '')
    p = int(raw) if raw.isdigit() else SURE
    return p if p in _steps(rows) else SURE

def cut(row, p):
    runs = sorted(row['runs'])
    if runs:
        return runs[max(0, -(-p * len(runs) // 100) - 1)]
    return _mark(row['marks'].get('p%d' % p))

def _far(plan, row, minute):
    if row['plain'] is None:
        return ''
    pd = (plan.get('axis') or {}).get('minutes_per_day') or 480
    n = int((minute - 1) // pd) - int((row['plain'] - 1) // pd)
    own = 'the plan&#8217;s own day (%s)' % esc(_day_text(plan, row['plain']))
    if n == 0:
        return 'On ' + own
    return '%s working %s %s %s' % (num(abs(n)), 'day' if abs(n) == 1 else 'days', 'after' if n > 0 else 'before', own)

def _answer(plan, row, p):
    what = {'all_written': 'all code written', 'all_merged': 'all merged'}.get(row['name'], 'the work ends')
    m = cut(row, p)
    if m is None:
        return ('%s: not run yet' % esc(what[0].upper() + what[1:]), '')
    return ('%s futures: %s by <b>%s</b>%s' % (sure_share(p), what, esc(_day_text(plan, m)), give_or_take(plan, row, p)), _far(plan, row, m))

def give_or_take(plan, row, p):
    pair = (row.get('between') or {}).get(p)
    if not pair:
        return ''
    pd = (plan.get('axis') or {}).get('minutes_per_day') or 480
    lo, hi = (int((m - 1) // pd) for m in pair)
    half = -(-(hi - lo) // 2)
    n = row.get('n') or len(row.get('runs') or []) or None
    said = 'less than a working day' if half == 0 else '%s working %s' % (num(half), 'day' if half == 1 else 'days')
    return ', give or take %s%s' % (said, ' with %s futures' % num(n) if n else '')

def _control(ctx, rows, sure, pick):
    plan = ctx.plan
    ran = any((cut(r, sure) is not None for r in rows))
    steps = _steps(rows)
    keep = str(pick) if pick is not None else None
    data = {}
    if ran:
        for p in steps:
            data[p] = {'w': sure_word(p), 's': sure_share(p), 'a': [list(_answer(plan, r, p)) for r in reversed(rows)]}
    dis = '' if ran else ' disabled'
    quick = ''.join(('<a class="fc-q" href="%s"%s>%s <span>(%s)</span></a>' % (href('/forecast', sure=str(p), future=keep), ' aria-current="true"' if p == sure else '', w, sure_share(p)) for p, w in CHOICES)) if ran else ''.join(('<span class="fc-q fc-qoff">%s <span>(%s)</span></span>' % (w, sure_share(p)) for p, w in CHOICES))
    slider = ''
    if len(steps) > 3:
        slider = '<label class="fc-sl" for="fc-range">From 1 of 10 to 19 of 20</label><input type="range" id="fc-range" name="sure" min="10" max="95" step="5" value="%d"%s aria-valuetext="%s futures, %s">' % (sure, dis, sure_share(sure), sure_word(sure))
    answers = []
    for i, r in enumerate(reversed(rows)):
        big, far = _answer(plan, r, sure) if ran else ('%s: not run yet' % esc(r['word']), '')
        answers.append('<div class="fc-an%s"><p class="fc-ab">%s</p><p class="fc-af">%s</p></div>' % (' fc-an2' if i else '', big, far))
    form = '<form class="fc-form" method="get" action="/forecast" id="fc-sure" data-steps="%s">%s%s<button class="btn fc-show" type="submit"%s>Show</button></form>' % (esc(json.dumps(data, separators=(',', ':'))), slider, '<input type="hidden" name="future" value="%d">' % pick if pick is not None else '', dis)
    word = '<p class="fc-word" id="fc-word"><b>%s futures</b>: %s</p>' % (sure_share(sure), sure_word(sure)) if ran else '<p class="fc-word" id="fc-word">not run yet</p>'
    return card('How sure do you want to be?', '<p class="fc-pred">This is a prediction, not a promise: the plan played many times, each with its own luck. Choose how sure you want to be; the days follow.</p>%s<div class="fc-qs">%s</div>%s<div class="fc-ans" id="fc-ans" aria-live="polite">%s</div>' % (form, quick, word, ''.join(answers)))

def run_count(ctx, fc):
    if fc and isinstance(fc.get('runs'), int):
        return fc['runs']
    n = ctx.meta.get('forecast_runs')
    return n if isinstance(n, int) and n > 0 else None

def _futures(fc, name):
    out = []
    for i, f in enumerate((fc or {}).get('futures') or []):
        if not isinstance(f, dict):
            continue
        m = f.get(name if name != 'end' else 'all_merged')
        if isinstance(m, (int, float)) and (not isinstance(m, bool)):
            pace = f.get('pace') if isinstance(f.get('pace'), dict) else {}
            out.append((i + 1, m, pace))
    return out

def _picked(ctx, futures):
    raw = str(ctx.query.get('future') or '')
    if not raw.isdigit():
        return None
    n = int(raw)
    return n if any((f[0] == n for f in futures)) else None
WEEKDAYS = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')

def _day_text(plan, minute):
    iso = date_of(plan, minute - 1)
    if not iso:
        return ''
    d = date.fromisoformat(iso)
    first = ((plan.get('axis') or {}).get('days') or [{}])[0].get('date') or iso
    year = '' if first[:4] == iso[:4] else ' %d' % d.year
    return '%s %d %s%s' % (WEEKDAYS[d.weekday()], d.day, MONTH_NAMES[d.month - 1][:3], year)

def future_sentence(plan, futures, n, row):
    _n, minute, pace = [f for f in futures if f[0] == n][0]
    said = []
    for who in sorted(pace, key=natural_key):
        p = pace[who]
        if not isinstance(p, (int, float)) or isinstance(p, bool):
            continue
        pct = int(round(abs(1 - p) * 100))
        said.append('%s %s' % (who, 'at their pace' if pct == 0 else '%d%% %s' % (pct, 'slower' if p < 1 else 'faster')))
    what = {'all_written': 'All code written'}.get(row['name'], 'All merged')
    day = '%s %s.' % (what, _day_text(plan, minute))
    return 'Future %d: %s' % (n, '%s. %s' % (', '.join(said), day) if said else day)

def _running(ctx):
    run = ctx.meta.get('forecast_run')
    run = run if isinstance(run, dict) else {}
    n = run.get('runs') if isinstance(run.get('runs'), int) and run['runs'] > 0 else run_count(ctx, None)
    runs = '%s runs of the plan' % num(n) if n else 'the plan, many times over'
    when = []
    if run.get('started'):
        when.append('Started at %s.' % run['started'])
    secs = run.get('about_seconds')
    if isinstance(secs, (int, float)) and (not isinstance(secs, bool)) and (secs > 0):
        when.append('It takes about %s.' % ('%s seconds' % num(int(round(secs))) if secs < 90 else '%s minutes' % num(int(round(secs / 60)))))
    said = ' '.join(when)
    done = ctx.meta.get('forecast_done')
    left = ''
    if isinstance(done, int) and n:
        left = '<div class="fc-meter" role="progressbar" aria-valuemin="0" aria-valuemax="%d" aria-valuenow="%d"><i style="width:%d%%"></i></div><p class="ov-line">%s of %s runs done.</p>' % (n, done, int(100 * done / n), num(done), num(n))
    else:
        left = '<div class="fc-meter fc-spin" aria-hidden="true"><i></i></div>'
    return '<section class="fc-busy" id="fc-busy" role="status" aria-live="polite"><p class="fc-bt">The forecast is running now</p><p class="ov-line">The server is replaying %s. %s This page looks again every few seconds and shows the result by itself when it ends; the other pages keep working.</p>%s</section>' % (esc(runs), esc(said or 'On a big board this takes a few minutes.'), left)
AX_W, AX_L, AX_R, DOT = (720, 16, 16, 8)

def _ticks(plan, lo, hi):
    pd = (plan.get('axis') or {}).get('minutes_per_day') or 480
    first = ((plan.get('axis') or {}).get('days') or [{}])[0].get('date') or ''
    months, weeks, prev = ([], [], None)
    m = lo
    while m <= hi:
        iso = date_of(plan, m)
        if not iso:
            return []
        d = date.fromisoformat(iso)
        if prev is not None and (d.year, d.month) != (prev.year, prev.month):
            months.append((m, MONTH_NAMES[d.month - 1][:3] + ('' if str(d.year) == first[:4] else ' %d' % d.year)))
        if prev is not None and d.isocalendar()[:2] != prev.isocalendar()[:2]:
            weeks.append((m, '%d %s' % (d.day, MONTH_NAMES[d.month - 1][:3])))
        prev = d
        m += pd
    ticks = months if len(months) >= 2 else weeks
    step = max(1, (len(ticks) + 7) // 8)
    return ticks[::step]

def _picture(ctx, row, futures, pick, sure=SURE):
    plan = ctx.plan
    dots = [(f[1], f[0]) for f in futures] or [(r, None) for r in row['runs']]
    cuts = {p: cut(row, p) for p in _steps([row])}
    cuts = {p: m for p, m in cuts.items() if m is not None}
    p80 = cuts.get(sure)
    pts = [d[0] for d in dots] + [p for p in [row['plain']] + list(cuts.values()) if p is not None]
    if not pts:
        return '<p class="ov-line">The plan holds no days to draw.</p>'
    lo, hi = (min(pts), max(pts))
    pd = (plan.get('axis') or {}).get('minutes_per_day') or 60
    pad = max((hi - lo) * 0.08, pd if dots else 12 * pd)
    lo, hi = (lo - pad, hi + pad)
    pw = AX_W - AX_L - AX_R

    def X(m):
        return AX_L + (m - lo) * pw / (hi - lo)
    stack, placed = ({}, [])
    for m, n in sorted(dots, key=lambda d: (d[0], d[1] or 0)):
        col = int((X(m) - AX_L) // DOT)
        h = stack.get(col, 0)
        stack[col] = h + 1
        placed.append((AX_L + col * DOT + DOT / 2, h, m, n))
    tall = max(stack.values()) if stack else 0
    top = 40
    base = top + max(3, tall) * DOT + 6
    H = base + 26
    o = ['<svg class="fc-ax" viewBox="0 0 %d %d" width="100%%" role="img" aria-labelledby="fc-axt"><title id="fc-axt">%s</title>' % (AX_W, H, 'Each future as a dot on a time axis' if dots else 'The plan&#8217;s own day on a time axis')]
    for m, label in _ticks(plan, lo, hi):
        x = X(m)
        o.append('<line class="fc-tk" x1="%.1f" y1="%d" x2="%.1f" y2="%d"/><text class="fc-sm" x="%.1f" y="%d" text-anchor="middle">%s</text>' % (x, top - 4, x, base + 4, x, base + 18, esc(label)))
    o.append('<line class="fc-base" x1="%d" y1="%d" x2="%d" y2="%d"/>' % (AX_L, base, AX_L + pw, base))
    keep = None if sure == SURE else str(sure)
    for x, h, m, n in placed:
        cy = base - 4 - h * DOT
        out = ' fc-out' if p80 is not None and m > p80 else ''
        if n is None:
            o.append('<circle class="fc-rd%s" data-m="%s" cx="%.1f" cy="%.1f" r="3.2"/>' % (out, m, x, cy))
            continue
        sel = n == pick
        o.append('<a class="fc-dk" href="%s#fc-fut" aria-label="Future %d: %s"%s><circle class="fc-hit" cx="%.1f" cy="%.1f" r="%d"/><circle class="fc-rd%s" data-m="%s" cx="%.1f" cy="%.1f" r="%.1f"/></a>' % (href('/forecast', future=str(n), sure=keep), n, esc(_day_text(plan, m)), ' aria-current="true"' if sel else '', x, cy, DOT // 2 + 1, (' fc-sel' if sel else '') + out, m, x, cy, 4.5 if sel else 3.2))

    def label(x, y, cls, words):
        right = x < AX_L + pw - 150
        return '<text class="%s" x="%.1f" y="%d" text-anchor="%s">%s</text>' % (cls, x + (5 if right else -5), y, 'start' if right else 'end', words)
    if row['plain'] is not None:
        x = X(row['plain'])
        o.append('<line class="fc-own" x1="%.1f" y1="%d" x2="%.1f" y2="%d"/>' % (x, 4, x, base))
        o.append(label(x, 14, 'fc-ownt', 'the plan: %s' % esc(_dm_of(plan, row['plain']))))
    count = ''
    if p80 is not None:
        x = X(p80)
        o.append('<line class="fc-80" id="fc-cut" x1="%.1f" y1="%d" x2="%.1f" y2="%d"/>' % (x, 18, x, base))
        side = _side(x, X(row['plain']) if row['plain'] is not None else None, pw)
        o.append('<text class="fc-80t" id="fc-cutt" x="%.1f" y="30" text-anchor="%s">%s by %s</text>' % (x + (5 if side == 'start' else -5), side, sure_share(sure), esc(_dm_of(plan, p80))))
        if dots:
            count = '<p class="ov-line fc-cnt" id="fc-cnt">%s</p>' % _count(sum((1 for d in dots if d[0] <= p80)), len(dots))
    moves = {}
    for p, m in cuts.items():
        x = X(m)
        side = _side(x, X(row['plain']) if row['plain'] is not None else None, pw)
        moves[p] = [round(x, 1), m, round(x + (5 if side == 'start' else -5), 1), side, '%s by %s' % (sure_share(p), _dm_of(plan, m)), _count(sum((1 for d in dots if d[0] <= m)), len(dots)) if dots else '']
    o.append('</svg>')
    return '<div class="fc-box" id="fc-pic" data-cuts="%s">%s</div>%s' % (esc(json.dumps(moves, separators=(',', ':'))), ''.join(o), count)

def _side(x, own, pw):
    if x > AX_L + pw - 150 or (own is not None and x < own < x + 120 and (x - 120 > AX_L)):
        return 'end'
    return 'start'

def _count(n, total):
    return '%s of %s futures end by this line' % (num(n), num(total))

def _dm_of(plan, minute):
    iso = date_of(plan, minute - 1)
    return _dm(iso) if iso else ''

def _dm(iso):
    y, m, d = iso.split('-')
    return '%d %s' % (int(d), MONTH_NAMES[int(m) - 1][:3])

def _reach(fc, row):
    if not row['plain_text']:
        return ''
    if row['runs']:
        n, total = (sum((1 for r in row['runs'] if r <= row['plain'])), len(row['runs']))
    else:
        share = (fc.get('end') or {}).get('on_or_before_plain')
        if share is None or not isinstance(fc.get('runs'), int):
            return ''
        n, total = (int(Fraction(str(share)) * fc['runs'] + Fraction(1, 2)), fc['runs'])
    return '<p class="ov-line fc-reach">The plan&#8217;s own day, %s, is reached in %s of the %s futures.</p>' % (esc(_day_of(row['plain_text'])), num(n), num(total))

def _how(ctx, fc):
    n = run_count(ctx, fc)
    many = '%s futures, each with its luck' % num(n) if n else 'Many futures, each with its luck'
    lens = (0.55, 0.8, 0.66, 0.92, 0.6)
    one = '<rect class="fc-plan" x="10" y="30" width="96" height="14" rx="3"/><line class="fc-own" x1="106" y1="20" x2="106" y2="54"/>'
    two = ''.join(('<rect class="fc-run" x="10" y="%d" width="%d" height="7" rx="2"/><circle class="fc-hd" cx="%d" cy="%.1f" r="3"/>' % (12 + i * 10, int(110 * f), 10 + int(110 * f), 15.5 + i * 10) for i, f in enumerate(lens)))
    pile = (1, 2, 4, 5, 3, 2, 1)
    three = ''.join(('<circle class="fc-hd" cx="%d" cy="%d" r="3"/>' % (30 + c * 10, 56 - h * 8) for c, k in enumerate(pile) for h in range(k))) + '<line class="fc-80" x1="78" y1="10" x2="78" y2="62"/><line class="fc-base" x1="20" y1="62" x2="110" y2="62"/>'
    steps = [('The plan: one finish day', one), (many, two), ('Where the dots pile up', three)]
    return '<ol class="fc-how">%s</ol>' % ''.join(('<li><svg viewBox="0 0 130 66" width="130" height="66" aria-hidden="true">%s</svg><span><b>%d</b> %s</span></li>' % (pic, i + 1, esc(words)) for i, (words, pic) in enumerate(steps)))

def _num_ok(v):
    return isinstance(v, (int, float)) and (not isinstance(v, bool))
LUCK_WORDS = {'pace': "people's pace", 'size': 'task sizes', 'returns': 'work sent back from review', 'review': 'review waits', 'merge': 'merge waits', 'answers': 'waits for answers', 'days_off': 'people away'}
LUCK_KINDS = ('size', 'returns', 'review', 'merge', 'answers', 'days_off', 'pace')

def _luck_word(kind):
    return LUCK_WORDS.get(str(kind), str(kind).replace('_', ' '))

def _share(v):
    return '%s%%' % _tenth(v * 100)

def _returns_said(plan, fc):
    sp = fc.get('spread') if isinstance(fc.get('spread'), dict) else {}
    source = sp.get('returns')
    if source not in ('measured', 'none', 'given'):
        return ''
    params = plan.get('parameters') or {}
    given = params.get('return_chance')
    measured = simulate_core.measured_return_share(params)
    if source == 'measured':
        return 'A review sends the work back %s: measured from the pace history, the share of hand-overs that came back.' % ('%s of the time' % _share(measured) if _num_ok(measured) else 'as often as measured')
    if source == 'none':
        if _num_ok(given) and given == 0:
            return 'No review sends work back in these futures: the share is set to 0.'
        if not isinstance(params.get('pace_history'), dict) or 'events' not in params['pace_history']:
            why = 'no pace history of events measures how often work comes back'
        elif _num_ok(measured):
            why = 'the pace history shows no task handed to review twice'
        else:
            why = 'the pace history holds no hand-over to review to measure it from'
        return 'No review sends work back in these futures: the plan works to paces, and a pace already holds the time spent on work sent back; %s.' % why
    on = fc.get('luck_on')
    if isinstance(on, (list, tuple)) and 'returns' not in on or (isinstance(on, dict) and (not on.get('returns'))):
        return 'No review sends work back in these futures: at most 0 returns a task.'
    usual = not _num_ok(given) or given == simulate_core.DEFAULT_RETURN_CHANCE
    return 'A review sends the work back %s of the time: %s.' % (_share(simulate_core.DEFAULT_RETURN_CHANCE if usual else given), 'the usual share, as the plan works to no pace that would hold it' if usual else 'the share the parameters give')

def _spread(fc, plan=None):
    sp = fc.get('spread') if isinstance(fc.get('spread'), dict) else None
    on = fc.get('luck_on')
    if sp is None and on is None:
        return ''
    bits = []
    if sp is not None:
        if sp.get('text'):
            bits.append(esc(str(sp['text']).rstrip('.') + '.'))
        elif sp.get('source') == 'history':
            weeks = sp.get('weeks')
            said = 'The spread comes from the team&#8217;s own measured weeks%s' % (' (%s)' % num(weeks) if isinstance(weeks, int) else '')
            shared = sp.get('shared')
            if _num_ok(shared):
                said += ', %s%% of it shared by the whole team' % _tenth(shared * 100 if shared <= 1 else shared)
            every = sp.get('redraw_weeks')
            if _num_ok(every) and every > 0:
                said += ', the pace drawn again every %s' % ('week' if every == 1 else '%s weeks' % _tenth(every))
            assumed = sp.get('assumed_for')
            if isinstance(assumed, list) and assumed:
                said += '; assumed for %s with too few weeks' % plural(len(assumed), 'person')
            bits.append(said + '.')
        elif sp.get('source'):
            bits.append('The spread is assumed, the same for everybody: too few clean weeks were measured to take it from the team&#8217;s own.')
    kinds_on, kinds_off = ([], [])
    if isinstance(on, dict):
        for k in sorted(on, key=natural_key):
            (kinds_on if on[k] else kinds_off).append(_luck_word(k))
    elif isinstance(on, (list, tuple)):
        kinds_on = [_luck_word(k) for k in on]
        kinds_off = [_luck_word(k) for k in LUCK_KINDS if k not in on]
    if kinds_on:
        bits.append('Luck played: %s.' % ', '.join((esc(k) for k in kinds_on)))
    if plan is not None:
        bits.append(esc(_returns_said(plan, fc)))
    left = list(kinds_off)
    left.append('new tasks arriving')
    bits.append('Not in it: %s.' % ', '.join((esc(k) for k in left)))
    return '<p class="ov-line fc-spread">%s</p>' % ' '.join((b for b in bits if b))

def _drivers(plan, fc):
    if not isinstance(fc.get('moved'), dict):
        return ''
    given = [dict(d, p80_minutes=d['mean_minutes']) for d in fc.get('drivers') or [] if isinstance(d, dict) and _num_ok(d.get('mean_minutes'))]
    if not given:
        return ''
    pd = (plan.get('axis') or {}).get('minutes_per_day') or 480

    def size(m):
        return '%s working day%s' % (_tenth(m / pd), '' if _tenth(m / pd) == '1' else 's') if m >= pd else '%s hour%s' % (_tenth(m / 60), '' if _tenth(m / 60) == '1' else 's')
    rows = [d for d in given if d['p80_minutes'] > 0 and _tenth(d['p80_minutes'] / 60) != '0']
    if not rows:
        return '<p class="ov-line">No kind of luck, played alone, moved the 8 of 10 day.</p>'
    top = max((d['p80_minutes'] for d in rows))
    out = []
    for d in rows:
        m = d['p80_minutes']
        out.append('<li><span class="fc-dl">%s</span><span class="fc-db"><i style="width:%d%%"></i></span><span class="fc-dv">+%s</span></li>' % (esc(d.get('label') or d.get('cause') or ''), max(2, int(100 * m / top)), esc(size(m))))
    return '<p class="ov-line">How much later each kind of luck, played alone, made the 8 of 10 day.</p><ul class="fc-drv">%s</ul>' % ''.join(out)

def _tenth(v):
    r = round(v, 1)
    return num(int(r)) if r == int(r) else '%.1f' % r
ROUTES = [('/', overview_page), ('/forecast', forecast_page)]
