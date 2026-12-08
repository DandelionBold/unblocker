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
import re
from fractions import Fraction
from . import address_text, credit_text, design, score_core
from .calendar_core import make_axis, make_person_calendar, round_half_up
from .report import GAP, People, Scale, _and_list, _axis_across, _busy_words, _cause_words, _cell, _chain_badge, _chart, _day_of, _days_word, _fold, _folds_head, _forecast_strip, _gap, _key, _num, _people_word, _percentiles, _plain_date_words, _say, _stop, _svg, _table, _worst_words, esc, fit, percent, text_width
from .schedule_core import available_minutes
from .shapes import natural_key
from .text_core import days_text, hours_text, plural
QUEUE_ROWS = 5
NAMED_TASKS = 20
TOP_TASKS = 10
TOP_BLOCKERS = 3
PROBLEM_LINES = 20
TITLE_PX = 260
WINDOW_DAYS = 20
MARK, PITCH = (8, 10)
BAND_TALL = 10
DEPTH_GAP = 4
STATES = (('ready', 'can start now'), ('doing', 'started'), ('review', 'in review, not merged yet'), ('waiting', 'blocked by another open task'))
SQ_CLASS = {'ready': 'r', 'doing': 'd', 'review': 'v', 'waiting': 'w'}
PATH_SAID = "A path is a run of one person's tasks in which each task waits for the one before, so they can work straight down it. Every task is on one path at most, the longest taken first. Press a path to light its tasks in every picture."
STATE_WORDS = {'doing': 'under way', 'ready': 'nothing open before it, so it could start now', 'review': 'written, waiting for a reviewer or to be merged', 'waiting': 'blocked: another open task comes before it'}
SUBMAP_TASKS = 12
SUBMAP_OPENS = 3
NODE_W, NODE_H = (86, 26)
LANE_GUTTER = 62
ROOM_SHARE = 2
WHAT_HAPPENED = {'W_UNKNOWN_LINK': 'a task was written as depending on something that is not in the list at all, so the link was not used', 'W_CANCELLED_LINK': 'a task was written as depending on something cancelled, so the link was dropped', 'W_DUP_LINK': 'the same link was written more than once, so it was counted once', 'W_OUTSIDE_LINK': 'work from outside the team was given a dependency of its own, which the plan does not follow', 'W_BLOCKER_NO_DATE': 'work from outside the team has no expected day, so the plan takes it as ready on the first day', 'W_STARTED_BEFORE_BLOCKER': 'a task is already started although something it waits on is not finished, and the plan does not wait', 'W_DUE_AT_RISK': 'a day the team promised is not reached by the plan', 'W_NO_OWNER': 'a task is already started and nobody is named as holding it', 'W_ASSIGNEE_NOT_DEVELOPER': 'a task names somebody who is not one of the developers', 'W_ASSIGNEE_WRONG_TRACK': 'a task names somebody who does not work on that kind of work', 'W_SPLIT_TOO_MANY_PARTS': 'a task would have been cut into more pieces than the settings allow', 'W_NO_TASKS': 'there is no open task to plan'}

def _strong(text):
    return '<strong>%s</strong>' % esc(text)

def _count(n, word):
    return '%s %s' % (_num(n), word if n == 1 else word + 's')

def _maybe_num(n):
    return None if n is None else _num(n)

def link_ledger(plan):
    declared = sum((len(t.get('depends_on') or []) for t in plan.get('tasks_in') or []))
    kept = sum((len(g.get('preds') or []) for g in plan['graph']['tasks'].values()))
    return {'declared': declared, 'kept': kept}

def problem_rows(plan):
    seen = {}
    for p in plan.get('problems') or []:
        code = p.get('code')
        if code not in seen:
            seen[code] = {'code': code, 'count': 0, 'text': p.get('text') or ''}
        seen[code]['count'] += 1
    rows = sorted(seen.values(), key=lambda r: (-r['count'], str(r['code'])))
    return [(WHAT_HAPPENED.get(r['code']), r['count'], _first_sentence(r['text'])) for r in rows]

def _first_sentence(text):
    text = str(text)
    cut = text.find('. ')
    if cut < 0 or cut > 200:
        return text if len(text) <= 200 else text[:199].rstrip() + '…'
    return text[:cut + 1] + ' …'

def _review_words(plan):
    rows = ((plan.get('bottlenecks') or {}).get('people') or {}).get('reviewers') or []
    if not rows:
        return 'No reviewer is kept in this plan. Review costs nobody any time in these numbers, so the dates are optimistic by however long review really takes.'
    top = max((r['load'] for r in rows))
    stage = next((s for s in (plan.get('bottlenecks') or {}).get('stages') or [] if s.get('stage') == 'reviewers'), None)
    waited = (stage or {}).get('parts_waited') or 0
    tail = '' if not waited else ' %s waited for a free reviewer, and that waiting cost the longest chain %s.' % (plural(waited, 'piece'), stage.get('cost_days') or 'no time')
    return '%s in the plan, and the busiest of them is at %d%% of their time.%s' % (plural(len(rows), 'reviewer'), top, tail)

def _ladder(index, sid, eyebrow, question, answer, because, small=True, rungs=''):
    tag = 'h1' if index == 0 else 'h2'
    return '<section id="%s" aria-labelledby="q%d"><p class="eyebrow">%s</p><%s class="q" id="q%d">%s</%s><p class="a%s">%s</p>%s%s</section>' % (sid, index, esc(eyebrow), tag, index, esc(question), tag, ' small' if small else '', answer, '<p class="because">%s</p>' % because if because else '', rungs)

def _q_trust(plan):
    problems = plan.get('problems') or []
    rows = problem_rows(plan)
    ledger = link_ledger(plan)
    counts = plan['counts']
    if not problems:
        answer = 'Nothing'
        because = 'The plan noticed nothing at all: every task it was given had what it needed, and no link was dropped.'
        body = ''
    else:
        answer = '%s <span class="unit">%s the plan noticed</span>' % (_num(len(problems)), 'thing' if len(problems) == 1 else 'things')
        because = 'The plan noticed %s %s, of %s. Each row below says what the plan did about that kind, and they are the first thing to read beside the date above.' % (_strong(_num(len(problems))), 'thing' if len(problems) == 1 else 'things', plural(len(rows), 'kind'))
        head = [('What the plan found, and what it did about it', False, True), ('Times', True, False)]
        table_rows = []
        for words, count, text in rows:
            said = words if words else 'for example: %s' % text
            table_rows.append(('%s%s' % (_cell(None, wrap=True, node=_say(said)), _cell(_num(count), num=True)), False, said))
        body = _table('What the plan noticed', head, table_rows)
        body += '<p class="note">A count in this table is of rows the page itself matched, so a nought in it is a real nought. Where the plan has no number at all the page prints a dash and says so.</p>'
    if not ledger['declared']:
        body += '<p class="prose">No task in this input was written as depending on another, so nothing in the plan waits on anything inside the team.</p>'
    elif ledger['kept'] == ledger['declared']:
        body += '<p class="prose">Every one of the %s dependencies written on these tasks is used by the plan: none was dropped.</p>' % _strong(_num(ledger['declared']))
    else:
        body += '<p class="prose">%s of the %s dependencies written on these tasks are the ones the plan used — %s%%. Why each of the others was not used is in the list above; the page does not guess at a share it cannot add up.</p>' % (_strong(_num(ledger['kept'])), _num(ledger['declared']), percent(Fraction(ledger['kept'], ledger['declared'])))
    squashed = sorted({k for pr in problems if pr.get('code') == 'W_UNKNOWN_LINK' for k in (pr.get('keys') or [])[1:] if ' ' in str(k) or ',' in str(k)})
    if squashed:
        body += _stop('cell', '%s of the names the plan could not find hold a space or a comma, so they look like several keys written into one cell: %s. A cell lists dependencies separated by a semicolon; written any other way the whole cell is read as one name and every link in it is dropped. Until that is fixed this plan holds far fewer links than the input meant, and every date and every order on this page follows from the links it kept.' % (_count(len(squashed), 'name'), ', '.join(squashed[:3])))
    if counts['outside']:
        body += '<p class="prose">%s of the %s %s from outside the team.</p>' % (_strong(_num(counts['outside'])), _count(counts['input'], 'task'), 'comes' if counts['outside'] == 1 else 'come')
    else:
        body += '<p class="prose">Nothing in this plan comes from outside the team, so no date here depends on anybody who is not on it.</p>'
    late = [p for p in problems if p.get('code') == 'W_DUE_AT_RISK']
    if late:
        body += _stop('late', '%s: a day the team promised is not reached by this plan. %s' % (_count(len(late), 'task'), late[0]['text']))
    stops = [p for p in problems if p.get('code') == 'W_STARTED_BEFORE_BLOCKER']
    if stops:
        more = ' and %s more like it' % _num(len(stops) - 1) if len(stops) > 1 else ''
        body += _stop('stop', '%s already started although something it waits on is not finished, and the plan does not wait for it. %s%s' % (_count(len(stops), 'task'), stops[0]['text'], more), warn=False)
    if problems:
        lines = ''.join(('<li>%s</li>' % _say(p['text']) for p in problems[:PROBLEM_LINES]))
        body += _folds_head()
        body += _fold('f-problems', 'Everything the plan noticed, in its own words', '%s %s in all; the first %s here, all of them in plan.json.' % (_num(len(problems)), 'line' if len(problems) == 1 else 'lines', _num(min(PROBLEM_LINES, len(problems)))), '<ul class="ol">%s</ul>' % lines)
    return _ladder(5, 'b5', 'The input', 'How much can these dates be trusted?', answer, because, rungs=body)

def task_states(plan):
    graph = plan['graph']['tasks']
    open_ = {k for k, v in graph.items() if v.get('kind') == 'open'}
    out = {}
    for k in open_:
        state = graph[k].get('state')
        if state in ('mine', 'returned'):
            out[k] = 'doing'
        elif state in ('with_reviewer', 'accepted'):
            out[k] = 'review'
        elif [q for q in graph[k].get('preds') or [] if q in open_]:
            out[k] = 'waiting'
        else:
            out[k] = 'ready'
    return (out, open_)

def state_counts(plan, people):
    states, open_ = task_states(plan)
    sched = plan['schedule']['tasks']
    per = {pid: {s: 0 for s, _w in STATES} for pid in people.devs}
    total = {s: 0 for s, _w in STATES}
    for k in open_:
        total[states[k]] += 1
        who = (sched.get(k) or {}).get('owner')
        if who in per:
            per[who][states[k]] += 1
    return (per, total)

