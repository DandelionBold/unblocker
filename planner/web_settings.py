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
from datetime import date, timedelta
from . import brief
from .report import esc
from .shapes import PARAMETER_NAMES, natural_key, parse_date
from .web_core import Page, callout, card, href, num, stat, stats, table
FIELDS = {'developers': 'developers', 'reviewers': 'reviewers', 'review_hours': 'review_hours', 'in_hand': 'in_hand', 'review_order': 'review_order', 'review_wait_limit_days': 'review_wait_limit_days', 'status': 'status_%d', 'status_name': 'status_name_%d', 'person': 'person_%s', 'writes': 'writes_%s', 'write_pace': 'write_pace_%s', 'reviews': 'reviews_%s', 'review_pace': 'review_pace_%s', 'first': 'first_%s', 'drop': 'drop', 'back': 'back', 'start_when': 'start_when', 'target_per_week': 'target_per_week', 'hand_out': 'hand_out', 'review_target_per_week': 'review_target_per_week', 'writers_review': 'writers_review', 'writers_review_pace': 'writers_review_pace', 'holidays_add': 'holidays_add', 'holiday_drop': 'holiday_drop', 'away': 'away_%s'}
DATE_HOW = 'a day as 2026-12-24, or days in a row as 2026-12-24 to 2026-12-31; several separated by commas'
SPAN_DAYS_MOST = 366
WRITERS_REVIEWS = [('off', 'Only the reviewers review', 'The people who write never review; reviews wait for the reviewers.'), ('on', 'Writers review too, when they have nothing to write', 'A writer with nothing they can start reviews until something opens, then goes back to writing. Nobody reviews a task they wrote.')]
START_WHENS = [('merged', 'When the code before it is merged', 'A task waits until every task it needs has passed review and is merged.'), ('written', 'When the code before it is written', 'A task starts as soon as every task it needs is written and handed to review; its own review still waits for those merges.')]
HAND_OUTS = [('free', 'Whoever is free first', 'The first person with free hands takes the next task.'), ('earliest', 'Whoever would finish it earliest', 'Each task goes to the person who would have it written soonest, counting their pace and what they already hold.'), ('areas', 'The people who own its area', 'Each area is owned by the people named on most of its tasks; a task goes to an owner of its area. Owning is a preference: someone with no task they can start in their own areas takes work from another, so nobody sits idle.')]
FIRSTS = [('review', 'Reviews first'), ('write', 'Writes first')]
REVIEW_ORDERS = [('frees_most', 'The review that frees the most work'), ('first_come', 'First come, first served')]
READINGS = [('closed', 'done'), ('mine', 'started'), ('with_reviewer', 'in review'), ('returned', 'sent back'), ('waiting', 'not started'), ('cancelled', 'cancelled')]
READING_WORD = dict(READINGS)
CSS = '\n.st-lead{margin-bottom:0;font-size:var(--type-mid);color:var(--ink);max-width:var(--measure-lead)}\n.st-form > * + *{margin-top:var(--sp-lg)}\n.st-f{display:grid;grid-template-columns:repeat(auto-fill,minmax(15rem,1fr));gap:var(--sp-lg) var(--sp-xl)}\n.st-i label,.st-i .st-l{display:block;font:var(--w-mid) var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink)}\n.st-i input,.st-sel{font:var(--type-mid)/var(--lh-head) var(--mono);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-s) var(--sp-md);\n  margin-top:var(--sp-xs);width:100%;max-width:10rem}\n.st-sel{font-family:var(--sans);max-width:19rem}\n.st-v{margin:var(--sp-xs) 0 0;font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--mono);color:var(--ink);overflow-wrap:anywhere}\n.st-h{margin:var(--sp-xs) 0 0;font-size:var(--type-floor);color:var(--ink2);max-width:var(--measure-lead)}\n.st-save{display:flex;align-items:center;gap:var(--sp-md);flex-wrap:wrap}\n.st-save p{margin:0;font-size:var(--type-floor);color:var(--ink2)}\n.st-dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:var(--sp-s) var(--sp-xl);margin:0}\n.st-dl dt{color:var(--ink2);font-size:var(--type-floor)}\n.st-dl dd{margin:0;overflow-wrap:anywhere}\n.st-notes{margin:0;padding-left:var(--sp-xl)}\n.st-notes li + li{margin-top:var(--sp-s)}\n.st-links{display:flex;gap:var(--sp-sm);flex-wrap:wrap}\n.st-team{display:flex;flex-direction:column;gap:var(--sp-sm)}\n.st-p{display:grid;grid-template-columns:minmax(8rem,12rem) repeat(2,minmax(13rem,1fr)) minmax(9rem,auto) auto;\n  gap:var(--sp-sm) var(--sp-lg);align-items:center;padding:var(--sp-sm) var(--sp-md);border:var(--bw-hair) solid var(--rule);\n  border-radius:var(--r-ctl);background:var(--card)}\n.st-p.st-new{border-style:dashed;background:var(--sunk)}\n.st-pn{font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink);overflow-wrap:anywhere}\n.st-p input[type=text]{font:var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-xs) var(--sp-sm);width:100%}\n.st-role{display:flex;align-items:center;gap:var(--sp-s);flex-wrap:wrap;font-size:var(--type-floor);color:var(--ink2)}\n.st-role label{display:inline-flex;align-items:center;gap:var(--sp-xs);color:var(--ink);font-weight:var(--w-mid)}\n.st-role input[type=number]{font:var(--type-mid)/var(--lh-head) var(--mono);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-xs) var(--sp-sm);width:6.5rem}\n.st-p .st-sel{margin-top:0;max-width:9rem}\n.st-role .st-kind{flex:1 1 100%;color:var(--ink)}\n.st-fact{font-weight:var(--w-reg,400);color:var(--ink)}\n.st-with{display:inline-flex;align-items:center;gap:var(--sp-xs);flex-wrap:wrap}\n.st-with label{font-weight:var(--w-reg,400);color:var(--ink2)}\n.st-with input[type=number]::placeholder{color:var(--ink2);opacity:1}\n.st-back{padding:var(--sp-xs) var(--sp-sm);font-size:var(--type-floor)}\n.st-tg{display:flex;align-items:center;gap:var(--sp-s);flex-wrap:wrap;margin:0;\n  font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink)}\n.st-tg input{font:var(--type-mid)/var(--lh-head) var(--mono);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-s) var(--sp-md);width:6.5rem}\n.st-joker{grid-column:1/-1;margin:0;font-size:var(--type-floor);color:var(--ink2)}\n.st-tip{margin:var(--sp-md) 0 0;padding:var(--sp-sm) var(--sp-md);border-left:var(--bw-strong) solid var(--rule2);\n  font-size:var(--type-floor);color:var(--ink);max-width:var(--measure-lead)}\n.st-ch{border:0;margin:0;padding:0;min-width:0}\n.st-ch legend{font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink);padding:0;margin-bottom:var(--sp-sm)}\n.st-ch + .st-ch{margin-top:var(--sp-lg)}\n.st-opt{display:grid;grid-template-columns:auto minmax(0,1fr);gap:0 var(--sp-sm);align-items:start;\n  padding:var(--sp-sm) var(--sp-md);border:var(--bw-hair) solid var(--rule);border-radius:var(--r-ctl);max-width:46rem}\n.st-opt + .st-opt{margin-top:var(--sp-s)}\n.st-opt input{margin-top:.3em}\n.st-opt b{font-weight:var(--w-mid);color:var(--ink)}\n.st-opt span{grid-column:2;font-size:var(--type-floor);color:var(--ink2)}\n.st-opt:has(input:checked){border-color:var(--ink2)}\n.st-busy{font-weight:var(--w-mid);color:var(--ink)}\n.st-away{grid-column:1/-1;display:flex;align-items:center;gap:var(--sp-s) var(--sp-sm);flex-wrap:wrap;margin:0;\n  font-size:var(--type-floor);color:var(--ink2)}\n.st-away label{font-weight:var(--w-mid);color:var(--ink)}\n.st-away input[type=text],.st-tg input[type=text]{font:var(--type-mid)/var(--lh-head) var(--mono);color:var(--ink);\n  background:var(--card);border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);\n  padding:var(--sp-xs) var(--sp-sm);width:min(100%,26rem)}\n.st-days{list-style:none;margin:0 0 var(--sp-md);padding:0;display:flex;flex-direction:column;gap:var(--sp-s)}\n.st-days li{display:flex;align-items:center;gap:var(--sp-md);flex-wrap:wrap}\n@media (max-width:760px){.st-p{grid-template-columns:minmax(0,1fr)}}\n'
JS = "\n(function(){var f=document.querySelector('form.st-form');if(!f)return;\nf.addEventListener('submit',function(){var b=f.querySelectorAll('button');\nsetTimeout(function(){for(var i=0;i<b.length;i++){b[i].disabled=true;}},0);\nvar s=document.getElementById('st-state');if(s){s.textContent='Planning again\\u2026 this page comes back by itself when the new plan is ready.';s.className='st-busy';}});})();\n"

