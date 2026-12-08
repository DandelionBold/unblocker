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
from .web_core import Page, callout, card, copy_button, empty, href, href_task, jira_search, keys_text, link_person, link_task, num, pager, quote, square, state_pill, state_word, table, tabs
PER_PAGE = 50
CHAIN_ROWS = 40
SORTS = (('longest', 'Longest'), ('soonest', 'Starts soonest'), ('blocked', 'Most blocked'))
SCOPE = '.mp'

def _scoped(css, scope):
    out, i, n = ([], 0, len(css))

    def rules(text):
        got, j = ([], 0)
        while True:
            a = text.find('{', j)
            if a < 0:
                return ''.join(got)
            b = text.find('}', a)
            sels = []
            for s in text[j:a].split(','):
                s = s.strip()
                if not s:
                    continue
                if s.startswith('#tip'):
                    sels.append(s)
                elif s.startswith(':root'):
                    head, _, rest = s.partition(' ')
                    sels.append('%s %s %s' % (head, scope, rest) if rest else s)
                else:
                    sels.append('%s %s' % (scope, s))
            got.append('%s{%s}\n' % (','.join(sels), text[a + 1:b]))
            j = b + 1
    while i < n:
        m = css.find('@media', i)
        if m < 0:
            out.append(rules(css[i:]))
            break
        out.append(rules(css[i:m]))
        a = css.find('{', m)
        depth, b = (1, a + 1)
        while depth:
            depth += {'{': 1, '}': -1}.get(css[b], 0)
            b += 1
        out.append('%s{%s}\n' % (css[m:a].strip(), rules(css[a + 1:b - 1])))
        i = b
    return ''.join(out)
