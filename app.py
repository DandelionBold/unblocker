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
import argparse
import csv
import datetime
import hashlib
import inspect
import io
import ipaddress
import json
import math
import os
import socket
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from planner import brief, web_check, web_core, web_overview
from planner.cli import Trouble, _developers, read_json, read_text
from planner.importers import Unreadable, from_jira_csv, status_mapping
from planner.plan import make_plan
from planner.shapes import PARALLEL_MOST, PARAMETER_NAMES, QUIET_DEFAULTS, VELOCITY_MOST, WRITERS_REVIEW_TOGETHER, natural_key, REVIEW_ORDERS as REVIEW_ORDER_WORDS
from planner.web_settings import FIELDS, HAND_OUTS, ORDER_SEARCHES, READING_WORD, REVIEW_OWNS, START_WHENS, WRITERS_REVIEWS, dates_in, days_words, hand_out_of, team_rows
LOCAL = ('127.0.0.1', '::1', '::ffff:127.0.0.1')
POST_MOST = 4 * 1024 * 1024
FORECAST_RUNS = 100
FORECAST_MIN_RUNS = 20
FORECAST_SECONDS = 100
COUNTED = (('ready', 'can start'), ('doing', 'started'), ('review', 'in review'), ('waiting', 'blocked'))

def when_text(moment):
    hour = moment.hour % 12 or 12
    return '%s %d %s %d:%02d %s' % (moment.strftime('%a'), moment.day, moment.strftime('%b'), hour, moment.minute, 'AM' if moment.hour < 12 else 'PM')

def new_source(path, link='Blocks', hours_per_point=None, statuses=None, overrides=None, forecast=False, area=None):
    return {'path': path, 'link': link or 'Blocks', 'hours_per_point': hours_per_point, 'statuses': dict(statuses or {}), 'overrides': dict(overrides or {}), 'forecast': bool(forecast), 'plan_file': None, 'area': area, 'searches': {}}
SEARCHES_KEPT = 6
SEARCH_FREE = ('runs', 'percentiles')

