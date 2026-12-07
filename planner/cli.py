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
import io
import json
import os
import sys
from . import version_text
from .backtest_core import backtest, backtest_markdown
from .brief import render_brief
from .importers import from_history, from_jira_csv, history_parameters
from .plan import VERSION as PLAN_VERSION, load_input, make_plan, plan_json
from .report import render
from .shapes import has_errors, natural_key
from .split_core import apply_splits, decide_splits
from .whatif_core import what_if
OK, BAD_INPUT, BAD_CALL = (0, 1, 2)

class Trouble(Exception):
    pass

def read_text(path):
    try:
        with open(path, encoding='utf-8-sig') as f:
            return f.read()
    except OSError as e:
        raise Trouble('%s could not be read (%s).' % (path, e.strerror or e))
    except UnicodeDecodeError:
        raise Trouble('%s is not text in UTF-8.' % path)

def read_json(path):
    text = read_text(path)
    try:
        return json.loads(text)
    except ValueError as e:
        raise Trouble('%s is not valid JSON: %s.' % (path, str(e).rstrip('.')))

def is_history(path):
    return os.path.isdir(path) and os.path.isfile(os.path.join(path, 'tasks.json')) and os.path.isdir(os.path.join(path, 'jira'))

def read_history(folder):
    if not is_history(folder):
        raise Trouble('%s is not a history folder: it needs tasks.json and a jira folder.' % folder)
    records = read_json(os.path.join(folder, 'tasks.json'))
    if not isinstance(records, list):
        raise Trouble('%s must hold a list of tasks.' % os.path.join(folder, 'tasks.json'))
    tracker = {}
    jira = os.path.join(folder, 'jira')
    for name in _folder_names(jira, '.json'):
        item = read_json(os.path.join(jira, name))
        tracker[item.get('key') or name[:-5]] = item
    return (records, tracker)

def read_prs(folder):
    where = os.path.join(folder, 'prs')
    if not os.path.isdir(where):
        return []
    return [read_json(os.path.join(where, name)) for name in _folder_names(where, '.json')]

def _folder_names(folder, suffix):
    try:
        return sorted((n for n in os.listdir(folder) if n.endswith(suffix)))
    except OSError as e:
        raise Trouble('%s could not be read (%s).' % (folder, e.strerror or e))

def read_tasks(path, at=None, owner=None):
    if not os.path.exists(path):
        raise Trouble('%s was not found.' % path)
    if is_history(path):
        records, tracker = read_history(path)
        tasks, notes = from_history(records, tracker, at)
        params = None
        if at:
            params, more = history_parameters(records, at, prs=read_prs(path))
            notes += more
        return (tasks, params, 'json', notes)
    if os.path.isdir(path):
        raise Trouble('%s is a folder: give a task file, a CSV export or a tracker history folder.' % path)
    if path.lower().endswith('.csv'):
        return (read_text(path), None, 'csv', [])
    return (read_json(path), None, 'json', [])

def merged_params(file_params, path):
    given = read_json(path) if path else None
    if isinstance(given, dict) and isinstance(given.get('parameters'), dict):
        given = given['parameters']
    if given is not None and (not isinstance(given, dict)):
        raise Trouble('%s must hold the parameters as an object.' % path)
    if file_params is None:
        return given
    out = dict(file_params)
    out.update(given or {})
    return out

def write_text(path, text):
    folder = os.path.dirname(path)
    try:
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    except OSError as e:
        raise Trouble('%s could not be written (%s).' % (path, e.strerror or e))

def _developers(value):
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return json.loads(value)
    except ValueError:
        raise Trouble('--developers takes a number, or JSON such as \'{"backend": 2, "web": 1}\'; "%s" is neither.' % value)