def _q_stuck(plan):
    bn = plan.get('bottlenecks') or {}
    stages = bn.get('stages') or []
    fix = bn.get('fix') or {}
    if not stages:
        return _ladder(6, 'b6', 'The flow', 'What is stuck, and what fixes it?', _gap(), 'No kind of waiting is kept in this plan, so the page cannot say what is stuck.')
    costs = [Fraction(str(s['cost_days'])) for s in stages if s.get('cost_days') is not None]
    if costs and max(costs) <= 0:
        answer = 'Nothing'
        because = 'Not one of the %s the plan watches for costs the chain that decides the end a single day: nothing in this plan is stuck.' % ('one kind of waiting' if len(stages) == 1 else '%s kinds of waiting' % _num(len(stages)))
    else:
        answer = esc(stages[0]['label'])
        because = _worst_words(plan)
    rows = []
    for s in stages:
        largest = s.get('largest') or {}
        rows.append((_cell(s['label'], wrap=True) + _cell(s.get('cost_days'), num=True) + _cell(_maybe_num(s.get('parts_waited')), num=True) + _cell(largest.get('key')) + _cell(largest.get('hours'), num=True), False, s['label']))
    body = _table('The kinds of waiting', [('What is waited for', False, True), ('Costs the chain (days)', True, False), ('Pieces that waited', True, False), ('The longest one', False, False), ('That one (h)', True, False)], rows, gaps=True)
    tried = fix.get('tried') or []
    if fix.get('text'):
        best = fix.get('change_text')
        cards = []
        for row in tried:
            is_best = row.get('change_text') == best and (row.get('gain') or 0) > 0
            gain = row.get('gain') or 0
            cards.append('<div class="fix%s"><h3>%s</h3><p class="price">%s</p><p>%s</p></div>' % (' best' if is_best else '', esc(row['change_text']), esc('%s sooner' % _days_word(row['gain_days'])) if gain > 0 else 'no day sooner', esc('The plan then ends %s.' % row['end_text'])))
        body += '<div class="fixes">%s</div>' % ''.join(cards)
        said = fix['text']
        if len(tried) == 1 and said.startswith('None of these changes ends'):
            said = 'That change does not end the plan sooner' + said[len('None of these changes ends the plan sooner'):]
        body += '<p class="because">%s</p>' % _say(said)
    else:
        body += '<p class="because quiet">%s</p>' % esc('The plan ran no change of its own against this board, so there is no measured fix to show. Nothing is guessed at here.')
    body += '<p class="prose">%s</p>' % esc(_review_words(plan))
    blockers = bn.get('blockers') or []
    if blockers:
        lines = ''.join(('<li>%s</li>' % _say(b['text']) for b in blockers[:TOP_BLOCKERS]))
        body += '<p class="prose">The plan waits on %s from outside the team. The %s it ranked highest:</p><ul class="ol">%s</ul>' % (_strong(_count(len(blockers), 'thing')), _num(min(TOP_BLOCKERS, len(blockers))), lines)
    return _ladder(6, 'b6', 'The flow', 'What is stuck, and what fixes it?', answer, because, rungs=body)
