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
from fractions import Fraction
from .calendar_core import round_half_up
from .shapes import natural_key, problem
from .text_core import plural
OPEN_STATES = ('waiting', 'mine', 'with_reviewer', 'returned', 'accepted')
NOT_STARTED = 'waiting'
STATED, DERIVED = ('stated', 'derived')
BY_TASK, BY_PLAN, ONE_PART, UNDER_WAY, TOO_BIG = ('task', 'plan', 'one', 'under_way', 'too_big')
_TESTS = re.compile('^(?:the\\s+|its\\s+|all\\s+|add\\s+|adding\\s+|write\\s+|writing\\s+|only\\s+)*\n                         (?:unit\\s*|integration\\s+|end\\s*to\\s*end\\s+|e2e\\s+|automated\\s+|\n                            manual\\s+|regression\\s+|qa\\s+)*\n                         (?:tests?|testing|test\\s+coverage|test\\s+suite|test\\s+cases?|test\\s+code|\n                            specs?|qa)\n                         (?:\\s+(?:only|pass|part(?:\\s+\\d+)?))?\n                         (?:\\s+(?:and\\s+)?(?:qa|fixtures|docs|documentation))*\n                         (?:\\s+(?:of|for|on)\\s+.*)?$', re.X)
_PART_FIRST = re.compile('^(?:(?:part|piece|pr)\\s*\\d+|\\d+|(?:first|second|third|fourth|fifth|last)\\s+(?:part|piece|pr))\\s*')
_MARKS = re.compile('[\\W_]+')

def size_of(task, lines_per_hour=None):
    stated = task.get('estimate_lines')
    if stated is not None:
        return (int(stated), STATED)
    hours = task.get('estimate_hours')
    typical = (lines_per_hour or {}).get('typical')
    if hours is None or not typical:
        return (None, None)
    return (int(round_half_up(Fraction(str(hours)) * Fraction(str(typical)))), DERIVED)

def size_text(lines, came_from):
    if lines is None:
        return 'its size in lines is not known'
    if came_from == STATED:
        return 'it is expected to change %d lines, as the task itself states' % lines
    return "it is expected to change %d lines, worked out from its hours and the lines a build hour has produced in the team's own merged work" % lines

def kind_of_work(title):
    text = _MARKS.sub(' ', str(title or '').lower()).strip()
    if not text:
        return None
    named = _PART_FIRST.sub('', text, count=1) or text
    return named if _TESTS.match(named) else None

def check_parts(tasks):
    problems = []
    for t in sorted(tasks, key=lambda t: natural_key(str(t.get('key')))):
        parts = t.get('parts')
        if not isinstance(parts, list):
            continue
        for k, part in enumerate(parts, 1):
            if not isinstance(part, dict):
                continue
            named = kind_of_work(part.get('title'))
            if named is None:
                continue
            problems.append(problem('warning', 'W_PART_IS_WORK_KIND', [t['key']], 'Task %s: part %d is "%s", which reads as a kind of work rather than a slice of the task. A part carries the tests of its own slice, so the tests are not usually a part of their own; if part %d really is a slice, it is worth a name that says which.' % (t['key'], k, part.get('title'), k)))
    return problems

def part_ids(key, parts):
    return ['%s#%d' % (key, k) for k in range(1, parts + 1)]

def _stated_parts(task):
    parts = task.get('parts')
    if isinstance(parts, list):
        return len(parts)
    if isinstance(parts, int) and parts > 1:
        return parts
    return None