def _changes(values):
    out = []
    for value in values:
        try:
            change = json.loads(value)
        except ValueError as e:
            raise Trouble('--change %s is not valid JSON: %s.' % (value, str(e).rstrip('.')))
        if not isinstance(change, dict):
            raise Trouble('--change %s must be an object, such as \'{"developers": 4}\'.' % value)
        out.append(change)
    return out

def _overrides(args):
    out = {'developers': _developers(getattr(args, 'developers', None)), 'seed': getattr(args, 'seed', None), 'start': getattr(args, 'start', None)}
    return {k: v for k, v in out.items() if v is not None}

def _say(lines, out):
    for line in lines:
        out.write(line + '\n')

def _problems(problems, out, errors_only=False):
    for p in problems:
        if p['level'] == 'error' or not errors_only:
            out.write('%s: %s\n' % ('Error' if p['level'] == 'error' else 'Note', p['text']))

def _notes(problems, out, skip=('W_DUE_AT_RISK',)):
    shown = [p for p in problems if p['level'] == 'warning' and p['code'] not in skip]
    for p in shown:
        out.write('Note: %s\n' % p['text'])
    return len(shown)

def cmd_plan(args, out):
    data, params, fmt, notes = read_tasks(args.tasks, args.at)
    _say(notes, out)
    previous = read_json(args.since) if args.since else None
    line = None
    plan = make_plan(data, merged_params(params, args.parameters), fmt, overrides=_overrides(args), runs=args.runs, team_runs=args.team_runs, extra_developers=args.extra, rules_runs=args.rules_runs, previous=previous, line=line)
    if not plan['ok']:
        _problems(plan['problems'], out, errors_only=True)
        return BAD_INPUT
    title = args.title or os.path.splitext(os.path.basename(os.path.normpath(args.tasks)))[0]
    write_text(os.path.join(args.out, 'plan.json'), plan_json(plan) + '\n')
    write_text(os.path.join(args.out, 'report.html'), render(plan, title))
    written = [os.path.join(args.out, 'plan.json'), os.path.join(args.out, 'report.html')]
    if getattr(args, 'brief', False):
        where = os.path.join(args.out, 'brief.html')
        write_text(where, render_brief(plan, title))
        written.append(where)
    _notes(plan['problems'], out)
    _say(plan['summary'], out)
    out.write('Wrote %s and %s.\n' % (', '.join(written[:-1]), written[-1]))
    return OK

def cmd_brief(args, out):
    plan = read_json(args.plan)
    if not isinstance(plan, dict) or 'ok' not in plan or 'version' not in plan:
        out.write('%s is not a plan.json written by this tool.\n' % args.plan)
        return BAD_INPUT
    if plan['version'] != PLAN_VERSION:
        out.write('%s was written in shape %s of plan.json and this release reads shape %s, so the page is not written: plan it again with this release.\n' % (args.plan, plan['version'], PLAN_VERSION))
        return BAD_INPUT
    if not plan['ok']:
        _problems(plan.get('problems') or [], out, errors_only=True)
        out.write('%s holds a plan that was refused, so there is no page to write.\n' % args.plan)
        return BAD_INPUT
    title = args.title or os.path.splitext(os.path.basename(os.path.dirname(os.path.abspath(args.plan)) or args.plan))[0]
    write_text(args.out, render_brief(plan, title))
    out.write('Wrote %s.\n' % args.out)
    return OK

def cmd_whatif(args, out):
    data, params, fmt, notes = read_tasks(args.tasks, args.at)
    changes = _changes(args.change)
    tasks, loaded, problems = load_input(data, merged_params(params, args.parameters), fmt, _overrides(args))
    if not has_errors(problems):
        decisions, said = decide_splits(tasks, loaded)
        problems = problems + said
        if not has_errors(problems):
            tasks, said = apply_splits(tasks, decisions)
            problems = problems + said
    if has_errors(problems):
        _problems(problems, out, errors_only=True)
        return BAD_INPUT
    result = what_if(tasks, loaded, changes, ranges=args.ranges, runs=args.runs)
    if args.json:
        out.write(plan_json(result) + '\n')
        return OK if result['after'] else BAD_INPUT
    _say(result['changes'], out)
    if result['after'] is None:
        _problems(result['problems'], out, errors_only=True)
        out.write(result['change_text'] + '\n')
        return BAD_INPUT
    out.write(result['change_text'] + '\n')
    return OK