CSS = _scoped(brief.MAP_CSS, SCOPE) + '\n.main:has(.mp){max-width:none}\n.mp .tool{position:static;left:auto;transform:none;width:auto;margin:0}\n.mp .mapscroll{max-height:calc(100vh - 16rem);min-height:22rem}\n.mp .mapgrid{gap:var(--sp-lg)}\n@media (min-width:1000px){.mp .mapgrid{grid-template-columns:minmax(0,1fr) 380px}}\n@media (min-width:1600px){.mp .mapgrid{grid-template-columns:minmax(0,1fr) 440px}}\n.mp .legend{margin:0 0 var(--sp-sm)}\n.mp-go{margin:var(--sp-md) 0 0;font-size:var(--type-floor)}\n.mp-lead{margin:0;color:var(--ink2);font-size:var(--type-floor);max-width:var(--measure-lead)}\n.pt-lead{margin:0;font-size:var(--type-mid);max-width:var(--measure-lead)}\n.pt-f{display:flex;flex-wrap:wrap;gap:var(--sp-sm) var(--sp-lg);align-items:flex-end}\n.pt-f label{display:flex;flex-direction:column;gap:var(--sp-xs);font-size:var(--type-floor);color:var(--ink2)}\n.pt-f label.ck{flex-direction:row;align-items:center;color:var(--ink)}\n.pt-f select{font:var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-s) var(--sp-md)}\n.pt-c .kr{margin:0}\n.pt-dl{display:grid;grid-template-columns:auto 1fr;gap:var(--sp-xs) var(--sp-lg);margin:var(--sp-md) 0;\n  font-size:var(--type-floor)}\n.pt-dl dt{color:var(--ink2)}\n.pt-dl dd{margin:0;min-width:0}\n.pt-n{white-space:nowrap}\n.pt-w{color:var(--ink2);font-size:var(--type-floor)}\n.ln{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;row-gap:var(--sp-sm);min-width:12rem}\n.ln li{position:relative;padding:0 var(--sp-xs)}\n.ln li+li:not(.ln-x)::before,.ln li:not(:last-child):not(.ln-x)::after{content:"";position:absolute;top:9px;\n  border-top:var(--bw-hair) solid var(--ink2);z-index:0}\n.ln li+li:not(.ln-x)::before{left:0;right:50%}\n.ln li:not(:last-child):not(.ln-x)::after{left:50%;right:0}\n.pt-c{min-width:min(30rem,72vw)}\n.ln a{position:relative;z-index:1;display:flex;flex-direction:column;align-items:center;gap:2px;\n  min-width:4.6rem;text-decoration:none;color:var(--ink);font:var(--type-floor)/1.2 var(--mono)}\n.ln a:hover span{text-decoration:underline}\n.ln svg{display:block;background:var(--card)}\n.ln .ln-x{align-self:flex-start;color:var(--ink2);font:var(--type-floor)/1.2 var(--sans);padding-top:2px}\n.pt-cp{margin-top:var(--sp-xs);display:flex;flex-wrap:wrap;gap:var(--sp-xs) var(--sp-sm);align-items:center}\n.pt-cp details.cp-x{flex:0 1 auto}\n.mp-go .cpw{margin-left:var(--sp-sm)}\n'
JS = "document.addEventListener('DOMContentLoaded',function(){\nif(!document.querySelector('.mp'))return;\n" + brief.TOOL_SCRIPT + '\n(function(){\n"use strict";\nvar mp=document.querySelector(\'.mp\'),card=document.getElementById(\'inspect\');\nfunction a(t,h){var e=document.createElement(\'a\');e.href=h;e.textContent=t;return e;}\nfunction addLink(){\n  if(!card||card.querySelector(\'.mp-go\'))return;\n  var key=card.querySelector(\'.ikey\');if(!key)return;\n  var p=document.createElement(\'p\');p.className=\'mp-go\';\n  var ph=card.querySelector(\'.relh.path\');\n  if(ph){p.appendChild(a(\'See every path on the Paths page\',\'/paths\'));\n    var ks=[].map.call(card.querySelectorAll(\'.relh.path + ul.rel .k\'),function(e){return e.textContent;});\n    p.appendChild(cp(ks.map(function(k){return (k+\'  \'+(T[k]||\'\')).replace(/\\s+$/,\'\');}).join(\'\\n\'),\n      \'Copy its keys\',\'Copied the path\'));}\n  else{p.appendChild(a(\'Open \'+key.textContent+\' on its own page\',\'/tasks/\'+encodeURIComponent(key.textContent)));\n    p.appendChild(cp(key.textContent,\'Copy \'+key.textContent,\'Copied \'+key.textContent));}\n  var x=card.querySelector(\'[data-clear]\');card.insertBefore(p,x);}\n/* a copy button the shell\'s own copy script answers (it listens on the whole page) */\nvar T={};try{var md=JSON.parse(document.getElementById(\'mapdata\').textContent);\n  md.k.forEach(function(k,n){T[k]=String(md.t[n]||\'\').split(/\\s+/).join(\' \').trim();});}catch(e){}\nfunction cp(text,word,said){var w=document.createElement(\'span\');w.className=\'cpw\';\n  var b=document.createElement(\'button\');b.className=\'cp\';b.type=\'button\';b.textContent=word;\n  b.setAttribute(\'data-copy\',text);b.setAttribute(\'data-said\',said);\n  var l=document.createElement(\'span\');l.className=\'vh\';l.setAttribute(\'role\',\'status\');\n  l.setAttribute(\'aria-live\',\'polite\');w.appendChild(b);w.appendChild(l);return w;}\nif(card&&window.MutationObserver)new MutationObserver(addLink).observe(card,{childList:true});\n/* every chip counts what pressing it would show, given what is already chosen; the state tabs\n   list the chosen person\'s (or everyone\'s) tasks in that state, a page at a time */\nvar MD=null;try{MD=JSON.parse(document.getElementById(\'mapdata\').textContent);}catch(e){}\nvar LOW=MD?MD.k.map(function(k,n){return (k+\' \'+MD.t[n]).toLowerCase();}):[],SHOWN={},PAGE=50;\nvar CLS={ready:\'r\',doing:\'d\',review:\'v\',waiting:\'w\'};\nfunction th(n){return String(n).replace(/\\B(?=(\\d{3})+(?!\\d))/g,\',\');}\nfunction chosen(){var w=document.querySelector(\'#whochips .chip.on\'),s=document.querySelector(\'#statechips .chip.on\'),\n  f=document.getElementById(\'mapfind\');\n  return {who:w?+w.getAttribute(\'data-who\'):-1,st:s?s.getAttribute(\'data-state\')||\'\':\'\',\n    q:f?f.value.trim().toLowerCase():\'\'};}\nfunction hits(who,st,q){var out=[];if(!MD)return out;\n  for(var n=0;n<MD.k.length;n++){if((who<0||MD.o[n]===who)&&(!st||MD.s[n]===st)&&(!q||LOW[n].indexOf(q)>=0))out.push(n);}\n  return out;}\nfunction setN(chip,n){var s=chip.querySelector(\'.n\');\n  if(!s){s=document.createElement(\'span\');s.className=\'n\';chip.appendChild(s);}s.textContent=th(n);}\nfunction fillState(st,c){var ul=document.getElementById(\'rows-\'+st);if(!ul)return;\n  var ns=hits(c.who,st,c.q),cap=SHOWN[st]||PAGE;ul.textContent=\'\';\n  ns.slice(0,cap).forEach(function(n){var li=document.createElement(\'li\');li.setAttribute(\'data-i\',n);\n    if(MD.o[n]>=0)li.style.setProperty(\'--who\',MD.c[MD.o[n]]);\n    var i=document.createElement(\'i\');i.className=\'sq \'+CLS[st];li.appendChild(i);\n    var b=document.createElement(\'b\');b.textContent=MD.k[n];li.appendChild(b);\n    var t=document.createElement(\'span\');t.textContent=MD.t[n];li.appendChild(t);\n    var o=document.createElement(\'span\');o.className=\'opens\';o.textContent=MD.o[n]>=0?MD.p[MD.o[n]]:\'nobody yet\';\n    li.appendChild(o);ul.appendChild(li);});\n  var word={doing:\'started\',review:\'in review\',waiting:\'blocked\'}[st];\n  var lead=document.getElementById(\'lead-\'+st);\n  if(lead)lead.textContent=th(ns.length)+\' task\'+(ns.length===1?\'\':\'s\')+(c.who>=0?\' of \'+MD.p[c.who]:\'\')\n    +\' \'+word+(c.q?\', matching the search\':\'\')+(ns.length>cap?\'; the first \'+th(cap)+\' shown\':\'\')+\':\';\n  var cps=document.getElementById(\'cp-\'+st);\n  if(cps){cps.textContent=\'\';if(ns.length){var keys=ns.map(function(n){return MD.k[n];});\n    cps.appendChild(cp(ns.map(function(n){return (MD.k[n]+\'  \'+(T[MD.k[n]]||\'\')).replace(/\\s+$/,\'\');}).join(\'\\n\'),\n      \'Copy these \'+th(ns.length),\'Copied \'+th(ns.length)+\' tasks\'));\n    cps.appendChild(cp(\'key in (\'+keys.join(\', \')+\')\',\'Copy as a tracker search\',\'Copied the tracker search\'));}}\n  var more=document.getElementById(\'more-\'+st);\n  if(more){more.textContent=\'\';if(ns.length>cap){var m=document.createElement(\'button\');m.className=\'chip\';\n    m.type=\'button\';m.setAttribute(\'data-more\',st);m.textContent=\'Show \'+th(Math.min(PAGE,ns.length-cap))+\' more\';\n    more.appendChild(m);}}}\nfunction recount(){if(!MD)return;var c=chosen();\n  [].forEach.call(document.querySelectorAll(\'#whochips .chip\'),function(b){\n    setN(b,hits(+b.getAttribute(\'data-who\'),c.st,c.q).length);});\n  [].forEach.call(document.querySelectorAll(\'#statechips .chip\'),function(b){\n    setN(b,hits(c.who,b.getAttribute(\'data-state\')||\'\',c.q).length);});\n  [\'doing\',\'review\',\'waiting\'].forEach(function(st){\n    var n=document.getElementById(\'n-\'+st);if(n)n.textContent=th(hits(c.who,st,c.q).length);fillState(st,c);});}\ndocument.addEventListener(\'click\',function(e){\n  var m=e.target.closest&&e.target.closest(\'[data-more]\');\n  if(m){var st=m.getAttribute(\'data-more\');SHOWN[st]=(SHOWN[st]||PAGE)+PAGE;fillState(st,chosen());return;}\n  if(e.target.closest&&e.target.closest(\'#whochips .chip,#statechips .chip\')){SHOWN={};recount();}});\nvar fd=document.getElementById(\'mapfind\');if(fd)fd.addEventListener(\'input\',function(){SHOWN={};recount();});\nrecount();\nfunction press(e){if(e)e.dispatchEvent(new MouseEvent(\'click\',{bubbles:true}));}\nvar t=mp.getAttribute(\'data-pick-task\'),pa=mp.getAttribute(\'data-pick-path\');\nif(t!==null){var r=document.querySelector(\'#dots rect[data-i="\'+t+\'"]\');press(r);\n  var box=document.querySelector(\'.mapscroll\');\n  if(r&&box){box.scrollLeft=Math.max(0,+r.getAttribute(\'x\')-box.clientWidth/2);\n    box.scrollTop=Math.max(0,+r.getAttribute(\'y\')-box.clientHeight/2);}}\nelse if(pa!==null){press(document.querySelector(\'[data-tab="paths"]\'));\n  press(document.querySelector(\'#pathrows [data-path="\'+pa+\'"]\'));}\n})();\n});\n'