def team_values(params):
    dev = params.get('developers')
    if isinstance(dev, list):
        developers = ('names', [d.get('id') if isinstance(d, dict) else str(d) for d in dev])
    elif isinstance(dev, dict):
        developers = ('tracks', [(t, dev[t]) for t in sorted(dev, key=natural_key)])
    else:
        developers = ('number', dev if dev is not None else 1)
    rev = params.get('reviewers')
    reviewers = len(rev) if isinstance(rev, list) else rev or 0
    hours = params.get('review_hours')
    if isinstance(hours, dict):
        hours = hours.get('typical')
    return {'developers': developers, 'reviewers': reviewers, 'review_hours': hours, 'in_hand': params.get('in_hand', 1), 'review_order': params.get('review_order', 'first_come'), 'review_wait_limit_days': params.get('review_wait_limit_days', 20), 'start_when': params.get('start_when', 'merged'), 'target_per_week': params.get('target_per_week'), 'review_target_per_week': params.get('review_target_per_week'), 'writers_review': 'on' if params.get('writers_review') else 'off', 'writers_review_pace': params.get('writers_review_pace')}

def _measure(p, kind):
    pace = p.get('pace')
    got = pace.get(kind) if isinstance(pace, dict) else None
    return got if isinstance(got, dict) else None