def search_key(data):
    params = data.get('parameters') or {}
    short = params.get('order').strip() if isinstance(params.get('order'), str) else None
    if (params.get('order_search') or short) != 'search':
        return None
    kept = {k: v for k, v in params.items() if k not in SEARCH_FREE}
    text = json.dumps({'tasks': data.get('tasks'), 'parameters': kept}, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def _keep_search(src, key, plan):
    found = plan.get('order_search') if plan.get('ok') else None
    if key is None or not isinstance(found, dict):
        return
    kept = src.setdefault('searches', {})
    kept.pop(key, None)
    kept[key] = found
    while len(kept) > SEARCHES_KEPT:
        kept.pop(next(iter(kept)))
APP_REVIEW_ORDER = 'frees_most'

def _merge(data, overrides):
    if isinstance(data, list):
        data = {'tasks': data}
    params = dict(data.get('parameters') or {})
    params.setdefault('review_order', APP_REVIEW_ORDER)
    params.update(overrides)
    if params.get('reviewers') == 0:
        params.pop('reviewers')
    return dict(data, parameters=params)

def _runs(forecast):
    if isinstance(forecast, int) and (not isinstance(forecast, bool)) and (forecast > 0):
        return dict(runs=forecast, team_runs=0)
    return dict(runs=FORECAST_RUNS, team_runs=0) if forecast is True else dict(runs=None, team_runs=None) if forecast else dict(runs=0, team_runs=0)

def read_team(path):
    data = read_json(path)
    if isinstance(data, dict) and isinstance(data.get('parameters'), dict):
        data = data['parameters']
    if not isinstance(data, dict):
        raise Trouble('%s must hold the team as an object, such as {"developers": [{"id": "Ana", "velocity": 6}]}.' % os.path.basename(path))
    data = dict(data)
    if isinstance(data.get('pace_history'), str):
        data['pace_history'] = read_history(os.path.join(os.path.dirname(os.path.abspath(path)), data['pace_history']))
    return data

def read_history(path):
    data = read_json(path)
    if not isinstance(data, dict) or not {'written', 'reviewed', 'events'} & set(data):
        raise Trouble('%s must hold a pace history: an object with "measured_on", "weeks", "written" and "reviewed", or with "measured_on" and "events".' % os.path.basename(path))
    return data

class Unusable(Trouble):
    pass

def _csv_tasks(rows, src):
    more = {}
    if src.get('area'):
        if 'area' not in inspect.signature(from_jira_csv).parameters:
            raise Trouble('--area is not known to this planner yet; the export is read without areas.')
        more['area'] = src['area']
    try:
        return from_jira_csv(rows, link=src['link'], hours_per_point=src['hours_per_point'], statuses=src['statuses'] or None, **more)
    except Unreadable as e:
        raise Unusable('%s: %s' % (os.path.basename(src['path']), e))

def read_input(src):
    path = src['path']
    if path.lower().endswith('.csv'):
        rows = list(csv.reader(io.StringIO(read_text(path).lstrip('\ufeff'))))
        tasks, notes, people = _csv_tasks(rows, src)
        data = {'tasks': tasks}
        if people:
            data['parameters'] = {'developers': [{'id': who} for who in people]}
        return (data, list(notes), _status_rows(rows, tasks), None)
    data = read_json(path)
    if isinstance(data, dict) and 'ok' in data and ('version' in data):
        return (None, ['Read a plan that was already made.'], None, data)
    return (data, [], None, None)

def _status_rows(rows, tasks):
    if not rows:
        return None
    head = [h.strip().lstrip('\ufeff') for h in rows[0]]
    keys = [i for i, h in enumerate(head) if h == 'Issue key']
    cols = [i for i, h in enumerate(head) if h == 'Status']
    state = {t['key']: t['state'] for t in tasks}
    seen = {}
    for row in rows[1:]:
        key = next((row[i].strip() for i in keys if i < len(row) and row[i].strip()), '')
        if key not in state:
            continue
        name = next((row[i].strip() for i in cols if i < len(row) and row[i].strip()), '(no status)')
        mark = seen.setdefault(name, {'name': name, 'count': 0, 'state': state[key]})
        mark['count'] += 1
    out = sorted(seen.values(), key=lambda r: (-r['count'], r['name'].lower(), r['name']))
    return out or None

def start_text(moment):
    hour = moment.hour % 12 or 12
    return '%04d-%02d-%02d %d:%02d %s' % (moment.year, moment.month, moment.day, hour, moment.minute, 'AM' if moment.hour < 12 else 'PM')

def _start_from(src, data, now):
    if now is None or 'start' in src['overrides']:
        return None
    given = data.get('parameters') if isinstance(data, dict) else None
    if isinstance(given, dict) and given.get('start') is not None:
        return None
    src['overrides']['start'] = start_text(now)
    src['start_now'] = True
    return 'The input holds no start moment, so the plan starts now, %s. Give another with --start "YYYY-MM-DD h:mm AM".' % when_text(now)

def plan_source(src, forecast=None, now=None, add_to=None):
    data, notes, statuses, ready = read_input(src)
    if ready is None:
        said = _start_from(src, data, now)
        if said:
            notes.append(said)
    fc = src['forecast'] if forecast is None else forecast
    if ready is not None:
        src['plan_file'] = ready
        if not src['overrides'] and forecast is None:
            notes.append('It is shown as it is; saving a setting plans it again.')
            return (ready, notes, statuses)
        if not ready.get('ok'):
            return (ready, notes, statuses)
        data = {'tasks': ready['tasks_in'], 'parameters': ready['parameters']}
    merged = _merge(data, src['overrides'])
    key = search_key(merged)
    found = (src.get('searches') or {}).get(key) if key else None
    plan = make_plan(merged, None, 'json', add_to=add_to, search_found=found, **_runs(fc))
    _keep_search(src, key, plan)
    return (plan, notes, statuses)

def load(path, forecast=False, developers=None, start=None):
    overrides = {}
    if developers is not None:
        overrides['developers'] = _developers(developers)
    if start:
        overrides['start'] = start
    plan, notes, _ = plan_source(new_source(path, overrides=overrides, forecast=forecast))
    return (plan, notes)

def new_state(plan, source, notes, moment, title=None, statuses=None, src=None):
    meta = {'title': title or os.path.splitext(os.path.basename(source))[0], 'read_text': when_text(moment), 'source': os.path.basename(source), 'notes': list(notes), 'statuses': statuses, 'can_change': True, 'said': None, 'refused': None}
    return {'plan': plan, 'meta': meta, 'cache': {}, 'source': src or new_source(source), 'lock': threading.Lock(), 'busy': None}

def _end(plan):
    return ((plan.get('schedule') or {}).get('end') or {}).get('text') if plan.get('ok') else None

def _errors(plan):
    return [p.get('text') for p in plan.get('problems') or [] if p.get('level') == 'error']

def _counts(plan):
    if not plan.get('ok'):
        return None
    states, _ = brief.task_states(plan)
    out = {s: 0 for s, _ in COUNTED}
    for s in states.values():
        if s in out:
            out[s] += 1
    return out

def _swap(state, plan, notes=None, statuses=None, read=None):
    with state['lock']:
        state['plan'] = plan
        state['cache'] = {}
        if notes is not None:
            state['meta']['notes'] = list(notes)
        if state['source']['path'].lower().endswith('.csv'):
            state['meta']['statuses'] = statuses
        if read is not None:
            state['meta']['read_text'] = read

class Refused(Exception):
    pass

def _finite(raw, said):
    try:
        value = float(raw)
    except ValueError:
        raise Refused(said)
    if not math.isfinite(value):
        raise Refused(said)
    return value

def _number(form, name, word, whole, low):
    raw = (form.get(FIELDS[name]) or '').strip()
    if raw == '':
        return None
    value = _finite(raw, '%s "%s" is not a number.' % (word, raw))
    if whole and value != int(value):
        raise Refused('%s "%s" must be a whole number.' % (word, raw))
    if value < low:
        raise Refused('%s must be at least %s; %s was given.' % (word, low, raw))
    return int(value) if whole else int(value) if value == int(value) else value

def _show(value):
    if isinstance(value, dict):
        value = value.get('typical')
    if isinstance(value, list):
        return str(len(value))
    if value is None:
        return '0'
    return str(int(value)) if isinstance(value, float) and value == int(value) else str(value)

def _pace_in(form, field, who, word):
    raw = (form.get(field) or '').strip()
    if raw == '':
        return None
    value = _finite(raw, '%s: %s "%s" is not a number.' % (who, word, raw))
    if not value > 0:
        raise Refused('%s: %s must be more than 0; %s was given.' % (who, word, raw))
    if value > VELOCITY_MOST:
        raise Refused('%s: %s must be at most %s; %s was given.' % (who, word, web_core.num(VELOCITY_MOST), raw))
    return int(value) if value == int(value) else value

def _sessions_in(form, field, who, word, was):
    if field not in form:
        return was
    raw = (form.get(field) or '').strip()
    if raw == '':
        return 1
    value = _finite(raw, '%s: %s "%s" is not a number.' % (who, word, raw))
    if value != int(value) or not 1 <= value <= PARALLEL_MOST:
        raise Refused('%s: %s must be a whole number from 1 to %d (1 is as measured); %s was given.' % (who, word, PARALLEL_MOST, raw))
    return int(value)

def _row_in(form, n, pid, was=None):
    was = was or {}
    back = form.get(FIELDS['back']) or ''
    write_pace = None if back == '%s:writes' % n else _pace_in(form, FIELDS['write_pace'] % n, pid, 'tasks written a day')
    review_pace = None if back == '%s:reviews' % n else _pace_in(form, FIELDS['review_pace'] % n, pid, 'reviews a day')
    writes = bool(form.get(FIELDS['writes'] % n)) or write_pace is not None
    reviews = bool(form.get(FIELDS['reviews'] % n)) or review_pace is not None
    first = form.get(FIELDS['first'] % n) or 'review'
    if first not in ('review', 'write'):
        raise Refused('%s: "%s" is not what a person does first.' % (pid, first))
    if not writes and (not reviews):
        raise Refused('%s neither writes nor reviews. Tick one, or take them off the team.' % pid)
    sessions = {}
    for short, word in (('write', 'writing sessions at once'), ('review', 'reviewing sessions at once'), ('free', 'reviewing sessions at once')):
        kind = {'write': 'writes', 'review': 'reviews', 'free': 'free'}[short]
        if short == 'free' and (not was.get('free_review')):
            sessions[short] = 1
            continue
        sessions[short] = 1 if back == '%s:%s_sessions' % (n, kind) else _sessions_in(form, FIELDS[short + '_sessions'] % n, pid, word, was.get(short + '_sessions') or 1)
    return {'id': pid, 'writes': writes, 'write_pace': write_pace if writes else None, 'reviews': reviews, 'review_pace': review_pace if reviews else None, 'first': first if writes and reviews else 'review', 'write_sessions': sessions['write'] if writes else 1, 'review_sessions': sessions['review'] if reviews else 1, 'free_sessions': sessions['free'] if writes and (not reviews) else 1}

def team_in(form, rows):
    new = (form.get(FIELDS['person'] % 'new') or '').strip()
    if FIELDS['person'] % 0 not in form and (not new):
        return None
    drop = form.get(FIELDS['drop'])
    known = {r['id']: r for r in rows}
    out = []
    i = 0
    while FIELDS['person'] % i in form:
        pid = (form.get(FIELDS['person'] % i) or '').strip()
        if pid and str(i) != drop:
            out.append(_row_in(form, i, pid, known.get(pid)))
        i += 1
    if new:
        if any((r['id'] == new for r in out)):
            raise Refused('%s is already on the team.' % new)
        out.append(_row_in(form, 'new', new))
    return out

def _same(rows):
    return sorted(((r['id'], r['writes'], r['write_pace'], r['reviews'], r['review_pace'], r['first'] if r['writes'] and r['reviews'] else 'review', r.get('write_sessions') or 1, r.get('review_sessions') or 1, r.get('free_sessions') or 1) for r in rows))

def _entry(base, row, pace, first=None, places=1, review_places=1):
    out = {k: v for k, v in (base or {}).items() if v is not None and v != [] and (k not in ('velocity', 'first', 'review_minutes', 'parallel', 'review_parallel'))}
    out['id'] = row['id']
    if out.get('kind') == 'person':
        out.pop('kind')
    if pace is not None:
        out['velocity'] = pace
        out.pop('speed', None)
    elif out.get('speed') == 1:
        out.pop('speed')
    if first == 'write':
        out['first'] = 'write'
    if places > 1:
        out['parallel'] = places
    if review_places > 1:
        out['review_parallel'] = review_places
    return out

def _days(raw, who=None):
    try:
        return dates_in(raw)
    except ValueError as e:
        raise Refused('%s, away: %s' % (who, e) if who else 'Days nobody works: %s' % e)

def away_in(form, rows):
    known = {r['id']: r.get('days_off') or [] for r in rows}
    out = {}
    i = 0
    while FIELDS['person'] % i in form:
        pid = (form.get(FIELDS['person'] % i) or '').strip()
        raw = form.get(FIELDS['away'] % i)
        if pid and raw is not None:
            days = _days(raw, pid)
            if days != sorted(known.get(pid, [])):
                out[pid] = days
        i += 1
    return out

def _away_said(pid, days):
    return '%s is away %s' % (pid, days_words(days)) if days else '%s is never away now' % pid

def holidays_in(form, before):
    days = set((str(d) for d in before))
    drop = form.get(FIELDS['holiday_drop'])
    if drop:
        gone = set(_days(drop))
        if not gone & days:
            raise Refused('%s is not among the days nobody works.' % drop)
        days -= gone
    add = form.get(FIELDS['holidays_add']) or ''
    if add.strip():
        days |= set(_days(add))
    after = sorted(days)
    return None if after == sorted((str(d) for d in before)) else after

def team_params(plan, rows, away=None, rule=None):
    params = plan.get('parameters') or {}
    given = {}
    for name in ('developers', 'reviewers'):
        value = params.get(name)
        given[name] = {p['id']: p for p in value if isinstance(p, dict)} if isinstance(value, list) else {}
    known = {p.get('id'): p for p in (plan.get('team') or {}).get('people') or []}
    devs, revs = ([], [])
    for r in rows:
        base_dev = given['developers'].get(r['id']) or given['reviewers'].get(r['id'])
        if base_dev is None and r['id'] in known:
            row = known[r['id']]
            base_dev = {k: row[k] for k in ('tracks', 'days_off') if row.get(k)}
        if r['writes']:
            free = r.get('free_sessions') or 1 if rule and (not r['reviews']) else 1
            devs.append(_entry(base_dev, r, r['write_pace'], places=r.get('write_sessions') or 1, review_places=free))
        if r['reviews']:
            base_rev = given['reviewers'].get(r['id']) or {k: v for k, v in (base_dev or {}).items() if k in ('hours_per_day', 'days_off')}
            revs.append(_entry(base_rev, r, r['review_pace'], r['first'] if r['writes'] else None, places=r.get('review_sessions') or 1))
    for entry in devs + revs:
        if entry['id'] in (away or {}):
            entry.pop('days_off', None)
            if away[entry['id']]:
                entry['days_off'] = list(away[entry['id']])
    return (devs, revs or 0)

def _sessions_said(now, before):
    if now > 1:
        return ', %d sessions at once (forced)' % now
    return ', 1 session at once (as measured)' if before > 1 else ''

def _person_words(r, was=None):
    was = was or {}
    said = []
    if r['writes']:
        said.append(('writes %s tasks a day' % _show(r['write_pace']) if r['write_pace'] is not None else 'writes at the measured pace' if was.get('write_measured') is not None else 'writes (no pace)') + _sessions_said(r.get('write_sessions') or 1, was.get('write_sessions') or 1))
    if r['reviews']:
        said.append(('reviews %s a day' % _show(r['review_pace']) if r['review_pace'] is not None else 'reviews at the measured pace' if was.get('review_measured') is not None else 'reviews (no pace)') + _sessions_said(r.get('review_sessions') or 1, was.get('review_sessions') or 1))
    free = _sessions_said(r.get('free_sessions') or 1, was.get('free_sessions') or 1)
    if free and r['writes'] and (not r['reviews']):
        said.append('reviews by the rule "Who reviews"' + free)
    text = ' and '.join(said)
    if r['writes'] and r['reviews']:
        text += ', %s first' % ('writing' if r['first'] == 'write' else 'reviewing')
    return text

def _team_said(before, after):
    old = {r['id']: r for r in before}
    new = {r['id']: r for r in after}
    said = []
    for pid in sorted(set(old) | set(new), key=natural_key):
        if pid not in new:
            said.append('%s is off the team' % pid)
        elif pid not in old:
            said.append('%s added: %s' % (pid, _person_words(new[pid])))
        elif _same([old[pid]]) != _same([new[pid]]):
            said.append('%s now %s' % (pid, _person_words(new[pid], old[pid])))
    return said

def days_text(plan):
    sched = plan.get('schedule') or {}
    written = (sched.get('all_written') or {}).get('text')
    merged = (sched.get('all_merged') or {}).get('text')
    if written and merged:
        return 'All code is written %s; all is merged %s.' % (written, merged)
    return 'The plan now ends %s.' % _end(plan)

def change_settings(state, form, timer=time.monotonic):
    src = state['source']
    old = state['plan']
    params = old.get('parameters') or {}
    wanted = {}
    rows = team_rows(old) if old.get('ok') else []
    asked = team_in(form, rows)
    team_said = []
    away = away_in(form, rows)
    rule = _old(params, 'writers_review')
    who = form.get(FIELDS['writers_review'])
    if who:
        answers = {'off': False, 'on': True, 'together': WRITERS_REVIEW_TOGETHER}
        if who not in answers:
            raise Refused('"%s" is not an answer to who reviews.' % who)
        if answers[who] != (WRITERS_REVIEW_TOGETHER if rule == WRITERS_REVIEW_TOGETHER else bool(rule)):
            wanted['writers_review'] = answers[who]
        rule = answers[who]
        if rule and FIELDS['writers_review_pace'] in form:
            pace = _number(form, 'writers_review_pace', "The writers' reviewing pace", False, 0.01)
            if pace != params.get('writers_review_pace'):
                wanted['writers_review_pace'] = pace
        elif not rule and params.get('writers_review_pace') is not None:
            wanted['writers_review_pace'] = None
    dropped = [] if rule else [r['id'] for r in rows if (r.get('free_sessions') or 1) > 1]
    if not rule:
        rows = [dict(r, free_sessions=1) for r in rows]
        asked = None if asked is None else [dict(r, free_sessions=1) for r in asked]
    if asked is not None and (_same(asked) != _same(rows) or away):
        if not any((r['writes'] for r in asked)):
            raise Refused('Nobody on the team writes. At least one person must write.')
        wanted['developers'], wanted['reviewers'] = team_params(old, asked, away, rule)
        team_said = _team_said(rows, asked) + [_away_said(pid, days) for pid, days in sorted(away.items(), key=lambda kv: natural_key(kv[0])) if any((r['id'] == pid for r in asked))]
    elif dropped:
        wanted['developers'], wanted['reviewers'] = team_params(old, rows if asked is None else asked, away, rule)
    if dropped:
        team_said.append('%s no longer %s by the rule, so the reviewing sessions at once given there go with it' % (', '.join(dropped), 'reviews' if len(dropped) == 1 else 'review'))
    holidays = holidays_in(form, params.get('holidays') or [])
    if holidays is not None:
        wanted['holidays'] = holidays
    if asked is None:
        dev = _number(form, 'developers', 'Developers', True, 1)
        if dev is not None and (not isinstance(params.get('developers'), (list, dict))):
            if dev != params.get('developers'):
                wanted['developers'] = dev
        rev = _number(form, 'reviewers', 'Reviewers', True, 0)
        old_rev = params.get('reviewers')
        old_n = len(old_rev) if isinstance(old_rev, list) else old_rev or 0
        if rev is not None and rev != old_n:
            wanted['reviewers'] = rev
    when = form.get(FIELDS['start_when'])
    if when:
        if when not in dict(((v, w) for v, w, _ in START_WHENS)):
            raise Refused('"%s" is not a rule for when a task may start.' % when)
        if when != params.get('start_when', 'merged'):
            wanted['start_when'] = when
    if FIELDS['target_per_week'] in form:
        target = _number(form, 'target_per_week', 'The target', False, 1)
        if target != params.get('target_per_week'):
            wanted['target_per_week'] = target
    if FIELDS.get('review_target_per_week') in form:
        target = _number(form, 'review_target_per_week', "The reviewers' target", False, 1)
        if target != params.get('review_target_per_week'):
            wanted['review_target_per_week'] = target
    hand = form.get(FIELDS['hand_out'])
    if hand:
        if hand not in dict(((v, w) for v, w, _ in HAND_OUTS)):
            raise Refused('"%s" is not a way to hand out tasks.' % hand)
        if hand != hand_out_of(old, rows):
            if 'hand_out' not in PARAMETER_NAMES:
                raise Refused('Who takes a task nobody is named for cannot be changed yet: this planner does not know that setting. Nothing was saved.')
            wanted['hand_out'] = hand
    own = form.get(FIELDS['review_own'])
    if own:
        if own not in dict(((v, w) for v, w, _ in REVIEW_OWNS)):
            raise Refused('"%s" is not an answer to whether a person may review their own task.' % own)
        if own != _old(params, 'review_own'):
            wanted['review_own'] = own
    searched = form.get(FIELDS['order_search'])
    if searched:
        if searched not in dict(((v, w) for v, w, _ in ORDER_SEARCHES)):
            raise Refused('"%s" is not a way to order the work.' % searched)
        if searched != _old(params, 'order_search'):
            wanted['order_search'] = searched
    hours = _number(form, 'review_hours', 'Hours for one review', False, 0.1)
    old_h = params.get('review_hours')
    old_typ = old_h.get('typical') if isinstance(old_h, dict) else old_h
    if hours is not None and hours != old_typ:
        wanted['review_hours'] = hours
    hand = _number(form, 'in_hand', 'Tasks one person holds at once', True, 1)
    if hand is not None and hand != params.get('in_hand'):
        wanted['in_hand'] = hand
    order = form.get(FIELDS['review_order'])
    if order is not None and order != '':
        if order not in REVIEW_ORDER_WORDS:
            raise Refused('"%s" is not an order for reviews.' % order)
        if order != params.get('review_order', 'first_come'):
            wanted['review_order'] = order
    wait = _number(form, 'review_wait_limit_days', 'Days a review may wait', True, 1)
    if wait is not None and wait != params.get('review_wait_limit_days', 20):
        wanted['review_wait_limit_days'] = wait
    mapping = dict(src['statuses'])
    moved = []
    found = {r['name']: r['state'] for r in state['meta'].get('statuses') or []}
    i = 0
    while FIELDS['status_name'] % i in form:
        name = form.get(FIELDS['status_name'] % i)
        pick = form.get(FIELDS['status'] % i)
        if pick and name in found:
            if pick not in READING_WORD and pick != found[name]:
                raise Refused('"%s" is not a way a status can be read.' % pick)
            if pick != found[name]:
                mapping[name.lower()] = pick
                moved.append('%s is read as %s' % (name, READING_WORD.get(pick, pick)))
        i += 1
    if not wanted and (not moved):
        return 'Nothing changed; the plan is as it was.'
    trial = dict(src, overrides=dict(src['overrides'], **wanted), statuses=mapping)
    began = timer()
    try:
        plan, notes, statuses = plan_source(trial, forecast=False)
    except Trouble as e:
        raise Refused(str(e))
    if not plan.get('ok'):
        raise Refused('The plan could not be made with these values: %s' % ' '.join(_errors(plan)[:3]))
    took = timer() - began
    src.update(overrides=trial['overrides'], statuses=mapping)
    _swap(state, plan, notes, statuses)
    keep_record(state, plan, _clock(state), write=False)
    state['plan_seconds'] = took
    words = {'developers': 'developers', 'reviewers': 'reviewers', 'review_hours': 'hours for one review', 'in_hand': 'tasks held at once', 'review_order': 'the review order', 'review_wait_limit_days': 'days a review may wait', 'start_when': 'when a task may start', 'target_per_week': 'the target a week for each person', 'review_target_per_week': "the reviewers' target a week for each", 'hand_out': 'who takes a task nobody is named for', 'writers_review': 'who reviews', 'writers_review_pace': "the writers' reviewing pace", 'review_own': 'may a person review their own task', 'order_search': 'the order of the work'}
    shown = {'merged': 'when the code before it is merged', 'written': 'when the code before it is written'}
    shown.update(((v, w.lower()) for v, w, _ in HAND_OUTS))
    picked = {'review_own': dict(((v, w.lower()) for v, w, _ in REVIEW_OWNS)), 'order_search': dict(((v, w.lower()) for v, w, _ in ORDER_SEARCHES))}
    choices = ('start_when', 'hand_out', 'writers_review', 'review_own', 'order_search')

    def show(k, v):
        if k in ('start_when', 'hand_out'):
            return shown.get(v, v)
        if k in picked:
            return picked[k].get(v, v)
        if k == 'writers_review':
            answer = 'together' if v == WRITERS_REVIEW_TOGETHER else 'on' if v else 'off'
            return dict(((a, w.lower()) for a, w, _ in WRITERS_REVIEWS))[answer]
        if k == 'writers_review_pace' and v is None:
            return "the reviewers' mean"
        if k in ('target_per_week', 'review_target_per_week') and v is None:
            return 'none'
        return _show(v)
    said = list(team_said)
    said += [('%s: now %s, was %s' if k in choices else '%s %s to %s') % ((words[k],) + ((show(k, v), show(k, hand_out_of(old, rows) if k == 'hand_out' else _old(params, k))) if k in choices else (show(k, _old(params, k)), show(k, v)))) for k, v in sorted(wanted.items()) if not (team_said and k in ('developers', 'reviewers')) and k != 'holidays']
    if 'holidays' in wanted:
        said.append('days nobody works: now %s, was %s' % (days_words(wanted['holidays']), days_words(params.get('holidays') or [])))
    said += moved
    gone = ' The forecast was left out; run it again on the Forecast page.' if old.get('forecast') else ''
    return 'Saved: %s. %s Planned again in %s.%s' % ('; '.join(said), days_text(plan), _seconds(took), gone)

def _seconds(took):
    return 'under a second' if took < 1 else '1 second' if took < 1.5 else '%d seconds' % round(took)

def _old(params, name):
    return params.get(name, QUIET_DEFAULTS.get(name))
RECORDS = 'plan-history'

def records_folder(state):
    return state.get('records') or os.path.join(os.path.dirname(os.path.abspath(state['source']['path'])), RECORDS)

def _write_record(path, rec):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(rec, sort_keys=True, indent=1, ensure_ascii=False) + '\n')