def _lane(ctx, keys, limit=None):
    graph = ctx.plan['graph']['tasks']
    shown = keys if limit is None else keys[:limit]
    items = []
    for k in shown:
        st = ctx.states.get(k)
        items.append('<li><a href="%s" title="%s"><svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">%s</svg><span>%s</span><span class="vh">%s</span></a></li>' % (href_task(k), esc(' '.join(str((graph.get(k) or {}).get('title') or '').split())[:120]), square(st, 1, 1, 16), esc(k), esc(', ' + state_word(st).lower())))
    if len(keys) > len(shown):
        items.append('<li class="ln-x">and %s more</li>' % num(len(keys) - len(shown)))
    return '<ol class="ln" aria-label="%s">%s</ol>' % (esc('%s tasks in order' % num(len(keys))), ''.join(items))
TAB_STATES = (('doing', 'Started'), ('review', 'In review'), ('waiting', 'Blocked'))

def chip_counts(ctx, who=None, state=''):
    sched = ctx.plan['schedule']['tasks']
    rows = [((sched.get(k) or {}).get('owner'), ctx.states[k]) for k in ctx.open]
    per = {p: sum((1 for o, s in rows if o == p and (not state or s == state))) for p in ctx.people.devs}
    per[''] = sum((1 for _o, s in rows if not state or s == state))
    mine = [(o, s) for o, s in rows if who is None or o == who]
    by = {s: sum((1 for _o, x in mine if x == s)) for s, _w in brief.STATES}
    by[''] = len(mine)
    return (per, by)

