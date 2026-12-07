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
from datetime import timedelta
from fractions import Fraction
WEEKDAYS = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
_HALF = Fraction(1, 2)

def _one_decimal(value):
    tenths = math.floor(value * 10 + _HALF)
    whole, rest = divmod(abs(tenths), 10)
    sign = '-' if tenths < 0 else ''
    return sign + str(whole) + ('' if rest == 0 else '.' + str(rest))

def hours_text(minutes):
    return _one_decimal(Fraction(minutes) / 60)

def days_text(minutes, axis):
    per_day = axis if isinstance(axis, int) else axis.minutes_per_day
    return _one_decimal(Fraction(minutes) / per_day)

def plural(n, word):
    return '%s %s' % (n, word if n == 1 else word + 's')

def clock_text(minute_of_day):
    hour, minute = divmod(minute_of_day % 1440, 60)
    return '%d:%02d %s' % (hour % 12 or 12, minute, 'AM' if hour < 12 else 'PM')

def date_text(day, base_year=None):
    text = '%s %d %s' % (WEEKDAYS[day.weekday()], day.day, MONTHS[day.month - 1])
    if base_year is not None and day.year != base_year:
        text += ' %d' % day.year
    return text

def when_text(day, minute_of_day, base_year=None):
    if minute_of_day >= 1440:
        day = day + timedelta(days=minute_of_day // 1440)
        minute_of_day = minute_of_day % 1440
    return date_text(day, base_year) + ' ' + clock_text(minute_of_day)
