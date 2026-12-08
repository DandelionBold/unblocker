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
import math
from bisect import bisect_left, bisect_right
from datetime import timedelta
from fractions import Fraction
from .shapes import WEEKDAY_NAMES, parse_clock, parse_date, parse_start
from .text_core import when_text
_HALF = Fraction(1, 2)

def round_half_up(x):
    if isinstance(x, (int, Fraction)):
        return math.floor(Fraction(x) + _HALF)
    return math.floor(x + 0.5)

def mins(h):
    return round_half_up(Fraction(str(h)) * 60)

def piece_minutes(w, speed):
    if speed == 1:
        return w
    return math.ceil(Fraction(w) / Fraction(str(speed)))

def _exact(x):
    return Fraction(x) if isinstance(x, (int, Fraction)) else Fraction(str(x))

def paced_minutes(w, speed, pace=1, carry=0):
    exact = _exact(carry) + _exact(w) / _exact(speed) / _exact(pace)
    m = round_half_up(exact)
    return (m, exact - m)

class Axis:
    __slots__ = ('day0', 't0', 'minutes_per_day', 'day_start', 'weekdays', 'holidays', 'base_year', '_dates')

    def __init__(self, day0, t0, minutes_per_day, day_start, weekdays, holidays):
        self.day0 = day0
        self.t0 = t0
        self.minutes_per_day = minutes_per_day
        self.day_start = day_start
        self.weekdays = weekdays
        self.holidays = holidays
        self.base_year = day0.year
        self._dates = [day0]

    def _next(self, day):
        day += timedelta(days=1)
        while not is_project_day(day, self.weekdays, self.holidays):
            day += timedelta(days=1)
        return day

    def date_of(self, d):
        if d < 0:
            raise ValueError('project day %d is before the start' % d)
        while len(self._dates) <= d:
            self._dates.append(self._next(self._dates[-1]))
        return self._dates[d]

    def _reach(self, day):
        while self._dates[-1] < day:
            self._dates.append(self._next(self._dates[-1]))

    def index_on_or_after(self, day):
        self._reach(day)
        return bisect_left(self._dates, day)

    def index_on_or_before(self, day):
        if day < self.day0:
            return -1
        self._reach(day)
        return bisect_right(self._dates, day) - 1

    def to_dict(self):
        return {'start': start_text(self, self.t0), 't0': self.t0, 'minutes_per_day': self.minutes_per_day}

def is_project_day(day, weekdays, holidays):
    return day.weekday() in weekdays and day not in holidays

def make_axis(params):
    D = mins(params['hours_per_day'])
    day_start = parse_clock(params['day_start'])
    weekdays = frozenset((WEEKDAY_NAMES.index(d) for d in params['working_days']))
    holidays = frozenset((parse_date(d) for d in params['holidays']))
    day, minute = parse_start(params['start'])
    if minute is None:
        minute = day_start
    if not is_project_day(day, weekdays, holidays) or minute >= day_start + D:
        day += timedelta(days=1)
        while not is_project_day(day, weekdays, holidays):
            day += timedelta(days=1)
        t0 = 0
    else:
        t0 = max(0, minute - day_start)
    return Axis(day, t0, D, day_start, weekdays, holidays)

class PersonCalendar:
    __slots__ = ('axis', 'D', 'H', 'off', 'last_off', 'speed', 'id')

    def __init__(self, axis, H, off, speed, pid):
        self.axis = axis
        self.D = axis.minutes_per_day
        self.H = H
        self.off = off
        self.last_off = max(off) if off else -1
        self.speed = speed
        self.id = pid

def make_person_calendar(axis, person, extra_off_days=()):
    D = axis.minutes_per_day
    hours = person.get('hours_per_day')
    H = D if hours is None else min(D, mins(hours))
    off = set(extra_off_days)
    for text in person.get('days_off') or []:
        day = parse_date(text)
        d = axis.index_on_or_before(day)
        if d >= 0 and axis.date_of(d) == day:
            off.add(d)
    return PersonCalendar(axis, H, frozenset(off), person.get('speed', 1), person.get('id'))

def next_available(cal, t):
    D, H = (cal.D, cal.H)
    d, m = divmod(t, D)
    if m >= H:
        d, t = (d + 1, (d + 1) * D)
    while d in cal.off:
        d, t = (d + 1, (d + 1) * D)
    return t

def advance(cal, t, w):
    if w < 0:
        raise ValueError('a piece of work cannot be negative')
    if w == 0:
        return t
    D, H = (cal.D, cal.H)
    t = next_available(cal, t)
    while True:
        d = t // D
        room = d * D + H - t
        if w <= room:
            return t + w
        w -= room
        if d + 1 > cal.last_off:
            full, rest = divmod(w, H)
            if rest == 0:
                return (d + full) * D + H
            return (d + full + 1) * D + rest
        t = next_available(cal, (d + 1) * D)

def start_text(axis, t):
    d, m = divmod(t, axis.minutes_per_day)
    return when_text(axis.date_of(d), axis.day_start + m, axis.base_year)

def finish_text(axis, t):
    if t <= 0:
        return start_text(axis, 0)
    d = (t - 1) // axis.minutes_per_day
    return when_text(axis.date_of(d), axis.day_start + t - d * axis.minutes_per_day, axis.base_year)

def release_minute(axis, day):
    d = axis.index_on_or_after(parse_date(day))
    return max(axis.t0, d * axis.minutes_per_day)

def due_minute(axis, day):
    d = axis.index_on_or_before(parse_date(day))
    if d < 0:
        return axis.t0
    return (d + 1) * axis.minutes_per_day

def moment_minute(axis, day, minute_of_day):
    d = axis.index_on_or_before(parse_date(day))
    if d < 0:
        return axis.t0
    D = axis.minutes_per_day
    if axis.date_of(d) != parse_date(day):
        return max(axis.t0, (d + 1) * D)
    return max(axis.t0, d * D + min(max(minute_of_day - axis.day_start, 0), D))