def tool_bar(ctx):
    people = ctx.people
    per, by = chip_counts(ctx)
    who = ['<button class="chip on" data-who="-1">Everyone<span class="n">%s</span></button>' % num(per[''])]
    for n, pid in enumerate(people.devs):
        who.append('<button class="chip" data-who="%d" style="%s"><span class="gl" aria-hidden="true">%s</span>%s<span class="n">%s</span></button>' % (n, people.style(pid), esc(people.glyph(pid)), esc(pid), num(per[pid])))
    kinds = ['<button class="chip on" data-state="">All states<span class="n">%s</span></button>' % num(by[''])]
    for state, said in brief.STATES:
        kinds.append('<button class="chip" data-state="%s"><i class="sq %s"></i>%s<span class="n">%s</span></button>' % (state, brief.SQ_CLASS[state], esc(said[:1].upper() + said[1:]), num(by[state])))
    return '<div class="toolbar"><input id="mapfind" type="search" placeholder="Find a task: its key or a word" aria-label="Find a task by its key or a word of its title"><div class="chips" id="whochips">%s</div><div class="chips" id="statechips">%s</div><div class="zoom"><button class="chip" data-zoom="-1" aria-label="Smaller squares">&#8722;</button><button class="chip" data-zoom="1" aria-label="Bigger squares">+</button></div></div>' % (''.join(who), ''.join(kinds))