def read_records(folder, trim=False):
    out = []
    try:
        names = sorted((n for n in os.listdir(folder) if len(n) == 15 and n.endswith('.json')))
    except OSError:
        return out
    lean = len(names) - web_check.RECENT_WITH_DAYS
    for i, name in enumerate(names):
        path = os.path.join(folder, name)
        try:
            with open(path, encoding='utf-8') as f:
                rec = json.load(f)
        except (OSError, ValueError):
            continue
        if not (isinstance(rec, dict) and rec.get('made_on') and isinstance(rec.get('plan'), dict)):
            continue
        if i < lean and 'days' in rec:
            rec = web_check.without_days(rec)
            if trim:
                try:
                    _write_record(path, rec)
                except OSError:
                    pass
        out.append(rec)
    return out

def forced_of(src, plan):
    out = sorted(('setting: %s' % k for k in src.get('overrides') or {} if not (k == 'start' and src.get('start_now'))))
    for p in (plan.get('team') or {}).get('people') or []:
        for kind, row in sorted((p.get('pace') or {}).items() if isinstance(p.get('pace'), dict) else ()):
            if isinstance(row, dict) and row.get('forced'):
                out.append('pace: %s %s' % (p.get('id'), kind))
    return out

def keep_record(state, plan, now, write=True):
    folder = records_folder(state)
    written = None
    rec = web_check.record_of(plan, now.date().isoformat()) if plan.get('ok') and write else None
    if rec is not None:
        rec['forced'] = forced_of(state['source'], plan)
    if rec is not None:
        try:
            os.makedirs(folder, exist_ok=True)
            written = os.path.join(folder, rec['made_on'] + '.json')
            _write_record(written, rec)
        except OSError as e:
            state['meta'].setdefault('notes', []).append('The weekly record could not be written: %s' % e)
            written = None
    records = read_records(folder, trim=written is not None)
    with state['lock']:
        state['meta']['check'] = {'records': records, 'folder': os.path.basename(folder)}
    return written