SCREENS = (('b1', '1', 'Lands'), ('b2', '2', 'Trust'), ('b3', '3', 'Idle'), ('b4', '4', 'Next'), ('b5', '5', 'Room'), ('b6', '6', 'Stuck'))
MAP_CSS = '\n.chips{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 6px}\n.chip{font:inherit;font-size:var(--type-floor);padding:5px 11px;border-radius:999px;\n  border:1px solid var(--rule2);background:var(--card);color:var(--ink);cursor:pointer}\n.chip .gl{color:var(--who);margin-right:6px}\n.chip.on{border-color:var(--ink);background:var(--sunk);font-weight:600}\n@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .chip{background:var(--card)}}\n#b3 .cards{display:grid;gap:18px;grid-template-columns:minmax(0,1fr);position:relative;left:50%;\n  transform:translateX(-50%);width:min(96vw,1520px)}\n#b3 .card{min-width:0;border:1px solid var(--rule);border-left:4px solid var(--who);border-radius:10px;\n  padding:14px 16px;background:var(--card)}\n#b3 .card .who{font-weight:700;font-size:var(--type-sub);margin:0 0 2px}\n#b3 .card .who .gl{color:var(--who);margin-right:8px}\n#b3 .card .line{color:var(--ink2);font-size:var(--type-floor);margin:0 0 10px}\nul.next{list-style:none;margin:0 0 14px;padding:0}\nul.next li{padding:3px 0;border-bottom:1px solid var(--rule);font-size:var(--type-floor)}\nul.next li:last-child{border:0}\nul.next li.rest{color:var(--ink2)}\n.when{color:var(--ink2);margin-left:6px;white-space:nowrap}\n.tree{border-top:1px solid var(--rule);padding-top:10px}\n.tlead{font-weight:600;font-size:var(--type-floor);margin:0 0 8px}\n.tstep{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 8px;padding-left:16px;\n  border-left:2px solid var(--rule2)}\n.tnode{border:1px solid var(--rule2);border-radius:8px;padding:7px 10px;background:var(--sunk);\n  font-size:var(--type-floor);max-width:100%;flex:0 1 auto}\n.tnode.root{border-color:var(--who);border-width:2px;background:var(--card);margin:0 0 8px;\n  display:inline-block}\n.tnode.more{color:var(--ink2);align-self:center;background:none;border-style:dashed}\n.tnode .who{display:block;color:var(--ink2);font-size:12px;margin-top:3px}\n.tnode .when{display:block;margin:2px 0 0;font-size:12px}\n.tnode .also{display:block;color:var(--warn);font-size:12px;margin-top:2px}\n.tool{position:relative;left:50%;transform:translateX(-50%);width:min(96vw,1520px);margin:14px 0}\n.toolbar{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:center;margin:0 0 10px}\n.toolbar .chips{margin:0}\n#mapfind{font:inherit;font-size:var(--type-floor);padding:7px 12px;border-radius:999px;\n  border:1px solid var(--rule2);background:var(--card);color:var(--ink);min-width:230px}\n.chips .n{margin-left:7px;color:var(--ink2);font-variant-numeric:tabular-nums}\n.chip.on .n{color:var(--ink)}\n.chip .sq{margin-right:7px}\n.zoom{display:flex;gap:6px;margin-left:auto}\n.zoom .chip{min-width:38px;font-weight:700}\n.mapgrid{display:grid;gap:14px;grid-template-columns:minmax(0,1fr)}\n@media (min-width:1000px){.mapgrid{grid-template-columns:minmax(0,1fr) 360px}}\n.mapscroll{overflow:auto;max-height:76vh;border:1px solid var(--rule);border-radius:10px;\n  background:var(--card);padding:10px}\n.inspect{display:flex;flex-direction:column;gap:10px;min-width:0}\n#inspect{border:1px solid var(--rule);border-radius:10px;background:var(--card);padding:14px 16px}\n#inspect .hint{color:var(--ink2);margin:0;font-size:var(--type-floor)}\n.badge{display:inline-flex;align-items:center;gap:7px;font-weight:700;font-size:var(--type-floor);\n  padding:3px 10px;border-radius:999px;background:var(--sunk)}\n.badge.r{background:var(--good-bg);color:var(--good)}\n.badge.d{background:var(--accent-bg);color:var(--accent)}\n.badge.w{background:var(--warn-bg);color:var(--warn)}\n.ikey{font-family:var(--mono);font-size:var(--type-sub);font-weight:700;margin:10px 0 2px}\n.ititle{margin:0 0 10px;font-size:var(--type-body)}\n.facts{margin:0 0 10px;display:grid;grid-template-columns:auto 1fr;gap:3px 12px;\n  font-size:var(--type-floor)}\n.facts dt{color:var(--ink2)}\n.facts dd{margin:0}\n.facts .who{font-weight:700;color:var(--who,var(--ink))}\n.why{font-size:var(--type-floor);margin:0 0 10px}\n.relh{font-size:var(--type-floor);font-weight:700;margin:10px 0 5px;padding-left:8px;\n  border-left:4px solid var(--rule2)}\n.relh.pre{border-color:var(--warn)}\n.relh.post{border-color:var(--accent)}\n.rel{list-style:none;margin:0;padding:0;max-height:168px;overflow:auto}\n.rel button{font:inherit;font-size:var(--type-floor);display:flex;gap:8px;align-items:center;\n  width:100%;text-align:left;padding:5px 8px;border:0;border-radius:6px;background:none;\n  color:var(--ink);cursor:pointer}\n.rel button:hover{background:var(--sunk)}\n.rel .k{font-family:var(--mono);font-weight:700}\n.rel .by{color:var(--who,var(--ink2));margin-left:auto;white-space:nowrap}\n.clearsel{font:inherit;font-size:var(--type-floor);margin-top:12px;padding:5px 12px;\n  border-radius:999px;border:1px solid var(--rule2);background:none;color:var(--ink);cursor:pointer}\n.sq{width:11px;height:11px;border-radius:2px;display:inline-block;flex:none;\n  background:var(--who,var(--ink2))}\n.sq.d{background:radial-gradient(var(--card) 0 2px,var(--who,var(--ink2)) 2.6px)}\n.sq.w{background:none;border:1.6px solid var(--who,var(--ink2))}\n.sq.v{background:linear-gradient(225deg,var(--card) 0 3px,var(--who,var(--ink2)) 3px)}\n.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:var(--type-floor);color:var(--ink2);\n  margin:0 0 8px}\n.legend .key{display:inline-flex;align-items:center;gap:6px}\n.legend i{width:11px;height:11px;border-radius:2px;display:inline-block;\n  background:var(--who,var(--ink2))}\n.legend .d i{background:radial-gradient(var(--card) 0 2px,var(--who,var(--ink2)) 2.6px)}\n.legend .w i{background:none;border:1.6px solid var(--who,var(--ink2))}\n.legend .v i{background:linear-gradient(225deg,var(--card) 0 3px,var(--who,var(--ink2)) 3px)}\n.listlead{font-weight:600;font-size:var(--type-floor);margin:4px 0 0}\nul.canlist{list-style:none;margin:0;padding:0;max-height:300px;overflow-y:auto;position:relative;\n  border:1px solid var(--rule);border-radius:10px;background:var(--card)}\nul.canlist li{padding:6px 10px;border-bottom:1px solid var(--rule);font-size:var(--type-floor);\n  cursor:pointer;display:flex;gap:8px;align-items:baseline}\nul.canlist li:last-child{border-bottom:0}\nul.canlist li:hover{background:var(--sunk)}\nul.canlist li.on{background:var(--sunk);box-shadow:inset 4px 0 0 var(--who,var(--ink))}\nul.canlist .opens{margin-left:auto;color:var(--ink2);white-space:nowrap}\nul.canlist .sq{align-self:center}\n.tabs{display:flex;gap:4px;border-bottom:1px solid var(--rule);margin:4px 0 0}\n.tab{font:inherit;font-size:var(--type-floor);padding:7px 12px;border:0;border-bottom:3px solid\n  transparent;background:none;color:var(--ink2);cursor:pointer;margin-bottom:-1px}\n.tab.on{color:var(--ink);border-bottom-color:var(--ink);font-weight:700}\n.tab .n{margin-left:7px;color:var(--ink2);font-weight:400;font-variant-numeric:tabular-nums}\n.pane{display:flex;flex-direction:column;gap:8px;min-width:0}\n.pane[hidden]{display:none}\n.pane .note{margin:0}\nul.pathrows{max-height:420px}\nul.pathrows li{flex-direction:column;align-items:stretch;gap:4px}\n.ptop{display:flex;gap:8px;align-items:center}\n.keys{display:flex;flex-wrap:wrap;row-gap:3px;font-family:var(--mono);font-size:12px;color:var(--ink)}\n.pk{display:inline-flex;align-items:center;gap:4px;white-space:nowrap}\n.pk+.pk::before{content:"\\2192";color:var(--ink2);margin:0 5px}\n.pk .sq{width:9px;height:9px}\n.keys .more{color:var(--ink2);margin-left:8px}\n.pw{color:var(--ink2);font-size:12px}\ndetails.paths{margin:8px 0 12px;font-size:var(--type-floor)}\ndetails.paths summary{cursor:pointer;font-weight:700}\ndetails.paths summary .hint{font-weight:400;color:var(--ink2);margin-left:10px}\ndetails.paths .note{margin:6px 0}\nol.pathlist{list-style:none;margin:6px 0 0;padding:0;max-height:360px;overflow:auto;position:relative;\n  border:1px solid var(--rule);border-radius:10px;background:var(--card)}\nol.pathlist li{border-bottom:1px solid var(--rule)}\nol.pathlist li:last-child{border-bottom:0}\n.pathbtn{font:inherit;font-size:var(--type-floor);display:flex;flex-wrap:wrap;gap:4px 12px;\n  align-items:baseline;width:100%;text-align:left;padding:7px 10px;border:0;background:none;\n  color:var(--ink);cursor:pointer}\n.pathbtn:hover{background:var(--sunk)}\n.pathbtn.on,ul.pathrows li.on{background:var(--sunk);box-shadow:inset 4px 0 0 var(--who,var(--ink))}\n.pathbtn .pn{font-weight:700}\n.pathbtn .pc{color:var(--ink2)}\n.pathbtn .keys{flex-basis:100%}\n.onpaths{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 8px}\n.relh.path{border-color:var(--ink)}\n.relh.path+.rel{max-height:320px}\n.said{font-size:var(--type-floor);color:var(--ink);background:var(--sunk);border-radius:8px;\n  padding:9px 12px;margin:8px 0}\n.said:empty{display:none}\n.ownwrap{margin:0 0 14px}\nsvg.space{display:block}\nsvg.space #webs line{stroke:var(--line-mark);stroke-width:.7;opacity:.28}\nsvg.space.has-sel #webs line{opacity:.05}\nsvg.space #lit line{stroke-width:1.8;fill:none}\nsvg.space #lit line.pre{stroke:var(--warn)}\nsvg.space #lit line.post{stroke:var(--accent)}\nrect[data-i]{cursor:pointer;fill:var(--who,var(--line-mark))}\nrect[data-i].w{fill-opacity:.10;stroke:var(--who,var(--line-mark));stroke-width:1.3}\nrect.hole,path.cut{fill:var(--card);pointer-events:none}\nrect[data-i].off{opacity:.07}\nsvg.space.has-sel rect[data-i]{opacity:.22}\nsvg.space.has-sel rect[data-i].off{opacity:.05}\nsvg.space.has-sel rect[data-i].near,svg.space.has-sel rect[data-i].sel{opacity:1}\nrect[data-i].near{stroke:var(--ink);stroke-width:1.4;stroke-opacity:1}\nrect[data-i].sel{stroke:var(--ink);stroke-width:3;stroke-opacity:1;fill-opacity:1}\nrect[data-i].onpath{stroke:var(--ink);stroke-width:2.2;stroke-opacity:1;fill-opacity:1}\nsvg.space.has-sel rect[data-i].onpath{opacity:1}\nsvg.space #lit line.path{stroke:var(--ink);stroke-width:2.4}\nsvg.own.has-path rect[data-i]{opacity:.22}\nsvg.own.has-path rect[data-i].onpath{opacity:1}\nsvg.own .inlinks line{stroke:var(--line-mark);stroke-width:.6;opacity:.4}\nsvg.own .ownlinks line{stroke:var(--who,var(--ink));stroke-width:1.4;opacity:.9}\nsvg.own .theirs{--who:var(--line-mark)}\n#tip{position:fixed;z-index:50;pointer-events:none;max-width:340px;padding:8px 11px;\n  border-radius:8px;background:var(--ink);color:var(--paper);font-size:13px;line-height:1.35;\n  box-shadow:0 6px 22px rgba(0,0,0,.35);display:none}\n#tip b{font-family:var(--mono)}\n#tip .s{display:block;opacity:.85}\n'
SCRIPT = '\n(function(){\n"use strict";\nvar root=document.documentElement;\nfunction isDark(){var a=root.getAttribute(\'data-theme\');\n  if(a)return a===\'dark\';\n  return window.matchMedia&&window.matchMedia(\'(prefers-color-scheme:dark)\').matches;}\nvar theme=document.getElementById(\'theme\');\ntry{var saved=localStorage.getItem(\'plan-theme\');if(saved)root.setAttribute(\'data-theme\',saved);}catch(e){}\nfunction label(){if(theme)theme.textContent=isDark()?\'Light\':\'Dark\';}\nif(theme)theme.addEventListener(\'click\',function(){\n  var next=isDark()?\'light\':\'dark\';root.setAttribute(\'data-theme\',next);\n  try{localStorage.setItem(\'plan-theme\',next);}catch(e){}\n  label();});\nlabel();\nfunction say(){\n  [].forEach.call(document.querySelectorAll(\'.chartnote\'),function(p){\n    var box=p.parentNode.querySelector(\'.scroller\');if(!box)return;\n    var over=box.scrollWidth>box.clientWidth+1;\n    p.textContent=\'This chart is \'+p.getAttribute(\'data-w\')+\' pixels wide and is never shrunk, so no label on it falls below 12 pixels. \'+\n      (over?\'It is wider than its box here, so it scrolls sideways inside it; the left and right arrow keys work.\'\n           :\'It fits in its box at this width, so there is nothing to scroll.\')+\n      (p.getAttribute(\'data-note\')?\' \'+p.getAttribute(\'data-note\'):\'\');});\n  [].forEach.call(document.querySelectorAll(\'.tablenote\'),function(p){\n    var box=p.previousElementSibling;if(!box||!box.classList.contains(\'scroller\'))return;\n    var over=box.scrollWidth>box.clientWidth+1;\n    p.textContent=over?\'This table is wider than its box here, so it scrolls sideways inside it; the left and right arrow keys work.\':\'\';\n    p.hidden=!over;});\n}\nif(window.requestAnimationFrame)window.requestAnimationFrame(say);else setTimeout(say,0);\nwindow.addEventListener(\'resize\',function(){setTimeout(say,0);});\ndocument.addEventListener(\'toggle\',function(){setTimeout(say,0);},true);\n})();\n'
TOOL_SCRIPT = '\n(function(){\n"use strict";\nvar el=document.getElementById(\'mapdata\');if(!el)return;\nvar D=JSON.parse(el.textContent),N=D.k.length,i;\nvar WORD={ready:\'Can start now\',doing:\'Started\',review:\'In review\',waiting:\'Blocked\'};\nvar CL={ready:\'r\',doing:\'d\',review:\'v\',waiting:\'w\'};\nvar pre=[],post=[];for(i=0;i<N;i++){pre.push([]);post.push([]);}\nD.L.forEach(function(l){pre[l[1]].push(l[0]);post[l[0]].push(l[1]);});\nvar low=D.k.map(function(k,n){return (k+\' \'+D.t[n]).toLowerCase();});\nfunction mk(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;\n  if(text!=null)e.textContent=text;return e;}\nvar P=D.P||[],C=D.C||[],pathOf=[],nth=[],count={};\nfor(i=0;i<N;i++)pathOf.push(-1);\nP.forEach(function(p,pi){p[1].forEach(function(n){pathOf[n]=pi;});\n  count[p[0]]=(count[p[0]]||0)+1;nth.push(count[p[0]]);});\nfunction nodesOf(pi){return pi<0?C:P[pi][1];}\nfunction pathName(pi){return pi<0?\'The plan’s longest chain\':D.p[P[pi][0]]+\'’s path \'+nth[pi];}\nfunction th(n){return Number(n).toLocaleString(\'en-US\');}\nfunction plur(n,w){return th(n)+\' \'+w+(n===1?\'\':\'s\');}\nfunction offPath(pi){var on={},off={},a=0,b=0,o=pi<0?-2:P[pi][0],ns=nodesOf(pi);\n  ns.forEach(function(n){on[n]=1;});\n  ns.forEach(function(n){pre[n].forEach(function(q){if(on[q]||off[q])return;off[q]=1;a++;\n    if(D.o[q]!==o)b++;});});\n  return [a,b];}\nvar waits=P.map(function(p,pi){return offPath(pi);});\nfunction waitWords(w){if(!w[0])return \'waits for nothing off it\';\n  if(!w[1])return \'also waits for \'+plur(w[0],\'task\')+\' of theirs\';\n  if(w[0]===w[1])return \'also waits for \'+plur(w[0],\'task\')+\' held by others\';\n  return \'also waits for \'+plur(w[0],\'task\')+\', \'+w[1]+\' held by others\';}\nfunction offWords(w){if(!w[0])return \'Nothing on it waits for a task off it, so it can be worked straight down.\';\n  var one=w[0]===1;\n  return \'Tasks on it also wait for \'+plur(w[0],\'open task\')+\' off it, \'+(!w[1]?(one?\'one of theirs.\':\n    \'all of them theirs.\'):(w[0]===w[1]?(one?\'held by somebody else.\':\'all held by other people.\'):\n    w[1]+\' held by other people.\'));}\nfunction holder(n){return D.o[n]>=0?D.p[D.o[n]]:\'nobody yet\';}\nfunction tint(e,n){if(D.o[n]>=0)e.style.setProperty(\'--who\',D.c[D.o[n]]);}\nfunction why(n){var b=pre[n].length;\n  if(D.s[n]===\'ready\')return \'Nothing still open comes before it.\';\n  if(D.s[n]===\'doing\')return \'Somebody has begun it.\'+(b?\' \'+th(b)+\' open task\'+(b>1?\'s\':\'\')\n    +\' still come\'+(b>1?\'\':\'s\')+\' before it, and the plan does not wait for \'+(b>1?\'them\':\'it\')+\'.\':\'\');\n  if(D.s[n]===\'review\')return \'Written and waiting for a reviewer. What waits for it cannot start until it is merged.\';\n  if(pre[n].every(function(q){return D.s[q]===\'review\';}))\n    return \'Waits only for code in review: \'+pre[n].map(function(q){return D.k[q];}).join(\', \')+\'.\';\n  return th(b)+\' open task\'+(b>1?\'s\':\'\')+\' must finish first.\';}\nfunction line1(n){return D.k[n]+\' \\u2014 \'+D.t[n];}\nfunction line2(n){return WORD[D.s[n]]+\' \\u00b7 \'+holder(n)+(D.w[n]?\' \\u00b7 starts \'+D.w[n]:\'\');}\n\nvar all=[],rowsOf=[];for(i=0;i<N;i++){all.push([]);rowsOf.push([]);}\n[].forEach.call(document.querySelectorAll(\'rect[data-i]\'),function(r){\n  all[+r.getAttribute(\'data-i\')].push(r);});\n[].forEach.call(document.querySelectorAll(\'li[data-i]\'),function(li){\n  rowsOf[+li.getAttribute(\'data-i\')].push(li);});\n\nvar svg=document.querySelector(\'svg.space\');\nvar box=document.querySelector(\'.mapscroll\');\nvar lit=svg?svg.querySelector(\'#lit\'):null;\nvar tmpl=svg?svg.querySelector(\'#webs line\'):null;\nvar dots=[];if(svg)[].forEach.call(svg.querySelectorAll(\'#dots rect[data-i]\'),function(r){\n  dots[+r.getAttribute(\'data-i\')]=r;});\nvar who=-1,st=\'\',query=\'\',sel=-1,zoom=1,selPath=null;\nvar W=svg?+svg.getAttribute(\'width\'):0,H=svg?+svg.getAttribute(\'height\'):0;\n\nfunction match(n){return (who<0||D.o[n]===who)&&(!st||D.s[n]===st)&&(!query||low[n].indexOf(query)>=0);}\nvar startRows=document.getElementById(\'startrows\'),startLead=document.getElementById(\'startlead\');\nfunction fillList(){\n  if(!startRows)return;\n  while(startRows.firstChild)startRows.removeChild(startRows.firstChild);\n  rowsOf.forEach(function(a){for(var j=a.length-1;j>=0;j--)if(a[j].parentNode===null||a[j].getAttribute(\'data-made\'))a.splice(j,1);});\n  var shown=0;\n  for(var n=0;n<N;n++){\n    if(D.s[n]!==\'ready\'||(who>=0&&D.o[n]!==who)||(query&&low[n].indexOf(query)<0))continue;\n    var li=mk(\'li\');li.setAttribute(\'data-i\',n);li.setAttribute(\'data-made\',\'1\');tint(li,n);\n    li.appendChild(mk(\'i\',\'sq\'));li.appendChild(mk(\'b\',null,D.k[n]));\n    li.appendChild(mk(\'span\',null,D.t[n]));li.appendChild(mk(\'span\',\'opens\',holder(n)));\n    if(n===sel)li.className=\'on\';\n    startRows.appendChild(li);rowsOf[n].push(li);shown++;}\n  if(startLead)startLead.textContent=shown+\' task\'+(shown===1?\'\':\'s\')+(who>=0?\' \'+D.p[who]:\'\')\n    +\' can start right now\'+(who>=0?\'\':\', coloured by who holds them\')+(query?\', matching the search\':\'\')+\':\';}\nvar pathRows=document.getElementById(\'pathrows\'),pathLead=document.getElementById(\'pathlead\');\nvar byLen=P.map(function(p,pi){return pi;}).sort(function(a,b){\n  return P[b][1].length-P[a][1].length||P[a][0]-P[b][0]||a-b;});\nfunction pathMatch(pi){var ns=nodesOf(pi),j,ok=who<0;\n  if(pi>=0)ok=ok||P[pi][0]===who;else for(j=0;j<ns.length&&!ok;j++)ok=D.o[ns[j]]===who;\n  if(!ok)return false;if(!query)return true;\n  for(j=0;j<ns.length;j++)if(low[ns[j]].indexOf(query)>=0)return true;return false;}\nfunction keyRun(box,ns,cap){\n  ns.slice(0,cap).forEach(function(n){var s=mk(\'span\',\'pk\');s.appendChild(mk(\'i\',\'sq \'+CL[D.s[n]]));\n    s.appendChild(document.createTextNode(D.k[n]));box.appendChild(s);});\n  if(ns.length>cap)box.appendChild(mk(\'span\',\'more\',\'+\'+th(ns.length-cap)+\' more\'));}\nfunction pathRow(pi){\n  var ns=nodesOf(pi),li=mk(\'li\');li.setAttribute(\'data-path\',pi);\n  if(pi>=0)li.style.setProperty(\'--who\',D.c[P[pi][0]]);\n  var top=mk(\'span\',\'ptop\');top.appendChild(mk(\'i\',\'sq\'+(pi<0?\' w\':\'\')));top.appendChild(mk(\'b\',null,pathName(pi)));\n  top.appendChild(mk(\'span\',\'opens\',plur(ns.length,\'task\')));li.appendChild(top);\n  var keys=mk(\'span\',\'keys\');keyRun(keys,ns,8);li.appendChild(keys);\n  li.appendChild(mk(\'span\',\'pw\',pi<0?\'no number of people ends the plan before it\':waitWords(waits[pi])));\n  if(pi===selPath)li.className=\'on\';\n  return li;}\nfunction fillPaths(){\n  if(!pathRows)return;\n  while(pathRows.firstChild)pathRows.removeChild(pathRows.firstChild);\n  var shown=0,chain=C.length&&pathMatch(-1);\n  if(chain)pathRows.appendChild(pathRow(-1));\n  byLen.forEach(function(pi){if(!pathMatch(pi))return;pathRows.appendChild(pathRow(pi));shown++;});\n  if(pathLead)pathLead.textContent=(chain?\'The plan’s longest chain, then \':\'\')+plur(shown,\'path\')\n    +(who>=0?\' of \'+D.p[who]:\' across the team, coloured by who holds them\')+\', the longest first\'\n    +(query?\', each holding a task that matches the search\':\'\')+\':\';}\nfunction paint(){\n  var seen=0;\n  for(var n=0;n<N;n++){var ok=match(n);if(ok)seen++;if(dots[n])dots[n].classList.toggle(\'off\',!ok);}\n  var c=document.getElementById(\'mapcount\');\n  if(c)c.textContent=(seen===N?\'All \'+th(N)+\' open tasks are shown.\':th(seen)+\' of the \'+th(N)+\' open tasks match; the rest are dimmed, not removed.\');\n  fillList();fillPaths();}\n\nfunction clearMarks(){\n  [].forEach.call(document.querySelectorAll(\'rect.sel,rect.near,rect.onpath\'),function(r){\n    r.classList.remove(\'sel\');r.classList.remove(\'near\');r.classList.remove(\'onpath\');});\n  [].forEach.call(document.querySelectorAll(\'li.on[data-i],.on[data-path]\'),function(li){li.classList.remove(\'on\');});\n  [].forEach.call(document.querySelectorAll(\'svg.has-path\'),function(s){s.classList.remove(\'has-path\');});\n  if(lit)while(lit.firstChild)lit.removeChild(lit.firstChild);\n  if(svg)svg.classList.remove(\'has-sel\');selPath=null;}\nfunction scrollMap(n){\n  if(!box||!dots[n])return;\n  box.scrollLeft=Math.max(0,+dots[n].getAttribute(\'x\')*zoom-box.clientWidth/2);\n  box.scrollTop=Math.max(0,+dots[n].getAttribute(\'y\')*zoom-box.clientHeight/2);}\nfunction join(a,b,cls){\n  if(!tmpl||!dots[a]||!dots[b])return;\n  var e=tmpl.cloneNode(false),h=+dots[a].getAttribute(\'width\')/2;\n  e.setAttribute(\'x1\',+dots[a].getAttribute(\'x\')+h);e.setAttribute(\'y1\',+dots[a].getAttribute(\'y\')+h);\n  e.setAttribute(\'x2\',+dots[b].getAttribute(\'x\')+h);e.setAttribute(\'y2\',+dots[b].getAttribute(\'y\')+h);\n  e.setAttribute(\'class\',cls);lit.appendChild(e);}\nfunction relList(title,cls,items){\n  var frag=document.createDocumentFragment();\n  frag.appendChild(mk(\'p\',\'relh \'+cls,title+\' (\'+th(items.length)+\')\'));\n  if(!items.length)return frag;\n  var ul=mk(\'ul\',\'rel\');\n  items.forEach(function(n){\n    var li=mk(\'li\'),b=mk(\'button\');b.setAttribute(\'data-go\',n);tint(b,n);\n    b.appendChild(mk(\'i\',\'sq \'+CL[D.s[n]]));b.appendChild(mk(\'span\',\'k\',D.k[n]));\n    b.appendChild(mk(\'span\',null,WORD[D.s[n]]));b.appendChild(mk(\'span\',\'by\',holder(n)));\n    li.appendChild(b);ul.appendChild(li);});\n  frag.appendChild(ul);return frag;}\nvar card=document.getElementById(\'inspect\');\nfunction showCard(n){\n  if(!card)return;\n  while(card.firstChild)card.removeChild(card.firstChild);\n  var badge=mk(\'span\',\'badge \'+CL[D.s[n]]);tint(badge,n);\n  badge.appendChild(mk(\'i\',\'sq \'+CL[D.s[n]]));badge.appendChild(mk(\'span\',null,WORD[D.s[n]]));\n  card.appendChild(badge);\n  card.appendChild(mk(\'p\',\'ikey\',D.k[n]));card.appendChild(mk(\'p\',\'ititle\',D.t[n]));\n  var dl=mk(\'dl\',\'facts\');\n  function fact(a,b,cls){dl.appendChild(mk(\'dt\',null,a));var dd=mk(\'dd\',cls||null,b);\n    if(cls)tint(dd,n);dl.appendChild(dd);}\n  fact(\'Held by\',holder(n),\'who\');\n  if(D.h[n]!=null)fact(\'Size\',th(D.h[n])+\' h of work\');\n  if(D.w[n])fact(\'Plan starts it\',D.w[n]);\n  if(D.e[n])fact(\'Plan finishes it\',D.e[n]);\n  card.appendChild(dl);\n  card.appendChild(mk(\'p\',\'why\',why(n)));\n  var inC=C.indexOf(n)>=0;\n  if(pathOf[n]>=0||inC){var pp=mk(\'p\',\'onpaths\');\n    if(pathOf[n]>=0){var pb=mk(\'button\',\'chip\',\'On \'+pathName(pathOf[n])+\' · \'\n      +plur(P[pathOf[n]][1].length,\'task\'));pb.setAttribute(\'data-path\',pathOf[n]);tint(pb,n);pp.appendChild(pb);}\n    if(inC){var cb=mk(\'button\',\'chip\',\'On the plan’s longest chain\');cb.setAttribute(\'data-path\',\'-1\');\n      pp.appendChild(cb);}\n    card.appendChild(pp);}\n  card.appendChild(relList(\'Waits for\',\'pre\',pre[n]));\n  card.appendChild(relList(\'Opens when it is done\',\'post\',post[n]));\n  var x=mk(\'button\',\'clearsel\',\'Clear\');x.setAttribute(\'data-clear\',\'1\');card.appendChild(x);}\nfunction showPath(pi){\n  if(!card)return;\n  while(card.firstChild)card.removeChild(card.firstChild);\n  var ns=nodesOf(pi),first=ns[0],last=ns[ns.length-1];\n  var badge=mk(\'span\',\'badge\');if(pi>=0)badge.style.setProperty(\'--who\',D.c[P[pi][0]]);\n  badge.appendChild(mk(\'i\',\'sq\'+(pi<0?\' w\':\'\')));badge.appendChild(mk(\'span\',null,pi<0?\'Longest chain\':\'Path\'));\n  card.appendChild(badge);\n  card.appendChild(mk(\'p\',\'ikey\',pathName(pi)));\n  card.appendChild(mk(\'p\',\'ititle\',pi<0?\'The run of tasks that decides the end: no number of people ends the plan before it does.\'\n    :plur(ns.length,\'task\')+\', each one waiting for the one before.\'));\n  var dl=mk(\'dl\',\'facts\');\n  function fact(a,b){dl.appendChild(mk(\'dt\',null,a));dl.appendChild(mk(\'dd\',null,b));}\n  var names=[],seen={};ns.forEach(function(n){var h=holder(n);if(!seen[h]){seen[h]=1;names.push(h);}});\n  fact(\'Held by\',names.join(\', \'));\n  var h=0,known=0;ns.forEach(function(n){if(D.h[n]!=null){h+=D.h[n];known++;}});\n  if(known)fact(\'Size\',th(Math.round(h*10)/10)+\' h of work\'+(known<ns.length?\', in the \'+th(known)+\' of its tasks that have a size\':\'\'));\n  if(D.w[first])fact(\'First task starts\',D.w[first]);\n  if(D.e[last])fact(\'Last task finishes\',D.e[last]);\n  card.appendChild(dl);\n  card.appendChild(mk(\'p\',\'why\',\'Its first task: \'+WORD[D.s[first]].toLowerCase()+\'. \'\n    +(pi<0?\'\':offWords(waits[pi]))));\n  card.appendChild(relList(\'Its tasks, in order\',\'path\',ns));\n  var x=mk(\'button\',\'clearsel\',\'Clear\');x.setAttribute(\'data-clear\',\'1\');card.appendChild(x);}\nfunction selectPath(pi,from){\n  clearMarks();sel=-1;selPath=pi;\n  var ns=nodesOf(pi);\n  ns.forEach(function(n,j){all[n].forEach(function(r){r.classList.add(\'onpath\');\n      var s=r.ownerSVGElement;if(s&&s!==svg)s.classList.add(\'has-path\');});\n    if(j>0&&post[ns[j-1]].indexOf(n)>=0)join(ns[j-1],n,\'path\');});\n  if(svg)svg.classList.add(\'has-sel\');\n  [].forEach.call(document.querySelectorAll(\'[data-path="\'+pi+\'"]\'),function(b){b.classList.add(\'on\');\n    var ul=b.closest(\'ul,ol\');if(ul&&from!==\'list\'&&from!==\'panel\')ul.scrollTop=Math.max(0,b.offsetTop-ul.clientHeight/2);});\n  showPath(pi);\n  if(from!==\'map\'&&ns.length)scrollMap(ns[0]);}\nfunction select(n,from){\n  clearMarks();sel=n;\n  if(n<0){if(card){while(card.firstChild)card.removeChild(card.firstChild);\n    card.appendChild(mk(\'p\',\'hint\',\'Press any square to see the task: what state it is in, who holds it, what it waits for and what it opens.\'));}\n    [].forEach.call(document.querySelectorAll(\'.panelsaid\'),function(p){p.textContent=\'\';});return;}\n  all[n].forEach(function(r){r.classList.add(\'sel\');});\n  pre[n].forEach(function(q){all[q].forEach(function(r){r.classList.add(\'near\');});join(q,n,\'pre\');});\n  post[n].forEach(function(q){all[q].forEach(function(r){r.classList.add(\'near\');});join(n,q,\'post\');});\n  if(svg)svg.classList.add(\'has-sel\');\n  rowsOf[n].forEach(function(li){li.classList.add(\'on\');var ul=li.parentNode;\n    if(ul&&from!==\'list\')ul.scrollTop=Math.max(0,li.offsetTop-ul.clientHeight/2);});\n  showCard(n);\n  if(from!==\'map\')scrollMap(n);}\n\ndocument.addEventListener(\'click\',function(e){\n  var c=e.target.closest?e.target:null;if(!c)return;\n  var go=c.closest(\'[data-go]\');if(go){select(+go.getAttribute(\'data-go\'),\'card\');return;}\n  if(c.closest(\'[data-clear]\')){select(-1);return;}\n  var pth=c.closest(\'[data-path]\');\n  if(pth){var pi=+pth.getAttribute(\'data-path\'),pw=c.closest(\'.ownwrap\');\n    selectPath(pi,pw?\'panel\':(c.closest(\'#inspect\')?\'card\':\'list\'));\n    if(pw){var ps=pw.querySelector(\'.panelsaid\');\n      if(ps)ps.textContent=pathName(pi)+\': \'+nodesOf(pi).map(function(n){return D.k[n];}).join(\' → \')\n        +\'. \'+(pi<0?\'\':offWords(waits[pi]));}\n    return;}\n  var tab=c.closest(\'[data-tab]\');\n  if(tab){var t=tab.getAttribute(\'data-tab\');\n    [].forEach.call(document.querySelectorAll(\'[data-tab]\'),function(b){var on=b===tab;\n      b.classList.toggle(\'on\',on);b.setAttribute(\'aria-selected\',on?\'true\':\'false\');});\n    [].forEach.call(document.querySelectorAll(\'[data-pane]\'),function(p){p.hidden=p.getAttribute(\'data-pane\')!==t;});\n    return;}\n  var r=c.closest(\'rect[data-i]\'),li=c.closest(\'li[data-i]\');\n  if(r||li){\n    var n=+(r||li).getAttribute(\'data-i\');\n    var wrap=c.closest(\'.ownwrap\');\n    select(n,wrap?\'panel\':(li?\'list\':\'map\'));\n    if(wrap){var p=wrap.querySelector(\'.panelsaid\');\n      if(p)p.textContent=line1(n)+\' \\u00b7 \'+line2(n)+\' \\u00b7 \'+why(n);}\n    return;}\n  var chip=c.closest(\'.chip\');if(!chip)return;\n  if(chip.hasAttribute(\'data-who\')){who=+chip.getAttribute(\'data-who\');\n    [].forEach.call(chip.parentNode.children,function(b){b.classList.toggle(\'on\',b===chip);});paint();}\n  else if(chip.hasAttribute(\'data-state\')){st=chip.getAttribute(\'data-state\');\n    [].forEach.call(chip.parentNode.children,function(b){b.classList.toggle(\'on\',b===chip);});paint();}\n  else if(chip.hasAttribute(\'data-zoom\')&&svg){\n    zoom=Math.min(2.5,Math.max(1,zoom+0.5*(+chip.getAttribute(\'data-zoom\'))));\n    svg.setAttribute(\'width\',W*zoom);svg.setAttribute(\'height\',H*zoom);}});\ndocument.addEventListener(\'keydown\',function(e){if(e.key===\'Escape\')select(-1);});\nvar find=document.getElementById(\'mapfind\');\nif(find){find.addEventListener(\'input\',function(){query=find.value.trim().toLowerCase();paint();});\n  find.addEventListener(\'keydown\',function(e){if(e.key!==\'Enter\')return;\n    for(var n=0;n<N;n++)if(match(n)){select(n,\'find\');break;}});}\n\nvar tip=mk(\'div\');tip.id=\'tip\';document.body.appendChild(tip);\ndocument.addEventListener(\'mousemove\',function(e){\n  var r=e.target.closest?e.target.closest(\'rect[data-i]\'):null;\n  if(!r){tip.style.display=\'none\';return;}\n  var n=+r.getAttribute(\'data-i\');\n  while(tip.firstChild)tip.removeChild(tip.firstChild);\n  tip.appendChild(mk(\'b\',null,D.k[n]));tip.appendChild(document.createTextNode(\' \'+D.t[n]));\n  tip.appendChild(mk(\'span\',\'s\',line2(n)));\n  tip.style.display=\'block\';\n  var x=e.clientX+14,y=e.clientY+16;\n  if(x+tip.offsetWidth>window.innerWidth-8)x=e.clientX-tip.offsetWidth-10;\n  if(y+tip.offsetHeight>window.innerHeight-8)y=e.clientY-tip.offsetHeight-10;\n  tip.style.left=Math.max(4,x)+\'px\';tip.style.top=Math.max(4,y)+\'px\';});\npaint();\n})();\n'