def team_rows(plan):
    out = []
    for p in (plan.get('team') or {}).get('people') or []:
        role = p.get('role')
        free = bool(p.get('reviews_when_free'))
        if free:
            role = 'developer'
        writes = role in ('developer', 'joker')
        reviews = role in ('reviewer', 'joker')
        row = {'id': str(p.get('id')), 'writes': writes, 'reviews': reviews, 'first': p.get('first') or 'review' if role == 'joker' else 'review', 'days_off': sorted((str(d) for d in p.get('days_off') or []))}
        given = {'writes': p.get('velocity') if writes else None, 'reviews': p.get('review_velocity') if role == 'joker' else p.get('velocity') if role == 'reviewer' else None}
        for kind, short in (('writes', 'write'), ('reviews', 'review')):
            m = _measure(p, kind) if row[kind] else None
            measured = m.get('measured') if m else None
            used = m.get('used') if m and m.get('used') is not None else given[kind]
            if measured is not None:
                field = used if m.get('forced') else None
            else:
                field = used
            row.update({short + '_pace': field, short + '_measure': m, short + '_measured': measured, short + '_used': used})
        if free:
            m = _measure(p, 'reviews') or {}
            row['free_review'] = {'used': m.get('used', p.get('review_velocity')), 'from': m.get('from_setting')}
        out.append(row)
    return sorted(out, key=lambda r: natural_key(r['id']))

def paces_in_use(rows):
    return any((r.get('write_used', r['write_pace']) is not None or r.get('review_used', r['review_pace']) is not None for r in rows))
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')

def dates_in(text):
    out = set()
    for part in re.split('[,;\\n]', text or ''):
        part = part.strip()
        if not part:
            continue
        ends = [e.strip() for e in re.split('\\s+to\\s+', part, flags=re.I)]
        if len(ends) > 2:
            raise ValueError('"%s" is not a day or a span of days: write %s.' % (part, DATE_HOW))
        days = []
        for e in ends:
            try:
                days.append(parse_date(e))
            except ValueError:
                raise ValueError('"%s" is not a day: write %s.' % (e, DATE_HOW))
        first, last = (days[0], days[-1])
        if last < first:
            raise ValueError('"%s" ends before it starts: the first day comes first.' % part)
        if (last - first).days >= SPAN_DAYS_MOST:
            raise ValueError('"%s" is more than a year of days; give a shorter span.' % part)
        while first <= last:
            out.add(first.isoformat())
            first += timedelta(days=1)
    return sorted(out)

def spans_of(days):
    out = []
    for iso in sorted(set(days)):
        d = date.fromisoformat(iso)
        if out and date.fromisoformat(out[-1][1]) + timedelta(days=1) == d:
            out[-1] = (out[-1][0], iso)
        else:
            out.append((iso, iso))
    return out

def span_text(span):
    return span[0] if span[0] == span[1] else '%s to %s' % span

def span_words(span):
    a, b = (date.fromisoformat(span[0]), date.fromisoformat(span[1]))
    if a == b:
        return '%d %s %d' % (a.day, MONTHS[a.month - 1], a.year)
    return '%d %s%s to %d %s %d' % (a.day, MONTHS[a.month - 1], '' if a.year == b.year else ' %d' % a.year, b.day, MONTHS[b.month - 1], b.year)

def days_words(days):
    if not days:
        return 'none'
    n = len(set(days))
    return '%s (%s day%s)' % (', '.join((span_words(s) for s in spans_of(days))), num(n), '' if n == 1 else 's')

def day_words(day):
    try:
        _, month, d = (int(x) for x in str(day).split('-'))
        return '%d %s' % (d, MONTHS[month - 1])
    except (ValueError, IndexError):
        return str(day)

def measured_words(m, unit):
    if not m or m.get('measured') is None:
        return 'not measured: type a pace'
    said = 'measured: %s a day' % _pace(m['measured'])
    if m.get('count') is not None and m.get('week'):
        said += ' (%s %s in the week of %s)' % (num(m['count']), unit[:-1] if m['count'] == 1 else unit, day_words(m['week']))
    return said

def uses_words(row, short, unit):
    measured, used = (row.get(short + '_measured'), row.get(short + '_used', row[short + '_pace']))
    if measured is not None and row[short + '_pace'] is not None:
        return 'forced to %s a day (measured %s)' % (_pace(used), _pace(measured))
    if measured is not None:
        return 'the measured %s a day' % _pace(used if used is not None else measured)
    if used is not None:
        return '%s a day, typed in, not measured' % _pace(used)
    return 'no pace: each task is timed from its own hours' if short == 'write' else 'no pace: each review takes the hours set below'

def plan_line(row):
    parts = [(w, uses_words(row, s, u)) for k, s, u, w in (('writes', 'write', 'tasks', 'Writing'), ('reviews', 'review', 'reviews', 'Reviewing')) if row[k]]
    if len(parts) == 1:
        text = parts[0][1]
        return 'The plan uses ' + text if not text.startswith('forced') else 'Forced to' + text[len('forced to'):]
    return 'The plan uses: ' + '; '.join(('%s %s' % (w.lower(), t) for w, t in parts))

def hand_out_of(plan, rows=None):
    given = (plan.get('parameters') or {}).get('hand_out')
    if given:
        return given
    return 'earliest' if paces_in_use(team_rows(plan) if rows is None else rows) else 'free'

def _plain(value):
    if isinstance(value, float) and value == int(value):
        value = int(value)
    return num(value) if isinstance(value, int) else str(value)

def _pace(value):
    if value is None:
        return ''
    if isinstance(value, float):
        value = round(value, 2)
        if value == int(value):
            value = int(value)
    return str(value)