def _clock(state):
    return (state.get('clock') or datetime.datetime.now)()

def reread(state, now):
    before = _counts(state['plan'])
    plan, notes, statuses = plan_source(state['source'])
    read = when_text(now)
    _swap(state, plan, notes, statuses, read)
    keep_record(state, plan, now)
    after = _counts(plan)
    if not plan.get('ok'):
        return 'Read again at %s; the plan could not be made: %s' % (read, ' '.join(_errors(plan)[:2]))
    if before is None:
        return 'Read again at %s. The plan ends %s.' % (read, _end(plan))
    moved = ['%s %s to %s' % (word, web_core.num(before[s]), web_core.num(after[s])) for s, word in COUNTED if before[s] != after[s]]
    return 'Read again at %s. %s The plan ends %s.' % (read, 'Changed: %s.' % '; '.join(moved) if moved else 'Nothing changed in what can start, is started, is in review or is blocked.', _end(plan))

def forecast_size(plan_seconds, run_seconds=None):
    plan_s = plan_seconds if plan_seconds else 1.0
    per_run = run_seconds if run_seconds else plan_s / 4
    room = FORECAST_SECONDS - plan_s
    runs = int(room / per_run) if per_run > 0 else FORECAST_RUNS
    runs = max(FORECAST_MIN_RUNS, min(FORECAST_RUNS, runs))
    return (runs, int(round(plan_s + runs * per_run)))