def _page(title, mast, nav, body, foot):
    return '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>%s</title>\n<style>%s%s</style>\n</head>\n<body>\n<a class="skip" href="#b1">Skip to the answer</a>\n%s\n%s\n<main class="wrap" id="main">\n%s\n</main>\n%s\n<script>%s%s</script>\n</body>\n</html>\n' % (esc(title), design.style_sheet(), MAP_CSS, mast, nav, body, foot, SCRIPT, TOOL_SCRIPT)

def _mast(plan, people):
    counts = plan['counts']
    bits = ['%s in, %s still open, %s h of work left' % (_count(counts['input'], 'task'), _num(counts['open']), hours_text(counts['work_minutes']))]
    revs = (plan.get('team') or {}).get('reviewers')
    bits.append('%s and %s' % (plural(len(people.devs), 'developer'), plural(len(people.revs), 'reviewer') if revs is not None else 'no reviewer kept in this plan'))
    hours = sorted({people.row(pid).get('hours_per_day') or plan['axis']['hours_per_day'] for pid in people.devs or people.order} or {plan['axis']['hours_per_day']})
    day = '%s h days' % hours[0] if len(hours) == 1 else 'days of %s to %s h, person by person' % (hours[0], hours[-1])
    bits.append('planned from %s, %s, %s' % (plan['axis']['start'], day, _and_list(plan['axis']['working_days'])))
    return '<header class="mast wrap"><p class="name">Unblocker</p><p class="sub">%s</p></header>' % esc(' · '.join(bits))

