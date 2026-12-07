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
from .calendar_core import make_axis, moment_minute
from .importers import cut_moment, finished_at, from_history, history_parameters, start_text_of, started_at
from .plan import make_plan
from .shapes import natural_key
from .text_core import days_text, plural, when_text

def _minute(axis, moment):
    return moment_minute(axis, moment.date(), moment.hour * 60 + moment.minute)

def _median(values):
    s = sorted(values)
    n = len(s)
    if not n:
        return None
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2

def _ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for x in range(i, j + 1):
            ranks[order[x]] = (i + j) / 2 + 1
        i = j + 1
    return ranks

def rank_correlation(a, b):
    if len(a) != len(b) or len(a) < 3:
        return None
    ra, rb = (_ranks(a), _ranks(b))
    ma, mb = (sum(ra) / len(ra), sum(rb) / len(rb))
    cov = sum(((x - ma) * (y - mb) for x, y in zip(ra, rb)))
    va = math.sqrt(sum(((x - ma) ** 2 for x in ra)))
    vb = math.sqrt(sum(((y - mb) ** 2 for y in rb)))
    if va == 0 or vb == 0:
        return None
    return round(cov / (va * vb), 3)

def _share(flags):
    return round(sum((1 for f in flags if f)) / len(flags), 3) if flags else None

def _mean(values):
    return round(sum(values) / len(values), 2) if values else None

def _worst(rows, field):
    usable = [r for r in rows if r.get(field) is not None]
    if not usable:
        return (None, None)
    row = max(usable, key=lambda r: abs(r[field]))
    return (row['key'], round(abs(row[field]), 2))

def _as_percent(error_days, horizon_days):
    if horizon_days is None or horizon_days <= 0:
        return None
    return round(100.0 * error_days / horizon_days, 1)

def backtest(records, tracker, at, base=None, runs=1000):
    tasks, notes = from_history(records, tracker, at)
    params, more = history_parameters(records, at, base)
    notes = notes + more
    params = dict(params)
    params['percentiles'] = sorted(set(params.get('percentiles') or [50, 80, 95]) | {50, 80, 95})
    plan = make_plan({'tasks': tasks}, params, runs=runs, team_runs=0, extra_developers=0)
    if not plan['ok']:
        return {'at': at, 'notes': notes, 'problems': plan['problems'], 'rows': [], 'metrics': None}
    axis = make_axis(plan['parameters'])
    D = axis.minutes_per_day
    by_key = {r['key']: r for r in records}
    fc = plan['forecast']
    lead = _lead_minutes(records, at, plan['parameters'])
    rows = []
    for k in sorted(plan['graph']['tasks'], key=natural_key):
        t = plan['graph']['tasks'][k]
        if t['kind'] != 'open':
            continue
        real = finished_at(by_key[k])
        real_minute = _minute(axis, real) if real is not None else None
        s = plan['schedule']['tasks'][k]
        r = fc['tasks'][k]
        row = {'key': k, 'title': t['title'], 'state': t['state'], 'plain': s['done'], 'plain_text': s['done_text'], 'p50': r['p50']['minute'], 'p80': r['p80']['minute'], 'p95': r['p95']['minute'], 'p80_text': r['p80']['text'], 'real': real_minute, 'real_text': None if real is None else start_text_of(real)}
        if real_minute is not None:
            row['error_days'] = round((s['done'] - real_minute) / D, 2)
            row['p50_error_days'] = round((r['p50']['minute'] - real_minute) / D, 2)
            row['horizon_days'] = round((real_minute - axis.t0) / D, 2)
            row['error_pct'] = _as_percent(row['error_days'], row['horizon_days'])
            if lead is not None:
                row['naive_error_days'] = round((axis.t0 + lead - real_minute) / D, 2)
                row['naive_error_pct'] = _as_percent(row['naive_error_days'], row['horizon_days'])
        rows.append(row)
    done = [r for r in rows if r['real'] is not None]
    by_natural_key = {k: i for i, k in enumerate(sorted((r['key'] for r in done), key=natural_key))}
    metrics = {'open': len(rows), 'compared': len(done), 'not_finished': len(rows) - len(done)}
    if done:
        errors = [r['error_days'] for r in done]
        percents = [abs(r['error_pct']) for r in done if r.get('error_pct') is not None]
        worst_key, worst_days = _worst(done, 'error_days')
        worst_pct_key, worst_pct = _worst(done, 'error_pct')
        metrics.update({'plain_median_abs_days': round(_median([abs(e) for e in errors]), 2), 'plain_median_signed_days': round(_median(errors), 2), 'plain_mean_abs_days': _mean([abs(e) for e in errors]), 'plain_mean_abs_pct': _mean(percents), 'plain_worst_abs_days': worst_days, 'plain_worst_abs_pct': worst_pct, 'plain_worst_key': worst_key, 'plain_worst_pct_key': worst_pct_key, 'p50_median_abs_days': round(_median([abs(r['p50_error_days']) for r in done]), 2), 'within_1_day': _share([abs(e) <= 1 for e in errors]), 'within_3_days': _share([abs(e) <= 3 for e in errors]), 'real_by_p50': _share([r['real'] <= r['p50'] for r in done]), 'real_by_p80': _share([r['real'] <= r['p80'] for r in done]), 'real_by_p95': _share([r['real'] <= r['p95'] for r in done]), 'order_correlation': rank_correlation([r['plain'] for r in done], [r['real'] for r in done]), 'order_correlation_key': rank_correlation([by_natural_key[r['key']] for r in done], [r['real'] for r in done]), 'order_correlation_estimate': rank_correlation([plan['graph']['tasks'][r['key']]['estimate_hours'] or 0 for r in done], [r['real'] for r in done])})
        metrics['order_baseline_wins'] = metrics['order_correlation'] is not None and metrics['order_correlation_key'] is not None and (metrics['order_correlation_key'] > metrics['order_correlation'])
        if lead is not None:
            naive_days = [abs(r['naive_error_days']) for r in done]
            naive_pct = [abs(r['naive_error_pct']) for r in done if r.get('naive_error_pct') is not None]
            metrics['naive_median_abs_days'] = round(_median(naive_days), 2)
            metrics['naive_mean_abs_days'] = _mean(naive_days)
            metrics['naive_mean_abs_pct'] = _mean(naive_pct)
            metrics['naive_worst_abs_days'] = _worst(done, 'naive_error_days')[1]
        last = max((r['real'] for r in done))
        metrics['project'] = {'real_last': last, 'real_last_days': days_text(last - axis.t0, D), 'plain': plan['schedule']['end']['minute'], 'p50': fc['end']['p50']['minute'], 'p80': fc['end']['p80']['minute'], 'p95': fc['end']['p95']['minute'], 'plain_error_days': round((plan['schedule']['end']['minute'] - last) / D, 2), 'p80_error_days': round((fc['end']['p80']['minute'] - last) / D, 2), 'plain_error_pct': _as_percent(round((plan['schedule']['end']['minute'] - last) / D, 2), round((last - axis.t0) / D, 2)), 'complete': not len(rows) - len(done)}
    return {'at': at, 'start': plan['axis']['start'], 'notes': notes, 'parameters': plan['parameters'], 'plan_end': plan['schedule']['end']['text'], 'p80_end': fc['end']['p80']['text'], 'runs': fc['runs'], 'rows': rows, 'metrics': metrics, 'lead_minutes': lead}