def _clock_text(moment):
    hour = moment.hour % 12 or 12
    return '%d:%02d %s' % (hour, moment.minute, 'AM' if moment.hour < 12 else 'PM')

def _sure(plan):
    fc = plan.get('forecast') or {}
    for name, words in (('all_merged', 'all is merged'), ('end', 'the work ends')):
        p80 = ((fc.get(name) or {}).get('p80') or {}).get('text')
        if p80:
            return ' In 8 futures of 10 %s by %s.' % (words, web_overview._day_of(p80))
    return ''

def start_forecast(state, timer=time.monotonic, clock=datetime.datetime.now):
    with state['lock']:
        if state.get('busy'):
            return 'The forecast is already running; the next page after it ends will say so.'
        state['busy'] = 'forecast'
        runs, about = forecast_size(state.get('plan_seconds'), state.get('run_seconds'))
        state['meta']['forecast_run'] = {'started': _clock_text(clock()), 'runs': runs, 'about_seconds': about}
        state['meta']['forecast_runs'] = runs
    src = state['source']
    began = timer()

    def run():
        try:
            old = state['plan'].get('forecast') if (state.get('plan') or {}).get('ok') else None
            plan, notes, statuses = plan_source(src, forecast=runs, add_to=old)
            took = timer() - began
            if plan.get('ok'):
                _swap(state, plan, notes, statuses)
                plan_s = state.get('plan_seconds') or 0
                state['run_seconds'] = max(0.001, (took - plan_s) / runs)
                total = (plan.get('forecast') or {}).get('runs') or runs
                said = 'The forecast finished: %s runs in %s%s.%s' % (web_core.num(runs), _seconds(took), '; it now rests on %s futures' % web_core.num(total) if total != runs else '', _sure(plan))
                state['meta']['forecast_last'] = {'runs': runs, 'seconds': int(round(took)), 'ended': _clock_text(clock())}
            else:
                said = 'The forecast could not be made: %s' % ' '.join(_errors(plan)[:2])
        except Exception as e:
            said = 'The forecast stopped: %s' % e
        with state['lock']:
            state['meta']['said'] = said
            state['meta'].pop('forecast_run', None)
            state['busy'] = None
    threading.Thread(target=run, daemon=True).start()
    return 'The forecast has started: %s runs of the plan, about %s. The pages keep answering; the Forecast page shows it running and the result when it ends.' % (web_core.num(runs), _seconds(about))