def decide_splits(tasks, params):
    limit = params.get('split_above_lines') or 800
    ceiling = params.get('max_parts') or 10
    per_hour = params.get('lines_per_hour')
    decisions, said = ([], [])
    for t in sorted(tasks, key=lambda t: natural_key(str(t.get('key')))):
        if t.get('state') not in OPEN_STATES:
            continue
        key = t['key']
        lines, came_from = size_of(t, per_hour)
        stated = _stated_parts(t)
        if stated is not None:
            parts, by = (stated, BY_TASK)
            text = '%s is listed as %d parts, which the plan keeps and schedules.' % (key, stated)
        elif lines is None:
            parts, by = (1, ONE_PART)
            text = 'The size of %s in lines is not known, so the plan does not split it.' % key
        elif lines <= limit:
            parts, by = (1, ONE_PART)
            text = '%s is one pull request: %s, which is within the %d-line limit.' % (key, size_text(lines, came_from), limit)
        elif t.get('state') != NOT_STARTED:
            parts, by = (1, UNDER_WAY)
            text = '%s is above the %d-line limit (%s), but it is already under way as one piece of work, so the plan does not split it.' % (key, limit, size_text(lines, came_from))
        elif -(-lines // limit) > ceiling:
            parts, by = (1, TOO_BIG)
            text = '%s would be %s at the %d-line limit (%s), which is more than max_parts, %d. The plan left it as one piece of work; a task this size needs a person to shape it.' % (key, plural(-(-lines // limit), 'part'), limit, size_text(lines, came_from), ceiling)
            said.append(problem('warning', 'W_SPLIT_TOO_MANY_PARTS', [key], text))
        else:
            parts, by = (-(-lines // limit), BY_PLAN)
            text = '%s is split into %d parts, each within the %d-line limit: %s.' % (key, -(-lines // limit), limit, size_text(lines, came_from))
        decisions.append({'key': key, 'lines': lines, 'lines_from': came_from, 'limit': limit, 'parts': parts, 'parts_from': by, 'part_ids': part_ids(key, parts), 'text': text})
    return (decisions, said + check_parts(tasks))

def apply_splits(tasks, decisions):
    by_key = {d['key']: d for d in decisions if d['parts_from'] == BY_PLAN}
    out, mine = ([], [])
    for t in tasks:
        d = by_key.get(t.get('key'))
        if d is None:
            out.append(t)
            continue
        copy = dict(t)
        copy['parts'] = d['parts']
        out.append(copy)
        mine.append(copy)
    return (out, check_parts(mine))

def shaping_of(params, decision):
    return {'split': 'by_size' if decision['parts_from'] == BY_PLAN else 'never', 'split_above_lines': decision['limit'], 'task_lines': decision['lines'], 'parts': decision['parts'], 'parts_start': 'after_merge' if params.get('parts_start', 'after_merge') == 'after_merge' else 'together', 'review_needs_whole': bool(params.get('review_needs_whole', True))}

def split_summary(decisions, params):
    stated = [d['key'] for d in decisions if d['lines_from'] == STATED]
    derived = [d['key'] for d in decisions if d['lines_from'] == DERIVED]
    unknown = [d['key'] for d in decisions if d['lines'] is None]
    split = [d['key'] for d in decisions if d['parts_from'] == BY_PLAN]
    given = [d['key'] for d in decisions if d['parts_from'] == BY_TASK]
    under_way = [d['key'] for d in decisions if d['parts_from'] == UNDER_WAY]
    too_big = [d['key'] for d in decisions if d['parts_from'] == TOO_BIG]
    known = len(stated) + len(derived)
    limit = decisions[0]['limit'] if decisions else params.get('split_above_lines') or 800
    ceiling = params.get('max_parts') or 10
    if not decisions:
        text = 'There is no task to plan, so nothing was split.'
    elif known == 0:
        text = "No task's size in lines is known, so the plan made no splitting decision: it split no task, and a task already listed as parts keeps its parts."
    else:
        if split:
            text = 'The plan split %d of the %d tasks: each is above the %d-line limit and not started, and its parts are listed up front and all scheduled.' % (len(split), len(decisions), limit)
        elif too_big:
            text = 'The plan split none of the %d tasks.' % len(decisions)
        else:
            text = 'The plan split none of the %d tasks: no task with a known size and no parts of its own is above the %d-line limit and not started.' % (len(decisions), limit)
        if unknown:
            text += ' The size of %d is not known, so the plan did not split %s.' % (len(unknown), 'it' if len(unknown) == 1 else 'them')
        if under_way:
            text += ' %d above the limit %s already under way and %s left as one piece of work.' % (len(under_way), 'is' if len(under_way) == 1 else 'are', 'is' if len(under_way) == 1 else 'are')
        if too_big:
            text += ' %d would be more than the %d parts a plan will list and %s left as one piece of work.' % (len(too_big), ceiling, 'is' if len(too_big) == 1 else 'are')
        if given:
            text += ' %d already listed as parts %s.' % (len(given), 'keeps its parts' if len(given) == 1 else 'keep their parts')
    return {'limit': limit, 'max_parts': ceiling, 'lines_per_hour': params.get('lines_per_hour'), 'stated': stated, 'derived': derived, 'unknown': unknown, 'split': split, 'parts_given': given, 'under_way': under_way, 'too_big': too_big, 'known': known, 'decided': bool(split), 'text': text, 'tasks': {d['key']: d for d in decisions}}
