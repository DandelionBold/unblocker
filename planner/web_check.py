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
from datetime import date, timedelta
from .graph_core import weekly_history
from .report import esc
from .shapes import natural_key, parse_clock, parse_start
from .web_core import Page, _working, callout, card, date_of, href_task, link_person, num, stat, stats, table
WEEKS_AHEAD = 4
TRUST_WEEKS = 4
TRUST_MISS = 25
KINDS = (('written', 'written', 'tasks written'), ('reviewed', 'reviewed', 'reviews passed'))
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
DAY_NAMES = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
RECENT_WITH_DAYS = 10
ON_PLAN_DAYS = 0.5
LOOK_AHEAD = 5
LEAST_DAYS = 10
OVERDUE_ROWS = 40

def _day(iso):
    return date.fromisoformat(str(iso)[:10])

def day_words(iso, year=True):
    d = _day(iso)
    return '%d %s%s' % (d.day, MONTHS[d.month - 1], ' %d' % d.year if year else '')

def week_weekday(history):
    weeks = (history or {}).get('weeks') or []
    if 'events' not in (history or {}) and weeks:
        return _day(weeks[-1]).weekday()
    return 6

def coming_weeks(made_on, history, n=WEEKS_AHEAD):
    first = _day(made_on)
    want = week_weekday(history)
    while first.weekday() != want:
        first += timedelta(days=1)
    return [(first + timedelta(days=7 * i)).isoformat() for i in range(n)]