def is_local(address):
    return address in LOCAL

def machine_names(hostname=None):
    name = (socket.gethostname() if hostname is None else hostname) or ''
    name = name.strip().lower().rstrip('.')
    names = {'localhost'}
    if name:
        first = name.partition('.')[0]
        names |= {name, first, first + '.local'}
    return names

def host_name(host):
    host = (host or '').strip().lower()
    if host.startswith('['):
        return host[1:].partition(']')[0]
    return host.rpartition(':')[0] if host.count(':') == 1 else host

def own_host(host, names):
    name = host_name(host)
    if not name:
        return False
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return name in names

def same_site(headers, names):
    host = (headers.get('Host') or '').strip().lower()
    if not own_host(host, names):
        return False
    origin = headers.get('Origin')
    if origin is not None:
        return origin.strip().lower() in ('http://' + host, 'https://' + host)
    site = headers.get('Sec-Fetch-Site')
    if site is not None:
        return site.strip().lower() in ('same-origin', 'none')
    referer = headers.get('Referer')
    if referer is not None:
        ref = referer.strip().lower()
        return any((ref == scheme + host or ref.startswith(scheme + host + '/') for scheme in ('http://', 'https://')))
    return True

def post_length(headers):
    try:
        length = int(headers.get('Content-Length') or 0)
    except ValueError:
        return None
    return length if 0 <= length <= POST_MOST else None

def _form(body):
    return web_core.parse_query(body.decode('utf-8', 'replace'))
FOREIGN = "This app answers only at this machine's own address: localhost, an address in numbers, or the machine's own name."