HELP = {'developers': 'How many people write the work. The plan shares the open tasks between them.', 'names': 'The plan uses these people, the ones the tracker assigns open work to. The number can be changed when the plan is given a number instead of names.', 'tracks': 'Developers for each kind of work, as the plan was given them.', 'reviewers': 'How many people review finished work at the same time. 0 means review is not held back by who is free.', 'review_order': 'Which waiting review a free reviewer takes: the one whose merge lets the most waiting tasks start, or simply the one that came first.', 'review_wait_limit_days': 'Every N working days a review waits counts like freeing one more task. Smaller means older reviews go sooner.', 'review_hours': 'How long one review takes, in hours, for a reviewer who has no pace.', 'in_hand': 'A limit, not a multiplier: nobody writes faster with a higher number. It is how many unfinished tasks one person may keep open at once. With 1 they start nothing new until their last task is through; raise it so people keep writing while their earlier work waits.', 'target_per_week': 'Tasks each person who writes is asked to finish in a week. It is drawn as a line on the pictures; it does not change the plan. Leave it empty for none.'}

def _field(name, label, value, helptext, editable, step='1', low='0', required=True):
    if editable:
        box = '<label for="st-%s">%s</label><input id="st-%s" name="%s" type="number" inputmode="decimal" min="%s" step="%s" value="%s"%s>' % (name, esc(label), name, esc(FIELDS[name]), low, step, esc('' if value is None else _raw(value)), ' required' if required else '')
    else:
        box = '<span class="st-l">%s</span><p class="st-v">%s</p>' % (esc(label), esc('none' if value is None else _plain(value)))
    return '<div class="st-i">%s<p class="st-h">%s</p></div>' % (box, esc(helptext))

def _select(name, label, value, options, helptext, editable):
    if editable:
        pick = ''.join(('<option value="%s"%s>%s</option>' % (esc(v), ' selected' if v == value else '', esc(w)) for v, w in options))
        box = '<label for="st-%s">%s</label><select class="st-sel" id="st-%s" name="%s">%s</select>' % (name, esc(label), name, esc(FIELDS[name]), pick)
    else:
        box = '<span class="st-l">%s</span><p class="st-v">%s</p>' % (esc(label), esc(dict(options).get(value, value)))
    return '<div class="st-i">%s<p class="st-h">%s</p></div>' % (box, esc(helptext))

def _raw(value):
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return str(value)

def _choice(name, legend, value, options, editable, extra=None):
    extra = extra or {}
    if not editable:
        word = next((w for v, w, _ in options if v == value), value)
        said = next((s for v, _, s in options if v == value), '')
        return '<div class="st-i"><span class="st-l">%s</span><p class="st-v">%s</p><p class="st-h">%s</p>%s</div>' % (esc(legend), esc(word), esc(said), extra.get(value, ''))
    opts = ''.join(('<label class="st-opt"><input type="radio" name="%s" value="%s"%s><b>%s</b><span>%s%s</span></label>' % (esc(FIELDS[name]), esc(v), ' checked' if v == value else '', esc(w), esc(s), extra.get(v, '')) for v, w, s in options))
    return '<fieldset class="st-ch"><legend>%s</legend>%s</fieldset>' % (esc(legend), opts)

def joker_words(first):
    return 'Writes and reviews: writes first, reviews when nothing waits to be written.' if first == 'write' else 'Writes and reviews: reviews first, writes when no review waits.'

def _role(n, kind, row, unit, can, who='The new person', fresh=False):
    short = 'write' if kind == 'writes' else 'review'
    word = 'Writes' if kind == 'writes' else 'Reviews'
    on, pace = (row[kind], row[short + '_pace'])
    m = row.get(short + '_measure')
    measured = row.get(short + '_measured')
    fact = measured_words(m, unit) if on and (not fresh) else ''
    if not can:
        if not on:
            return '<span class="st-role">does not %s</span>' % ('write' if kind == 'writes' else 'review')
        return '<span class="st-role"><b>%s</b>, <span class="st-fact">%s</span></span>' % (esc(word), esc(fact))
    pace_name = FIELDS[short + '_pace'] % n
    back = '<button class="btn st-back" type="submit" name="%s" value="%s:%s" aria-label="%s: back to the measured pace">Back to measured</button>' % (esc(FIELDS['back']), n, kind, esc('%s, %s' % (who, word.lower()))) if measured is not None and pace is not None else ''
    fact_html = '<span class="st-fact">, %s</span>' % esc(fact) if fact else ''
    if not on and (not fresh):
        return '<span class="st-role"><span class="st-kind"><label><input type="checkbox" name="%s" value="1">%s</label></span></span>' % (esc(FIELDS[kind] % n), word)
    return '<span class="st-role"><span class="st-kind"><label><input type="checkbox" name="%s" value="1"%s>%s</label>%s</span><span class="st-with"><label for="st-%s">Plan with<span class="vh"> (%s: %s a day)</span></label><input id="st-%s" name="%s" type="number" inputmode="decimal" min="0" step="any" value="%s" placeholder="%s"><span>a day</span>%s</span></span>' % (esc(FIELDS[kind] % n), ' checked' if on else '', word, fact_html, esc(pace_name), esc(who), esc(unit), esc(pace_name), esc(pace_name), esc(_pace(pace)), 'measured' if measured is not None else 'no pace', back)

