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
from .calendar_core import finish_text, piece_minutes, start_text
from .shapes import natural_key
from .text_core import hours_text

def cpm(graph, axis):
    t0 = axis.t0
    parts = graph['parts']
    order = graph['part_order']
    preds = graph['part_preds']
    succs = graph['part_succs']
    dur, ES, EF, done = ({}, {}, {}, {})
    for j in order:
        part = parts[j]
        dur[j] = piece_minutes(part['W'], part['speed'])
        es = max(t0, part['release'])
        for i, g in preds[j]:
            if EF[i] + g > es:
                es = EF[i] + g
        ES[j] = es
        EF[j] = es + dur[j]
        done[j] = EF[j] + part['L']
    T = max(done.values()) if done else t0
    LS, LF, TF, FF = ({}, {}, {}, {})
    for i in reversed(order):
        L = parts[i]['L']
        lf = T - L
        free = T - L
        for j, g in succs[i]:
            if LS[j] - g < lf:
                lf = LS[j] - g
            if ES[j] - g < free:
                free = ES[j] - g
        LF[i] = lf
        LS[i] = lf - dur[i]
        TF[i] = LS[i] - ES[i]
        FF[i] = free - EF[i]
    out_parts = {}
    for pid in order:
        out_parts[pid] = {'es': ES[pid], 'ef': EF[pid], 'ls': LS[pid], 'lf': LF[pid], 'done': done[pid], 'duration': dur[pid], 'total_float': TF[pid], 'free_float': FF[pid], 'es_text': start_text(axis, ES[pid]), 'ef_text': finish_text(axis, EF[pid]), 'ls_text': start_text(axis, LS[pid]), 'lf_text': finish_text(axis, LF[pid]), 'done_text': finish_text(axis, done[pid]), 'total_float_text': hours_text(TF[pid]), 'free_float_text': hours_text(FF[pid])}
    near = graph['near_critical_minutes']
    info = graph['tasks']
    out_tasks = {}
    blockers = {}
    for key in graph['order']:
        facts = info[key]
        if facts['kind'] == 'outside':
            firsts = [info[s]['parts'][0] for s in facts['succs']]
            slack = min((LS[j] - facts['release'] for j in firsts), default=None)
            blockers[key] = {'release': facts['release'], 'release_text': start_text(axis, facts['release']), 'blocks': list(facts['succs']), 'slack': slack, 'slack_text': None if slack is None else hours_text(slack)}
            continue
        own = facts['parts']
        tf = min((TF[p] for p in own))
        ff = min((FF[p] for p in own))
        es = ES[own[0]]
        last = max((done[p] for p in own))
        out_tasks[key] = {'es': es, 'done': last, 'total_float': tf, 'free_float': ff, 'critical': tf == 0, 'near_critical': 0 < tf <= near, 'es_text': start_text(axis, es), 'done_text': finish_text(axis, last), 'total_float_text': hours_text(tf), 'free_float_text': hours_text(ff)}
    result = {'t0': t0, 'end': {'minute': T, 'text': finish_text(axis, T)}, 'parts': out_parts, 'tasks': out_tasks, 'blockers': blockers}
    found = critical_paths(graph, result)
    result['critical_paths'] = found['paths']
    result['critical_paths_count'] = found['count']
    return result

def critical_paths(graph, cpm_result, limit=10):
    parts = graph['parts']
    info = graph['tasks']
    cp = cpm_result['parts']
    t0 = cpm_result['t0']
    crit = {pid for pid, v in cp.items() if v['total_float'] == 0}

    def tight_out(i):
        ef = cp[i]['ef']
        return [j for j, g in graph['part_succs'][i] if j in crit and ef + g == cp[j]['es']]
    tight_succ = {i: tight_out(i) for i in crit}
    has_tight_pred = set()
    for i in crit:
        has_tight_pred.update(tight_succ[i])

    def run(entry):
        out = [entry]
        task = parts[entry]['task']
        while True:
            nxt = [j for j in tight_succ[out[-1]] if parts[j]['task'] == task]
            if not nxt:
                return out
            out.append(nxt[0])

    def node(entries):
        nxt = set()
        end = False
        for e in entries:
            for pid in run(e):
                if not tight_succ[pid]:
                    end = True
                for j in tight_succ[pid]:
                    if parts[j]['task'] != parts[pid]['task']:
                        nxt.add(parts[j]['task'])
        return (end, sorted(nxt, key=natural_key))
    inner = {}
    for key in graph['order']:
        if info[key]['kind'] == 'open':
            first = info[key]['parts'][0]
            if first in crit and first in has_tight_pred:
                inner[key] = node([first])
    starts = {}
    for key in graph['order']:
        if info[key]['kind'] != 'open':
            continue
        entries = [pid for pid in info[key]['parts'] if pid in crit and pid not in has_tight_pred]
        if entries:
            first = info[key]['parts'][0]
            prefix = []
            release = parts[first]['release']
            if first in entries and release > t0 and (cp[first]['es'] == release):
                outside = [b for b in info[key]['preds'] if info[b]['kind'] == 'outside' and info[b]['release'] == release]
                prefix = sorted(outside, key=natural_key)[:1]
            starts[key] = (prefix + [key], node(entries))
    count_of = {}
    for key in reversed(graph['topo']):
        if key in inner:
            end, nxt = inner[key]
            count_of[key] = (1 if end else 0) + sum((count_of[n] for n in nxt))
    count = 0
    for key, (_, (end, nxt)) in starts.items():
        count += (1 if end else 0) + sum((count_of[n] for n in nxt))
    paths = []
    ordered = sorted(starts.values(), key=lambda s: tuple((natural_key(k) for k in s[0])))
    for prefix, (end, nxt) in ordered:
        stack = [(prefix, end, nxt)]
        while stack and len(paths) < limit:
            seq, end_here, children = stack.pop()
            if end_here:
                paths.append(seq)
                if len(paths) >= limit:
                    break
            for n in reversed(children):
                stack.append((seq + [n], inner[n][0], inner[n][1]))
        if len(paths) >= limit:
            break
    return {'paths': paths, 'count': count}