def make_handler(state, shared=False, clock=datetime.datetime.now, names=None):
    names = set(names) if names is not None else machine_names()

    class Handler(BaseHTTPRequestHandler):
        server_version = 'planner'
        sys_version = ''

        def log_message(self, *args):
            pass

        def _reader(self):
            return shared and (not is_local(self.client_address[0]))

        def _send(self, status, headers, body, head_only=False):
            self.send_response(status)
            for name, value in headers:
                self.send_header(name, value)
            self.end_headers()
            if not head_only:
                self.wfile.write(body)

        def _get(self, head_only=False):
            path, _, query = self.path.partition('?')
            with state['lock']:
                view = dict(state, meta=dict(state['meta'], can_change=not self._reader()))
            status, headers, body = web_core.respond(view, 'GET', path, query)
            if status == 200 and dict(headers).get('Content-Type', '').startswith('text/html'):
                with state['lock']:
                    if view['meta'].get('said') == state['meta'].get('said'):
                        state['meta']['said'] = None
                    if path == '/settings':
                        state['meta']['refused'] = None
            self._send(status, headers, body, head_only)

        def _foreign(self):
            if own_host(self.headers.get('Host'), names):
                return False
            self._plain(403, FOREIGN)
            return True

        def do_GET(self):
            if not self._foreign():
                self._get()

        def do_HEAD(self):
            if not self._foreign():
                self._get(head_only=True)

        def _plain(self, status, text):
            data = text.encode('utf-8')
            self._send(status, [('Content-Type', 'text/plain; charset=utf-8'), ('Content-Length', str(len(data)))], data)

        def do_POST(self):
            length = post_length(self.headers)
            if length is None:
                self.close_connection = True
                return self._plain(400, 'That change gives no length that can be used.')
            body = self.rfile.read(length) if length else b''
            path = self.path.partition('?')[0]
            if self._reader():
                return self._plain(403, 'Only the person who started the app can change the plan.')
            if not same_site(self.headers, names):
                return self._plain(403, "A change is taken only from the app's own pages, opened at this machine's own address.")
            back = path
            try:
                if path == '/settings':
                    try:
                        said = change_settings(state, _form(body))
                    except Refused as e:
                        state['meta']['refused'] = str(e)
                        said = None
                elif path == '/reread':
                    back = self._came_from()
                    try:
                        said = reread(state, clock())
                    except Trouble as e:
                        said = 'The file could not be read again: %s The plan is as it was.' % e
                elif path == '/forecast/run':
                    back = self._came_from('/forecast')
                    said = start_forecast(state)
                else:
                    return self._plain(404, 'There is no change at this address.')
            except Exception as e:
                said = 'That change could not be made (%s: %s). The plan is as it was.' % (type(e).__name__, e)
            with state['lock']:
                state['meta']['said'] = said
            self._send(303, [('Location', back), ('Content-Length', '0')], b'')

        def _came_from(self, default='/'):
            ref = self.headers.get('Referer') or ''
            host = self.headers.get('Host') or ''
            for scheme in ('http://', 'https://'):
                if host and ref.startswith(scheme + host + '/'):
                    return ref[len(scheme + host):]
            return default
    return Handler

def make_server(state, port=8737, share=False, names=None):
    state.setdefault('lock', threading.Lock())
    state.setdefault('busy', None)
    state.setdefault('source', new_source((state.get('meta') or {}).get('source') or 'plan.json'))
    state['meta'].setdefault('refused', None)
    server = ThreadingHTTPServer(('0.0.0.0' if share else '127.0.0.1', port), make_handler(state, shared=share, names=names))
    server.daemon_threads = True
    return server

def own_address(net=socket):
    for target in ('192.0.2.1', '10.255.255.255'):
        try:
            probe = net.socket(net.AF_INET, net.SOCK_DGRAM)
        except OSError:
            continue
        try:
            probe.connect((target, 9))
            found = probe.getsockname()[0]
        except OSError:
            found = None
        finally:
            probe.close()
        if found and (not found.startswith('127.')) and (found != '0.0.0.0'):
            return found
    try:
        found = net.gethostbyname(net.gethostname())
    except OSError:
        return None
    return None if found.startswith('127.') else found

def _positive(kind):

    def read(value):
        try:
            n = kind(value)
        except ValueError:
            raise argparse.ArgumentTypeError('"%s" is not a number' % value)
        if n < 0:
            raise argparse.ArgumentTypeError('"%s" is below 0' % value)
        return n
    return read

def address(host, port):
    return 'http://%s:%d/' % (host, port)