def _person_row(n, row, can):
    both = row['writes'] and row['reviews']
    if can:
        name = '<input type="hidden" name="%s" value="%s"><span class="st-pn">%s</span>' % (esc(FIELDS['person'] % n), esc(row['id']), esc(row['id']))
        first = '<label class="vh" for="st-first-%s">What %s does first</label><select class="st-sel" id="st-first-%s" name="%s">%s</select>' % (n, esc(row['id']), n, esc(FIELDS['first'] % n), ''.join(('<option value="%s"%s>%s</option>' % (v, ' selected' if v == row['first'] else '', w) for v, w in FIRSTS))) if both else '<span></span>'
        drop = '<button class="btn" type="submit" name="%s" value="%s" aria-label="Take %s off the team">Take off</button>' % (esc(FIELDS['drop']), n, esc(row['id']))
    else:
        name, first, drop = ('<span class="st-pn">%s</span>' % esc(row['id']), '<span></span>', '')
    note = '<p class="st-joker">%s.%s%s</p>' % (esc(plan_line(row)), ' ' + esc(joker_words(row['first'])) if both else '', ' Also %s.' % esc(free_review_words(row)) if row.get('free_review') else '')
    return '<div class="st-p" role="group" aria-label="%s">%s%s%s%s%s%s%s</div>' % (esc(row['id']), name, _role(n, 'writes', row, 'tasks', can, row['id']), _role(n, 'reviews', row, 'reviews', can, row['id']), first, drop, note, _away(n, row, can))

def _away(n, row, can):
    days = row.get('days_off') or []
    if not can:
        return '<p class="st-away">Away: %s</p>' % esc(days_words(days)) if days else ''
    field = FIELDS['away'] % n
    return '<p class="st-away"><label for="st-%s">Away</label><input type="text" id="st-%s" name="%s" value="%s" placeholder="2026-12-24 to 2026-12-31" autocomplete="off" aria-describedby="st-away-how"><span>%s</span></p>' % (esc(field), esc(field), esc(field), esc(', '.join((span_text(s) for s in spans_of(days)))), esc('Away %s.' % days_words(days) if days else 'Never away.'))

def _holidays(ctx, can):
    days = sorted((str(d) for d in (ctx.plan.get('parameters') or {}).get('holidays') or []))
    spans = spans_of(days)
    if spans:
        items = ''.join(('<li><span>%s</span>%s</li>' % (esc(span_words(s)), '<button class="btn st-back" type="submit" name="%s" value="%s" aria-label="Take %s off">Take off</button>' % (esc(FIELDS['holiday_drop']), esc(span_text(s)), esc(span_words(s))) if can else '') for s in spans))
        listed = '<ul class="st-days">%s</ul>' % items
    else:
        listed = '<p class="st-h">None: everyone works every working day of the week.</p>'
    if not can:
        return listed
    add = '<p class="st-tg"><label for="st-hol">Add days nobody works</label><input type="text" id="st-hol" name="%s" placeholder="2026-12-24 to 2027-01-01" autocomplete="off" aria-describedby="st-away-how"><button class="btn" type="submit">Add</button></p>' % esc(FIELDS['holidays_add'])
    return listed + add + '<p class="st-h" id="st-away-how">Write %s. A person\'s own days away are on their row under The team.</p>' % esc(DATE_HOW)

def _new_row():
    n = 'new'
    blank = {'writes': True, 'reviews': False, 'write_pace': None, 'review_pace': None}
    return '<div class="st-p st-new" role="group" aria-label="Add a person"><span><label class="vh" for="st-new-name">Name of the person to add</label><input type="text" id="st-new-name" name="%s" placeholder="Add a person: their name" autocomplete="off"></span>%s%s<select class="st-sel" name="%s" aria-label="What they do first">%s</select><button class="btn" type="submit">Add</button></div>' % (esc(FIELDS['person'] % n), _role(n, 'writes', blank, 'tasks', True, fresh=True), _role(n, 'reviews', blank, 'reviews', True, fresh=True), esc(FIELDS['first'] % n), ''.join(('<option value="%s">%s</option>' % (v, w) for v, w in FIRSTS)))

def _team(ctx, can):
    rows = team_rows(ctx.plan)
    paced = paces_in_use(rows)
    parts = ['<div class="st-team">']
    parts += [_person_row(i, r, can) for i, r in enumerate(rows)]
    if can:
        parts.append(_new_row())
    parts.append('</div>')
    if any((r.get('write_measured') is not None or r.get('review_measured') is not None for r in rows)):
        tip = 'A pace is what a person finishes in one working day: tasks written, or reviews passed. It is measured from the tracker; leave "Plan with" empty to plan with it, or type a number there to plan with that number instead. Tick both for someone who writes and reviews; the plan sends them where the work waits.'
    elif paced:
        tip = 'A pace is what a person finishes in one working day: tasks written, or reviews passed. To plan for three times the work in a day, raise the pace. Tick both for someone who writes and reviews; the plan sends them where the work waits.'
    else:
        tip = 'Nobody has a pace yet, so the plan times each task from its own hours. Give each person a pace (tasks or reviews they finish in a working day) to plan from what they really do. Tick both for someone who writes and reviews.'
    if not any((r['reviews'] for r in rows)):
        tip += ' Nobody reviews, so review is not held back by people.'
    parts.append('<p class="st-tip">%s</p>' % esc(tip))
    return ''.join(parts)