def cmd_next(args, out):
    data, params, fmt, notes = read_tasks(args.tasks, args.at)
    plan = make_plan(data, merged_params(params, args.parameters), fmt, overrides=_overrides(args), runs=0, extra_developers=0)
    if not plan['ok']:
        _problems(plan['problems'], out, errors_only=True)
        return BAD_INPUT
    if args.json:
        out.write(json.dumps(plan['next_up'], sort_keys=True, ensure_ascii=False) + '\n')
        return OK
    devs = sorted(plan['next_up'], key=natural_key)
    if args.developer:
        if args.developer not in plan['next_up']:
            out.write('%s is not one of the developers: %s.\n' % (args.developer, ', '.join(devs)))
            return BAD_INPUT
        devs = [args.developer]
    _notes(plan['problems'], out)
    order = {e['key']: e for e in plan['order']}
    tracks = {p['id']: p['tracks'] for p in plan['team']['people']}
    for dev in devs:
        out.write('%s%s\n' % (dev, ' (%s only)' % ', '.join(tracks[dev]) if tracks.get(dev) else ''))
        items = plan['next_up'][dev]
        if not items:
            out.write('  nothing left\n')
        for item in items:
            out.write('  %d. %s\n' % (item['place'], item['text']))
            if item['start_text']:
                out.write('     starts %s\n' % item['start_text'])
            if item['note']:
                out.write('     %s\n' % item['note'])
            ahead = order[item['key']].get('ahead_of_next')
            if ahead:
                out.write('     %s\n' % ahead)
    return OK

def cmd_import_jira(args, out):
    text = read_text(args.export)
    rows = list(csv.reader(io.StringIO(text.lstrip('\ufeff'))))
    tasks, notes, people = from_jira_csv(rows, link=args.link, hours_per_point=args.hours_per_point, keep_epics=args.keep_epics)
    _say(notes, out)
    body = {'tasks': tasks}
    if people and (not args.no_team):
        body['parameters'] = {'developers': [{'id': who} for who in people]}
    write_text(args.out, json.dumps(body, indent=1, sort_keys=True, ensure_ascii=False) + '\n')
    out.write('Wrote %s.\n' % args.out)
    return OK

def cmd_import_history(args, out):
    records, tracker = read_history(args.folder)
    tasks, notes = from_history(records, tracker, args.at)
    body = {'tasks': tasks}
    if args.at:
        base = merged_params(None, args.parameters) or {}
        params, more = history_parameters(records, args.at, base, prs=read_prs(args.folder))
        notes += more
        body['parameters'] = params
    _say(notes, out)
    write_text(args.out, json.dumps(body, indent=1, sort_keys=True, ensure_ascii=False) + '\n')
    out.write('Wrote %s.\n' % args.out)
    return OK

def cmd_backtest(args, out):
    records, tracker = read_history(args.folder)
    base = merged_params(None, args.parameters) or {}
    results = [backtest(records, tracker, at, base, runs=args.runs) for at in args.at]
    if args.out:
        write_text(args.out, json.dumps(results, indent=1, sort_keys=True, ensure_ascii=False) + '\n')
    out.write(backtest_markdown(results))
    return OK if any((r.get('metrics') for r in results)) else BAD_INPUT