def _dates(plan):
    axis = plan.get('axis') or {}
    per_day = axis.get('minutes_per_day')
    known = {}

    def of(minute):
        if not per_day or not isinstance(minute, (int, float)):
            return None
        i = int(minute // per_day)
        if i not in known:
            known[i] = date_of(plan, minute)
        return known[i]
    return of

def planned_ends(plan):
    sched = plan.get('schedule') or {}
    ends = {}
    for pid, dev in (sched.get('developers') or {}).items():
        for p in dev.get('pieces') or []:
            if p.get('kind') != 'build' or p.get('end') is None:
                continue
            key = p.get('part') or p.get('task')
            if key not in ends or p['end'] > ends[key][0]:
                ends[key] = (p['end'], pid, p.get('task'))
    written = {}
    for end, pid, task in ends.values():
        if task not in written or end < written[task][0]:
            written[task] = (end, pid)
    passed, seen = ({}, set())
    for group in ('reviewers', 'developers'):
        for pid, row in (sched.get(group) or {}).items():
            for r in row.get('reviews') or []:
                if r.get('id') in seen or r.get('returned') or r.get('end') is None:
                    continue
                seen.add(r.get('id'))
                task = str(r.get('part') or '').split('#')[0]
                if task not in passed or r['end'] < passed[task][0]:
                    passed[task] = (r['end'], r.get('reviewer') or pid)
    return (written, passed)

def _end_day(of, end):
    return of(end - 1 if isinstance(end, (int, float)) and end > 0 else end)

def planned_days(plan):
    of = _dates(plan)
    out = {}
    for kind, found in zip(('written', 'reviewed'), planned_ends(plan)):
        days = out.setdefault(kind, {})
        for task in sorted(found, key=lambda k: natural_key(str(k))):
            end, pid = found[task]
            day = _end_day(of, end)
            if task and day:
                days.setdefault(day, {}).setdefault(str(pid), []).append(str(task))
    return out

def task_days(rec):
    out = {}
    for kind, by_day in ((rec or {}).get('days') or {}).items():
        for day, people in (by_day or {}).items():
            for pid, keys in (people or {}).items():
                for key in keys or ():
                    out.setdefault(str(key), {})[kind] = (str(day)[:10], str(pid))
    return out

def planned_counts(plan, weeks):
    of = _dates(plan)
    last = (_day(weeks[-1]) + timedelta(days=7)).isoformat() if weeks else ''

    def week(iso):
        if not iso or iso < weeks[0] or iso >= last:
            return None
        return max((w for w in weeks if w <= iso))
    written, passed = planned_ends(plan)
    people = [str(p.get('id')) for p in (plan.get('team') or {}).get('people') or []]
    out = {pid: {'written': {w: 0 for w in weeks}, 'reviewed': {w: 0 for w in weeks}} for pid in people}
    for kind, found in (('written', written), ('reviewed', passed)):
        for end, pid in found.values():
            w = week(_end_day(of, end))
            if w is not None:
                out.setdefault(str(pid), {'written': {x: 0 for x in weeks}, 'reviewed': {x: 0 for x in weeks}})[kind][w] += 1
    return out

def record_of(plan, made_on):
    params = plan.get('parameters') or {}
    history = params.get('pace_history')
    if not plan.get('ok') or not history:
        return None
    weeks = coming_weeks(made_on, history)
    sched = plan.get('schedule') or {}
    pace = {}
    for p in (plan.get('team') or {}).get('people') or []:
        got = {}
        for kind in ('writes', 'reviews'):
            m = (p.get('pace') or {}).get(kind) if isinstance(p.get('pace'), dict) else None
            if isinstance(m, dict) and m.get('used') is not None:
                got[kind] = m['used']
        pace[str(p.get('id'))] = got
    named = {}
    of = _dates(plan)
    for name in ('all_written', 'all_merged'):
        moment = sched.get(name) or {}
        named[name] = {'text': moment.get('text'), 'date': _end_day(of, moment.get('minute'))}
    first = ((plan.get('axis') or {}).get('days') or [{}])[0].get('date')
    return {'made_on': made_on, 'measured_on': history.get('measured_on'), 'weeks': weeks, 'start': params.get('start'), 'first_day': first, 'days': planned_days(plan), 'pace': pace, 'plan': planned_counts(plan, weeks), 'all_written': named['all_written'], 'all_merged': named['all_merged'], 'open': (plan.get('counts') or {}).get('open')}

def without_days(rec):
    return {k: v for k, v in rec.items() if k != 'days'}

def miss(planned, happened):
    if not planned:
        return None
    return round((happened - planned) * 100.0 / planned)

def checked_weeks(records, history):
    if not history or not records:
        return []
    h = weekly_history(history)
    end = _day(h['measured_on'])
    out = []
    for w in h.get('weeks') or []:
        if _day(w) + timedelta(days=7) > end:
            continue
        made = [r for r in records if w in (r.get('weeks') or []) and str(r.get('made_on')) <= w]
        if not made:
            continue
        rec = max(made, key=lambda r: str(r.get('made_on')))
        people, team = ({}, {k: [0, 0] for k, _, _ in KINDS})
        for pid in sorted(rec.get('plan') or {}, key=natural_key):
            row = {}
            for kind, _, _ in KINDS:
                planned = (rec['plan'][pid].get(kind) or {}).get(w) or 0
                happened = (((h.get(kind) or {}).get(pid) or {}).get(w) or {}).get('count', 0)
                row[kind] = (planned, happened)
                team[kind][0] += planned
                team[kind][1] += happened
            people[pid] = row
        out.append({'week': w, 'made_on': rec.get('made_on'), 'people': people, 'team': {k: tuple(v) for k, v in team.items()}})
    return out

def week_right(week):
    for kind, _, _ in KINDS:
        m = miss(*week['team'][kind])
        if m is not None and abs(m) > TRUST_MISS:
            return False
    return True

def verdict(weeks):
    if len(weeks) < TRUST_WEEKS:
        return ('info', 'Not enough weeks yet (%d of %d).' % (len(weeks), TRUST_WEEKS))
    last = weeks[-TRUST_WEEKS:]
    off = sum((1 for w in last if not week_right(w)))
    if not off:
        return ('good', 'The last four weekly predictions were within %d%%: the dates have earned trust.' % TRUST_MISS)
    return ('warn', 'Off by more than %d%% in %d of the last %d weeks.' % (TRUST_MISS, off, TRUST_WEEKS))

def day_moves(records):
    out, before = ([], None)
    for r in sorted(records, key=lambda r: str(r.get('made_on'))):
        row = {'made_on': r.get('made_on')}
        for name, short in (('all_written', 'written'), ('all_merged', 'merged')):
            got = r.get(name) or {}
            row[short] = got
            was = (before or {}).get(name) or {}
            row[short + '_moved'] = (_day(got['date']) - _day(was['date'])).days if got.get('date') and was.get('date') else None
        out.append(row)
        before = r
    return out

def dow_words(iso, ref=None):
    d = _day(iso)
    year = ' %d' % d.year if ref is not None and _day(ref).year != d.year else ''
    return '%s %d %s%s' % (DAY_NAMES[d.weekday()], d.day, MONTHS[d.month - 1], year)

class WorkDays:

    def __init__(self, plan):
        self.weekdays, self.holidays = _working(plan)

    def works(self, d):
        return d.weekday() in self.weekdays and d.isoformat() not in self.holidays

    def _step(self, iso, by):
        d = _day(iso)
        for _ in range(3700):
            if self.works(d):
                break
            d += timedelta(days=by)
        return d.isoformat()

    def on_or_after(self, iso):
        return self._step(iso, 1)

    def on_or_before(self, iso):
        return self._step(iso, -1)

    def span(self, first, last):
        out, d, end = ([], _day(first), _day(last))
        while d <= end:
            if self.works(d):
                out.append(d.isoformat())
            d += timedelta(days=1)
        return out

def first_day_of(rec, plan, cal=None):
    cal = cal or WorkDays(plan)
    if rec.get('first_day'):
        return str(rec['first_day'])[:10]
    axis = plan.get('axis') or {}
    try:
        day, minute = parse_start(rec.get('start'))
        late = minute is not None and minute >= parse_clock(axis.get('day_start')) + int(axis.get('minutes_per_day'))
    except (ValueError, TypeError):
        day, late = (_day(rec.get('made_on')), False)
    if late or not cal.works(day):
        day += timedelta(days=1)
    return cal.on_or_after(day.isoformat())

def has_days(rec):
    return isinstance(rec.get('days'), dict)

def pick_base(records, history, plan, asked=None):
    records = sorted(records, key=lambda r: str(r.get('made_on')))
    for r in records:
        if asked and str(r.get('made_on')) == asked:
            return r
    cal = WorkDays(plan)
    measured = str(history.get('measured_on'))[:10]
    started = [r for r in records if first_day_of(r, plan, cal) < measured]
    for group in ([r for r in started if has_days(r)], started, [r for r in records if has_days(r)], records):
        if group:
            return group[0]
    return None

def _reach(curve, value, at):
    here = curve[at]
    if value == here:
        return 0.0

    def point(i):
        return curve[i] if i >= 0 else 0
    if value < here:
        i = at
        while i >= 0 and point(i - 1) > value:
            i -= 1
        low = point(i - 1)
        return at - (i - 1 + (value - low) / float(point(i) - low))
    i = at + 1
    while i < len(curve) and curve[i] < value:
        i += 1
    if i >= len(curve):
        return None
    return i - 1 + (value - curve[i - 1]) / float(curve[i] - curve[i - 1]) - at

def compare(planned, done, at):
    p, d = (planned[at], done[at])
    diff = d - p
    days = _reach(planned, d, at)
    if days is not None and days < ON_PLAN_DAYS:
        state = 'on'
    else:
        state = 'ahead' if diff > 0 else 'behind'
    return {'planned': p, 'done': d, 'diff': diff, 'days': days, 'state': state}

def _running(per_day, axis):
    out, total, days, i = ([], 0, sorted(per_day), 0)
    for day in axis:
        while i < len(days) and days[i] <= day:
            total += per_day[days[i]]
            i += 1
        out.append(total)
    return out

def _planned_by_day(rec, cal, first):
    planned = {'written': {}, 'reviewed': {}}
    if has_days(rec):
        for kind in planned:
            for day, people in (rec['days'].get(kind) or {}).items():
                for who, keys in (people or {}).items():
                    mine = planned[kind].setdefault(str(who), {})
                    mine[str(day)[:10]] = mine.get(str(day)[:10], 0) + len(keys or ())
        return (planned, None)
    weeks = sorted(rec.get('weeks') or [])
    for pid, kinds in (rec.get('plan') or {}).items():
        for kind in planned:
            for w, n in ((kinds or {}).get(kind) or {}).items():
                days = [d for d in cal.span(w, (_day(w) + timedelta(days=6)).isoformat()) if d >= first]
                for d in days if n else ():
                    mine = planned[kind].setdefault(str(pid), {})
                    mine[d] = mine.get(d, 0) + n / float(len(days))
    return (planned, (_day(weeks[-1]) + timedelta(days=6)).isoformat() if weeks else None)

def on_track(rec, history, plan):
    cal = WorkDays(plan)
    measured = str(history.get('measured_on'))[:10]
    daily = has_days(rec)
    made = str(rec.get('made_on'))[:10]
    first = first_day_of(rec, plan, cal)
    if not daily and rec.get('weeks'):
        first = cal.on_or_after(max(first, sorted(rec['weeks'])[0]))
    planned, covered = _planned_by_day(rec, cal, first)
    last_planned = max([d for kind in planned.values() for mine in kind.values() for d in mine] + [first])
    check_day = cal.on_or_before((_day(measured) - timedelta(days=1)).isoformat())
    started = check_day >= first
    end = max(last_planned, check_day, measured) if covered is None else max(covered, first)
    axis = cal.span(first, end) or [first]
    index = {d: i for i, d in enumerate(axis)}
    at = min(index.get(check_day, len(axis) - 1), len(axis) - 1) if started else -1
    now = index.get(measured) if measured >= first else None
    upto = now if now is not None else at
    plan_days = task_days(rec)
    counted = {'written': {}, 'reviewed': {}}
    for e in sorted(history.get('events') or [], key=lambda e: str(e.get('day'))):
        day, kind, key = (str(e.get('day'))[:10], e.get('kind'), str(e.get('key')))
        if kind not in counted or day > measured or key in counted[kind]:
            continue
        in_plan = kind in (plan_days.get(key) or {})
        if daily and (not (day > made or (day == made and in_plan))):
            continue
        if not daily and day < first:
            continue
        counted[kind][key] = (max(cal.on_or_before(day), first), str(e.get('who') or ''), in_plan)
    done = {'written': {}, 'reviewed': {}}
    for kind in counted:
        for _key, (day, who, _in) in counted[kind].items():
            mine = done[kind].setdefault(who, {})
            mine[day] = mine.get(day, 0) + 1
    people = sorted({w for kind in planned for w in planned[kind]} | {w for kind in done for w in done[kind]}, key=natural_key)
    lines = {}
    for who in people:
        lines[who] = {}
        for kind in planned:
            p = _running(planned[kind].get(who) or {}, axis)
            d = _running(done[kind].get(who) or {}, axis)[:upto + 1]
            if p[-1] or (d and d[-1]):
                lines[who][kind] = {'planned': p, 'done': d}
    team = {}
    for kind in planned:
        rows = [lines[who][kind] for who in people if kind in lines[who]]
        team[kind] = {'planned': [sum((r['planned'][i] for r in rows)) for i in range(len(axis))], 'done': [sum((r['done'][i] for r in rows)) for i in range(upto + 1)]}
    out = {'daily': daily, 'made_on': made, 'first_day': first, 'measured_on': measured, 'check_day': axis[at] if started else None, 'started': started, 'axis': axis, 'at': at, 'now': now, 'covered': covered if covered is not None and started and (check_day > covered) else None, 'team': team, 'people': lines, 'overdue': {'written': [], 'reviewed': []}, 'early': {'written': 0, 'reviewed': 0}, 'unplanned': {'written': 0, 'reviewed': 0}}
    if not started:
        return out
    check = axis[at]
    for row in [team] + [lines[who] for who in people]:
        for kind in row:
            row[kind]['at'] = compare(row[kind]['planned'], row[kind]['done'], at)
    for kind in counted:
        for key, (day, _who, in_plan) in counted[kind].items():
            if day > check:
                continue
            if not in_plan:
                out['unplanned'][kind] += 1 if daily else 0
            elif plan_days[key][kind][0] > check:
                out['early'][kind] += 1
    if daily:
        late = set()
        for kind in ('written', 'reviewed'):
            for key in sorted(plan_days, key=natural_key):
                got = plan_days[key].get(kind)
                if not got or got[0] > check or key in counted[kind] or (key in late):
                    continue
                out['overdue'][kind].append({'key': key, 'day': got[0], 'who': got[1], 'late': at - index.get(cal.on_or_before(got[0]), 0)})
            late = {row['key'] for row in out['overdue']['written']}
            out['overdue'][kind].sort(key=lambda row: row['day'])
    return out
CSS = '\n.ck-bars{display:flex;flex-direction:column;gap:var(--sp-sm)}\n.ck-row{display:grid;grid-template-columns:minmax(6rem,10rem) minmax(0,1fr) minmax(7rem,auto);gap:var(--sp-xs) var(--sp-md);align-items:center}\n.ck-who{font-weight:var(--w-mid);color:var(--ink);overflow-wrap:anywhere}\n.ck-pair{display:flex;flex-direction:column;gap:2px;min-width:0}\n.ck-bar{display:block;height:.6rem;border-radius:var(--r-ctl);min-width:2px}\n.ck-plan{border:var(--bw-hair) solid var(--ink2);background:transparent}\n.ck-real{background:var(--ink)}\n.ck-num{font:var(--type-floor)/var(--lh-head) var(--mono);color:var(--ink2)}\n.ck-key{display:flex;gap:var(--sp-lg);flex-wrap:wrap;font-size:var(--type-floor);color:var(--ink2);margin:0 0 var(--sp-md)}\n.ck-key span{display:inline-flex;align-items:center;gap:var(--sp-xs)}\n.ck-key .ck-bar{width:1.5rem}\n.ck-h{margin:var(--sp-md) 0 var(--sp-s);font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink)}\n@media (max-width:760px){.ck-row{grid-template-columns:minmax(0,1fr)}}\n.ck-heads{display:grid;gap:var(--gap-grid);grid-template-columns:repeat(auto-fit,minmax(min(100%,16rem),1fr));margin-top:var(--sp-sm)}\n.ck-head{display:flex;flex-direction:column;gap:var(--sp-xs);background:var(--card);border:var(--bw-hair) solid var(--rule);\n  border-left:var(--bw-edge) solid var(--line-mark);border-radius:var(--r-box);padding:var(--sp-md) var(--sp-lg);min-width:0}\n.ck-head.ck-behind{border-left-color:var(--bad)}\n.ck-head.ck-ahead{border-left-color:var(--good)}\n.ck-hl{font:var(--w-mid) var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink2)}\n.ck-hv{font:var(--w-bold) var(--type-question)/1.15 var(--sans);font-variant-numeric:tabular-nums lining-nums;color:var(--ink)}\n.ck-behind .ck-hv,.ck-d.ck-behind{color:var(--bad)}\n.ck-ahead .ck-hv,.ck-d.ck-ahead{color:var(--good)}\n.ck-hn{font-size:var(--type-floor);line-height:var(--lh-head);color:var(--ink2)}\n.ck-d{font-weight:var(--w-mid);white-space:nowrap}\n.ck-d.ck-on{color:var(--ink2);font-weight:var(--w-body)}\n.ck-note{margin:var(--sp-sm) 0 0;font-size:var(--type-floor);color:var(--ink2);max-width:var(--measure-lead)}\n.ck-hp{padding:0 var(--sp-lg);margin-top:var(--sp-md);margin-bottom:var(--sp-sm)}\n.ck-form{display:flex;flex-wrap:wrap;align-items:center;gap:var(--sp-s) var(--sp-md);margin:var(--sp-md) 0 0;font-size:var(--type-floor);color:var(--ink2)}\n.ck-form select{width:auto;max-width:100%}\n.ck-sec{margin:var(--sp-2xl) 0 var(--sp-xs);font:var(--w-mid) var(--type-sub)/var(--lh-title) var(--sans);color:var(--ink)}\n.ck-charts{display:grid;gap:var(--sp-lg);grid-template-columns:repeat(auto-fit,minmax(min(100%,22rem),1fr))}\n.ck-charts.ck-small{grid-template-columns:repeat(auto-fill,minmax(min(100%,16rem),1fr))}\n.ck-fig{margin:0;min-width:0}\n.ck-fig figcaption{font:var(--w-mid) var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink);display:flex;\n  flex-wrap:wrap;gap:0 var(--sp-sm);justify-content:space-between}\n.ck-fn{font-weight:var(--w-body)}\n.ck-svg{display:block;width:100%;height:auto}\n.ck-svg text{font-size:11px;fill:var(--ink2);font-family:var(--sans)}\n.ck-g{stroke:var(--chart-grid);stroke-width:1}\n.ck-ax{stroke:var(--chart-axis);stroke-width:1}\n.ck-lp{fill:none;stroke:var(--ink2);stroke-width:1.5;stroke-dasharray:5 4}\n.ck-ld{fill:none;stroke:var(--who,var(--accent));stroke-width:2.5;stroke-linejoin:round;stroke-linecap:round}\n.ck-lt{stroke:var(--who,var(--accent));stroke-width:1.5;stroke-dasharray:2 3}\n.ck-pt{fill:var(--who,var(--accent))}\n.ck-pn{fill:var(--card);stroke:var(--who,var(--accent));stroke-width:2}\n.ck-now{stroke:var(--ink);stroke-width:1;stroke-dasharray:2 2}\n.ck-svg text.ck-nowt{fill:var(--ink);font-weight:600}\n.ck-hit{fill:var(--ink);fill-opacity:0}\n.ck-hit:hover{fill-opacity:.07}\n.ck-tip{position:fixed;z-index:60;background:var(--ink);color:var(--paper);padding:var(--sp-s) var(--sp-m);\n  border-radius:var(--r-ctl);font:var(--type-floor)/1.35 var(--sans);pointer-events:none;max-width:20rem}\n.ck-tip[hidden]{display:none}\n.ck-more{padding:0 var(--sp-lg) var(--sp-sm);font-size:var(--type-floor)}\n.ck-more p{margin:var(--sp-xs) 0 0;line-height:1.9}\n'
JS = '\n(function(){\nvar tip=null;\nfunction hide(){if(tip){tip.hidden=true;}}\nfunction show(e){\n  var t=e.target,s=t&&t.getAttribute?t.getAttribute("data-tip"):null;\n  if(!s||!t.classList||!t.classList.contains("ck-hit")){hide();return;}\n  if(!tip){tip=document.createElement("div");tip.className="ck-tip";tip.setAttribute("role","status");document.body.appendChild(tip);}\n  tip.textContent=s;tip.hidden=false;\n  var w=tip.offsetWidth,h=tip.offsetHeight,x=e.clientX+14,y=e.clientY+16;\n  if(x+w>window.innerWidth-8){x=e.clientX-w-14;}\n  if(y+h>window.innerHeight-8){y=e.clientY-h-16;}\n  tip.style.left=Math.max(4,x)+"px";tip.style.top=Math.max(4,y)+"px";\n}\nfunction ready(){\n  var all=document.querySelectorAll(".ck-hit > title"),i;\n  if(!all.length){return;}\n  for(i=0;i<all.length;i++){all[i].parentNode.setAttribute("data-tip",all[i].textContent);\n    all[i].parentNode.removeChild(all[i]);}\n  document.addEventListener("mousemove",show);\n  document.addEventListener("click",show);\n  document.addEventListener("scroll",hide,true);\n}\nif(document.readyState==="loading"){document.addEventListener("DOMContentLoaded",ready);}else{ready();}\n})();\n'

def _miss_words(m):
    if m is None:
        return 'none planned'
    if m == 0:
        return 'as planned'
    return '%d%% %s' % (abs(m), 'more' if m > 0 else 'fewer')

def _bar_row(who, planned, happened, top):
    width = lambda n: '%.1f%%' % (100.0 * n / top) if top else '0%'
    m = miss(planned, happened)
    off = m is not None and abs(m) > TRUST_MISS
    return '<div class="ck-row"><span class="ck-who">%s</span><span class="ck-pair" role="img" aria-label="%s: planned %s, happened %s"><span class="ck-bar ck-plan" style="width:%s"></span><span class="ck-bar ck-real" style="width:%s"></span></span><span class="ck-num">%s planned, %s happened: %s%s</span></div>' % (esc(who), esc(who), num(planned), num(happened), width(planned), width(happened), num(planned), num(happened), '<strong>%s</strong>' % esc(_miss_words(m)) if off else esc(_miss_words(m)), ' (off)' if off else '')

def _week_card(week):
    parts = []
    for kind, _, words in KINDS:
        rows = [('The team',) + week['team'][kind]]
        rows += [(pid,) + week['people'][pid][kind] for pid in week['people'] if any(week['people'][pid][kind])]
        top = max((max(p, h) for _, p, h in rows)) or 1
        parts.append('<h3 class="ck-h">%s</h3><div class="ck-bars">%s</div>' % (esc(words[:1].upper() + words[1:]), ''.join((_bar_row(who, p, h, top) for who, p, h in rows))))
    verdict_word = 'within %d%%' % TRUST_MISS if week_right(week) else 'off by more than %d%%' % TRUST_MISS
    return card('Week of %s' % day_words(week['week']), '<p class="ck-num">Planned on %s; the team was %s.</p>%s' % (esc(day_words(week['made_on'])), esc(verdict_word), ''.join(parts)))

def _moved(n):
    if n is None:
        return ''
    if n == 0:
        return 'did not move'
    return '%s day%s %s' % (num(abs(n)), '' if abs(n) == 1 else 's', 'later' if n > 0 else 'earlier')

def _days_card(records):
    rows = []
    for r in reversed(day_moves(records)):
        rows.append([esc(day_words(r['made_on'])), esc(r['written'].get('text') or 'no day'), esc(_moved(r['written_moved'])), esc(r['merged'].get('text') or 'no day'), esc(_moved(r['merged_moved']))])
    return card('How the two named days moved', table('The two named days in each record, newest first', ['Planned on', 'All code written', 'Moved', 'All merged', 'Moved'], rows, hide_caption=True), flush=True)
UNITS = {'written': ('task', 'Tasks written', 'tasks written', 'Writing'), 'reviewed': ('review', 'Reviews passed', 'reviews passed', 'Reviews')}
MARKS = {'behind': '&#9660;', 'ahead': '&#9650;', 'on': '&#9679;'}

def _count(n, word):
    n = int(round(n))
    return '%s %s%s' % (num(n), word, '' if n == 1 else 's')

def _whole(n):
    return num(int(round(n)))

def _days_words(days):
    if days is None:
        return 'more than the whole plan holds'
    half = round(days * 2) / 2.0
    if half < ON_PLAN_DAYS:
        return 'less than half a working day'
    return 'about %s working day%s' % ('%d' % half if half == int(half) else '%.1f' % half, '' if half == 1 else 's')

def gap_words(c, kind):
    if c['state'] == 'on':
        return 'On plan'
    return '%s by %s' % ('Behind' if c['state'] == 'behind' else 'Ahead', _count(abs(c['diff']), UNITS[kind][0]))

def _gap_note(c, kind):
    n = abs(int(round(c['diff'])))
    if not n:
        return 'exactly as planned'
    if c['state'] == 'on':
        return '%s %s, %s' % (_count(n, UNITS[kind][0]), 'behind' if c['diff'] < 0 else 'ahead', _days_words(c['days']))
    return _days_words(c['days'])

def _diff_cell(c):
    n = abs(int(round(c['diff'])))
    if not n:
        return '<span class="ck-d ck-on">as planned</span>'
    word = 'behind' if c['diff'] < 0 else 'ahead'
    return '<span class="ck-d ck-%s"><span aria-hidden="true">%s</span> %s %s</span>' % (c['state'], MARKS[word], _whole(n), word)

def _nice_top(n):
    n, step = (max(1, n), 1)
    while True:
        for m in (1, 2, 5):
            if n <= m * step * 4:
                unit = m * step
                return (unit * int(-(-n // unit)), unit)
        step *= 10

def chart_svg(title, row, track, small=False):
    axis, at, now = (track['axis'], track['at'], track['now'])
    shown = min(len(axis), max(LEAST_DAYS, max(at, now if now is not None else -1) + 1 + LOOK_AHEAD))
    P, D = (row['planned'][:shown], row['done'][:shown])
    W, H = (300, 150) if small else (520, 230)
    L, R, T, B = (40, 12, 20, 24)
    pw, ph = (W - L - R, H - T - B)
    top, unit = _nice_top(max([P[-1]] + D))

    def X(i):
        return L + (i + 1) * pw / float(shown)

    def Y(v):
        return T + ph * (1 - v / float(top))
    ref = track['measured_on']
    o = ['<svg class="ck-svg" viewBox="0 0 %d %d" role="img" aria-label="%s">' % (W, H, esc('%s: the plan and what was done, working day by working day' % title))]
    for v in [0, top] if small else [unit * i for i in range(top // unit + 1)]:
        o.append('<line class="%s" x1="%d" y1="%.1f" x2="%d" y2="%.1f"/><text x="%d" y="%.1f" text-anchor="end">%s</text>' % ('ck-ax' if v == 0 else 'ck-g', L, Y(v), W - R, Y(v), L - 5, Y(v) + 4, _whole(v)))
    last_x = -100
    for i in range(shown):
        d = _day(axis[i])
        if i and (d - _day(axis[i - 1])).days == 1:
            continue
        if X(i) - last_x < 46 or X(i) > W - R - 14:
            continue
        last_x = X(i)
        o.append('<line class="ck-g" x1="%.1f" y1="%d" x2="%.1f" y2="%d"/><text x="%.1f" y="%d" text-anchor="middle">%d %s</text>' % (X(i), T + ph, X(i), T + ph + 4, X(i), H - 6, d.day, MONTHS[d.month - 1]))

    def line(vals, first=-1):
        return ' '.join(('%.1f,%.1f' % (X(first + j), Y(v)) for j, v in enumerate(vals)))
    o.append('<polyline class="ck-lp" points="%s"/>' % line([0] + P))
    if at >= 0:
        x = X(at)
        right = x < L + pw * 0.6
        o.append('<line class="ck-now" x1="%.1f" y1="%d" x2="%.1f" y2="%d"/><text class="ck-nowt" x="%.1f" y="%d" text-anchor="%s">to %s</text>' % (x, T - 8, x, T + ph, x + (4 if right else -4), T - 9, 'start' if right else 'end', esc(dow_words(axis[at]))))
        o.append('<polyline class="ck-ld" points="%s"/>' % line([0] + D[:at + 1]))
        if shown <= 40:
            o += ['<circle class="ck-pt" cx="%.1f" cy="%.1f" r="2.6"/>' % (X(i), Y(D[i])) for i in range(at + 1)]
    if now is not None and at < now < shown:
        before = D[at] if at >= 0 else 0
        o.append('<line class="ck-lt" x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/><circle class="ck-pn" cx="%.1f" cy="%.1f" r="3.4"/>' % (X(at), Y(before), X(now), Y(D[now]), X(now), Y(D[now])))
    step = pw / float(shown)
    for i in range(shown):
        day = dow_words(axis[i], ref)
        if i <= at:
            gap = int(round(D[i])) - int(round(P[i]))
            tip = '%s: planned %s, done %s (%s)' % (day, _whole(P[i]), _whole(D[i]), 'as planned' if not gap else '%s %s' % (_whole(abs(gap)), 'behind' if gap < 0 else 'ahead'))
        elif i == now:
            tip = '%s (today, not finished): planned %s, done so far %s' % (day, _whole(P[i]), _whole(D[i]))
        else:
            tip = '%s: planned %s' % (day, _whole(P[i]))
        o.append('<rect class="ck-hit" x="%.1f" y="%d" width="%.1f" height="%d"><title>%s</title></rect>' % (X(i) - step / 2, T, step, ph, esc(tip)))
    o.append('</svg>')
    return ''.join(o)

def _figure(title, row, track, small=False, style='', note=''):
    return '<figure class="ck-fig"%s><figcaption>%s%s</figcaption>%s</figure>' % (' style="%s"' % style if style else '', esc(title), ' <span class="ck-fn">%s</span>' % note if note else '', chart_svg(title, row, track, small))

def _legend(track):

    def line(cls):
        return '<svg width="28" height="10" aria-hidden="true"><line class="%s" x1="1" y1="5" x2="27" y2="5"/></svg>' % cls
    items = ['<span>%sThe plan</span>' % line('ck-lp'), '<span>%sDone</span>' % line('ck-ld')]
    if track['now'] is not None and track['now'] > track['at']:
        items.append('<span><svg width="12" height="10" aria-hidden="true"><circle class="ck-pn" cx="6" cy="5" r="3.4"/></svg>Today so far (%s, not finished)</span>' % esc(dow_words(track['measured_on'])))
    return '<p class="ck-key">%s</p><p class="ck-note">Each point is the total since %s, at the end of a working day. Days off are left out. Point at a day for its numbers.</p>' % (''.join(items), esc(dow_words(track['first_day'], track['measured_on'])))

def _head_tile(kind, c):
    return '<div class="ck-head ck-%s"><span class="ck-hl">%s</span><span class="ck-hv"><span aria-hidden="true">%s</span> %s</span><span class="ck-hn">%s</span><span class="ck-hn">planned %s, done %s</span></div>' % (c['state'], esc(UNITS[kind][1]), MARKS[c['state']], esc(gap_words(c, kind)), esc(_gap_note(c, kind)), _whole(c['planned']), _whole(c['done']))

def _headline(track):
    ref = track['measured_on']
    if not track['started']:
        first = track['first_day']
        words = 'Nothing to compare yet. This plan starts on %s, and the pace history is measured up to %s. A day counts once it has passed: the first day shows here with a pace history measured after %s. Until then the charts show what the plan expects.' % (dow_words(first, ref), dow_words(ref), dow_words(first, ref))
        n = min(5, len(track['axis']))
        tiles = [stat('The plan starts', dow_words(first, ref), 'its first working day')]
        tiles += [stat('%s, first %d working days' % (UNITS[k][1], n), int(round(track['team'][k]['planned'][n - 1])), 'what the plan expects') for k in ('written', 'reviewed')]
        return callout('info', words, 'Are we on plan?') + stats(tiles)
    said = []
    for kind in ('written', 'reviewed'):
        c = track['team'][kind]['at']
        name, verb = (UNITS[kind][3].lower(), 'is' if kind == 'written' else 'are')
        if c['state'] == 'on':
            said.append('%s %s on plan' % (name, verb))
        else:
            said.append('%s %s %s (%s)' % (name, verb, gap_words(c, kind).lower(), _days_words(c['days'])))
    states = {track['team'][k]['at']['state'] for k in ('written', 'reviewed')}
    tone = 'warn' if 'behind' in states else 'good'
    title = 'Behind the plan' if 'behind' in states else 'Ahead of the plan' if states == {'ahead'} else 'On plan'
    words = 'Up to the end of %s: %s.' % (dow_words(track['check_day'], ref), '; '.join(said))
    out = callout(tone, words[0].upper() + words[1:], title)
    out += '<div class="ck-heads">%s</div>' % ''.join((_head_tile(k, track['team'][k]['at']) for k in ('written', 'reviewed')))
    at, now = (track['at'], track['now'])
    if now is not None and now > at:
        got = {k: (track['team'][k]['done'][now] - track['team'][k]['done'][at], track['team'][k]['planned'][now] - track['team'][k]['planned'][at]) for k in ('written', 'reviewed')}
        out += '<p class="ck-note">Today, %s, so far: %s written and %s passed (the plan for the whole day: %s and %s). Today joins the numbers above once it has passed.</p>' % (esc(dow_words(ref)), _count(got['written'][0], 'task'), _count(got['reviewed'][0], 'review'), _whole(got['written'][1]), _whole(got['reviewed'][1]))
    return out

def _who(ctx, who):
    return link_person(ctx.people, who) if who in ctx.people.rows else esc(who)

def _people_card(ctx, track):
    head = ['Person', 'Written: planned', 'Done', 'Difference', 'Reviews: planned', 'Done', 'Difference']
    rows = []
    for name, row in [('<strong>The team</strong>', track['team'])] + [(_who(ctx, who), track['people'][who]) for who in track['people'] if track['people'][who]]:
        cells = [name]
        for kind in ('written', 'reviewed'):
            c = (row.get(kind) or {}).get('at')
            cells += [_whole(c['planned']), _whole(c['done']), _diff_cell(c)] if c else ['', '', '']
        rows.append(cells)
    ref = track['measured_on']
    return card('Each person, up to the end of %s' % dow_words(track['check_day'], ref), table('Planned and done since %s, person by person' % dow_words(track['first_day'], ref), head, rows, num=(1, 2, 4, 5), hide_caption=True), flush=True)

def _people_charts(ctx, track):
    figs = []
    for who, row in track['people'].items():
        for kind in ('written', 'reviewed'):
            if kind not in row:
                continue
            c = row[kind].get('at')
            figs.append(_figure('%s: %s' % (who, UNITS[kind][2]), row[kind], track, small=True, style=ctx.people.style(who) if who in ctx.people.rows else '', note=_diff_cell(c) if c else ''))
    if not figs:
        return ''
    return card('Each person, day by day', '<div class="ck-charts ck-small">%s</div>' % ''.join(figs))

def _overdue_card(ctx, track):
    ref = track['measured_on']
    parts = []
    tasks = (ctx.plan.get('graph') or {}).get('tasks') or {}
    for kind, words in (('written', 'Not written yet'), ('reviewed', 'Written, but the review has not passed')):
        found = track['overdue'][kind]
        if not found:
            continue
        rows = []
        for row in found[:OVERDUE_ROWS]:
            key = '<a class="tk" href="%s">%s</a>' % (href_task(row['key']), esc(row['key'])) if row['key'] in tasks else esc(row['key'])
            rows.append([key, esc((tasks.get(row['key']) or {}).get('title') or ''), esc(dow_words(row['day'], ref)), _who(ctx, row['who']), 'that day' if not row['late'] else _count(row['late'], 'working day')])
        more = ''
        if len(found) > OVERDUE_ROWS:
            rest = found[OVERDUE_ROWS:]
            more = '<details class="ck-more"><summary>And %s more</summary><p>%s</p></details>' % (_whole(len(rest)), ' '.join(('<a class="tk" href="%s">%s</a>' % (href_task(r['key']), esc(r['key'])) for r in rest)))
        parts.append('<h3 class="ck-h ck-hp">%s: %s</h3>%s%s' % (esc(words), _count(len(found), UNITS[kind][0]), table(words, ['Task', 'Title', 'Planned for', 'Who', 'Late by'], rows, wrap=(1,), hide_caption=True), more))
    if not parts:
        parts.append('<p class="ck-note ck-hp">Nothing: every task the plan had written or reviewed by %s is done.</p>' % esc(dow_words(track['check_day'], ref)))
    early, extra = (track['early'], track['unplanned'])
    parts.append('<p class="ck-note ck-hp">Done early (the plan had them on a later day): %s written, %s passed. Not in this plan (added or changed after it was made): %s written, %s passed. Both count as done above.</p>' % (_count(early['written'], 'task'), _count(early['reviewed'], 'review'), _count(extra['written'], 'task'), _count(extra['reviewed'], 'review')))
    return card('Should be done by now, but is not', ''.join(parts), flush=True)

def _base_form(records, base, plan, track):
    ref = track['measured_on']

    def label(r):
        return 'Plan made on %s, starts %s%s' % (dow_words(r['made_on'], ref), dow_words(first_day_of(r, plan), ref), '' if has_days(r) else ' (weekly numbers only)')
    if len(records) < 2:
        said = label(base)
        return '<p class="ck-note">Compared with the %s. It is the only saved plan; when there are more, you can pick which one to compare with here.</p>' % esc(said[0].lower() + said[1:])
    options = ''.join(('<option value="%s"%s>%s</option>' % (esc(r['made_on']), ' selected' if r is base else '', esc(label(r))) for r in records))
    return '<form class="ck-form" method="get" action="/check"><label for="ck-base">Compare with</label><select id="ck-base" name="base">%s</select><button class="btn" type="submit">Show</button></form><p class="ck-note">Unless you pick one, this is the oldest saved plan that has already started.</p>' % options

def track_part(ctx, records, history):
    if 'events' not in history:
        return callout('info', 'The day-by-day view needs a pace history with events (one line for each task written and each review passed, with its day). This one holds weekly counts only, so only the weekly check below can be shown.', 'Are we on plan?')
    base = pick_base(records, history, ctx.plan, str(ctx.query.get('base') or '') or None)
    track = on_track(base, history, ctx.plan)
    parts = [_headline(track), _base_form(records, base, ctx.plan, track)]
    if not track['daily']:
        note = 'This saved plan holds weekly numbers only: it is from before each task&#8217;s day was kept, or older than the %d newest records, which alone keep it. Each week&#8217;s number is shared evenly over its working days, and there is no list of late tasks.' % RECENT_WITH_DAYS
        if track['covered']:
            note += ' It reaches only to %s, so the comparison stops there.' % esc(dow_words(track['covered'], track['measured_on']))
        parts.append(callout('info', '', 'Rough numbers', html=note))
    parts.append(card('The team, day by day', _legend(track) + '<div class="ck-charts">%s</div>' % ''.join((_figure(UNITS[k][1], track['team'][k], track) for k in ('written', 'reviewed')))))
    if track['started']:
        parts.append(_people_card(ctx, track))
    parts.append(_people_charts(ctx, track))
    if track['started'] and track['daily']:
        parts.append(_overdue_card(ctx, track))
    return ''.join(parts)

def check_page(ctx):
    meta = ctx.meta.get('check') or {}
    records = sorted(meta.get('records') or [], key=lambda r: str(r.get('made_on')))
    folder = meta.get('folder') or 'plan-history'
    history = (ctx.plan.get('parameters') or {}).get('pace_history')
    sub = 'Are we working to the plan? What a saved plan expected by now against what the tracker counted, and how its dates moved.'
    if not history:
        body = callout('info', 'This plan is not made from a pace history, so there is nothing to check it against and no record is kept. Start the app with --pace-history (or a team file that names one): each time it plans, it keeps what the plan expects in each of the next four weeks, and this page sets that against what the tracker counts once those weeks have passed.')
        return Page('Was it right?', body, subtitle=sub, active='check')
    weeks = checked_weeks(records, history)
    parts = [track_part(ctx, records, history)] if records else []
    kind, words = verdict(weeks)
    if records:
        parts.append('<h2 class="ck-sec">Week by week: were the plan&#8217;s numbers right?</h2>')
    parts.append(callout(kind, words, 'The weekly check' if records else 'The verdict'))
    if not records:
        parts.append(callout('info', "No record is kept yet. Each time the app plans from the pace history it writes one into %s beside the input: what the plan expects each person to write and review in each of the next four weeks. When a week has passed, give the app the new pace history and re-read; the plan's numbers for that week then show here against what happened." % folder))
        return Page('Was it right?', ''.join(parts), subtitle=sub, active='check')
    last = records[-1]
    parts.append(stats([stat('Records kept', len(records), 'the last on %s' % day_words(last['made_on'])), stat('Weeks checked', len(weeks), '%d make a verdict' % TRUST_WEEKS), stat('Open tasks', last.get('open'), 'in the last record')]))
    if not weeks:
        first = min((w for r in records for w in r.get('weeks') or [] if w >= str(r.get('made_on'))), default=None)
        ready = day_words((_day(first) + timedelta(days=7)).isoformat()) if first else None
        parts.append(callout('info', 'No week can be checked yet: a week counts once it has passed and the pace history holds it. The first is the week of %s, which can be checked from %s with a pace history measured then.' % (day_words(first), ready) if first else 'No week can be checked yet.'))
    else:
        parts.append('<p class="ck-key"><span><span class="ck-bar ck-plan"></span>What the plan said</span><span><span class="ck-bar ck-real"></span>What happened</span></p>')
        parts += [_week_card(w) for w in reversed(weeks)]
    parts.append(_days_card(records))
    return Page('Was it right?', ''.join(parts), subtitle=sub, active='check')
ROUTES = [('/check', check_page)]