def _areas_html(plan, mode):
    areas = (plan.get('team') or {}).get('areas')
    if mode != 'areas':
        return ' Choose it and save to see the areas this board has.' if 'hand_out' in PARAMETER_NAMES else ' Not ready yet: this planner does not know areas.'
    if not areas:
        return ' This board has no areas: no task carries one, so tasks go to whoever would finish them earliest.'
    items = sorted(areas.items(), key=lambda kv: natural_key(str(kv[0]))) if isinstance(areas, dict) else [(a.get('area') or a.get('name'), a) for a in areas if isinstance(a, dict)]
    said = []
    for name, row in items:
        owners = row.get('owners') if isinstance(row, dict) else row
        owners = [str(o) for o in owners or []]
        said.append('%s: %s' % (name, ', '.join(owners) if owners else 'no owner'))
    return esc(' Found %s %s. ' % (num(len(items)), 'area' if len(items) == 1 else 'areas')) + '<br>'.join((esc(s) for s in said))

def writers_in_plan(plan):
    people = {str(p.get('id')) for p in (plan.get('team') or {}).get('people') or [] if p.get('role') in ('developer', 'joker')}
    found = set()
    for t in ((plan.get('schedule') or {}).get('tasks') or {}).values():
        owner = t.get('owner') if isinstance(t, dict) else None
        if owner is not None and str(owner) in people and (t.get('start') is not None) and (t.get('state') not in ('closed', 'cancelled', 'with_reviewer')):
            found.add(str(owner))
    return sorted(found, key=natural_key)

def _working_days(plan):
    return len((plan.get('parameters') or {}).get('working_days') or (plan.get('axis') or {}).get('working_days') or []) or 5

def target_words(plan, target):
    if not isinstance(target, (int, float)) or isinstance(target, bool) or target <= 0:
        return None
    writers = len(writers_in_plan(plan))
    week = target * writers
    a_day = week / _working_days(plan)
    said = '%s %s: %s a week, %s reviews a day' % (num(writers), 'writer' if writers == 1 else 'writers', _pace(week), _pace(round(a_day, 1)))
    rows = [r for r in team_rows(plan) if r['reviews']]
    paces = [r.get('review_used') for r in rows]
    known = [p for p in paces if p is not None]
    if not rows:
        return said + '. Nobody reviews, so review is not held back by people.'
    if known:
        total = round(sum(known), 1)
        said += '; the team reviews %s a day' % _pace(total)
        if len(known) > 1:
            said += ' (%s)' % ' + '.join((_pace(p) for p in known))
        if len(known) < len(paces):
            said += ', besides %s with no pace' % num(len(paces) - len(known))
        gap = round(a_day - total, 1)
        if gap > 0:
            said += '. That is %s a day short' % _pace(gap)
        if any((r.get('free_review') for r in team_rows(plan))):
            said += ', before the writers who review when they have nothing to write'
    else:
        said += '; no reviewer has a pace'
    return said + '.'

def _target(plan, value, can):
    meaning = target_words(plan, value)
    under = '<p class="st-h" id="st-target-says">%s</p>' % esc(meaning or 'No target: leave it empty for none, or type what each person who writes should finish in a week. It is drawn on the pictures; it does not change the plan.')
    if can:
        box = '<label class="st-tg" for="st-target_per_week">Target: each person finishes <input id="st-target_per_week" name="%s" type="number" inputmode="decimal" min="1" step="any" value="%s" aria-describedby="st-target-says"> tasks a week</label>' % (esc(FIELDS['target_per_week']), esc('' if value is None else _raw(value)))
    else:
        box = '<p class="st-tg">Target: each person finishes <b>%s</b> tasks a week</p>' % esc('none' if value is None else _plain(value))
    return '<div class="st-i st-target">%s%s</div>' % (box, under)

def review_target_words(plan, target):
    if not isinstance(target, (int, float)) or isinstance(target, bool) or target <= 0:
        return None
    rows = [r for r in team_rows(plan) if r['reviews']]
    if not rows:
        return "Nobody on this team reviews, so the reviewers' target asks nothing of anyone."
    days = _working_days(plan)
    week = target * len(rows)
    a_day = round(week / days, 1)
    said = '%s %s: %s a week, %s a day' % (num(len(rows)), 'reviewer' if len(rows) == 1 else 'reviewers', _pace(week), _pace(a_day))
    known = [r.get('review_used') for r in rows if r.get('review_used') is not None]
    if known:
        now = round(sum(known), 1)
        said += '; they pass %s a day now' % _pace(now)
        if len(known) < len(rows):
            said += ' (%s with no pace)' % num(len(rows) - len(known))
        gap = round(a_day - now, 1)
        said += ', %s a day short of it' % _pace(gap) if gap > 0 else ', %s a day above it' % _pace(-gap) if gap < 0 else ', exactly the target'
    else:
        said += '; no reviewer has a pace'
    said += '.'
    free = sum((1 for r in team_rows(plan) if r.get('free_review')))
    if free:
        said += ' The %s who only %s also %s when they have nothing to write; they are not asked for reviews a week.' % ('one' if free == 1 else num(free), 'writes' if free == 1 else 'write', 'reviews' if free == 1 else 'review')
    writers_target = (plan.get('parameters') or {}).get('target_per_week')
    if isinstance(writers_target, (int, float)) and (not isinstance(writers_target, bool)) and (writers_target > 0):
        needs = round(writers_target * len(writers_in_plan(plan)) / days, 1)
        said += " The writers' target needs %s reviews a day; the reviewers' target gives %s" % (_pace(needs), _pace(a_day))
        said += ', %s short.' % _pace(round(needs - a_day, 1)) if needs > a_day else ', enough.'
    return said