def _foot(plan):
    counts, axis = (plan['counts'], plan['axis'])
    fc = plan.get('forecast')
    runs = '%s %s' % (_num(fc['runs']), 'run' if fc['runs'] == 1 else 'runs') if fc else 'no runs'
    chains = plan['cpm']['critical_paths_count']
    zone = axis.get('time_zone_label')
    missing = []
    if not fc:
        missing.append('an 80% date, and any range at all around the date: the simulation was not run for this plan')
    if plan.get('drift') is None:
        missing.append('what has moved since an earlier plan: no earlier plan was given')
    if plan.get('rules') is None:
        missing.append('whether another order would end sooner: the other orders were not tried')
    if (plan.get('team') or {}).get('reviewers') is None:
        missing.append('anything at all about review: no reviewer was named, so review costs nobody any time in these numbers')
    if not zone:
        missing.append('the team’s time zone')
    said = '<p>What this plan does not hold. Where one of their numbers has a place on this page, that place carries a dash; the rest have no place here at all:</p><ul class="ol">%s</ul>' % ''.join(('<li>%s</li>' % esc(m) for m in missing)) if missing else ''
    return '<footer class="wrap"><p><b>%s</b></p><p>%s</p><p>%s</p>%s<p>%s</p></footer>' % (esc(credit_text()), esc(address_text()), esc('Every word and number above is drawn from one run of the planner over %s %s: %s, %s, %s of work. Times are this team’s own clock%s.' % ('this' if counts['input'] == 1 else 'these', _count(counts['input'], 'task'), runs, plural(chains, 'longest chain') if chains == 1 else '%s longest chains' % _num(chains), _count(counts['parts'], 'piece'), ' (%s)' % zone if zone else '')), said, esc('This page is the short one: it answers the same questions as the full report without a row for every task, so its length is set by how many people are on the team and not by how many tasks there are. It loads nothing from anywhere and works with the machine offline.'))