def _lead_minutes(records, at, params):
    cut = cut_moment(at)
    pairs = [(started_at(r), finished_at(r)) for r in records if 'summary' in r]
    pairs = [(s, f) for s, f in pairs if s is not None and f is not None and (f <= cut) and (s <= f)]
    if not pairs:
        return None
    first = min((s for s, _ in pairs))
    axis = make_axis(dict(params, start=start_text_of(first)))
    return int(_median([_minute(axis, f) - _minute(axis, s) for s, f in pairs]))

def _pct(x):
    return '-' if x is None else '%d%%' % round(x * 100)

def cut_text(at):
    cut = cut_moment(at)
    return when_text(cut.date(), cut.hour * 60 + cut.minute, cut.year)

def backtest_markdown(results):
    out = ['| Cut | Open tasks | Finished later | Plain plan off by (median) | Bias (median) | Within 1 day | Within 3 days | Real end by 50% / 80% / 95% date | Order (rank correlation) | Order, key order | Naive guess off by |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for r in results:
        m = r.get('metrics') or {}
        if not m or not m.get('compared'):
            out.append('| %s | %s | 0 | - | - | - | - | - | - | - | - |' % (cut_text(r['at']), m.get('open', 0)))
            continue
        out.append('| %s | %d | %d | %s days | %s days | %s | %s | %s / %s / %s | %s | %s | %s days |' % (cut_text(r['at']), m['open'], m['compared'], m['plain_median_abs_days'], m['plain_median_signed_days'], _pct(m['within_1_day']), _pct(m['within_3_days']), _pct(m['real_by_p50']), _pct(m['real_by_p80']), _pct(m['real_by_p95']), m['order_correlation'], m.get('order_correlation_key', '-'), m.get('naive_median_abs_days', '-')))
    out.append('')
    out.append('| Cut | Mean error (days) | Worst error (days) | Worst task | Mean error (%) | Worst error (%) | Worst task (%) | Naive guess, mean (days) |')
    out.append('|---|---|---|---|---|---|---|---|')
    for r in results:
        m = r.get('metrics') or {}
        if not m or not m.get('compared'):
            out.append('| %s | - | - | - | - | - | - | - |' % cut_text(r['at']))
            continue
        out.append('| %s | %s | %s | %s | %s%% | %s%% | %s | %s |' % (cut_text(r['at']), m['plain_mean_abs_days'], m['plain_worst_abs_days'], m['plain_worst_key'], m['plain_mean_abs_pct'], m['plain_worst_abs_pct'], m['plain_worst_pct_key'], m.get('naive_mean_abs_days', '-')))
    out.append('')
    for r in results:
        m = r.get('metrics') or {}
        p = m.get('project')
        if not p:
            continue
        out.append('Cut %s (plan from %s, %s): plain end %s, 80%% date %s. The last of these tasks really finished %s working days after the start; the plain end was off by %s days, the 80%% date by %s days%s.' % (cut_text(r['at']), r['start'], plural(m['open'], 'open task'), r['plan_end'], r['p80_end'], p['real_last_days'], p['plain_error_days'], p['p80_error_days'], '' if p['complete'] else ' (%s not finished in the history)' % plural(m['not_finished'], 'task')))
        out.append('The order: %s against %s for plain key order%s; the plan %s there.' % (m['order_correlation'], m.get('order_correlation_key', '-'), '' if m.get('order_correlation_estimate') is None else ' and %s for the estimate alone' % m['order_correlation_estimate'], 'loses' if m.get('order_baseline_wins') else 'wins'))
    return '\n'.join(out) + '\n'