HELP_TAIL = 'exit codes:\n  0  the work is done\n  1  the input was read but cannot be used (an error in a task, a parameter or a change, or\n     something you asked for is not in the plan)\n  2  a file could not be read or written, or the command line itself is wrong\n\nexamples:\n  python3 -m planner import-jira examples/jira-export.csv --out out/tasks.json\n  python3 -m planner plan out/tasks.json --start "2026-12-08 9:00 AM" --brief --out out\n  python3 -m planner plan examples/tasks.json --developers 3 --brief --out out\n  python3 -m planner brief out/plan.json --out out/brief.html\n  python3 -m planner whatif examples/tasks.json --change \'{"developers": 4}\'\n  python3 -m planner next examples/tasks.json --developer kamal\n\nEvery time is on the 12-hour clock and every date reads like "Mon 7 Dec".\n'

def parser():
    p = argparse.ArgumentParser(prog='python3 -m planner', formatter_class=argparse.RawDescriptionHelpFormatter, description="Plan a team's work from its tasks. Plain arithmetic: the same input and the same seed always give the same plan.", epilog=HELP_TAIL)
    p.add_argument('--version', action='version', version=version_text(), help='print the name of the tool, its version and who made it')
    sub = p.add_subparsers(dest='command', required=True, metavar='command', title='commands', description='Run a command with --help to see its own settings.')

    def task_args(q):
        q.add_argument('tasks', help='the tasks: a JSON file, a CSV file or a tracker history folder')
        q.add_argument('--parameters', '--params', dest='parameters', metavar='FILE', help='a JSON file with the settings (the team, the working day, the spreads); it is laid over any settings inside the task file')
        q.add_argument('--developers', metavar='N', help='how many developers work on it: a number, or JSON for teams, such as \'{"backend": 2, "web": 1}\'')
        q.add_argument('--seed', type=int, metavar='N', help='the seed of the simulation (the same seed gives the same ranges)')
        q.add_argument('--start', metavar='WHEN', help='when the plan starts, "YYYY-MM-DD h:mm AM"')
        q.add_argument('--at', metavar='WHEN', help='a history folder only: plan from the state the team was in at this moment')
    q = sub.add_parser('plan', help='make the plan: plan.json and report.html', description='Read the tasks, compute everything, and write plan.json (every number) and report.html (the page a person reads).')
    task_args(q)
    q.add_argument('--out', required=True, metavar='FOLDER', help='the folder for plan.json and report.html')
    q.add_argument('--runs', type=int, metavar='N', help='how many simulation runs (0 = no simulation; left out = a count that fits the size)')
    q.add_argument('--team-runs', type=int, dest='team_runs', metavar='N', help='simulation runs for each row of the team-size table (0 = plain end only)')
    q.add_argument('--extra', type=int, default=3, metavar='N', help='how far above the team the team-size table goes (default 3)')
    q.add_argument('--rules-runs', type=int, dest='rules_runs', default=0, metavar='N', help='also try the known ordering rules, with this many runs each (default: not tried)')
    q.add_argument('--since', metavar='FILE', help='an earlier plan.json: also report what has moved since')
    q.add_argument('--title', metavar='TEXT', help="the title of the report (default: the task file's name)")
    q.add_argument('--brief', action='store_true', help='also write brief.html: the same questions on one short page, whose length is set by how many people are on the team and not by how many tasks')
    q.set_defaults(func=cmd_plan)
    q = sub.add_parser('brief', help='a plan.json -> brief.html, the same questions on one short page', description='Read a plan.json that is already on disk and write the short page from it. Nothing is planned again and the file is only read, so the page can be written as often as you like.')
    q.add_argument('plan', help='the plan.json an earlier run wrote')
    q.add_argument('--out', required=True, metavar='FILE', help='the page to write')
    q.add_argument('--title', metavar='TEXT', help='the title of the page (default: the name of the folder the plan is in)')
    q.set_defaults(func=cmd_brief)
    q = sub.add_parser('whatif', help='what changes when one thing changes', description='Plan twice and say what the change did: the new end date and the difference in working days.')
    task_args(q)
    q.add_argument('--change', action='append', required=True, metavar='JSON', help='the change, as JSON; repeat for more. For example \'{"developers": 4}\', \'{"slip_blocker": "OPS-7", "days": 2}\', \'{"remove_task": "APP-8"}\', \'{"take_off": "maya"}\' or \'{"set": {"hours_per_day": 6}}\'')
    q.add_argument('--ranges', action='store_true', help='also compare the 80%% dates (this runs the simulation twice, so it is slower)')
    q.add_argument('--runs', type=int, metavar='N', help='simulation runs when --ranges is used')
    q.add_argument('--json', action='store_true', help='print the whole result as JSON instead of sentences')
    q.set_defaults(func=cmd_whatif)
    q = sub.add_parser('next', help='the next three tasks of each developer, with the reason', description='For each developer, the next three tasks the plan gives them, and why each one comes first, in numbers.')
    task_args(q)
    q.add_argument('--developer', metavar='ID', help='only this developer')
    q.add_argument('--json', action='store_true', help='print JSON instead of sentences')
    q.set_defaults(func=cmd_next)
    q = sub.add_parser('import-jira', help="a tracker's CSV export -> a task file", description='Turn the CSV a tracker exports from its search page into one task file. Statuses, estimates, assignees and the links between tasks are read; the people the open work is assigned to become the team.')
    q.add_argument('export', help='the CSV file the tracker exported')
    q.add_argument('--link', default='Blocks', metavar='TYPE', help='the link type that means "cannot start until that is finished" (default: Blocks)')
    q.add_argument('--hours-per-point', type=float, metavar='H', help='hours for one story point, used when a task has no time estimate')
    q.add_argument('--keep-epics', action='store_true', help='plan epics as tasks too')
    q.add_argument('--no-team', action='store_true', help='do not make the assigned people the team; give --developers to plan instead')
    q.add_argument('--out', required=True, metavar='FILE', help='the task file to write')
    q.set_defaults(func=cmd_import_jira)
    q = sub.add_parser('import-history', help='a tracker history folder -> a task file', description='Turn a downloaded tracker history into one task file. With --at the tasks get the states they had at that moment, and the settings are measured from what had finished before it.')
    q.add_argument('folder', help='the history folder (tasks.json and jira/)')
    q.add_argument('--at', metavar='WHEN', help='the moment to read, "YYYY-MM-DD h:mm AM" or "YYYY-MM-DD"')
    q.add_argument('--parameters', '--params', dest='parameters', metavar='FILE', help='base settings (the working day) that --at builds on')
    q.add_argument('--out', required=True, metavar='FILE', help='the task file to write')
    q.set_defaults(func=cmd_import_history)
    q = sub.add_parser('backtest', help='plan from past moments and compare with what happened', description="Plan from the state the team was in on a past day, then compare each task's planned end with the day it really finished.")
    q.add_argument('folder', help='the history folder (tasks.json and jira/)')
    q.add_argument('--at', action='append', required=True, metavar='WHEN', help='a past moment to plan from; repeat for more')
    q.add_argument('--parameters', '--params', dest='parameters', metavar='FILE', help='base settings (the working day)')
    q.add_argument('--runs', type=int, default=1000, metavar='N', help='simulation runs per moment (default 1,000)')
    q.add_argument('--out', metavar='FILE', help='also write the whole result as JSON')
    q.set_defaults(func=cmd_backtest)
    return p

def ready_stream(out):
    try:
        out.reconfigure(encoding='utf-8', errors='backslashreplace')
    except (AttributeError, ValueError, OSError):
        pass
    return out

def main(argv=None, out=None):
    out = ready_stream(out or sys.stdout)
    args = parser().parse_args(argv)
    try:
        return args.func(args, out)
    except Trouble as e:
        out.write('Error: %s\n' % e)
        return BAD_CALL
    except (OSError, ValueError) as e:
        out.write('Error: %s\n' % e)
        return BAD_CALL