TREE_WIDE, TREE_STEPS = (4, 3)
NEXT_ROWS = 3

def _bar_rows(plan):
    table = plan.get('team_table') or {}
    rows = ((table.get('curves') or [{}])[0] or {}).get('rows') or []
    return ([r for r in rows if r.get('end_text')], table.get('floor') or {})

def _team_bars(plan):
    rows, floor = _bar_rows(plan)
    if not rows:
        return ''
    start = plan['axis']['t0']
    ends = [r['end']['minute'] if isinstance(r.get('end'), dict) else r.get('end') for r in rows]
    ends = [e for e in ends if isinstance(e, int)]
    if not ends:
        return ''
    longest = max(ends)
    floor_minute = floor.get('minute')
    gutter, bar_h, gap, right = (92, 30, 10, 260)
    width = gutter + 420 + right
    height = len(rows) * (bar_h + gap) + 34
    out = []
    for i, row in enumerate(rows):
        end = row['end']['minute'] if isinstance(row.get('end'), dict) else row.get('end')
        y = i * (bar_h + gap)
        wide = max(4.0, 420.0 * (end - start) / max(1, longest - start))
        said = '%s%s' % (plural(row['n'], 'developer'), ' (now)' if row.get('current') else '')
        out.append('<text x="0" y="%d" font-size="%d" fill="var(--ink)"%s>%s</text>' % (y + 20, design.LABEL, ' font-weight="700"' if row.get('current') else '', esc(said)))
        out.append('<rect x="%d" y="%d" width="%.1f" height="%d" rx="4" fill="%s"/>' % (gutter, y, wide, bar_h, 'var(--accent)' if row.get('current') else 'var(--rule2)'))
        out.append('<text x="%.1f" y="%d" font-size="%d" fill="var(--ink)">%s</text>' % (gutter + wide + 8, y + 20, design.LABEL, esc(_day_of(row['end_text']))))
    if isinstance(floor_minute, int) and longest > start:
        fx = gutter + 420.0 * (floor_minute - start) / max(1, longest - start)
        out.append('<line x1="%.1f" y1="0" x2="%.1f" y2="%d" stroke="var(--ink2)" stroke-width="1.5" stroke-dasharray="4 3"/>' % (fx, fx, len(rows) * (bar_h + gap) - gap))
        out.append('<text x="%.1f" y="%d" font-size="%d" fill="var(--ink2)">%s</text>' % (fx + 5, len(rows) * (bar_h + gap) + 8, design.LABEL, esc('no team size ends before ' + _day_of(floor.get('text') or ''))))
    return _chart('How many people against when it ends', _svg(width, height, 'A bar for each team size the plan was run at, with the day it ends written on it.', ''.join(out), 'bars'), width)
DOT, STEP = (10, 12)
COL_TALL = 44
SPACE_GAP = 6