def _review_target(plan, value, can):
    meaning = review_target_words(plan, value)
    under = '<p class="st-h" id="st-review-target-says">%s</p>' % esc(meaning or "No reviewers' target: leave it empty for none, or type what each person who reviews should pass in a week. It is drawn on the pictures; it does not change the plan.")
    if can:
        box = '<label class="st-tg" for="st-review_target_per_week">Target: each reviewer passes <input id="st-review_target_per_week" name="%s" type="number" inputmode="decimal" min="1" step="any" value="%s" aria-describedby="st-review-target-says"> reviews a week</label>' % (esc(FIELDS['review_target_per_week']), esc('' if value is None else _raw(value)))
    else:
        box = '<p class="st-tg">Target: each reviewer passes <b>%s</b> reviews a week</p>' % esc('none' if value is None else _plain(value))
    return '<div class="st-i st-target">%s%s</div>' % (box, under)

def reviewers_mean(rows):
    known = [r['review_used'] for r in rows if r['reviews'] and r.get('review_used') is not None]
    return round(sum(known) / len(known), 1) if known else None

def free_review_words(row):
    got = row.get('free_review') or {}
    used = got.get('used')
    if used is None:
        return 'reviews when they have nothing to write, each review taking the hours set below (from the setting)'
    where = 'the pace given in the setting' if got.get('from') == 'given' else "the reviewers' mean, from the setting"
    return 'reviews %s a day when they have nothing to write: %s' % (_pace(used), where)

def _writers_pace_html(plan, rows, value, can):
    mean = reviewers_mean(rows)
    hint = "%s, the reviewers' mean" % _pace(mean) if mean is not None else "the reviewers' mean"
    if not can:
        return esc(' Each reviews %s a day.' % (_pace(value) if value is not None else hint))
    return ' <span class="st-with"><span>Each reviews</span><input id="st-writers_review_pace" name="%s" type="number" inputmode="decimal" min="0" step="any" value="%s" placeholder="%s" aria-label="Reviews each such writer passes a day (empty: %s)"><span>a day</span></span>' % (esc(FIELDS['writers_review_pace']), esc('' if value is None else _raw(value)), esc(hint), esc(hint))

def _rules(ctx, can):
    plan = ctx.plan
    params = plan.get('parameters') or {}
    vals = team_values(params)
    rows = team_rows(plan)
    mode = hand_out_of(plan, rows)
    parts = [_choice('start_when', 'When may a task start?', vals['start_when'], START_WHENS, can), _choice('hand_out', 'Who takes a task nobody is named for?', mode, HAND_OUTS, can, {'areas': _areas_html(plan, mode)}), _choice('writers_review', 'Who reviews?', vals['writers_review'], WRITERS_REVIEWS, can, {'on': _writers_pace_html(plan, rows, vals['writers_review_pace'], can)}), '<div style="margin-top:var(--sp-lg)">%s</div>' % _target(plan, vals['target_per_week'], can), '<div style="margin-top:var(--sp-md)">%s</div>' % _review_target(plan, vals['review_target_per_week'], can)]
    return ''.join(parts)

def _reviews(ctx, can):
    rows = team_rows(ctx.plan)
    vals = team_values(ctx.plan.get('parameters') or {})
    out = [_select('review_order', 'Which review goes next', vals['review_order'], REVIEW_ORDERS, HELP['review_order'], can), _field('review_wait_limit_days', 'Days a review may wait', vals['review_wait_limit_days'], HELP['review_wait_limit_days'], can, low='1')]
    if any((r['reviews'] and r['review_pace'] is None for r in rows)):
        out.append(_field('review_hours', 'Hours for one review', vals['review_hours'], HELP['review_hours'], can, step='any', low='0.1'))
    if not paces_in_use(rows):
        out.append(_field('in_hand', 'Tasks one person holds at once', vals['in_hand'], HELP['in_hand'], can, low='1'))
    return '<div class="st-f">%s</div>' % ''.join(out)

def team_words(plan, rows):
    writing = set(writers_in_plan(plan))
    groups = [('write', 'writes', [r for r in rows if r['writes'] and (not r['reviews'])]), ('review', 'reviews', [r for r in rows if r['reviews'] and (not r['writes'])]), ('write and review', 'writes and reviews', [r for r in rows if r['writes'] and r['reviews']])]
    parts = []
    for many, one, group in groups:
        if not group:
            continue
        part = '%s %s' % (num(len(group)), one if len(group) == 1 else many)
        if many != 'review':
            idle = sum((1 for r in group if str(r['id']) not in writing))
            if idle == len(group):
                part += ' (the plan has %s write nothing)' % ('them' if idle == 1 else 'them all')
            elif idle:
                part += ' (the plan has %s of them write nothing)' % num(idle)
        parts.append(part)
    said = '%s %s: %s' % (num(len(rows)), 'person' if len(rows) == 1 else 'people', ', '.join(parts))
    if not any((r['reviews'] for r in rows)):
        said += '; review is not limited by people'
    free = sum((1 for r in rows if r.get('free_review')))
    if free:
        said += '; %s who only %s also %s when they have nothing to write' % ('the one' if free == 1 else 'the %s' % num(free), 'writes' if free == 1 else 'write', 'reviews' if free == 1 else 'review')
    return said

