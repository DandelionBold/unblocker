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
from .shapes import natural_key
from .web_core import Page, callout, card, date_of, num, stat, stats, table
WEEKS_AHEAD = 4
TRUST_WEEKS = 4
TRUST_MISS = 25
KINDS = (('written', 'written', 'tasks written'), ('reviewed', 'reviewed', 'reviews passed'))
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')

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
    per_day, t0 = (axis.get('minutes_per_day'), axis.get('t0') or 0)
    known = {}

    def of(minute):
        if not per_day or not isinstance(minute, (int, float)):
            return None
        i = int((minute - t0) // per_day)
        if i not in known:
            known[i] = date_of(plan, minute)
        return known[i]
    return of

def planned_counts(plan, weeks):
    sched = plan.get('schedule') or {}
    of = _dates(plan)
    last = (_day(weeks[-1]) + timedelta(days=7)).isoformat() if weeks else ''

    def week(iso):
        if not iso or iso < weeks[0] or iso >= last:
            return None
        return max((w for w in weeks if w <= iso))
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
    people = [str(p.get('id')) for p in (plan.get('team') or {}).get('people') or []]
    out = {pid: {'written': {w: 0 for w in weeks}, 'reviewed': {w: 0 for w in weeks}} for pid in people}
    for kind, found in (('written', written), ('reviewed', passed)):
        for end, pid in found.values():
            w = week(of(end))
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
    for name in ('all_written', 'all_merged'):
        moment = sched.get(name) or {}
        named[name] = {'text': moment.get('text'), 'date': date_of(plan, moment.get('minute'))}
    return {'made_on': made_on, 'measured_on': history.get('measured_on'), 'weeks': weeks, 'start': params.get('start'), 'pace': pace, 'plan': planned_counts(plan, weeks), 'all_written': named['all_written'], 'all_merged': named['all_merged'], 'open': (plan.get('counts') or {}).get('open')}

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
CSS = '\n.ck-bars{display:flex;flex-direction:column;gap:var(--sp-sm)}\n.ck-row{display:grid;grid-template-columns:minmax(6rem,10rem) minmax(0,1fr) minmax(7rem,auto);gap:var(--sp-xs) var(--sp-md);align-items:center}\n.ck-who{font-weight:var(--w-mid);color:var(--ink);overflow-wrap:anywhere}\n.ck-pair{display:flex;flex-direction:column;gap:2px;min-width:0}\n.ck-bar{display:block;height:.6rem;border-radius:var(--r-ctl);min-width:2px}\n.ck-plan{border:var(--bw-hair) solid var(--ink2);background:transparent}\n.ck-real{background:var(--ink)}\n.ck-num{font:var(--type-floor)/var(--lh-head) var(--mono);color:var(--ink2)}\n.ck-key{display:flex;gap:var(--sp-lg);flex-wrap:wrap;font-size:var(--type-floor);color:var(--ink2);margin:0 0 var(--sp-md)}\n.ck-key span{display:inline-flex;align-items:center;gap:var(--sp-xs)}\n.ck-key .ck-bar{width:1.5rem}\n.ck-h{margin:var(--sp-md) 0 var(--sp-s);font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink)}\n@media (max-width:760px){.ck-row{grid-template-columns:minmax(0,1fr)}}\n'
JS = ''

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

def check_page(ctx):
    meta = ctx.meta.get('check') or {}
    records = sorted(meta.get('records') or [], key=lambda r: str(r.get('made_on')))
    folder = meta.get('folder') or 'plan-history'
    history = (ctx.plan.get('parameters') or {}).get('pace_history')
    sub = "The plan's weekly numbers against what the tracker counted, and how its dates moved."
    if not history:
        body = callout('info', 'This plan is not made from a pace history, so there is nothing to check it against and no record is kept. Start the app with --pace-history (or a team file that names one): each time it plans, it keeps what the plan expects in each of the next four weeks, and this page sets that against what the tracker counts once those weeks have passed.')
        return Page('Was it right?', body, subtitle=sub, active='check')
    weeks = checked_weeks(records, history)
    parts = []
    kind, words = verdict(weeks)
    parts.append(callout(kind, words, 'The verdict'))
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