def space_places(plan):
    graph = plan['graph']['tasks']
    _states, open_ = task_states(plan)
    rank = {row['key']: row.get('rank', 0) for row in plan.get('order') or []}
    by_depth = {}
    for k in open_:
        by_depth.setdefault(graph[k]['level'], []).append(k)
    depths = sorted(by_depth)
    at, x = ({}, 0)
    tallest = 0
    for level in depths:
        here = sorted(by_depth[level], key=lambda k: (rank.get(k, 1 << 30), natural_key(k)))
        for i, k in enumerate(here):
            at[k] = (x + i // COL_TALL * STEP, i % COL_TALL * STEP)
            tallest = max(tallest, min(len(here), COL_TALL) * STEP)
        x += max(1, -(-len(here) // COL_TALL)) * STEP + SPACE_GAP
    return (at, depths, x - SPACE_GAP + DOT, tallest + DOT)

def space_order(plan):
    at, depths, width, height = space_places(plan)
    index = sorted(at, key=lambda k: (at[k][0], at[k][1], natural_key(k)))
    return (at, depths, width, height, index, {k: i for i, k in enumerate(index)})

def _squares(keys, at, where, states, top, size):
    out = []
    for k in keys:
        x, y = at[k]
        out.append('<rect class="%s" data-i="%d" x="%d" y="%d" width="%d" height="%d" rx="1.5"/>' % (SQ_CLASS[states[k]], where[k], x, y + top, size, size))
        if states[k] == 'doing':
            hole = max(2, size // 3)
            out.append('<rect class="hole" x="%d" y="%d" width="%d" height="%d"/>' % (x + (size - hole) // 2, y + top + (size - hole) // 2, hole, hole))
        elif states[k] == 'review':
            cut = max(3, size * 2 // 5)
            out.append('<path class="cut" d="M%d %dh%dv%dz"/>' % (x + size - cut, y + top, cut, cut))
    return ''.join(out)

def _space(plan, people):
    graph = plan['graph']['tasks']
    sched = plan['schedule']['tasks']
    states, _open = task_states(plan)
    at, depths, width, height, index, where = space_order(plan)
    if not at:
        return ('', [])
    head = 18
    half = DOT // 2
    out = ['<g id="webs">']
    for k in index:
        x2, y2 = at[k]
        for q in graph[k].get('preds') or []:
            if q in at:
                out.append('<line x1="%d" y1="%d" x2="%d" y2="%d"/>' % (at[q][0] + half, at[q][1] + head + half, x2 + half, y2 + head + half))
    out.append('</g><g id="dots">')
    by_owner = {}
    for k in index:
        who = (sched.get(k) or {}).get('owner')
        by_owner.setdefault(who if who in people.devs else '', []).append(k)
    for who in list(people.devs) + ['']:
        if by_owner.get(who):
            out.append('<g%s>%s</g>' % (' style="%s"' % people.style(who) if who else '', _squares(by_owner[who], at, where, states, head, DOT)))
    out.append('</g><g id="lit"></g>')
    for i, level in enumerate(depths):
        if i == 0 or i == len(depths) - 1 or (level + 1) % 10 == 0:
            first = next((k for k in index if graph[k]['level'] == level), None)
            if first:
                out.append('<text x="%d" y="%d" font-size="%d" fill="var(--ink2)">%d</text>' % (at[first][0], head - 6, design.LABEL, level + 1))
    label = 'Every open task as a square and every link between two of them as a line, laid out left to right by how much comes before a task.'
    return (_svg(width, height + head + 8, label, ''.join(out), 'space'), index)

def _tool_data(plan, people, index):
    graph, sched = (plan['graph']['tasks'], plan['schedule']['tasks'])
    states, _open = task_states(plan)
    where = {k: i for i, k in enumerate(index)}
    pids = list(people.devs)
    links = []
    for k in index:
        for q in graph[k].get('preds') or []:
            if q in where:
                links.append([where[q], where[k]])

    def owner(k):
        who = (sched.get(k) or {}).get('owner')
        return pids.index(who) if who in pids else -1
    data = {'k': index, 't': [graph[k].get('title') or '' for k in index], 'o': [owner(k) for k in index], 's': [states[k] for k in index], 'w': [(sched.get(k) or {}).get('start_text') or '' for k in index], 'e': [(sched.get(k) or {}).get('done_text') or '' for k in index], 'h': [graph[k].get('estimate_hours') for k in index], 'p': pids, 'c': [people.fill(pid) for pid in pids], 'L': links, 'P': [[pids.index(pid), [where[k] for k in path]] for pid, path in team_paths(plan, people)], 'C': team_chain(plan, index)}
    return '<script type="application/json" id="mapdata">%s</script>' % json.dumps(data, separators=(',', ':'), sort_keys=True).replace('<', '\\u003c')

def _tool_bar(plan, people):
    per, total = state_counts(plan, people)
    who = ['<button class="chip on" data-who="-1">Everyone</button>']
    for n, pid in enumerate(people.devs):
        who.append('<button class="chip" data-who="%d" style="%s"><span class="gl" aria-hidden="true">%s</span>%s<span class="n">%s</span></button>' % (n, people.style(pid), esc(people.glyph(pid)), esc(pid), _num((per.get(pid) or {}).get('ready', 0))))
    kinds = ['<button class="chip on" data-state="">All states</button>']
    for state, said in STATES:
        kinds.append('<button class="chip" data-state="%s"><i class="sq %s"></i>%s<span class="n">%s</span></button>' % (state, SQ_CLASS[state], esc(said[:1].upper() + said[1:]), _num(total[state])))
    return '<div class="toolbar"><input id="mapfind" type="search" placeholder="Find a task: its key or a word" aria-label="Find a task by its key or a word of its title"><div class="chips" id="whochips">%s</div><div class="chips" id="statechips">%s</div><div class="zoom"><button class="chip" data-zoom="-1" aria-label="Smaller squares">&#8722;</button><button class="chip" data-zoom="1" aria-label="Bigger squares">+</button></div></div>' % (''.join(who), ''.join(kinds))

def _s_space(plan, people):
    svg, index = _space(plan, people)
    if not svg:
        return ''
    counts = plan['counts']
    left_out = counts['input'] - len(index)
    lead = 'Every square is one open task and every line is one task waiting for another. The number beside a name is how many tasks that person can start right now. Point at a square to see what it is; press it to see what it waits for and what it opens.'
    note = '%s that %s finished, cancelled or outside the team %s not drawn.' % (_count(left_out, 'task'), 'is' if left_out == 1 else 'are', 'is' if left_out == 1 else 'are') if left_out > 0 else ''
    return '<section id="b2" aria-labelledby="q2"><p class="eyebrow">The map</p><h2 class="q" id="q2">What is connected to what?</h2><p class="prose">%s</p><div class="tool">%s<div class="mapgrid"><div class="mapmain"><div class="scroller mapscroll" tabindex="0" role="group" aria-label="%s">%s</div><p class="note" id="mapcount"></p>%s</div><aside class="inspect"><div id="inspect" aria-live="polite"><p class="hint">Press any square to see the task: what state it is in, who holds it, what it waits for and what it opens.</p></div><div class="tabs" role="tablist" aria-label="Lists beside the map"><button class="tab on" role="tab" aria-selected="true" data-tab="start">Can start now</button><button class="tab" role="tab" aria-selected="false" data-tab="paths">Paths<span class="n">%s</span></button></div><div class="pane" data-pane="start"><p class="listlead" id="startlead"></p><ul class="canlist" id="startrows"></ul></div><div class="pane" data-pane="paths" hidden><p class="listlead" id="pathlead"></p><p class="note">%s</p><ul class="canlist pathrows" id="pathrows"></ul></div></aside></div></div>%s</section>' % (esc(lead), _tool_bar(plan, people), esc('Every open task and every link between them. Scrolls sideways.'), svg, '<p class="note">%s</p>' % esc(note) if note else '', _num(len(team_paths(plan, people))), esc(PATH_SAID), _tool_data(plan, people, index))

def _s_answer(plan, people):
    counts = plan['counts']
    _per, total = state_counts(plan, people)
    rows, floor = _bar_rows(plan)
    said = _plain_date_words(plan)
    bits = []
    if floor.get('text'):
        bits.append('The tasks themselves could not end before %s, whatever the team' % _day_of(floor['text']))
    worst = _worst_words(plan)
    stages = (plan.get('bottlenecks') or {}).get('stages') or []
    costs = [Fraction(str(s['cost_days'])) for s in stages if s.get('cost_days') is not None]
    if worst and worst != GAP and costs and (max(costs) > 0):
        bits.append(worst.rstrip('.'))
    after = ''
    ended = [r for r in rows if r.get('end') is not None]
    if len(ended) > 1:
        last, before = (ended[-1], ended[-2])
        if last['end'] < before['end']:
            after = 'The plan was run up to %s, and that last one still ended it sooner than one fewer did, so a bigger team may end sooner still: it was not tried past there.' % plural(last['n'], 'developer')
        else:
            flat = last['n']
            for r in reversed(ended[:-1]):
                if r['end'] != last['end']:
                    break
                flat = r['n']
            after = 'From %s on, adding people does not end it any sooner.' % plural(flat, 'developer')
    head = _forecast_strip(plan) if plan.get('forecast') else ''
    p80 = ((plan.get('forecast') or {}).get('end') or {}).get('p80') or {}
    if p80.get('text'):
        day, unit = (_day_of(p80['text']), '80 runs in every 100 end by this day')
    else:
        day = _day_of(plan['schedule']['end']['text'])
        unit = 'the plain plan: no forecast was run, so there is no range around it'
    return '<section id="b1" aria-labelledby="q1"><p class="eyebrow">The answer</p><h1 class="q" id="q1">When does this end?</h1><p class="a">%s <span class="unit">%s</span></p><p class="because">%s</p>%s%s<p class="prose">%s</p><p class="counts">%s</p></section>' % (esc(day), esc(unit), esc(' With %s.' % plural(len(people.devs), 'developer')) + ' ' + said, head, _team_bars(plan), esc('. '.join(bits) + ('.' if bits else '') + (' ' + after if after else '')), esc('%s started · %s in review · %s ready, nobody on them · %s locked behind another task' % (_num(total['doing']), _num(total['review']), _num(total['ready']), _num(total['waiting']))))

def _opens_tree(plan, people, root, owner):
    graph = plan['graph']['tasks']
    sched = plan['schedule']['tasks']
    open_ = {k for k, v in graph.items() if v.get('kind') == 'open'}
    if root not in graph:
        return ''
    steps, seen, front = ([], {root}, [root])
    for _n in range(TREE_STEPS):
        nxt = []
        for k in front:
            for s in graph[k].get('succs') or []:
                if s in open_ and s not in seen:
                    seen.add(s)
                    nxt.append(s)
        if not nxt:
            break
        steps.append(sorted(nxt, key=natural_key))
        front = nxt[:TREE_WIDE]
    if not steps:
        return '<p class="prose">%s</p>' % esc('Merging %s opens nothing: no other open task waits for it.' % root)
    rows = ['<div class="tnode root"><b>%s</b> %s<span class="who">%s</span></div>' % (_key(root), esc(fit(graph[root].get('title') or '', 320, 15)), esc(owner))]
    for step in steps:
        shown = step[:TREE_WIDE]
        boxes = []
        for k in shown:
            who = (sched.get(k) or {}).get('owner') or 'nobody yet'
            when = (sched.get(k) or {}).get('start_text') or ''
            more = len([q for q in graph[k].get('preds') or [] if q in open_]) - 1
            boxes.append('<div class="tnode"><b>%s</b> %s<span class="who">%s</span>%s%s</div>' % (_key(k), esc(fit(graph[k].get('title') or '', 300, 14)), esc(who), '<span class="when">starts %s</span>' % esc(_day_of(when)) if when else '', '<span class="also">also waits for %s</span>' % _num(more) if more > 0 else ''))
        if len(step) > TREE_WIDE:
            boxes.append('<div class="tnode more">+%s more</div>' % _num(len(step) - TREE_WIDE))
        rows.append('<div class="tstep">%s</div>' % ''.join(boxes))
    return '<div class="tree" style="%s"><p class="tlead">%s</p>%s</div>' % (people.style(owner) if owner in people.devs else '', esc('When %s is merged it opens:' % root), ''.join(rows))
OWN_TALL, THEIRS_TALL = (12, 10)
OWN_DOT, OWN_STEP = (8, 10)

def own_work(plan, people, pid):
    graph, sched = (plan['graph']['tasks'], plan['schedule']['tasks'])
    _states, open_ = task_states(plan)
    owner = {k: (sched.get(k) or {}).get('owner') for k in open_}
    mine = {k for k in open_ if owner.get(k) == pid}
    own_links, in_links, before = ([], [], set())
    for k in sorted(mine, key=natural_key):
        for q in graph[k].get('preds') or []:
            if q not in open_:
                continue
            if q in mine:
                own_links.append((q, k))
            else:
                in_links.append((q, k))
                before.add(q)
    parent = {k: k for k in mine}

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in own_links:
        ra, rb = (root(a), root(b))
        if ra != rb:
            parent[ra] = rb
    groups = {}
    for k in mine:
        groups.setdefault(root(k), []).append(k)
    biggest = max((len(v) for v in groups.values()), default=0)
    alone = sum((1 for v in groups.values() if len(v) == 1))
    joined = sorted((sorted(v, key=natural_key) for v in groups.values() if len(v) > 1), key=lambda v: (-len(v), natural_key(v[0])))
    return {'mine': mine, 'own_links': own_links, 'in_links': in_links, 'before': before, 'biggest': biggest, 'alone': alone, 'joined': joined}

def own_paths(plan, work):
    graph = plan['graph']['tasks']
    mine = work['mine']
    preds = {k: [] for k in mine}
    for q, k in work['own_links']:
        preds[k].append(q)
    for k in preds:
        preds[k].sort(key=natural_key)
    order = sorted(mine, key=lambda k: (graph[k]['level'], natural_key(k)))
    left = set(mine)
    paths = []
    while True:
        best, back, top = ({}, {}, None)
        for k in order:
            if k not in left:
                continue
            best[k], back[k] = (1, None)
            for q in preds[k]:
                if q in best and best[q] + 1 > best[k]:
                    best[k], back[k] = (best[q] + 1, q)
            if top is None or best[k] > best[top]:
                top = k
        if top is None or best[top] < 2:
            return paths
        path = []
        while top is not None:
            path.append(top)
            top = back[top]
        path.reverse()
        paths.append(path)
        left.difference_update(path)

def team_paths(plan, people):
    got = getattr(people, '_paths', None)
    if got is None:
        got = [(pid, path) for pid in people.devs for path in own_paths(plan, own_work(plan, people, pid))]
        people._paths = got
    return got

def team_chain(plan, index):
    where = {k: i for i, k in enumerate(index)}
    chain = [where[k] for k in (plan['cpm'].get('critical_paths') or [[]])[0] or [] if k in where]
    return chain if len(chain) > 1 else []

def _square_key():
    out = []
    for state, said in STATES:
        out.append('<span class="key %s"><i></i>%s</span>' % (SQ_CLASS[state], esc(said)))
    return '<p class="legend">%s</p>' % ''.join(out)

def _can_start_list(plan, people, pid):
    graph, sched = (plan['graph']['tasks'], plan['schedule']['tasks'])
    states, open_ = task_states(plan)
    rank = {row['key']: row.get('rank', 1 << 30) for row in plan.get('order') or []}
    mine = [k for k in open_ if (sched.get(k) or {}).get('owner') == pid and states[k] == 'ready']
    mine.sort(key=lambda k: (rank.get(k, 1 << 30), natural_key(k)))
    where = space_order(plan)[5]
    if not mine:
        return '<p class="prose">%s</p>' % esc('Nothing of theirs can be started right now: every open task of theirs has another open task before it.')
    rows = []
    for k in mine:
        opens = len([s for s in graph[k].get('succs') or [] if s in open_])
        rows.append('<li data-i="%d"><b>%s</b> %s<span class="opens">%s</span></li>' % (where[k], _key(k), esc(fit(graph[k].get('title') or '', 300, 14)), esc('opens %s' % _num(opens) if opens else 'opens nothing')))
    return '<p class="listlead">%s</p><ul class="canlist" data-who="%s">%s</ul>' % (esc('%s they could start right now, in the order the plan would take them:' % _count(len(mine), 'task')), esc(pid), ''.join(rows))

def path_waits(plan, pid, path, open_=None):
    graph, sched = (plan['graph']['tasks'], plan['schedule']['tasks'])
    if open_ is None:
        open_ = task_states(plan)[1]
    on = set(path)
    off = {q for k in path for q in graph[k].get('preds') or [] if q in open_ and q not in on}
    return (len(off), sum((1 for q in off if (sched.get(q) or {}).get('owner') != pid)))

def _wait_words(off, others):
    if not off:
        return 'waits for nothing off it'
    if not others:
        return 'also waits for %s of theirs' % _count(off, 'task')
    if others == off:
        return 'also waits for %s held by others' % _count(off, 'task')
    return 'also waits for %s, %s held by others' % (_count(off, 'task'), _num(others))

def _path_list(plan, people, pid, work):
    states, open_ = task_states(plan)
    total = len(work['mine'])
    mine = [(i, path) for i, (who, path) in enumerate(team_paths(plan, people)) if who == pid]
    if not mine:
        return '<p class="note">%s</p>' % esc('No task of theirs waits for another task of theirs, so they have no path: each of their %s is taken on its own.' % _count(total, 'task'))
    on = sum((len(path) for _i, path in mine))
    said = 'They have %s, the longest of %s. %s of their %s %s on no path.' % (_count(len(mine), 'path'), _count(len(mine[0][1]), 'task'), _num(total - on), _count(total, 'task'), 'is' if total - on == 1 else 'are')
    rows = []
    for n, (i, path) in enumerate(mine, 1):
        off, others = path_waits(plan, pid, path, open_)
        rows.append('<li><button class="pathbtn" data-path="%d"><span class="pn">%s</span><span class="pc">%s</span><span class="pw">%s</span><span class="keys">%s</span></button></li>' % (i, esc('Path %d' % n), esc(_count(len(path), 'task')), esc(_wait_words(off, others)), ''.join(('<span class="pk"><i class="sq %s"></i>%s</span>' % (SQ_CLASS[states[k]], esc(k)) for k in path))))
    return '<details class="paths" open><summary>%s<span class="hint">%s</span></summary><p class="note">%s %s</p><ol class="pathlist">%s</ol></details>' % (esc('Their %s' % _count(len(mine), 'path')), esc('press to hide or show'), esc(PATH_SAID), esc(said), ''.join(rows))

def _own_panel(plan, people, pid):
    graph, sched = (plan['graph']['tasks'], plan['schedule']['tasks'])
    states, _open = task_states(plan)
    work = own_work(plan, people, pid)
    mine, before = (work['mine'], work['before'])
    if not mine:
        return ''
    where = space_order(plan)[5]
    rank = {row['key']: row.get('rank', 0) for row in plan.get('order') or []}
    depths = sorted({graph[k]['level'] for k in mine | before})
    mine_at, before_at = ({}, {})
    x = 0
    head, gap = (16, 10)
    top_h = 0
    for level in depths:
        here = sorted((k for k in mine if graph[k]['level'] == level), key=lambda k: (rank.get(k, 1 << 30), natural_key(k)))
        theirs = sorted((k for k in before if graph[k]['level'] == level), key=natural_key)
        cols = max(1, -(-len(here) // OWN_TALL), -(-len(theirs) // THEIRS_TALL))
        for i, k in enumerate(theirs):
            before_at[k] = (x + i // THEIRS_TALL * OWN_STEP, i % THEIRS_TALL * OWN_STEP)
        base = THEIRS_TALL * OWN_STEP + gap
        for i, k in enumerate(here):
            mine_at[k] = (x + i // OWN_TALL * OWN_STEP, base + i % OWN_TALL * OWN_STEP)
        top_h = max(top_h, base + min(len(here), OWN_TALL) * OWN_STEP)
        x += cols * OWN_STEP + 5
    width, height = (x - 5 + OWN_DOT, top_h + head + 6)
    at = dict(before_at)
    at.update(mine_at)
    out = ['<g class="inlinks">']
    for q, k in work['in_links']:
        if q in at and k in at:
            out.append('<line x1="%d" y1="%d" x2="%d" y2="%d"/>' % (at[q][0] + OWN_DOT // 2, at[q][1] + head + OWN_DOT // 2, at[k][0] + OWN_DOT // 2, at[k][1] + head + OWN_DOT // 2))
    out.append('</g><g class="ownlinks">')
    for q, k in work['own_links']:
        if q in at and k in at:
            out.append('<line x1="%d" y1="%d" x2="%d" y2="%d"/>' % (at[q][0] + OWN_DOT // 2, at[q][1] + head + OWN_DOT // 2, at[k][0] + OWN_DOT // 2, at[k][1] + head + OWN_DOT // 2))
    out.append('</g><g class="theirs">')
    for k, (dx, dy) in sorted(before_at.items(), key=lambda it: natural_key(it[0])):
        out.append(_squares([k], {k: (dx, dy)}, where, states, head, OWN_DOT))
    out.append('</g><g class="own">')
    for k, (dx, dy) in sorted(mine_at.items(), key=lambda it: natural_key(it[0])):
        out.append(_squares([k], {k: (dx, dy)}, where, states, head, OWN_DOT))
    out.append('</g>')
    out.append('<text x="0" y="%d" font-size="%d" fill="var(--ink2)">%s</text>' % (head - 5, design.LABEL, esc('held by others, theirs wait for these')))
    out.append('<text x="0" y="%d" font-size="%d" fill="var(--ink2)">%s</text>' % (THEIRS_TALL * OWN_STEP + head + 7, design.LABEL, esc('their own tasks')))
    svg = _svg(width, height, "%s's tasks as dots, with the links that touch them." % pid, ''.join(out), 'own')
    said = '%s links join two of their own tasks, and %s held by other people %s before them. This shows what stands before their work, not what their work opens for other people.' % (_num(len(work['own_links'])), _count(len(before), 'task'), 'stands' if len(before) == 1 else 'stand')
    return '<div class="ownwrap" style="%s" data-who="%s">%s%s<p class="said panelsaid"></p><p class="note">%s</p>%s%s</div>' % (people.style(pid), esc(pid), _square_key(), _chart("%s's tasks and the links that touch them" % pid, svg, width), esc(said), _path_list(plan, people, pid, work), _can_start_list(plan, people, pid))

def _person_card(plan, people, pid):
    graph = plan['graph']['tasks']
    sched = plan['schedule']['tasks']
    per, _total = state_counts(plan, people)
    counts = per.get(pid) or {}
    path = [k for k in (plan['schedule']['developers'].get(pid) or {}).get('path') or [] if k in graph]
    head = '<p class="who"><span class="gl" aria-hidden="true">%s</span>%s</p>' % (esc(people.glyph(pid)), esc(pid))
    line = esc('%s. %s started, %s in review, %s ready, %s locked.' % (_count(sum(counts.values()), 'task'), _num(counts.get('doing', 0)), _num(counts.get('review', 0)), _num(counts.get('ready', 0)), _num(counts.get('waiting', 0))))
    if not path:
        return '<div class="card" style="%s">%s<p class="line">%s</p><p class="prose">%s</p></div>' % (people.style(pid), head, line, esc('The plan gives them nothing at all.'))
    now, rest = (path[0], path[1:1 + NEXT_ROWS])
    rows = ['<li><b>Now</b> %s %s%s</li>' % (_key(now), esc(fit(graph[now].get('title') or '', 300, 14)), ' <span class="when">until %s</span>' % esc(_day_of((sched.get(now) or {}).get('done_text') or '')) if (sched.get(now) or {}).get('done_text') else '')]
    for k in rest:
        when = (sched.get(k) or {}).get('start_text') or ''
        rows.append('<li>%s %s%s</li>' % (_key(k), esc(fit(graph[k].get('title') or '', 300, 14)), ' <span class="when">starts %s</span>' % esc(_day_of(when)) if when else ''))
    left = len(path) - 1 - len(rest)
    if left > 0:
        rows.append('<li class="rest">%s</li>' % esc('+%s after.' % _count(left, 'task')))
    return '<div class="card" style="%s">%s<p class="line">%s</p>%s<ul class="next">%s</ul>%s</div>' % (people.style(pid), head, line, _own_panel(plan, people, pid), ''.join(rows), _opens_tree(plan, people, now, pid))

def _s_people(plan, people):
    if not people.devs:
        return '<section id="b3" aria-labelledby="q3b"><p class="eyebrow">The people</p><h2 class="q" id="q3b">Who does what?</h2><p class="because">No developer is kept in this plan.</p></section>'
    return '<section id="b3" aria-labelledby="q3b"><p class="eyebrow">The people</p><h2 class="q" id="q3b">Who does what, and what does it open?</h2><div class="cards">%s</div></section>' % ''.join((_person_card(plan, people, pid) for pid in people.devs))

def _decisions(plan, people):
    sched = plan['schedule']['developers']
    order = {row['key']: row for row in plan.get('order') or []}
    pieces = sorted(((p, pid) for pid in sched for p in sched[pid].get('pieces') or []), key=lambda it: (it[0].get('start', 0), it[0].get('task') or ''))
    want = [('start', 'carried on a task they had already begun'), ('build', 'took a task nobody was on'), ('merge', "began a task that somebody else's merge had just freed")]
    out = []
    for cause, said in want:
        found = next((it for it in pieces if str(it[0].get('cause') or '').split(':')[0] == cause), None)
        if not found:
            continue
        piece, pid = found
        why = (order.get(piece.get('task')) or {}).get('text') or ''
        out.append('<li><b>%s</b> — %s %s. %s%s</li>' % (esc(_day_of(piece.get('start_text') or '')), esc(pid), esc(said), _key(piece.get('task') or ''), ' ' + esc(why) if why else ''))
    return ''.join(out)

def _s_how(plan, people):
    graph, sched = (plan['graph']['tasks'], plan['schedule']['tasks'])
    open_ = {k for k, v in graph.items() if v.get('kind') == 'open'}
    links = [(q, k) for k in open_ for q in graph[k].get('preds') or [] if q in open_]
    same = sum((1 for q, k in links if (sched.get(q) or {}).get('owner') and (sched.get(q) or {}).get('owner') == (sched.get(k) or {}).get('owner')))
    rule = 'Whenever anything finishes, every free developer first carries on work they already hold — a fix, then the next part of something, then a task they had started — and only then takes a new one. A new task goes to whoever can finish it earliest, and a tie goes to the lower key.'
    queue = ''
    if links and people.devs:
        queue = "A developer's list is a queue and not a chain: %s of the %s links join two tasks of one person, which is %.0f%%, and handing the work out at random among %s would give about %d%%." % (_num(same), _num(len(links)), 100.0 * same / len(links), _people_word(len(people.devs)), round(100.0 / len(people.devs)))
    rows = _decisions(plan, people)
    return '<section id="b4" aria-labelledby="q4"><p class="eyebrow">The working</p><h2 class="q" id="q4">How did the plan choose?</h2><p class="because">%s</p>%s<p class="note">%s</p></section>' % (esc(rule), '<p class="prose">%s</p><ol class="ol">%s</ol>' % (esc('Three choices it really made, one of each kind:'), rows) if rows else '', esc(queue))

def _nav3():
    out = []
    for i, word in ((1, 'Answer'), (2, 'Map'), (3, 'People'), (4, 'How')):
        out.append('<a href="#b%d"><span class="n">%d</span>%s</a>' % (i, i, word))
    return '<nav class="nav" aria-label="The three screens"><div class="wrap">%s%s</div></nav>' % (''.join(out), '<button id="theme" class="chip">Dark</button>')

def render_brief(plan, title='Plan'):
    if not plan.get('ok'):
        body = '<section id="b1" aria-labelledby="q1"><p class="eyebrow">The plan</p><h1 class="q" id="q1">Can this plan be made?</h1><p class="a small">No.</p><p class="because">The plan was not made, so there is no date, no queue and no bottleneck. Every reason the input was refused is below, in the words of the thing that refused it.</p><ul class="ol">%s</ul></section>' % ''.join(('<li>%s</li>' % _say(p['text']) for p in plan.get('problems') or []))
        return _page(title, '', '', body, '<footer class="wrap"><p><b>%s</b></p><p>%s</p><p>%s</p></footer>' % (esc(credit_text()), esc(address_text()), esc('The plan was refused, so this page carries no numbers at all. It loads nothing from anywhere and works with the machine offline.')))
    people = People(plan)
    body = '\n'.join([_s_answer(plan, people), _s_space(plan, people), _s_people(plan, people), _s_how(plan, people), _fold('rest', 'The rest of the numbers', 'every count this page leaves out, and what it does not know', _q_trust(plan) + _q_stuck(plan))])
    return _page(title, _mast(plan, people), _nav3(), body, _foot(plan))