def _lead(plan, rows):
    who = team_words(plan, rows)
    sched = plan.get('schedule') or {}
    written = (sched.get('all_written') or {}).get('text')
    merged = (sched.get('all_merged') or {}).get('text')
    if written and merged:
        return '<p class="st-lead">%s. All code written <strong>%s</strong>; all merged <strong>%s</strong>.</p>' % (esc(who[:1].upper() + who[1:]), esc(written), esc(merged))
    end = (sched.get('end') or {}).get('text')
    if end:
        return '<p class="st-lead">%s. The last task is done <strong>%s</strong>.</p>' % (esc(who[:1].upper() + who[1:]), esc(end))
    return '<p class="st-lead">%s. The plan holds no end date.</p>' % esc(who[:1].upper() + who[1:])

def _statuses(ctx, can):
    found = ctx.meta.get('statuses')
    if not found:
        return callout('info', 'This list comes from a tracker export. The app was opened from a file that holds no tracker statuses; open it on a .csv export to choose how each status is read.')
    rows = []
    for i, row in enumerate(found):
        state = row.get('state')
        word = READING_WORD.get(state, state)
        if can:
            options = list(READINGS)
            if state not in READING_WORD:
                options.append((state, str(state)))
            pick = ''.join(('<option value="%s"%s>%s</option>' % (esc(v), ' selected' if v == state else '', esc(w)) for v, w in options))
            cell = '<input type="hidden" name="%s" value="%s"><label class="vh" for="st-s%d">How %s is read</label><select class="st-sel" id="st-s%d" name="%s">%s</select>' % (esc(FIELDS['status_name'] % i), esc(row.get('name')), i, esc(row.get('name')), i, esc(FIELDS['status'] % i), pick)
        else:
            cell = esc(word)
        rows.append([esc(row.get('name')), num(row.get('count')), cell])
    return table('How each tracker status is read', ['Status in the tracker', 'Tasks', 'Read as'], rows, num=(1,), hide_caption=True)

def settings_page(ctx):
    can = bool(ctx.meta.get('can_change'))
    parts = []
    refused = ctx.meta.get('refused')
    if refused:
        parts.append(callout('warn', refused, 'Not saved'))
    rows = team_rows(ctx.plan)
    parts.append(_lead(ctx.plan, rows))
    cards = [card('The team', _team(ctx, can)), card('How the work flows', _rules(ctx, can)), card('Days nobody works', _holidays(ctx, can)), card('Reviews', _reviews(ctx, can)), card('How each tracker status is read', _statuses(ctx, can), flush=bool(ctx.meta.get('statuses')))]
    if can:
        first = '<button class="vh" type="submit" tabindex="-1" aria-hidden="true">Save</button>'
        save = '<div class="st-save"><button class="btn btn-primary" type="submit">Calculate again</button><p id="st-state" role="status">This plans the work again with these values. On a board of 2,000 tasks it takes a few seconds; this page comes back by itself.</p></div>'
        parts.append('<form class="st-form" method="post" action="/settings">%s%s%s</form>' % (first, ''.join(cards), save))
    else:
        parts.append(''.join(cards))
        parts.append(callout('info', 'Only the person who started the app can change these.'))
    return Page('Settings', ''.join(parts), subtitle='Who writes, who reviews and how fast; how the work flows; how the tracker is read.', active='settings')

def data_page(ctx):
    meta, plan = (ctx.meta, ctx.plan)
    counts = plan.get('counts') or {}
    by_state = counts.get('by_state') or {}
    given = counts.get('input')
    if given is None and plan.get('tasks_in') is not None:
        given = len(plan['tasks_in'])
    finished = by_state.get('closed') if by_state else None
    parts = [stats([stat('Tasks given', given), stat('Open', counts.get('open')), stat('Finished', finished), stat('Things the plan noticed', len(plan.get('problems') or []))])]
    file_html = '<dl class="st-dl"><dt>File</dt><dd>%s</dd><dt>Read</dt><dd>%s</dd></dl>' % (esc(meta.get('source') or 'Not read from a file'), esc(meta.get('read_text') or 'Not read from a file'))
    parts.append(card('What was read', file_html))
    notes = meta.get('notes') or []
    if notes:
        said = '<ul class="st-notes">%s</ul>' % ''.join(('<li>%s</li>' % esc(n) for n in notes))
    else:
        said = '<p class="st-h">The import said nothing more about this file.</p>'
    parts.append(card('What the import said', said))
    rows = [[esc(_cap(words or code_text)), num(count), esc(first)] for words, count, first, code_text in _problems(plan)]
    parts.append(card('What the plan noticed', table('What the plan noticed', ['Kind', 'How many', 'The first one says'], rows, num=(1,), wrap=(0, 2), hide_caption=True, empty_html='<p class="st-h">The plan noticed nothing worth saying.</p>'), flush=bool(rows)))
    links = '<div class="st-links"><a class="btn" href="%s">The one-file page</a><a class="btn" href="%s">The plan (plan.json)</a></div><p class="st-h">The one-file page holds the whole plan and can be sent to somebody who does not run the app.</p>' % (href('/export/brief.html'), href('/export/plan.json'))
    parts.append(card('Exports', links))
    return Page('Data', ''.join(parts), subtitle='What was read, and what the plan noticed.', active='data')

def _cap(text):
    text = str(text)
    return text[:1].upper() + text[1:]

def _problems(plan):
    out = []
    for words, count, first in brief.problem_rows(plan):
        out.append((words, count, first, 'Other'))
    return out
ROUTES = [('/settings', settings_page), ('/data', data_page)]