def parser():
    ap = argparse.ArgumentParser(prog='app.py', description='The plan as a small website.')
    ap.add_argument('input', help="a plan.json, a task .json file, or a tracker's .csv export")
    ap.add_argument('--port', type=int, default=8737, help='the port to serve on (default 8737)')
    ap.add_argument('--share', action='count', default=0, help='let other machines open it too; they can read but not change it')
    ap.add_argument('--no-open', dest='no_open', action='count', default=0, help='do not open the browser')
    ap.add_argument('--forecast', action='count', default=0, help='also run the forecast (slower)')
    ap.add_argument('--developers', metavar='N', help='how many developers to plan for')
    ap.add_argument('--reviewers', metavar='N', type=_positive(int), help='how many people review at once (0: review is not limited by people)')
    ap.add_argument('--review-hours', dest='review_hours', metavar='H', type=_positive(float), help='hours one review takes')
    ap.add_argument('--review-order', dest='review_order', choices=REVIEW_ORDER_WORDS, help="which waiting review a free reviewer takes: frees_most (the app's default: the one whose merge lets the most waiting tasks start) or first_come (the planner's default)")
    ap.add_argument('--review-wait-days', dest='review_wait_limit_days', metavar='N', type=_positive(int), help='with frees_most: every N working days a review waits counts like freeing one more task; smaller means older reviews go sooner (default 20)')
    ap.add_argument('--in-hand', dest='in_hand', metavar='N', type=_positive(int), help='tasks one person holds at once')
    ap.add_argument('--status', metavar='"NAME=STATE"', action='append', default=[], help='how a tracker status is read: done, started, review, sent back, not started or cancelled (repeatable)')
    ap.add_argument('--link', metavar='TYPE', default='Blocks', help='the link type that means "cannot start until that is finished" (default Blocks)')
    ap.add_argument('--hours-per-point', dest='hours_per_point', metavar='H', type=_positive(float), help='hours for one story point, when a task has no time estimate')
    ap.add_argument('--title', metavar='TEXT', help="the plan's name in the side bar")
    ap.add_argument('--start', metavar='WHEN', help='when the plan starts, "YYYY-MM-DD h:mm AM"')
    ap.add_argument('--team', metavar='FILE', help='a JSON file of parameters: developers and reviewers with id, velocity and parallel (sessions at once against the week the pace was measured: 1 is as measured, more is a forced what-if; a developer who reviews by writers_review may give review_parallel; a person in both lists writes and reviews, and their reviewers entry may say "first": "write"), start_when, target_per_week, review_target_per_week, hand_out, writers_review, writers_review_pace, review_own, order_search, search_tries, and anything a parameters file takes; the options here are laid over it')
    ap.add_argument('--pace-history', dest='pace_history', metavar='FILE', help='a JSON file of what the tracker measured each week (tasks written and reviews passed a person); a person given no velocity plans with the pace measured from it')
    ap.add_argument('--start-when', dest='start_when', choices=('merged', 'written'), help='a task may start when the code before it is merged, or when it is written')
    ap.add_argument('--target', dest='target_per_week', metavar='N', type=_positive(float), help='tasks each person who writes is asked to finish a week')
    ap.add_argument('--review-target', dest='review_target_per_week', metavar='N', type=_positive(float), help='reviews each person who reviews is asked to pass a week')
    ap.add_argument('--hand-out', dest='hand_out', choices=('free', 'earliest', 'areas', 'longest'), help='who takes a task nobody is named for: whoever is free first, whoever would finish it earliest, the people who own its area, or (longest) the free writer who has gone longest without work of either kind')
    ap.add_argument('--order', dest='order_search', choices=('rules', 'search'), help='the order of the work: rules (the default, the order the order rules give) or search (a fixed number of orders tried with the same planner, the one that ends earliest planned, beside the day no order can end before; the same on every machine)')
    ap.add_argument('--search-tries', dest='search_tries', metavar='N', type=_positive(int), help='with --order search: how many orders to try (default: from the size of the board, at most 1,000)')
    ap.add_argument('--writers-review', dest='writers_review', action='store_true', default=None, help='every writer also reviews, but only when they have nothing to write; never a task they wrote')
    ap.add_argument('--writers-review-together', dest='writers_review', action='store_const', const=WRITERS_REVIEW_TOGETHER, help="every writer also reviews the others' work in turn with their own writing (a review takes one of their sessions); works with no reviewer named")
    ap.add_argument('--review-own', dest='review_own', choices=('when_needed', 'never'), help='may a person who writes and reviews review a task they wrote: when_needed (the default: only when nobody else who reviews all along may) or never')
    ap.add_argument('--writers-review-pace', dest='writers_review_pace', metavar='N', type=_positive(float), help='with --writers-review: reviews each such writer passes a working day (default: the mean pace of the people who review)')
    ap.add_argument('--area', choices=('parent', 'component', 'label'), help="for a tracker's .csv: the column that gives each task its area")
    ap.add_argument('--records', metavar='FOLDER', help='where the weekly record of a plan made from a pace history is kept, one file a day (default: a folder plan-history beside the input)')
    return ap

def source_of(args):
    try:
        statuses = status_mapping(args.status)
    except ValueError as e:
        raise Trouble(str(e))
    overrides = {}
    if args.team:
        overrides.update(read_team(args.team))
    if args.pace_history:
        overrides['pace_history'] = read_history(args.pace_history)
    if args.developers is not None:
        overrides['developers'] = _developers(args.developers)
    for name in ('start', 'reviewers', 'review_hours', 'in_hand', 'review_order', 'review_wait_limit_days', 'start_when', 'target_per_week', 'review_target_per_week', 'hand_out', 'writers_review', 'writers_review_pace', 'order_search', 'search_tries', 'review_own'):
        value = getattr(args, name)
        if value is not None and value != '':
            if isinstance(value, float) and value == int(value):
                value = int(value)
            overrides[name] = value
    return new_source(args.input, args.link, args.hours_per_point, statuses, overrides, 'full' if args.forecast else False, area=args.area)

def main(argv=None, out=None):
    out = out or sys.stdout
    args = parser().parse_args(argv)
    out.write('Reading %s ...\n' % os.path.basename(args.input))
    out.flush()
    try:
        src = source_of(args)
    except Trouble as e:
        out.write('%s\n' % e)
        return 2
    began = time.monotonic()
    try:
        plan, notes, found = plan_source(src, now=datetime.datetime.now())
    except Unusable as e:
        out.write('%s\n' % e)
        return 1
    except Trouble as e:
        out.write('%s\n' % e)
        return 2
    for line in notes:
        out.write('%s\n' % line)
    if not plan.get('ok'):
        for text in _errors(plan):
            out.write('%s\n' % text)
        out.write('The plan could not be made; the pages say why.\n')
    state = new_state(plan, args.input, notes, datetime.datetime.now(), args.title, found, src)
    state['plan_seconds'] = time.monotonic() - began
    if args.records:
        state['records'] = os.path.abspath(args.records)
    kept = keep_record(state, plan, datetime.datetime.now())
    if kept:
        out.write("Kept this plan's weekly record in %s\n" % kept)
    try:
        server = make_server(state, args.port, bool(args.share))
    except OSError as e:
        out.write('Port %d could not be used (%s). Try another with --port.\n' % (args.port, e.strerror or e))
        return 2
    url = address('127.0.0.1', server.server_address[1])
    out.write('The plan is at %s\n' % url)
    if args.share:
        there = own_address()
        out.write('Shared: others on this network can open %s and read it; only this machine can change it.\n' % address(there or "<this machine's address>", server.server_address[1]))
    out.write('Press Ctrl+C to stop.\n')
    out.flush()
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        out.write('Stopped.\n')
    finally:
        server.server_close()
    return 0
if __name__ == '__main__':
    sys.exit(main())