def _state_tabs(ctx):
    _per, by = chip_counts(ctx)
    out = []
    for st, word in TAB_STATES:
        out.append(('<button class="tab" role="tab" aria-selected="false" data-tab="%s">%s<span class="n" id="n-%s">%s</span></button>' % (st, esc(word), st, num(by[st])), '<div class="pane" data-pane="%s" hidden><p class="listlead" id="lead-%s">%s</p><div class="pt-cp" id="cp-%s"></div><ul class="canlist" id="rows-%s"></ul><p id="more-%s"></p></div>' % (st, st, esc('%s tasks %s.' % (num(by[st]), word.lower())), st, st, st)))
    return out

def _map_path(n):
    return '/map?path=' + quote(str(n))

def _int(text):
    try:
        return int(str(text).strip())
    except ValueError:
        return None

def map_page(ctx):
    plan, people = (ctx.plan, ctx.people)
    svg, index = ctx.memo('map_space', lambda: brief._space(plan, people))
    if not svg:
        return Page('Map', empty('Nothing to draw', 'Every task is finished, so no task waits for another. Add open tasks on the Data page and read the file again.', '<a href="/data">Go to Data</a>'), subtitle='What is connected to what.', active='map')
    data = ctx.memo('map_data', lambda: brief._tool_data(plan, people, index))
    where = ctx.memo('map_where', lambda: {k: i for i, k in enumerate(index)})
    paths = brief.team_paths(plan, people)
    chain = brief.team_chain(plan, index)
    note, attr = ('', '')
    want = ctx.query.get('task')
    pick = ctx.query.get('path')
    if want:
        if want in where:
            attr = ' data-pick-task="%d"' % where[want]
        else:
            note = callout('info', '', html='%s is not on the map: only open tasks are drawn. %s says what state it is in.' % (esc(want), link_task(want)))
    elif pick not in (None, ''):
        n = _int(pick)
        if n is not None and (0 <= n < len(paths) or (n == -1 and chain)):
            attr = ' data-pick-path="%d"' % n
        else:
            note = callout('info', 'There is no path %s. The Paths page lists every one.' % pick)
    counts = plan.get('counts') or {}
    left_out = (counts.get('input') or len(index)) - len(index)
    lead = '%s %s drawn, one square each, laid out left to right by how much comes before them; a line joins a task to one it waits for. Press a square to see what it waits for and what it opens.' % (num(len(index)), 'open task is' if len(index) == 1 else 'open tasks are')
    if left_out > 0:
        lead += ' %s finished, cancelled or outside the team %s not drawn.' % (num(left_out), 'task is' if left_out == 1 else 'tasks are')
    body = '%s<div class="mp"%s><p class="mp-lead">%s</p><div class="tool">%s%s<div class="mapgrid"><div class="mapmain"><div class="scroller mapscroll" tabindex="0" role="group" aria-label="%s">%s</div><p class="note" id="mapcount"></p></div><aside class="inspect" aria-label="The task or path you picked"><div id="inspect" aria-live="polite"><p class="hint">Press any square to see the task: what state it is in, who holds it, what it waits for and what it opens.</p></div><div class="tabs" role="tablist" aria-label="Lists beside the map"><button class="tab on" role="tab" aria-selected="true" data-tab="start">Can start now</button>%s<button class="tab" role="tab" aria-selected="false" data-tab="paths">Paths<span class="n">%s</span></button></div><div class="pane" data-pane="start"><p class="listlead" id="startlead"></p><ul class="canlist" id="startrows"></ul></div>%s<div class="pane" data-pane="paths" hidden><p class="listlead" id="pathlead"></p><p class="note">%s</p><ul class="canlist pathrows" id="pathrows"></ul></div></aside></div></div>%s</div>' % (note, attr, esc(lead), tool_bar(ctx), brief._square_key(), esc('Every open task and every link between them. Scrolls both ways.'), svg, ''.join((t for t, _p in _state_tabs(ctx))), num(len(paths)), ''.join((p for _t, p in _state_tabs(ctx))), esc(brief.PATH_SAID), data)
    return Page('Map', body, subtitle='What is connected to what.', active='map', actions='<a class="btn" href="/paths">Every path as a list</a>')

def _rows(ctx):
    plan, people = (ctx.plan, ctx.people)
    sched = plan['schedule']['tasks']
    nth, out = ({}, [])
    for i, (pid, path) in enumerate(brief.team_paths(plan, people)):
        nth[pid] = nth.get(pid, 0) + 1
        off, others = brief.path_waits(plan, pid, path, ctx.open)
        first = sched.get(path[0]) or {}
        out.append({'i': i, 'pid': pid, 'n': nth[pid], 'path': path, 'off': off, 'others': others, 'start': first.get('start'), 'start_text': first.get('start_text') or '', 'can': ctx.states.get(path[0]) in ('ready', 'doing')})
    return out

def _chain(ctx):
    graph = ctx.plan['graph']['tasks']
    keys = [k for k in ((ctx.plan.get('cpm') or {}).get('critical_paths') or [[]])[0] or [] if k in ctx.open]
    if len(keys) < 2:
        return ''
    sched = ctx.plan['schedule']['tasks']
    holders = []
    for k in keys:
        who = (sched.get(k) or {}).get('owner')
        if who and who not in holders:
            holders.append(who)
    said = '%s tasks, each waiting for the one before, across people. No number of people ends the plan before this chain does.' % num(len(keys))
    first, last = (sched.get(keys[0]) or {}, sched.get(keys[-1]) or {})
    facts = [('It starts with', link_task(keys[0], graph[keys[0]].get('title')) + ' ' + state_pill(ctx.states.get(keys[0]))), ('Held by', ', '.join((link_person(ctx.people, p) for p in holders)) or 'nobody yet'), ('Last task finishes', esc(last.get('done_text') or '') or 'not placed')]
    if first.get('start_text'):
        facts.insert(1, ('First task starts', esc(first['start_text'])))
    copies = '<div class="pt-cp">%s%s</div>' % (copy_button(keys_text(ctx.plan, keys), 'Copy its %s tasks' % num(len(keys)), 'Copied the longest chain'), copy_button(jira_search(keys), 'Copy as a tracker search', 'Copied the longest chain as a tracker search'))
    body = '<p class="pt-lead">%s</p><dl class="pt-dl">%s</dl><div class="pt-c">%s</div>%s' % (esc(said), ''.join(('<dt>%s</dt><dd>%s</dd>' % (esc(a), b) for a, b in facts)), _lane(ctx, keys, limit=CHAIN_ROWS), copies)
    return card("The plan's longest chain", body, actions='<a class="btn" href="%s">Show on the map</a>' % _map_path(-1))

def paths_page(ctx):
    people = ctx.people
    q = ctx.query
    rows = ctx.memo('path_rows', lambda: _rows(ctx))
    total, can = (len(rows), sum((1 for r in rows if r['can'])))
    who = q.get('who') or ''
    who = who if who in people.devs else ''
    sort = q.get('sort') if q.get('sort') in dict(SORTS) else 'longest'
    only = q.get('start') == '1'
    got = [r for r in rows if (not who or r['pid'] == who) and (not only or r['can'])]
    big = 1 << 60
    if sort == 'soonest':
        got.sort(key=lambda r: (r['start'] if r['start'] is not None else big, r['i']))
    elif sort == 'blocked':
        got.sort(key=lambda r: (-r['off'], -r['others'], r['i']))
    else:
        got.sort(key=lambda r: (-len(r['path']), r['i']))
    pages = max(1, -(-len(got) // PER_PAGE))
    page = min(max(_int(q.get('page') or '1') or 1, 1), pages)
    shown = got[(page - 1) * PER_PAGE:page * PER_PAGE]
    lead = "A path is a run of one person's tasks in which each waits for the one before, so they can work straight down it. There %s %s, and %s of them can be started today or already %s." % ('is' if total == 1 else 'are', '1 path' if total == 1 else '%s paths' % num(total), num(can), 'is' if can == 1 else 'are')
    keep = {'who': who or None, 'start': '1' if only else None}
    sort_tabs = tabs([(s, w, href('/paths', sort=None if s == 'longest' else s, **keep)) for s, w in SORTS], sort, label='Sort the paths')
    opts = ['<option value="">Everyone</option>'] + ['<option value="%s"%s>%s</option>' % (esc(p), ' selected' if p == who else '', esc(p)) for p in sorted(people.devs, key=natural_key)]
    form = '<form class="pt-f" method="get" action="/paths"><label>Person<select name="who">%s</select></label><label class="ck"><input type="checkbox" name="start" value="1"%s> Only paths whose first task can start or is started</label>%s<button class="btn" type="submit">Show</button></form>' % (''.join(opts), ' checked' if only else '', '<input type="hidden" name="sort" value="%s">' % sort if sort != 'longest' else '')
    body = ['<p class="pt-lead">%s</p>' % esc(lead), _chain(ctx), form, sort_tabs]
    if not got:
        if total:
            body.append(empty('No path matches', 'Widen the filter: pick everyone, or show paths that cannot start yet.', '<a href="/paths">Show every path</a>'))
        else:
            body.append(empty('Nobody has a path yet', 'No task waits for another task of the same person. Paths appear when one person holds tasks that wait for each other; the Map shows how the tasks link.', '<a href="/map">Open the map</a>'))
    else:
        trs = []
        for r in shown:
            trs.append([link_person(people, r['pid']), '<span class="pt-n">Path %d</span>' % r['n'], num(len(r['path'])), '<div class="pt-c">%s<div class="pt-cp">%s</div></div>' % (_lane(ctx, r['path']), copy_button(keys_text(ctx.plan, r['path']), 'Copy its keys', 'Copied path %d of %s' % (r['n'], r['pid']))), esc(brief._wait_words(r['off'], r['others'])), esc(r['start_text']) or ('in review' if ctx.states.get(r['path'][0]) == 'review' else 'not placed'), '<a href="%s">show on the map</a>' % _map_path(r['i'])])
        what = '%s of %s paths' % (num(len(got)), num(total)) if len(got) != total else '%s paths' % num(total)
        body.append(table('Paths, %s' % what, ['Person', 'Path', 'Tasks', 'Its tasks in order', 'Off the path', 'First task starts', 'Map'], trs, num=(2,), wrap=(3, 4)))
        body.append(pager(page, pages, '/paths', total=len(got), word='paths', sort=None if sort == 'longest' else sort, **keep))
    return Page('Paths', ''.join((b for b in body if b)), active='paths', subtitle='Which runs of work can a person go straight down?', actions='<a class="btn" href="/map">Open the map</a>')
ROUTES = [('/map', map_page), ('/paths', paths_page)]
