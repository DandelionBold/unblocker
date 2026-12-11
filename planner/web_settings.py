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
from .search_core import SEARCH_BUDGET, SEARCH_MOST
from .shapes import PARALLEL_MOST, PARAMETER_NAMES, natural_key, parse_date
from .web_core import Page, callout, card, dumps, href, num, stat, stats, table
FIELDS = {'developers': 'developers', 'reviewers': 'reviewers', 'review_hours': 'review_hours', 'in_hand': 'in_hand', 'review_order': 'review_order', 'review_wait_limit_days': 'review_wait_limit_days', 'status': 'status_%d', 'status_name': 'status_name_%d', 'person': 'person_%s', 'writes': 'writes_%s', 'write_pace': 'write_pace_%s', 'reviews': 'reviews_%s', 'review_pace': 'review_pace_%s', 'first': 'first_%s', 'write_sessions': 'write_par_%s', 'review_sessions': 'review_par_%s', 'free_sessions': 'free_par_%s', 'drop': 'drop', 'back': 'back', 'start_when': 'start_when', 'target_per_week': 'target_per_week', 'hand_out': 'hand_out', 'review_target_per_week': 'review_target_per_week', 'writers_review': 'writers_review', 'writers_review_pace': 'writers_review_pace', 'review_own': 'review_own', 'order_search': 'order_search', 'holidays_add': 'holidays_add', 'holiday_drop': 'holiday_drop', 'away': 'away_%s'}
DATE_HOW = 'a day as 2026-12-24, or days in a row as 2026-12-24 to 2026-12-31; several separated by commas'
SPAN_DAYS_MOST = 366
WRITERS_REVIEWS = [('off', 'Only the reviewers review', 'The people who write never review; reviews wait for the reviewers.'), ('on', 'Writers review too, when they have nothing to write', 'A writer with nothing they can start reviews until something opens, then goes back to writing. Nobody reviews a task they wrote.'), ('together', 'Writers review together, while they write', "Each writer reviews the others' work in turn with their own writing, a review taking one of their sessions; a person named to review takes a waiting review first. With nobody named to review, the writers are the reviewers (two writers at least). Nobody reviews a task they wrote.")]
START_WHENS = [('merged', 'When the code before it is merged', 'A task waits until every task it needs has passed review and is merged.'), ('written', 'When the code before it is written', 'A task starts as soon as every task it needs is written and handed to review; its own review still waits for those merges.')]
HAND_OUTS = [('free', 'Whoever is free first', 'The first person with free hands takes the next task.'), ('earliest', 'Whoever would finish it earliest', 'Each task goes to the person who would have it written soonest, counting their pace and what they already hold.'), ('areas', 'The people who own its area', 'Each area is owned by the people named on most of its tasks; a task goes to an owner of its area. Owning is a preference: someone with no task they can start in their own areas takes work from another, so nobody sits idle.'), ('longest', 'Whoever has waited longest', 'The free writer who has gone longest without work of either kind, writing or reviewing, takes it; on a tie, whoever has written fewer tasks. Nobody is passed over for ever.')]
REVIEW_OWNS = [('when_needed', 'When needed', 'A person who writes and reviews reviews a task they wrote only when nobody else who reviews all along may take it.'), ('never', 'Never', "Another person always reviews it: the review waits for them, and the task's why says so.")]
ORDER_SEARCHES = [('rules', "The rules' order", 'Tasks go in the order the order rules give: started work first, then the work that frees the most.'), ('search', 'Search for an earlier finish', 'Orders are tried with the same planner and the plan is laid out in the one that ends earliest, beside the day no order can end before. The same input gives the same order on every machine.')]
FIRSTS = [('review', 'Reviews first'), ('write', 'Writes first')]
REVIEW_ORDERS = [('frees_most', 'The review that frees the most work', 'A free reviewer takes the waiting review whose merge lets the most waiting tasks start; an old review still gets its turn (the next rule).'), ('first_come', 'First come, first served', 'A free reviewer takes the review that has waited longest.')]
READINGS = [('closed', 'done'), ('mine', 'started'), ('with_reviewer', 'in review'), ('returned', 'sent back'), ('waiting', 'not started'), ('cancelled', 'cancelled')]
READING_WORD = dict(READINGS)
SESSIONS_SENSE = 'sessions at once, compared with the week the pace was measured; 1 = as measured'
CSS = '\n.st-lead{margin-bottom:0;font-size:var(--type-mid);color:var(--ink);max-width:var(--measure-lead)}\n.st-form > * + *{margin-top:var(--sp-lg)}\n.st-i label,.st-i .st-l{display:block;font:var(--w-mid) var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink)}\n.st-i input,.st-sel{font:var(--type-mid)/var(--lh-head) var(--mono);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-s) var(--sp-md);\n  margin-top:var(--sp-xs);width:100%;max-width:10rem}\n.st-sel{font-family:var(--sans);max-width:22rem;width:auto;margin-top:0}\n.st-v{margin:0;font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink);overflow-wrap:anywhere}\n.st-h{margin:var(--sp-xs) 0 0;font-size:var(--type-floor);color:var(--ink2);max-width:var(--measure-lead)}\n.st-save{display:flex;align-items:center;gap:var(--sp-md);flex-wrap:wrap}\n.st-save p{margin:0;font-size:var(--type-floor);color:var(--ink2);max-width:var(--measure-lead)}\n.st-dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:var(--sp-s) var(--sp-xl);margin:0}\n.st-dl dt{color:var(--ink2);font-size:var(--type-floor)}\n.st-dl dd{margin:0;overflow-wrap:anywhere}\n.st-notes{margin:0;padding-left:var(--sp-xl)}\n.st-notes li + li{margin-top:var(--sp-s)}\n.st-links{display:flex;gap:var(--sp-sm);flex-wrap:wrap}\n.st-team{display:flex;flex-direction:column;gap:var(--sp-sm)}\n.st-p{display:flex;flex-direction:column;gap:var(--sp-s);padding:var(--sp-sm) var(--sp-md);\n  border:var(--bw-hair) solid var(--rule);border-radius:var(--r-ctl);background:var(--card);min-width:0}\n.st-p.st-new{border-style:dashed;background:var(--sunk)}\n.st-who{display:flex;align-items:center;gap:var(--sp-sm) var(--sp-lg);flex-wrap:wrap}\n.st-who .st-pn{flex:1 1 10rem}\n.st-pn{font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink);overflow-wrap:anywhere}\n.st-p input[type=text]{font:var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-xs) var(--sp-sm);flex:2 1 12rem;min-width:0}\n.st-r{display:flex;align-items:center;gap:var(--sp-s) var(--sp-lg);flex-wrap:wrap;font-size:var(--type-floor);color:var(--ink2)}\n.st-role{display:flex;align-items:center;gap:var(--sp-s) var(--sp-md);flex-wrap:wrap;font-size:var(--type-floor);color:var(--ink2);min-width:0}\n.st-role label{display:inline-flex;align-items:center;gap:var(--sp-xs);color:var(--ink);font-weight:var(--w-mid)}\n.st-role input[type=number],.st-n{font:var(--type-mid)/var(--lh-head) var(--mono);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-xs) var(--sp-sm);width:6.5rem}\n.st-role input.st-n,.st-n{width:4.5rem}\n.st-role .st-kind{flex:1 1 100%;color:var(--ink)}\n.st-fact{font-weight:var(--w-reg,400);color:var(--ink)}\n.st-with{display:inline-flex;align-items:center;gap:var(--sp-xs);flex-wrap:wrap}\n.st-with label{font-weight:var(--w-reg,400);color:var(--ink2)}\n.st-with input[type=number]::placeholder{color:var(--ink2);opacity:1}\n.st-sx{color:var(--ink2)}\n.st-forced{flex:1 1 100%;display:flex;align-items:center;gap:var(--sp-s) var(--sp-md);flex-wrap:wrap;color:var(--ink);\n  font-weight:var(--w-mid)}\n.st-back{padding:var(--sp-xs) var(--sp-sm);font-size:var(--type-floor)}\n.st-tg{display:flex;align-items:center;gap:var(--sp-s);flex-wrap:wrap;margin:0;\n  font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink)}\n.st-tg input{font:var(--type-mid)/var(--lh-head) var(--mono);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);padding:var(--sp-s) var(--sp-md);width:6.5rem}\n.st-joker{margin:0;font-size:var(--type-floor);color:var(--ink2)}\n.st-tip{margin:var(--sp-md) 0 0;padding:var(--sp-sm) var(--sp-md);border-left:var(--bw-strong) solid var(--rule2);\n  font-size:var(--type-floor);color:var(--ink);max-width:var(--measure-lead)}\n.st-busy{font-weight:var(--w-mid);color:var(--ink)}\n.st-away{display:flex;align-items:center;gap:var(--sp-s) var(--sp-sm);flex-wrap:wrap;margin:0;\n  font-size:var(--type-floor);color:var(--ink2)}\n.st-away label{font-weight:var(--w-mid);color:var(--ink)}\n.st-away input[type=text],.st-tg input[type=text]{font:var(--type-mid)/var(--lh-head) var(--mono);color:var(--ink);\n  background:var(--card);border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-ctl);\n  padding:var(--sp-xs) var(--sp-sm);width:min(100%,26rem)}\n.st-days{list-style:none;margin:0 0 var(--sp-md);padding:0;display:flex;flex-direction:column;gap:var(--sp-s)}\n.st-days li{display:flex;align-items:center;gap:var(--sp-md);flex-wrap:wrap}\n.st-rules{display:flex;flex-direction:column}\n.st-rule{padding:var(--sp-sm) 0;border-top:var(--bw-hair) solid var(--rule)}\n.st-rule:first-child{border-top:0;padding-top:0}\n.st-rl{display:flex;align-items:center;gap:var(--sp-s) var(--sp-md);flex-wrap:wrap;font-size:var(--type-floor);color:var(--ink2)}\n.st-rl > label,.st-rl > .st-rn{flex:0 0 16rem;max-width:100%;font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink)}\n.st-rl .st-i{margin:0}\n.st-now{margin:var(--sp-xs) 0 0;font-size:var(--type-floor);color:var(--ink)}\n.st-r .st-now{flex:1 1 100%;margin:0;color:var(--ink2)}\n.st-more{margin-top:var(--sp-xs);font-size:var(--type-floor);color:var(--ink2)}\n.st-more summary{cursor:pointer;color:var(--ink2);width:max-content;max-width:100%}\n.st-more ul{margin:var(--sp-xs) 0 0;padding-left:var(--sp-xl);max-width:var(--measure-lead);color:var(--ink)}\n.st-more li + li{margin-top:var(--sp-xs)}\n.st-rule details.st-more{margin:var(--sp-xs) 0 0;padding:0;border:0;border-radius:0;background:none;box-shadow:none}\n.st-rule details.st-more > summary{padding:0;font:var(--w-body) var(--type-floor)/var(--lh-head) var(--sans)}\n.st-n.st-wide{width:13rem;max-width:100%}\n.st-more.st-big summary{font:var(--w-mid) var(--type-mid)/var(--lh-head) var(--sans);color:var(--ink)}\n.st-more.st-big > :not(summary){margin-top:var(--sp-md)}\n'
JS = "\n(function(){var f=document.querySelector('form.st-form');if(!f)return;\nf.addEventListener('submit',function(){var b=f.querySelectorAll('button');\nsetTimeout(function(){for(var i=0;i<b.length;i++){b[i].disabled=true;}},0);\nvar s=document.getElementById('st-state');if(s){s.textContent='Planning again\\u2026 this page comes back by itself when the new plan is ready.';s.className='st-busy';}});})();\n"
LIVE_HTML = '<aside class="pn st-live" id="st-live" aria-label="How it goes with the values on this page" hidden><script type="application/json" id="st-live-data">%s</script></aside>'
LIVE_CSS = '\n.st-two{display:grid;grid-template-columns:minmax(0,1fr);gap:var(--sp-lg)}\n.st-live{display:flex;flex-direction:column;gap:var(--sp-md);padding:0 var(--sp-lg) var(--sp-md);min-width:0}\n.st-live[hidden],.st-pill[hidden],.st-lv-acts[hidden]{display:none}\n.st-lv-top{position:sticky;top:0;z-index:5;background:var(--card);padding:var(--sp-md) 0 var(--sp-sm);\n  border-bottom:var(--bw-hair) solid var(--rule)}\n.st-lv-h{display:flex;align-items:center;justify-content:space-between;gap:var(--sp-sm);flex-wrap:wrap}\n.st-lv-nums{display:grid;grid-template-columns:repeat(auto-fit,minmax(8.5rem,1fr));gap:var(--sp-sm) var(--sp-lg);margin-top:var(--sp-sm)}\n.st-lv-n{display:flex;flex-direction:column;gap:var(--sp-hair);min-width:0}\n.st-lv-l,.st-lv-x{font-size:var(--type-floor);color:var(--ink2)}\n.st-lv-v{font:var(--w-bold) var(--type-panel)/var(--lh-title) var(--sans);color:var(--ink)}\n.st-lv-acts{display:flex;gap:var(--sp-sm);flex-wrap:wrap;margin-top:var(--sp-sm)}\n.st-lv-t{margin:0 0 var(--sp-s);font:var(--w-bold) var(--type-floor)/var(--lh-head) var(--sans);color:var(--ink)}\n.st-pill{display:inline-block;width:max-content;padding:1px var(--sp-sm);border-radius:var(--r-pill);\n  font:var(--w-mid) var(--type-floor)/1.5 var(--sans);white-space:nowrap}\n.st-s-bad{color:var(--bad);background:var(--bad-bg)}\n.st-s-warn{color:var(--warn);background:var(--warn-bg)}\n.st-s-good{color:var(--good);background:var(--good-bg)}\n.st-s-acc{color:var(--accent);background:var(--accent-bg)}\n.st-g-r{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:var(--sp-hair) var(--sp-sm);align-items:baseline}\n.st-g-r + .st-g-r{margin-top:var(--sp-s)}\n.st-g-n{grid-row:1;grid-column:1;font-size:var(--type-floor);color:var(--ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n.st-g-v{grid-row:1;grid-column:2;font-size:var(--type-floor);color:var(--ink);text-align:right}\n.st-g{grid-row:2;grid-column:1/-1;display:block;width:100%;height:16px}\n.st-g-bg{fill:var(--sunk)}\n.st-g-w{fill:var(--line-mark)}\n.st-g-m{fill:var(--good)}\n.st-g-soft{opacity:.45}\n.st-g-t{stroke:var(--ink);stroke-width:2;vector-effect:non-scaling-stroke}\n.st-g-t2{stroke-dasharray:3 2}\n.st-g-k{margin:var(--sp-s) 0 0;font-size:var(--type-floor);color:var(--ink2)}\n.st-ch-svg{display:block}\n.st-ch-g{stroke:var(--chart-grid);stroke-width:1}\n.st-ch-a{stroke:var(--chart-axis);stroke-width:1}\n.st-ch-x{font:var(--type-chart-label) var(--sans);fill:var(--ink2)}\n.st-ch-w{fill:none;stroke:var(--ink);stroke-width:1.75;stroke-linejoin:round}\n.st-ch-m{fill:none;stroke:var(--good);stroke-width:4;stroke-linejoin:round}\n.st-ch-p{stroke-width:2;stroke-dasharray:5 4}\n.st-ch-t{stroke:var(--accent);stroke-width:1.5;stroke-dasharray:1.5 3}\n.st-ch-d{fill:var(--card);stroke:var(--good);stroke-width:2}\n.st-ch-k{display:flex;flex-wrap:wrap;gap:var(--sp-xs) var(--sp-md)}\n.st-ch-k span{display:inline-flex;align-items:center;gap:var(--sp-xs)}\n.st-tip2{border-left:var(--bw-item) solid var(--rule2);padding:var(--sp-xs) 0 var(--sp-xs) var(--sp-md);font-size:var(--type-floor);color:var(--ink)}\n.st-tip2 + .st-tip2{margin-top:var(--sp-sm)}\n.st-tip2 p{margin:0}\n.st-t-warn{border-left-color:var(--warn)}\n.st-t-good{border-left-color:var(--good)}\n.st-t-bad{border-left-color:var(--bad)}\n.st-t-acc{border-left-color:var(--accent)}\n.st-tip-a{list-style:none;margin:var(--sp-s) 0 0;padding:0;display:flex;flex-direction:column;gap:var(--sp-s)}\n.st-tip-a li{display:flex;flex-direction:column;align-items:flex-start;gap:var(--sp-hair)}\n.st-tip-a span{color:var(--ink2)}\n.st-tip-a .btn{white-space:normal;text-align:left}\n.st-goal{display:flex;align-items:center;gap:var(--sp-s) var(--sp-sm);flex-wrap:wrap;font-size:var(--type-floor);color:var(--ink2)}\n.st-goal input[type=date]{width:auto}\n.st-goal input[type=number]{width:5rem}\n.st-goal-v{margin:var(--sp-sm) 0;font-size:var(--type-floor);color:var(--ink)}\n.st-g-strong{color:var(--ink);font-weight:var(--w-mid)}\n.st-ways{margin:var(--sp-s) 0 var(--sp-s);padding-left:var(--sp-xl);display:flex;flex-direction:column;gap:var(--sp-sm);font-size:var(--type-floor);color:var(--ink)}\n.st-ways li > *{display:block}\n.st-ways li span{color:var(--ink2)}\n.st-ways li .btn{display:inline-block;margin-top:var(--sp-xs)}\n.st-chg{outline:var(--bw-strong) solid var(--warn);outline-offset:1px}\n@media (min-width:1240px){\n  .st-two{grid-template-columns:minmax(0,1fr) 23rem;align-items:start}\n  .st-two .st-live{order:2;position:sticky;top:var(--sp-md);max-height:calc(100vh - 2 * var(--sp-md));overflow-y:auto}\n}\n'
LIVE_JS = '\n(function(){\n\'use strict\';\nfunction start(){\nvar form=document.getElementById(\'st-form\');\nif(!form)return;\n/* a rule\'s one line follows the answer chosen */\nvar sels=form.querySelectorAll(\'select[data-says]\'),q;\nfor(q=0;q<sels.length;q++){(function(s){s.addEventListener(\'change\',function(){\n  var o=s.options[s.selectedIndex],p=document.getElementById(s.getAttribute(\'data-says\'));\n  if(o&&p&&o.getAttribute(\'data-said\'))p.textContent=o.getAttribute(\'data-said\');});})(sels[q]);}\n/* a kind of work that is not ticked sends no pace and no sessions, so an old number is never saved */\nfunction sync(){var rows=form.querySelectorAll(\'.st-r[data-kind]\'),j,k;\n  for(j=0;j<rows.length;j++){var c=rows[j].querySelector(\'input[type=checkbox]\');if(!c)continue;\n    var ins=rows[j].querySelectorAll(\'input[type=number]\');for(k=0;k<ins.length;k++)ins[k].disabled=!c.checked;}}\nsync();\nvar box=document.getElementById(\'st-live\'),raw=document.getElementById(\'st-live-data\');\nif(!box||!raw){form.addEventListener(\'change\',sync);return;}\nvar D;try{D=JSON.parse(raw.textContent);}catch(e){form.addEventListener(\'change\',sync);return;}\nvar NS=\'http://www.w3.org/2000/svg\',LOW=0.9,HIGH=1.1,WD=D.wd||5,K=1,MOST=D.most||20;\nvar MON=[\'Jan\',\'Feb\',\'Mar\',\'Apr\',\'May\',\'Jun\',\'Jul\',\'Aug\',\'Sep\',\'Oct\',\'Nov\',\'Dec\'],DAY=[\'Sun\',\'Mon\',\'Tue\',\'Wed\',\'Thu\',\'Fri\',\'Sat\'];\nfunction fmt(v){if(v===null||v===undefined||!isFinite(v))return \'—\';return (Math.round(v*10)/10).toLocaleString(\'en-US\',{maximumFractionDigits:1});}\nfunction h(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined&&text!==null)e.textContent=text;return e;}\nfunction sv(tag,at,parent){var e=document.createElementNS(NS,tag),k;for(k in at){if(Object.prototype.hasOwnProperty.call(at,k))e.setAttribute(k,at[k]);}if(parent)parent.appendChild(e);return e;}\nfunction field(name){return form.elements[name]||null;}\nfunction mean(a){var s=0,i;for(i=0;i<a.length;i++)s+=a[i];return a.length?s/a.length:null;}\nfunction plural(n,word){return fmt(n)+\' \'+word+(n===1?\'\':\'s\');}\nfunction blank(v){return !String(v===undefined||v===null?\'\':v).replace(/\\s/g,\'\');}\n\n/* the calendar: the plan\'s own days first, then the working days after them */\nvar cal=D.days.slice(),off={},wk={},i;\nfor(i=0;i<D.holidays.length;i++)off[D.holidays[i]]=1;\nfor(i=0;i<D.weekdays.length;i++)wk[D.weekdays[i]]=1;\nfunction iso(d){return d.toISOString().slice(0,10);}\nfunction dateOf(n){\n  n=Math.max(0,Math.min(n,6000));\n  var d=new Date(cal[cal.length-1]+\'T00:00:00Z\'),guard=0;\n  while(cal.length<=n&&guard<60000){guard++;d.setUTCDate(d.getUTCDate()+1);\n    if((!D.weekdays.length||wk[d.getUTCDay()])&&!off[iso(d)])cal.push(iso(d));}\n  return new Date(cal[Math.min(n,cal.length-1)]+\'T00:00:00Z\');\n}\nfunction dayWords(d,year){return DAY[d.getUTCDay()]+\' \'+d.getUTCDate()+\' \'+MON[d.getUTCMonth()]+(year===false?\'\':\' \'+d.getUTCFullYear());}\n\n/* the form as it stands; ov holds values to try without touching the form */\nfunction read(ov){\n  ov=ov||{};\n  function has(n){return Object.prototype.hasOwnProperty.call(ov,n);}\n  function num(n){var v;if(has(n)){v=ov[n];}else{var e=field(n);if(!e||e.disabled)return null;v=e.value;}v=parseFloat(v);return isFinite(v)&&v>0?v:null;}\n  function on(n){if(has(n))return !!ov[n];var e=field(n);return !!(e&&e.checked);}\n  function txt(n,d){if(has(n))return ov[n];var e=field(n);return e&&e.value?e.value:d;}\n  function cnt(n,d){var v=num(n);if(v===null&&!has(n)&&!field(n))v=d;return v?Math.max(1,Math.min(MOST,Math.round(v))):1;}\n  function person(n,id,a){return {n:n,id:id,writes:on(\'writes_\'+n),reviews:on(\'reviews_\'+n),wTyped:num(\'write_pace_\'+n),\n    rTyped:num(\'review_pace_\'+n),wAuto:a.w,rAuto:a.r,wMeasured:!!a.wm,rMeasured:!!a.rm,wPar:cnt(\'write_par_\'+n,a.wp),\n    rPar:cnt(\'review_par_\'+n,a.rp),fPar:cnt(\'free_par_\'+n,a.fp),first:txt(\'first_\'+n,\'review\')};}\n  var P=[],j;\n  for(j=0;j<D.people.length;j++)P.push(person(D.people[j].n,D.people[j].id,D.people[j]));\n  var nn=String(txt(\'person_new\',\'\')).replace(/^\\s+|\\s+$/g,\'\');\n  if(nn)P.push(person(\'new\',nn,{w:null,r:null,wp:1,rp:1,fp:1}));\n  return {P:P,rule:txt(\'writers_review\',D.rule||\'off\'),free:num(\'writers_review_pace\'),target:num(\'target_per_week\'),\n    rtarget:num(\'review_target_per_week\'),gate:txt(\'start_when\',D.start_when)===\'merged\'&&D.start_when===\'merged\'&&D.pile_most>0};\n}\n\n/* day by day: what is written, what waits for review, what is merged */\nfunction sim(W,R,F,rule,gate,unlimited){\n  var left=D.to_write,q=D.pre,m=0,w=0,d=0,total=D.to_merge,T=Infinity,Wd=[],Md=[],idleSum=0,freeSum=0;\n  var cap=gate?D.pile_most:Infinity;\n  if(total<=0)return {T:0,Wd:[],Md:[],idle:0,free:0};\n  while(d<6000){\n    var can=Math.max(0,Math.min(W,left,cap-q));\n    var idle=W>0?1-can/W:1;\n    if(rule===\'together\'&&F>0&&W>0&&!unlimited){\n      /* writers take turns: one review for each task while reviews wait, so a review costs writing time */\n      var turn=Math.max(0,Math.min(W*F/(W+F),left,cap-q));\n      var wanted=Math.max(0,q+turn-R);\n      var given=Math.min(F*(1-turn/W),wanted);\n      can=Math.max(0,Math.min(W*(1-given/F),left,cap-q));\n      idle=Math.min(1,given/F+Math.max(0,1-given/F-can/W));\n    }\n    var rc=unlimited?Infinity:R+(rule===\'off\'?0:F*idle);\n    freeSum+=idle;\n    var avail=q+can,mg=Math.min(avail,rc);\n    if(can<=1e-9&&mg<=1e-9)break;\n    idleSum+=idle;\n    if(m+mg>=total-1e-6){T=d+(mg>0?Math.min(1,(total-m)/mg):1);Wd.push(D.pre+w+can);Md.push(total);d++;break;}\n    left-=can;w+=can;q=avail-mg;m+=mg;d++;\n    Wd.push(D.pre+w);Md.push(m);\n  }\n  return {T:T,Wd:Wd,Md:Md,idle:d?idleSum/d:0,free:d?freeSum/d:0};\n}\n\nfunction fill(list,last){\n  var known=[],j;\n  for(j=0;j<list.length;j++){if(list[j].pace)known.push(list[j].pace);}\n  var m=mean(known);if(m===null)m=last||0;\n  for(j=0;j<list.length;j++){if(!list[j].pace){list[j].pace=m;list[j].guess=true;}list[j].cap=list[j].pace*list[j].par;}\n  return m;\n}\nfunction total(list){var s=0,j;for(j=0;j<list.length;j++)s+=list[j].cap;return s;}\nfunction level(have,need){if(!(need>0))return null;return have<LOW*need?\'short\':have>HIGH*need?\'spare\':\'balanced\';}\n\nfunction calc(S){\n  var W=[],R=[],Fr=[],j,p;\n  for(j=0;j<S.P.length;j++){p=S.P[j];\n    /* a person in both lists counts on both sides, at their full pace, as the target lines count them */\n    if(p.writes)W.push({p:p,pace:p.wTyped||p.wAuto,par:p.wPar});\n    if(p.reviews)R.push({p:p,pace:p.rTyped||p.rAuto,par:p.rPar});\n    if(p.writes&&!p.reviews)Fr.push({p:p,pace:S.free||D.common_free,par:p.fPar});\n  }\n  fill(W,W.length?D.rate_w/W.length:0);\n  var rmean=fill(R,R.length?D.rate_m/R.length:0);\n  for(j=0;j<Fr.length;j++){if(!Fr[j].pace){Fr[j].pace=rmean;Fr[j].mean=true;}Fr[j].cap=Fr[j].pace*Fr[j].par;}\n  var o={S:S,W:W,R:R,Fr:S.rule===\'off\'?[]:Fr,rmean:rmean,rule:S.rule};\n  o.Wc=total(W);o.Rn=total(R);o.F=total(o.Fr);\n  o.unlimited=R.length===0&&o.F<=0;\n  o.sim=sim(o.Wc/K,o.Rn/K,o.F/K,S.rule,S.gate,o.unlimited);\n  o.Fpart=S.rule===\'off\'?0:o.F*(S.rule===\'together\'?o.sim.free:o.sim.idle);\n  o.Rc=o.Rn+o.Fpart;\n  o.balance=o.unlimited?\'open\':o.Wc<=0?\'nowriter\':o.Rc<LOW*o.Wc?\'review\':o.Wc<LOW*o.Rc?\'writing\':\'balanced\';\n  o.days=isFinite(o.sim.T)?Math.max(1,Math.ceil(o.sim.T-1e-6)):null;\n  o.end=o.days?dateOf(o.days-1):null;\n  o.needW=S.target?S.target/WD:null;\n  o.needR=S.rtarget?S.rtarget/WD:null;\n  o.teamW=S.target?S.target*W.length/WD:null;\n  o.teamR=S.rtarget?S.rtarget*R.length/WD:null;\n  return o;\n}\n\nvar WORD={review:\'Review is the limit\',writing:\'Writing is the limit\',balanced:\'Balanced\',open:\'Nobody reviews\',nowriter:\'Nobody writes\'};\nvar TONE={review:\'warn\',writing:\'warn\',balanced:\'good\',open:\'acc\',nowriter:\'bad\',short:\'bad\',spare:\'acc\'};\nfunction pill(word,tone){return h(\'span\',\'st-pill st-s-\'+(tone||TONE[word]||\'good\'),word);}\nfunction against(days){\n  if(!D.plan_days||!days)return \'\';\n  var dd=days-D.plan_days,n=Math.abs(dd);\n  if(!dd)return \'the same day as the plan\';\n  return (n<2*WD?plural(n,\'working day\'):\'about \'+plural(Math.round(n/WD),\'week\'))+(dd<0?\' earlier\':\' later\')+\' than the plan\';\n}\n\n/* ---- what is drawn ---- */\nvar first=serial(),parts={};\nfunction serial(){\n  var out=[],j,e;\n  for(j=0;j<form.elements.length;j++){e=form.elements[j];\n    if(!e.name||e.type===\'submit\'||e.type===\'button\'||e.type===\'hidden\')continue;\n    out.push(e.name+\'=\'+(e.type===\'checkbox\'?(e.checked?1:0):e.value)+(e.disabled?\'!\':\'\'));}\n  return out.join(\'&\');\n}\nfunction build(){\n  box.hidden=false;\n  var top=h(\'div\',\'st-lv-top\');\n  var head=h(\'div\',\'st-lv-h\');\n  head.appendChild(h(\'h2\',\'pn-t\',\'With these values\'));\n  parts.dirty=h(\'span\',\'st-pill st-s-warn\',\'Changed, not saved\');parts.dirty.hidden=true;head.appendChild(parts.dirty);\n  top.appendChild(head);\n  parts.nums=h(\'div\',\'st-lv-nums\');top.appendChild(parts.nums);\n  parts.acts=h(\'div\',\'st-lv-acts\');\n  var again=h(\'button\',\'btn btn-primary\',\'Calculate again\');again.type=\'submit\';again.setAttribute(\'form\',\'st-form\');\n  var back=h(\'button\',\'btn\',\'Put back\');back.type=\'button\';\n  back.addEventListener(\'click\',function(){form.reset();sync();update();});\n  parts.acts.appendChild(again);parts.acts.appendChild(back);parts.acts.hidden=true;top.appendChild(parts.acts);\n  box.appendChild(top);\n  function sect(title,key){var s=h(\'section\',\'st-lv-s\');s.appendChild(h(\'h3\',\'st-lv-t\',title));parts[key]=h(\'div\',\'st-lv-b\');s.appendChild(parts[key]);box.appendChild(s);}\n  sect(\'Finish by\',\'goal\');buildGoal(parts.goal);\n  sect(\'Writing against review, a day\',\'cap\');\n  sect(\'Written against merged, week by week\',\'chart\');\n  sect(\'Suggestions\',\'tips\');\n  sect(\'Each person against the target\',\'people\');\n  var d=h(\'details\',\'st-more\');d.appendChild(h(\'summary\',\'\',\'How these numbers are made\'));\n  parts.how=h(\'ul\',\'\');d.appendChild(parts.how);box.appendChild(d);\n}\nfunction tile(label,big,small,extra){\n  var t=h(\'div\',\'st-lv-n\');t.appendChild(h(\'span\',\'st-lv-l\',label));\n  var b=h(\'b\',\'st-lv-v\',big);t.appendChild(b);if(extra)t.appendChild(extra);\n  if(small)t.appendChild(h(\'span\',\'st-lv-x\',small));return t;\n}\nfunction drawNums(c){\n  var n=parts.nums;n.textContent=\'\';\n  n.appendChild(tile(\'Writing\',fmt(c.Wc)+\' tasks a day\',fmt(c.Wc*WD)+\' a week, \'+plural(c.W.length,\'writer\')));\n  var small=c.unlimited?\'nobody reviews: a review takes only its own time\':fmt(c.Rc*WD)+\' a week, \'+plural(c.R.length,\'reviewer\');\n  if(c.Fpart>0)small+=\' (\'+fmt(c.Rn)+\') and \'+fmt(c.Fpart)+\' from the writers\'+(c.rule===\'on\'?\' when they have nothing to write\':\' while they write\');\n  n.appendChild(tile(\'Review\',c.unlimited?\'not limited\':fmt(c.Rc)+\' reviews a day\',small));\n  var gap=c.Wc-c.Rc,say=c.balance===\'open\'?\'review does not hold the plan back\':c.balance===\'nowriter\'?\'tick Writes for somebody\':\n    Math.abs(gap)<0.05?\'written and reviewed at the same rate\':fmt(Math.abs(gap))+\' a day more \'+(gap>0?\'written than reviewed\':\'reviewed than written\');\n  var t=h(\'div\',\'st-lv-n\');t.appendChild(h(\'span\',\'st-lv-l\',\'Balance\'));t.appendChild(pill(WORD[c.balance],TONE[c.balance]));t.appendChild(h(\'span\',\'st-lv-x\',say));n.appendChild(t);\n  n.appendChild(tile(\'All merged, a quick estimate\',c.end?dayWords(c.end):\'no end: nothing can be merged\',\n    (D.plan_end?\'The plan: \'+D.plan_end+\'. \':\'\')+(c.end&&D.plan_days?\'The estimate is \'+against(c.days)+\'. \':\'\')+\'Ignores what waits for what.\'));\n}\n\nfunction bar(max,value,second,tone,ticks){\n  var s=sv(\'svg\',{viewBox:\'0 0 200 16\',preserveAspectRatio:\'none\',\'class\':\'st-g\',\'aria-hidden\':\'true\'}),j;\n  sv(\'rect\',{x:0,y:3,width:200,height:10,\'class\':\'st-g-bg\'},s);\n  var w=max>0?Math.min(200,200*value/max):0;\n  sv(\'rect\',{x:0,y:3,width:w.toFixed(1),height:10,\'class\':\'st-g-\'+tone},s);\n  if(second>0)sv(\'rect\',{x:w.toFixed(1),y:3,width:Math.max(0,Math.min(200-w,200*second/max)).toFixed(1),height:10,\'class\':\'st-g-\'+tone+\' st-g-soft\'},s);\n  for(j=0;j<(ticks||[]).length;j++){if(ticks[j].v>0){var x=Math.min(199,200*ticks[j].v/max).toFixed(1);sv(\'line\',{x1:x,x2:x,y1:0,y2:16,\'class\':\'st-g-t\'+(ticks[j].alt?\' st-g-t2\':\'\')},s);}}\n  return s;\n}\nfunction row(name,svg,text,word,tone){\n  var r=h(\'div\',\'st-g-r\');r.appendChild(h(\'span\',\'st-g-n\',name));r.appendChild(svg);\n  var v=h(\'span\',\'st-g-v\',text);if(word){v.appendChild(document.createTextNode(\' \'));v.appendChild(pill(word,tone));}r.appendChild(v);return r;\n}\nfunction drawCap(c){\n  var b=parts.cap;b.textContent=\'\';\n  var need=c.teamW,max=Math.max(c.Wc,c.unlimited?0:c.Rc,need||0,c.teamR||0,1)*1.08;\n  b.appendChild(row(\'Writing\',bar(max,c.Wc,0,\'w\',need?[{v:need}]:[]),fmt(c.Wc)+\' tasks a day\',need?level(c.Wc,need):null,need?TONE[level(c.Wc,need)]:null));\n  if(c.unlimited){b.appendChild(row(\'Review\',bar(max,0,0,\'m\',[]),\'not limited by people\'));}\n  else{\n    var ticks=[];if(c.teamR)ticks.push({v:c.teamR});if(need)ticks.push({v:need,alt:true});\n    b.appendChild(row(\'Review\',bar(max,c.Rc-c.Fpart,c.Fpart,\'m\',ticks),fmt(c.Rc)+\' reviews a day\',c.teamR?level(c.Rn,c.teamR):null,c.teamR?TONE[level(c.Rn,c.teamR)]:null));\n  }\n  var key=[];\n  if(need)key.push("writers\' target: "+fmt(need)+\' a day (\'+fmt(c.S.target)+\' a week each, \'+plural(c.W.length,\'writer\')+\'), which also needs \'+fmt(need)+\' reviews a day\');\n  if(c.teamR)key.push("reviewers\' target: "+fmt(c.teamR)+\' a day (\'+fmt(c.S.rtarget)+\' a week each, \'+plural(c.R.length,\'reviewer\')+\')\');\n  if(c.Fpart>0)key.push(\'the lighter part is the writers reviewing\');\n  b.appendChild(h(\'p\',\'st-g-k\',key.length?\'The marks are the targets. \'+key.join(\'; \')+\'.\':\'No target is set, so no mark is drawn.\'));\n}\nfunction drawPeople(c){\n  var b=parts.people;b.textContent=\'\';\n  var max=1,j,all=[];\n  for(j=0;j<c.W.length;j++)all.push({x:c.W[j],need:c.needW,tone:\'w\',unit:\'tasks\',kind:\'writes\'});\n  for(j=0;j<c.R.length;j++)all.push({x:c.R[j],need:c.needR,tone:\'m\',unit:\'reviews\',kind:\'reviews\'});\n  for(j=0;j<c.Fr.length;j++)all.push({x:c.Fr[j],need:null,tone:\'m\',unit:\'reviews\',kind:c.rule===\'on\'?\'reviews when free\':\'reviews while writing\',soft:true});\n  for(j=0;j<all.length;j++)max=Math.max(max,all[j].x.cap,all[j].need||0);\n  max*=1.08;\n  for(j=0;j<all.length;j++){var a=all[j],lv=level(a.x.cap,a.need);\n    var text=fmt(a.x.cap)+\' \'+a.unit+\' a day\'+(a.need?\', needs \'+fmt(a.need):\'\');\n    b.appendChild(row(a.x.p.id+\' · \'+a.kind,bar(max,a.soft?0:a.x.cap,a.soft?a.x.cap:0,a.tone,a.need?[{v:a.need}]:[]),text,lv,lv?TONE[lv]:null));}\n  if(!all.length)b.appendChild(h(\'p\',\'st-g-k\',\'Nobody is ticked to write or to review.\'));\n  else b.appendChild(h(\'p\',\'st-g-k\',(c.needW||c.needR)?\'The mark on each bar is what the target asks of one person a day.\':\'No target is set, so the bars show only what each person does a day.\'));\n}\nfunction drawChart(c){\n  var b=parts.chart;b.textContent=\'\';\n  var VW=340,VH=190,L=38,Rm=8,Tp=10,Bm=24,pw=VW-L-Rm,ph=VH-Tp-Bm,top=Math.max(1,D.to_merge),j;\n  var lastReal=D.weeks.length?D.weeks[D.weeks.length-1][0]:0,lastProj=c.days?c.days-1:lastReal,last=Math.max(lastReal,Math.min(lastProj,lastReal*4+60));\n  function X(n){return L+(n+1)*pw/(last+1);}\n  function Y(v){return Tp+ph-Math.min(top,v)*ph/top;}\n  function line(pts,cls){var a=[],q;for(q=0;q<pts.length;q++)a.push(pts[q][0].toFixed(1)+\',\'+pts[q][1].toFixed(1));return sv(\'polyline\',{points:a.join(\' \'),\'class\':cls},s);}\n  var s=sv(\'svg\',{viewBox:\'0 0 \'+VW+\' \'+VH,width:\'100%\',\'class\':\'st-ch-svg\',role:\'img\',\'aria-label\':\'Tasks written and merged, added up week by week: the plan, and a projection with the values on this page\'});\n  var marks=[0,top/2,top];\n  for(j=0;j<marks.length;j++){sv(\'line\',{x1:L,x2:VW-Rm,y1:Y(marks[j]),y2:Y(marks[j]),\'class\':\'st-ch-g\'},s);sv(\'text\',{x:L-5,y:Y(marks[j])+4,\'text-anchor\':\'end\',\'class\':\'st-ch-x\'},s).textContent=fmt(Math.round(marks[j]));}\n  var prev=-99,pm=-1,gapx=30;\n  for(j=0;j<=last;j++){var d=dateOf(j);if(d.getUTCMonth()!==pm){pm=d.getUTCMonth();var x=X(j-1);\n    if(j>0)sv(\'line\',{x1:x,x2:x,y1:Tp+ph,y2:Tp+ph+4,\'class\':\'st-ch-a\'},s);\n    if(x-prev>gapx){sv(\'text\',{x:x+2,y:VH-7,\'class\':\'st-ch-x\'},s).textContent=MON[pm]+(pm===0?\' \'+d.getUTCFullYear():\'\');prev=x;gapx=pm===0?56:30;}}}\n  if(c.teamW){var reach=Math.min(last,top/c.teamW-1);sv(\'line\',{x1:X(-1),y1:Y(0),x2:X(reach),y2:Y((reach+1)*c.teamW),\'class\':\'st-ch-t\'},s);}\n  var wp=[[X(-1),Y(D.pre)]],mp=[[X(-1),Y(0)]];\n  for(j=0;j<D.weeks.length;j++){var w=D.weeks[j];\n    if(D.written_day===null||j===0||D.weeks[j-1][0]<D.written_day)wp.push([X(Math.min(w[0],D.written_day===null?w[0]:D.written_day)),Y(w[1])]);\n    if(D.has_merge&&(D.merged_day===null||j===0||D.weeks[j-1][0]<D.merged_day))mp.push([X(Math.min(w[0],D.merged_day===null?w[0]:D.merged_day)),Y(w[2])]);}\n  if(D.has_merge)line(mp,\'st-ch-m\');\n  line(wp,\'st-ch-w\');\n  var pwp=[[X(-1),Y(D.pre)]],pmp=[[X(-1),Y(0)]],n=c.sim.Wd.length,wdone=false;\n  for(j=0;j<n&&j<=last;j++){if(j%WD===WD-1||j===n-1||j===last){\n    if(!wdone)pwp.push([X(j),Y(c.sim.Wd[j])]);if(c.sim.Wd[j]>=top-1e-6)wdone=true;\n    pmp.push([X(j),Y(c.sim.Md[j])]);}}\n  if(D.has_merge||!c.unlimited)line(pmp,\'st-ch-m st-ch-p\');\n  line(pwp,\'st-ch-w st-ch-p\');\n  if(c.days&&lastProj<=last){sv(\'circle\',{cx:X(lastProj),cy:Y(top),r:3.5,\'class\':\'st-ch-d\'},s);}\n  b.appendChild(s);\n  var k=h(\'p\',\'st-g-k st-ch-k\');\n  function sw(cls,text){var sp=h(\'span\',\'\');var g=sv(\'svg\',{width:22,height:10,\'aria-hidden\':\'true\'});sv(\'line\',{x1:1,y1:5,x2:21,y2:5,\'class\':cls},g);sp.appendChild(g);sp.appendChild(document.createTextNode(text));k.appendChild(sp);}\n  sw(\'st-ch-w\',\'written, the plan\');if(D.has_merge)sw(\'st-ch-m\',\'merged, the plan\');\n  sw(\'st-ch-w st-ch-p\',\'dashed: a projection with the values on this page\');\n  if(c.teamW)sw(\'st-ch-t\',"the writers\' target");\n  b.appendChild(k);\n  b.appendChild(h(\'p\',\'st-g-k\',c.end?\'The projection has all merged \'+dayWords(c.end)+(D.plan_end?\'; the plan, \'+D.plan_end:\'\')+\'. The solid lines change only after Calculate again.\':\'With these values nothing can be merged, so the projection has no end.\'));\n}\n\n/* ---- suggestions ---- */\nfunction apply(ops){\n  var k2,e;\n  for(k2 in ops){if(!Object.prototype.hasOwnProperty.call(ops,k2))continue;e=field(k2);if(!e)continue;\n    if(e.type===\'checkbox\')e.checked=!!ops[k2];else e.value=String(ops[k2]);}\n  sync();\n  for(k2 in ops){if(Object.prototype.hasOwnProperty.call(ops,k2)){e=field(k2);if(e&&e.classList){e.classList.add(\'st-chg\');}}}\n  update();\n}\nfunction gives(ops,now){\n  var c=calc(read(ops));\n  var out=fmt(c.Rc)+\' reviews a day against \'+fmt(c.Wc)+\' written: \'+WORD[c.balance].toLowerCase();\n  if(c.end&&now.days&&c.days!==now.days){var dd=now.days-c.days,n=Math.abs(dd);out+=\', all merged about \'+dayWords(c.end)+\' (\'+(n<2*WD?plural(n,\'working day\'):plural(Math.round(n/WD),\'week\'))+(dd>0?\' sooner\':\' later\')+\')\';}\n  return {text:out+\'.\',days:c.days};\n}\n/* sessions at once above the measured 1 is a what-if the team chooses, like a forced pace */\nfunction atOnce(x,kind,n){\n  var m=kind===\'review\'?x.p.rMeasured:x.p.wMeasured;\n  return \'What-if: if \'+x.p.id+\' ran \'+n+\' \'+(kind===\'review\'?\'review\':\'writing\')+\' sessions at once instead of the 1 \'+\n    (m?\'they ran when measured\':\'the pace given is for\');\n}\nfunction fastest(list,kind){var best=null,j;for(j=0;j<list.length;j++){var x=list[j];\n  if(x.p.n!==\'new\'&&field(kind+\'_pace_\'+x.p.n)&&(!best||x.pace>best.pace))best=x;}return best;}\nfunction tips(c){\n  var out=[],S=c.S,j,best,ops,names,nn=field(\'person_new\'),sel=field(\'writers_review\');\n  function tip(text,tone){var t={text:text,tone:tone||\'warn\',acts:[]};out.push(t);return t;}\n  function act(t,label,ops,say){t.acts.push({label:label,ops:ops,say:say});}\n  function offer(t,label,ops,more){var g=gives(ops,c);if(g.days&&(!c.days||g.days<=c.days))act(t,label,ops,g.text+(more||\'\'));}\n  var guess=[];\n  for(j=0;j<c.W.length;j++){if(c.W[j].guess)guess.push(c.W[j].p.id+\' (writes, counted at \'+fmt(c.W[j].pace)+\' a day)\');}\n  for(j=0;j<c.R.length;j++){if(c.R[j].guess)guess.push(c.R[j].p.id+\' (reviews, counted at \'+fmt(c.R[j].pace)+\' a day)\');}\n  if(guess.length)tip(\'No pace is known for \'+guess.join(\', \')+\': the mean of the others is used here. Type a pace on their card for a truer number.\',\'acc\');\n  if(c.balance===\'review\'){\n    var t=tip(\'Review is the limit: \'+fmt(c.Rc)+\' reviews a day against \'+fmt(c.Wc)+\' tasks written, \'+fmt(c.Wc-c.Rc)+\' a day short. Work piles up waiting for review, and the end date follows the reviews.\');\n    if(nn&&blank(nn.value)&&c.rmean>0){var pace=Math.round(c.rmean*10)/10;ops={person_new:\'New reviewer\',writes_new:false,reviews_new:true,review_pace_new:pace};\n      offer(t,\'One more reviewer at \'+fmt(pace)+\' a day (the reviewers’ mean)\',ops,\' Give the new person their real name on the last card.\');}\n    best=fastest(c.R,\'review\');\n    if(best){var need=Math.ceil((best.pace+(c.Wc-c.Rc)/best.par)*10-1e-9)/10;ops={};ops[\'review_pace_\'+best.p.n]=need;\n      offer(t,\'Force \'+best.p.id+\'’s pace to \'+fmt(need)+\' reviews a day (now \'+fmt(best.pace)+\')\',ops,\' A forced pace is a what-if: the measured one is what they did.\');}\n    if(S.rule!==\'together\'&&sel&&sel.tagName===\'SELECT\')offer(t,\'Who reviews: writers review together, while they write\',{writers_review:\'together\'});\n    if(S.rule===\'off\'&&sel&&sel.tagName===\'SELECT\')offer(t,\'Who reviews: writers too, when they have nothing to write\',{writers_review:\'on\'});\n    /* never the first or the only remedy */\n    if(t.acts.length&&best&&best.par<MOST&&field(\'review_par_\'+best.p.n)){ops={};ops[\'review_par_\'+best.p.n]=best.par+1;offer(t,atOnce(best,\'review\',best.par+1),ops);}\n  }else if(c.balance===\'writing\'){\n    var t2=tip(\'Writing is the limit: \'+fmt(c.Wc)+\' tasks written a day against \'+fmt(c.Rc)+\' reviews, so \'+fmt(c.Rc-c.Wc)+\' reviews a day go unused. The end date follows the writing.\');\n    var wl=[];for(j=0;j<c.W.length;j++)wl.push(c.W[j].pace);var wm=Math.round((mean(wl)||0)*10)/10;\n    if(nn&&blank(nn.value)&&wm>0)offer(t2,\'One more writer at \'+fmt(wm)+\' tasks a day (the writers’ mean)\',{person_new:\'New writer\',writes_new:true,reviews_new:false,write_pace_new:wm},\' Give the new person their real name on the last card.\');\n    best=fastest(c.W,\'write\');\n    if(best){var needw=Math.ceil((best.pace+(c.Rc-c.Wc)/best.par)*10-1e-9)/10;ops={};ops[\'write_pace_\'+best.p.n]=needw;\n      offer(t2,\'Force \'+best.p.id+\'’s pace to \'+fmt(needw)+\' tasks a day (now \'+fmt(best.pace)+\')\',ops,\' A forced pace is a what-if: the measured one is what they did.\');}\n    /* (no "writes first" for a person in both lists: counted on both sides, it changes nothing here) */\n    if(t2.acts.length&&best&&best.par<MOST&&field(\'write_par_\'+best.p.n)){ops={};ops[\'write_par_\'+best.p.n]=best.par+1;offer(t2,atOnce(best,\'write\',best.par+1),ops);}\n  }else if(c.balance===\'balanced\'){\n    tip(\'Writing and review are balanced: \'+fmt(c.Wc)+\' tasks written a day, \'+fmt(c.Rc)+\' reviewed.\',\'good\');\n  }else if(c.balance===\'nowriter\'){\n    tip(\'Nobody is ticked to write, so nothing new gets written. Tick Writes on a card.\',\'bad\');\n  }\n  if(S.target&&c.W.length){\n    names=[];for(j=0;j<c.W.length;j++){if(level(c.W[j].cap,c.needW)===\'short\')names.push(c.W[j].p.id+\' at \'+fmt(c.W[j].cap));}\n    var reach=Math.floor(Math.min(c.Wc,c.unlimited?c.Wc:c.Rc)*WD/c.W.length+1e-9);\n    var passes=!c.unlimited&&c.Rc<LOW*c.teamW;\n    if(names.length||passes){\n      var text="The writers\' target of "+fmt(S.target)+\' a week needs \'+fmt(c.needW)+\' tasks a day from each writer.\';\n      if(names.length)text+=\' Short of it: \'+names.join(\', \')+\'.\';\n      if(passes)text+=\' Together it needs \'+fmt(c.teamW)+\' reviews a day; the team reviews \'+fmt(c.Rc)+\', so at most \'+fmt(c.Rc*WD)+\' a week can be merged.\';\n      var t3=tip(text);\n      if(reach>0&&reach<S.target){act(t3,"Set the writers\' target to "+fmt(reach)+\' a week\',{target_per_week:reach},\'What the team can write and get merged now: \'+fmt(Math.min(c.Wc,c.unlimited?c.Wc:c.Rc)*WD)+\' a week between \'+plural(c.W.length,\'writer\')+\'. The target is a line on the pictures; it does not move the end date.\');}\n    }\n  }\n  if(S.rtarget&&c.R.length){\n    names=[];for(j=0;j<c.R.length;j++){if(level(c.R[j].cap,c.needR)===\'short\')names.push(c.R[j].p.id+\' at \'+fmt(c.R[j].cap));}\n    if(names.length){\n      var t4=tip("The reviewers\' target of "+fmt(S.rtarget)+\' a week needs \'+fmt(c.needR)+\' reviews a day from each reviewer. Short of it: \'+names.join(\', \')+\'.\'+(c.Wc>0?\' To keep up with the writing they would need \'+fmt(c.Wc*WD/c.R.length)+\' a week each.\':\'\'));\n      var can=Math.floor(c.Rn*WD/c.R.length+1e-9);\n      if(can>0&&can<S.rtarget){act(t4,"Set the reviewers\' target to "+fmt(can)+\' a week\',{review_target_per_week:can},\'What they pass now: \'+fmt(c.Rn*WD)+\' a week between \'+plural(c.R.length,\'reviewer\')+\'.\');}\n    }\n  }\n  return out;\n}\nfunction drawTips(c){\n  var b=parts.tips,list=tips(c),j,k2;b.textContent=\'\';\n  if(!list.length){b.appendChild(h(\'p\',\'st-g-k\',\'Nothing to suggest: the capacities and the targets fit.\'));return;}\n  for(j=0;j<list.length;j++){\n    var t=list[j],d=h(\'div\',\'st-tip2 st-t-\'+t.tone);d.appendChild(h(\'p\',\'\',t.text));\n    if(t.acts.length){var ul=h(\'ul\',\'st-tip-a\');\n      for(k2=0;k2<t.acts.length;k2++){(function(a){var li=h(\'li\',\'\');var bt=h(\'button\',\'btn\',a.label);bt.type=\'button\';\n        bt.addEventListener(\'click\',function(){apply(a.ops);});li.appendChild(bt);if(a.say)li.appendChild(h(\'span\',\'\',a.say));ul.appendChild(li);})(t.acts[k2]);}\n      d.appendChild(ul);}\n    b.appendChild(d);}\n}\n\n/* the live words on each card, and under the two targets a line of its own (the server\'s stays) */\nfunction now(c){\n  var old=form.querySelectorAll(\'.st-now\'),j;\n  for(j=0;j<old.length;j++)old[j].parentNode.removeChild(old[j]);\n  function put(name,text,word,tone){\n    var cb=field(name);if(!cb||!cb.closest)return;var r=cb.closest(\'.st-r\');if(!r)return;\n    var s=h(\'span\',\'st-now\',text);if(word){s.appendChild(document.createTextNode(\' \'));s.appendChild(pill(word,tone));}r.appendChild(s);\n  }\n  function words(x,unit){return \'Now: \'+(x.par>1?fmt(x.pace)+\' × \'+fmt(x.par)+\' sessions at once = \':\'\')+fmt(x.cap)+\' \'+unit+\' a day\'+(x.guess?\' (no pace known: the mean of the others)\':\'\');}\n  for(j=0;j<c.W.length;j++){var lv=level(c.W[j].cap,c.needW);put(\'writes_\'+c.W[j].p.n,words(c.W[j],\'tasks\')+(c.needW?\', the target needs \'+fmt(c.needW):\'\'),lv,lv?TONE[lv]:null);}\n  for(j=0;j<c.R.length;j++){var lr=level(c.R[j].cap,c.needR);put(\'reviews_\'+c.R[j].p.n,words(c.R[j],\'reviews\')+(c.needR?\', the target needs \'+fmt(c.needR):\'\'),lr,lr?TONE[lr]:null);}\n  for(j=0;j<c.Fr.length;j++){put(\'free_par_\'+c.Fr[j].p.n,\'Now: reviews up to \'+fmt(c.Fr[j].cap)+\' a day \'+(c.rule===\'on\'?\'when they have nothing to write\':\'in turn with their writing\')+(c.Fr[j].mean?" (the reviewers\' mean)":\'\')+\'.\');}\n  function under(name,text){var e=document.getElementById(\'st-\'+name);if(!e||!e.closest)return;var r=e.closest(\'.st-rule\');if(!r)return;r.appendChild(h(\'p\',\'st-now\',text));}\n  if(c.S.target){var a=\'With the values on this page: \'+plural(c.W.length,\'writer\')+\', \'+fmt(c.S.target*c.W.length)+\' a week, \'+fmt(c.teamW)+\' a day. They write \'+fmt(c.Wc)+\' a day (\'+(level(c.Wc,c.teamW)||\'\')+\')\';\n    a+=c.unlimited?\'; nobody reviews, so review is not held back by people.\':\'; the team reviews \'+fmt(c.Rc)+\' a day, \'+(c.Rc<c.teamW?fmt(c.teamW-c.Rc)+\' a day short of what the target needs.\':\'enough for the target.\');under(\'target_per_week\',a);}\n  if(c.S.rtarget){under(\'review_target_per_week\',\'With the values on this page: \'+(c.R.length?plural(c.R.length,\'reviewer\')+\', \'+fmt(c.S.rtarget*c.R.length)+\' a week, \'+fmt(c.teamR)+\' a day. They pass \'+fmt(c.Rn)+\' a day (\'+level(c.Rn,c.teamR)+\')\'+(c.teamW?". The writers\' target needs "+fmt(c.teamW)+\' reviews a day; this target gives \'+fmt(c.teamR)+(c.teamR<c.teamW?\', \'+fmt(c.teamW-c.teamR)+\' short.\':\', enough.\'):\'.\'):"nobody on this team reviews, so the reviewers\' target asks nothing of anyone."));}\n}\nfunction how(){\n  var u=parts.how,items=[\n    \'Writing a day: each writer’s pace × their sessions at once, added up. Review a day: the same for the reviewers. An empty pace box counts the pace the plan uses for that person. Someone who writes and reviews is counted on both sides at their full pace, as the targets count them: for them the sum is the most they could do, not what they will.\',\n    \'Sessions at once are compared with the week the pace was measured: 1 is as measured. Above 1 is forced, a what-if like a typed pace, because a measured pace already holds however many tasks the person ran side by side.\',\n    \'With “Writers review together” each writer’s reviewing pace is added to the reviews, in turn with their writing. With “Writers too, when they have nothing to write” only the share of their day left over from writing is added.\',\n    \'Balance: review is the limit when the reviews a day are under 90% of the tasks written a day; writing is the limit the other way round; within 10% is balanced.\',\n    \'Against a target: short is under 90% of what the target asks, spare is over 110%, balanced is between. A target a week is divided by the \'+fmt(WD)+\' working days.\',\n    \'The quick estimate walks the open work day by day: \'+fmt(D.to_write)+\' tasks still to write and \'+fmt(D.to_merge)+\' still to merge (\'+fmt(D.pre)+\' already wait for review). Each day the writers write what their capacity allows and the reviewers merge what theirs allows.\'+(D.pile_most>0&&D.start_when===\'merged\'?\' Because a task waits for the merges before it, writers stop when \'+fmt(D.pile_most)+\' tasks wait for review, the most the plan ever shows.\':\'\')+\' The last day lands on the plan’s working days, counted from its start.\',\n    \'It ignores which task waits for which, days away and who owns what. To keep it honest it is scaled so that the saved values give the plan’s own end date\'+(D.plan_days?\' (the plan takes \'+fmt(D.plan_days)+\' working days; plain capacity gives \'+fmt(D.plan_days/K)+\', so every pace is divided by \'+(Math.round(K*100)/100)+\')\':\'\')+\'. The real date comes from Calculate again.\'];\n  u.textContent=\'\';for(var j=0;j<items.length;j++)u.appendChild(h(\'li\',\'\',items[j]));\n}\n/* ---- a date to finish by: what it needs, and the smallest changes that reach it ---- */\nvar goal=\'\';\ntry{goal=window.localStorage.getItem(\'planner-finish-by\')||\'\';}catch(e){goal=\'\';}\nif(!/^\\d{4}-\\d{2}-\\d{2}$/.test(goal))goal=\'\';\nfunction goalDays(){\n  if(!goal)return null;\n  while(cal[cal.length-1]<goal&&cal.length<6000)dateOf(cal.length);\n  var n=0;while(n<cal.length&&cal[n]<=goal)n++;\n  return n;\n}\nfunction span(n){return n<2*WD?plural(n,\'working day\'):\'about \'+plural(Math.round(n/WD),\'week\');}\nfunction setGoal(v,from){\n  goal=/^\\d{4}-\\d{2}-\\d{2}$/.test(v)?v:\'\';\n  try{if(goal)window.localStorage.setItem(\'planner-finish-by\',goal);else window.localStorage.removeItem(\'planner-finish-by\');}catch(e){}\n  if(from!==\'date\')parts.gDate.value=goal;\n  if(from!==\'weeks\'){var n=goalDays();parts.gWeeks.value=n?String(Math.round(n/WD*10)/10):\'\';}\n  update();\n}\nfunction buildGoal(b){\n  var r=h(\'div\',\'st-goal\'),l=h(\'label\',\'\',\'Date\');l.setAttribute(\'for\',\'st-goal-d\');r.appendChild(l);\n  parts.gDate=h(\'input\',\'st-n\');parts.gDate.type=\'date\';parts.gDate.id=\'st-goal-d\';parts.gDate.min=cal[0];r.appendChild(parts.gDate);\n  var l2=h(\'label\',\'\',\'or working weeks from the start\');l2.setAttribute(\'for\',\'st-goal-w\');r.appendChild(l2);\n  parts.gWeeks=h(\'input\',\'st-n\');parts.gWeeks.type=\'number\';parts.gWeeks.id=\'st-goal-w\';parts.gWeeks.min=\'1\';parts.gWeeks.step=\'1\';parts.gWeeks.setAttribute(\'inputmode\',\'decimal\');r.appendChild(parts.gWeeks);\n  var x=h(\'button\',\'btn st-back\',\'No goal\');x.type=\'button\';x.addEventListener(\'click\',function(){setGoal(\'\');});r.appendChild(x);\n  b.appendChild(r);parts.goalOut=h(\'div\',\'\');b.appendChild(parts.goalOut);\n  parts.gDate.addEventListener(\'input\',function(){setGoal(parts.gDate.value,\'date\');});\n  parts.gWeeks.addEventListener(\'input\',function(){var w=parseFloat(parts.gWeeks.value);\n    setGoal(isFinite(w)&&w>0?iso(dateOf(Math.max(1,Math.round(w*WD))-1)):\'\',\'weeks\');});\n  parts.gDate.value=goal;var n=goalDays();parts.gWeeks.value=n?String(Math.round(n/WD*10)/10):\'\';\n}\nfunction merge(a,b){var o={},k2;for(k2 in a){if(Object.prototype.hasOwnProperty.call(a,k2))o[k2]=a[k2];}for(k2 in b){if(Object.prototype.hasOwnProperty.call(b,k2))o[k2]=b[k2];}return o;}\n/* one step further from the values in base: the rule, one new person, and (kind 9, a what-if only, left\n   out with noSessions) one more session at once, at most 2 above the page */\nfunction steps(base,c0,noSessions){\n  var c=calc(read(base)),out=[],j,x,ops,sel=field(\'writers_review\'),nn=field(\'person_new\');\n  function was(list,n){for(var q=0;q<list.length;q++){if(list[q].p.n===n)return list[q].par;}return 1;}\n  if(!noSessions){\n    for(j=0;j<c.R.length;j++){x=c.R[j];if(x.p.n!==\'new\'&&field(\'review_par_\'+x.p.n)&&x.par<MOST&&x.par<was(c0.R,x.p.n)+2){ops={};ops[\'review_par_\'+x.p.n]=x.par+1;out.push({kind:9,label:atOnce(x,\'review\',x.par+1),ops:ops});}}\n    for(j=0;j<c.W.length;j++){x=c.W[j];if(x.p.n!==\'new\'&&field(\'write_par_\'+x.p.n)&&x.par<MOST&&x.par<was(c0.W,x.p.n)+2){ops={};ops[\'write_par_\'+x.p.n]=x.par+1;out.push({kind:9,label:atOnce(x,\'write\',x.par+1),ops:ops});}}\n  }\n  if(c.rule!==\'together\'&&sel&&sel.tagName===\'SELECT\'&&!c.unlimited)out.push({kind:3,label:\'Who reviews: writers review together, while they write\',ops:{writers_review:\'together\'}});\n  if(nn&&blank(nn.value)&&!Object.prototype.hasOwnProperty.call(base,\'person_new\')){\n    var rp=Math.round(c.rmean*10)/10,wl=[];for(j=0;j<c.W.length;j++)wl.push(c.W[j].pace);var wp=Math.round((mean(wl)||0)*10)/10;\n    if(rp>0&&!c.unlimited)out.push({kind:4,label:\'One more reviewer at \'+fmt(rp)+\' reviews a day (the reviewers’ mean)\',ops:{person_new:\'New reviewer\',writes_new:false,reviews_new:true,review_pace_new:rp}});\n    if(wp>0)out.push({kind:4,label:\'One more writer at \'+fmt(wp)+\' tasks a day (the writers’ mean)\',ops:{person_new:\'New writer\',writes_new:true,reviews_new:false,write_pace_new:wp}});\n  }\n  for(j=0;j<out.length;j++){out[j].delta=out[j].ops;out[j].ops=merge(base,out[j].ops);out[j].c=calc(read(out[j].ops));out[j].days=out[j].c.days||Infinity;}\n  return out;\n}\n/* the smallest forced pace, at most half as much again, that reaches the goal by itself */\nfunction paces(c,gd){\n  var out=[];\n  function one(x,kind,unit){\n    if(x.p.n===\'new\'||!(x.pace>0)||!field(kind+\'_pace_\'+x.p.n))return;\n    var name=kind+\'_pace_\'+x.p.n,lo=x.pace,hi=x.pace*1.5,ops={},q,r;\n    ops[name]=hi;r=calc(read(ops));if(!r.days||r.days>gd)return;\n    for(q=0;q<12;q++){var mid=(lo+hi)/2;ops[name]=mid;r=calc(read(ops));if(r.days&&r.days<=gd)hi=mid;else lo=mid;}\n    var v=Math.ceil(hi*10-1e-9)/10;ops={};ops[name]=v;r=calc(read(ops));\n    if(r.days&&r.days<=gd)out.push({kind:2,label:\'Force \'+x.p.id+\'’s pace to \'+fmt(v)+\' \'+unit+\' a day (now \'+fmt(x.pace)+\')\',ops:ops,delta:ops,c:r,days:r.days});\n  }\n  for(var j=0;j<c.R.length;j++)one(c.R[j],\'review\',\'reviews\');\n  for(j=0;j<c.W.length;j++)one(c.W[j],\'write\',\'tasks\');\n  return out;\n}\nfunction ways(c,gd,o){\n  var all=steps({},c,false).concat(paces(c,gd)),enough=[],whatif=[],j;\n  function added(s){return s.c.Wc+s.c.Rc-c.Wc-c.Rc;}\n  for(j=0;j<all.length;j++){if(all[j].days<=gd)(all[j].kind===9?whatif:enough).push(all[j]);}\n  function order(a,b){return added(a)-added(b)||a.kind-b.kind;}\n  enough.sort(order);whatif.sort(order);\n  function item(ol,s,text){var li=h(\'li\',\'\');var bt=h(\'button\',\'btn\',\'Apply\');bt.type=\'button\';bt.setAttribute(\'aria-label\',\'Apply: \'+s.label);\n    bt.addEventListener(\'click\',function(){apply(s.delta);});li.appendChild(h(\'b\',\'\',s.label));li.appendChild(h(\'span\',\'\',text));li.appendChild(bt);ol.appendChild(li);}\n  function lands(s){return \'All merged about \'+dayWords(s.c.end)+(s.days<=gd?(gd-s.days?\', \'+span(gd-s.days)+\' before the goal.\':\', on the goal.\'):\', \'+span(s.days-gd)+\' after the goal.\');}\n  /* sessions at once: after another remedy, worded as a what-if, never alone */\n  function after(){\n    if(!whatif.length)return;\n    o.appendChild(h(\'p\',\'st-g-k\',\'Or, as a what-if only (a measured pace already holds what they ran side by side):\'));\n    var ow=h(\'ol\',\'st-ways\');for(var q=0;q<whatif.length&&q<3;q++)item(ow,whatif[q],lands(whatif[q]));o.appendChild(ow);\n  }\n  var ol=h(\'ol\',\'st-ways\');\n  if(enough.length){\n    o.appendChild(h(\'p\',\'st-g-k st-g-strong\',enough.length===1?\'One change is enough on its own:\':\'Any one of these is enough on its own, the one that adds the least capacity first:\'));\n    for(j=0;j<enough.length&&j<5;j++)item(ol,enough[j],lands(enough[j]));\n    o.appendChild(ol);after();return;\n  }\n  var base={},cur=c.days||Infinity,chain=[],guard=0;\n  while(guard++<12){\n    var list=steps(base,c,true),best=null;\n    for(j=0;j<list.length;j++){if(!best||list[j].days<best.days||(list[j].days===best.days&&list[j].kind<best.kind))best=list[j];}\n    if(!best||!(best.days<cur))break;\n    chain.push(best);base=best.ops;cur=best.days;\n    if(cur<=gd)break;\n  }\n  if(!chain.length){o.appendChild(h(\'p\',\'st-g-k st-g-strong\',\'No change this page can suggest brings the end closer. The date needs more people, a faster pace, or a smaller scope.\'));return;}\n  var last=chain[chain.length-1];\n  o.appendChild(h(\'p\',\'st-g-k st-g-strong\',cur<=gd?\'No single change is enough. These together reach it, each step the one that helps most:\'\n    :\'No mix this page can try reaches the date (one new person, the rule). The earliest these reach is \'+dayWords(last.c.end)+\', \'+span(cur-gd)+\' after the goal:\'));\n  for(j=0;j<chain.length;j++)item(ol,chain[j],\'With the steps so far: \'+lands(chain[j]).replace(/^A/,\'a\'));\n  o.appendChild(ol);\n  if(chain.length>1){var bt=h(\'button\',\'btn\',\'Apply all \'+fmt(chain.length));bt.type=\'button\';bt.addEventListener(\'click\',function(){apply(last.ops);});o.appendChild(bt);}\n  after();\n}\nfunction drawGoal(c){\n  var o=parts.goalOut;o.textContent=\'\';\n  var gd=goalDays();\n  if(gd===null){o.appendChild(h(\'p\',\'st-g-k\',\'Type a date, or working weeks counted from the plan’s start (\'+dayWords(dateOf(0))+\'), to see what it takes to finish by then.\'));return;}\n  if(gd<1){o.appendChild(h(\'p\',\'st-g-k\',\'That is before the plan starts, \'+dayWords(dateOf(0))+\'.\'));return;}\n  var ok=!!(c.days&&c.days<=gd),p=h(\'p\',\'st-goal-v\');\n  p.appendChild(pill(ok?\'Reached\':\'Missed\',ok?\'good\':\'bad\'));\n  p.appendChild(document.createTextNode(\' \'+(c.end?\'With the values on this page all is merged about \'+dayWords(c.end)+\', \'+(c.days===gd?\'on the goal\':span(Math.abs(gd-c.days))+(ok?\' before the goal\':\' after the goal\'))+\' (\'+fmt(gd)+\' working days from the start).\':\'With the values on this page nothing can be merged.\')));\n  o.appendChild(p);\n  var needR=D.to_merge*K/gd,needW=D.to_write*K/gd,max=Math.max(needR,needW,c.Wc,c.unlimited?0:c.Rc,1)*1.08;\n  function have(v,need){return fmt(v)+\' of the \'+fmt(need)+\' a day needed\'+(v>=need?\'\':\', \'+fmt(need-v)+\' more to find\');}\n  if(!c.unlimited)o.appendChild(row(\'Reviews\',bar(max,c.Rc-c.Fpart,c.Fpart,\'m\',[{v:needR}]),have(c.Rc,needR),c.Rc>=needR?\'enough\':\'short\',c.Rc>=needR?\'good\':\'bad\'));\n  o.appendChild(row(\'Writing\',bar(max,c.Wc,0,\'w\',[{v:needW}]),have(c.Wc,needW),c.Wc>=needW?\'enough\':\'short\',c.Wc>=needW?\'good\':\'bad\'));\n  o.appendChild(h(\'p\',\'st-g-k\',\'Needed a day is the open work divided by the \'+fmt(gd)+\' working days to the goal: \'+fmt(D.to_merge)+\' to merge, \'+fmt(D.to_write)+\' to write\'+(Math.abs(K-1)>0.005?\', scaled by \'+(Math.round(K*100)/100)+\' like the quick estimate\':\'\')+\'.\'));\n  if(!ok)ways(c,gd,o);\n  if(D.plan_days&&D.plan_end)o.appendChild(h(\'p\',\'st-g-k\',\'The plan as last calculated: all merged \'+D.plan_end+\', \'+(D.plan_days===gd?\'on the goal\':span(Math.abs(gd-D.plan_days))+(D.plan_days<gd?\' before the goal\':\' after the goal\'))+\'.\'));\n  o.appendChild(h(\'p\',\'st-g-k\',\'These are quick estimates that ignore what waits for what. Calculate again gives the real date.\'));\n}\nfunction update(){\n  var c=calc(read());\n  drawNums(c);drawGoal(c);drawTips(c);drawCap(c);drawPeople(c);drawChart(c);now(c);\n  var dirty=serial()!==first;parts.dirty.hidden=!dirty;parts.acts.hidden=!dirty;\n  if(!dirty){var ch=form.querySelectorAll(\'.st-chg\'),j;for(j=0;j<ch.length;j++)ch[j].classList.remove(\'st-chg\');}\n}\n/* scale once, from the saved values, so the estimate starts on the plan\'s own end */\n(function(){var c=calc(read());if(D.plan_days&&c.days){K=D.plan_days/c.days;if(!(K>0.2&&K<5))K=1;}})();\nbuild();how();first=serial();update();\nform.addEventListener(\'input\',function(){sync();update();});\nform.addEventListener(\'change\',function(){sync();update();});\n}\nif(document.readyState===\'loading\')document.addEventListener(\'DOMContentLoaded\',start);else start();\n})();\n'
CSS += LIVE_CSS
JS += LIVE_JS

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
    rule = params.get('writers_review')
    return {'developers': developers, 'reviewers': reviewers, 'review_hours': hours, 'in_hand': params.get('in_hand', 1), 'review_order': params.get('review_order', 'first_come'), 'review_wait_limit_days': params.get('review_wait_limit_days', 20), 'start_when': params.get('start_when', 'merged'), 'target_per_week': params.get('target_per_week'), 'review_target_per_week': params.get('review_target_per_week'), 'writers_review': 'together' if rule == 'together' else 'on' if rule else 'off', 'writers_review_pace': params.get('writers_review_pace'), 'review_own': params.get('review_own') or 'when_needed', 'order_search': params.get('order_search') or 'rules'}

def _measure(p, kind):
    pace = p.get('pace')
    got = pace.get(kind) if isinstance(pace, dict) else None
    return got if isinstance(got, dict) else None

def _sessions_of(value):
    return value if isinstance(value, int) and (not isinstance(value, bool)) and (value > 1) else 1

def team_rows(plan):
    params = plan.get('parameters') or {}
    hours = params.get('review_hours')
    hours = hours.get('typical') if isinstance(hours, dict) else hours
    out = []
    for p in (plan.get('team') or {}).get('people') or []:
        role = p.get('role')
        free = bool(p.get('reviews_when_free'))
        review_sessions = _sessions_of(p.get('review_parallel') if role == 'joker' else p.get('parallel') if role == 'reviewer' else None)
        if free:
            role = 'developer'
        writes = role in ('developer', 'joker')
        reviews = role in ('reviewer', 'joker')
        row = {'id': str(p.get('id')), 'writes': writes, 'reviews': reviews, 'first': p.get('first') or 'review' if role == 'joker' else 'review', 'days_off': sorted((str(d) for d in p.get('days_off') or [])), 'write_sessions': _sessions_of(p.get('parallel')) if writes else 1, 'review_sessions': review_sessions if reviews else 1, 'free_sessions': review_sessions if free else 1}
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
        day = p.get('hours_per_day')
        if isinstance(hours, (int, float)) and (not isinstance(hours, bool)) and (hours > 0) and isinstance(day, (int, float)) and (not isinstance(day, bool)):
            row['review_default'] = (round(day / hours, 1), hours)
        if free:
            m = _measure(p, 'reviews') or {}
            row['free_review'] = {'used': m.get('used', p.get('review_velocity')), 'from': m.get('from_setting'), 'together': bool(p.get('reviews_while_writing'))}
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

def sessions_words(row, short):
    n = row.get(short + '_sessions') or 1
    if n <= 1:
        return ''
    if short == 'free':
        return 'Forced: %d review sessions at once while they review by the rule "Who reviews": plans %d × their reviewing pace' % (n, n)
    if row.get(short + '_measured') is not None:
        return 'Forced: %d sessions at once (measured with 1): plans %d × the %s pace' % (n, n, 'forced' if row.get(short + '_pace') is not None else 'measured')
    if row.get(short + '_used') is not None:
        return 'Forced: %d sessions at once (the pace given is for 1): plans %d × the pace given' % (n, n)
    return 'Forced: %d sessions at once: %d %s side by side, each timed from its own hours' % (n, n, 'tasks' if short == 'write' else 'reviews')

def hand_out_of(plan, rows=None):
    given = (plan.get('parameters') or {}).get('hand_out')
    if given:
        return given
    return 'earliest' if paces_in_use(team_rows(plan) if rows is None else rows) else 'free'

def search_tries(plan):
    given = (plan.get('parameters') or {}).get('search_tries')
    if isinstance(given, int) and (not isinstance(given, bool)):
        return given
    parts = (plan.get('counts') or {}).get('parts')
    parts = parts if isinstance(parts, int) and (not isinstance(parts, bool)) else 0
    return min(SEARCH_MOST, SEARCH_BUDGET // max(1, parts))

def order_searches(plan):
    tries = search_tries(plan)
    said = '%s It tries %s %s on this board, each planned in full: on a big board that can take a minute.' % (ORDER_SEARCHES[1][2], num(tries), 'order' if tries == 1 else 'orders')
    return [ORDER_SEARCHES[0], (ORDER_SEARCHES[1][0], ORDER_SEARCHES[1][1], said)]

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

def _raw(value):
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return str(value)
HELP = {'developers': 'How many people write the work. The plan shares the open tasks between them.', 'names': 'The plan uses these people, the ones the tracker assigns open work to. The number can be changed when the plan is given a number instead of names.', 'tracks': 'Developers for each kind of work, as the plan was given them.', 'reviewers': 'How many people review finished work at the same time. 0 means review is not held back by who is free.', 'review_order': 'Which waiting review a free reviewer takes: the one whose merge lets the most waiting tasks start, or simply the one that came first.', 'review_wait_limit_days': 'With "the review that frees the most work": every N working days a review waits counts like freeing one more task. Smaller means older reviews go sooner.', 'review_hours': 'How long one review takes, in hours, for a person who reviews with no pace.', 'in_hand': 'A limit, not a multiplier: nobody writes faster with a higher number. It is how many unfinished tasks one person may keep open at once. With 1 they start nothing new until their last task is through; raise it so people keep writing while their earlier work waits.', 'target_per_week': 'Tasks each person who writes is asked to finish in a week. It is drawn as a line on the pictures; it does not change the plan. Leave it empty for none.'}

def joker_words(first):
    return 'Writes and reviews: writes first, reviews when nothing waits to be written.' if first == 'write' else 'Writes and reviews: reviews first, writes when no review waits.'

def _sessions(n, short, row, can, who):
    value = row.get(short + '_sessions') or 1
    forced = sessions_words(row, short)
    if not can:
        return '<span class="st-forced">%s.</span>' % esc(forced) if forced else ''
    name = FIELDS[short + '_sessions'] % n
    kind = {'write': 'writes', 'review': 'reviews', 'free': 'free'}[short]
    box = '<span class="st-with st-ses"><label for="st-%s">Sessions at once<span class="vh">, %s: compared with the week the pace was measured</span></label><input class="st-n" id="st-%s" name="%s" type="number" inputmode="numeric" min="1" max="%d" step="1" value="%d"><span class="st-sx">1 = as measured</span></span>' % (esc(name), esc(who), esc(name), esc(name), PARALLEL_MOST, value)
    if not forced:
        return box
    back = '<button class="btn st-back" type="submit" name="%s" value="%s:%s_sessions" aria-label="%s: back to 1 session at once, as measured">Back to 1</button>' % (esc(FIELDS['back']), n, kind, esc(who))
    return box + '<span class="st-forced">%s.%s</span>' % (esc(forced), back)

def _role(n, kind, row, unit, can, who='The new person', fresh=False):
    short = 'write' if kind == 'writes' else 'review'
    word = 'Writes' if kind == 'writes' else 'Reviews'
    on, pace = (row[kind], row[short + '_pace'])
    m = row.get(short + '_measure')
    measured = row.get(short + '_measured')
    fact = measured_words(m, unit) if on and (not fresh) else ''
    if not can:
        if not on:
            return '<div class="st-r"><span class="st-role">does not %s</span></div>' % ('write' if kind == 'writes' else 'review')
        return '<div class="st-r"><span class="st-role"><b>%s</b>, <span class="st-fact">%s</span>%s</span></div>' % (esc(word), esc(fact), _sessions(n, short, row, False, who))
    if not on and (not fresh):
        return '<div class="st-r" data-kind="%s"><span class="st-role"><span class="st-kind"><label><input type="checkbox" name="%s" value="1">%s</label></span></span></div>' % (kind, esc(FIELDS[kind] % n), word)
    pace_name = FIELDS[short + '_pace'] % n
    back = '<button class="btn st-back" type="submit" name="%s" value="%s:%s" aria-label="%s: back to the measured pace">Back to measured</button>' % (esc(FIELDS['back']), n, kind, esc('%s, %s' % (who, word.lower()))) if measured is not None and pace is not None else ''
    fact_html = '<span class="st-fact">, %s</span>' % esc(fact) if fact else ''
    return '<div class="st-r" data-kind="%s"><span class="st-role"><span class="st-kind"><label><input type="checkbox" name="%s" value="1"%s>%s</label>%s</span><span class="st-with"><label for="st-%s">Plan with<span class="vh"> (%s: %s a day)</span></label><input id="st-%s" name="%s" type="number" inputmode="decimal" min="0" step="any" value="%s" placeholder="%s"><span>a day</span>%s</span>%s</span></div>' % (kind, esc(FIELDS[kind] % n), ' checked' if on else '', word, fact_html, esc(pace_name), esc(who), esc(unit), esc(pace_name), esc(pace_name), esc(_pace(pace)), 'measured' if measured is not None else 'no pace', back, '' if fresh else _sessions(n, short, row, True, who))

def _free_role(n, row, can):
    said = free_review_words(row)
    if not can:
        return '<div class="st-r"><span class="st-role">Also %s.%s</span></div>' % (esc(said), _sessions(n, 'free', row, False, row['id']))
    return '<div class="st-r" data-kind="free"><span class="st-role"><span class="st-kind">Also %s.</span>%s</span></div>' % (esc(said), _sessions(n, 'free', row, True, row['id']))

def _person_row(n, row, can):
    both = row['writes'] and row['reviews']
    if can:
        head = '<input type="hidden" name="%s" value="%s"><span class="st-pn">%s</span>%s<button class="btn st-back" type="submit" name="%s" value="%s" aria-label="Take %s off the team">Take off</button>' % (esc(FIELDS['person'] % n), esc(row['id']), esc(row['id']), '<label class="vh" for="st-first-%s">What %s does first</label><select class="st-sel" id="st-first-%s" name="%s">%s</select>' % (n, esc(row['id']), n, esc(FIELDS['first'] % n), ''.join(('<option value="%s"%s>%s</option>' % (v, ' selected' if v == row['first'] else '', w) for v, w in FIRSTS))) if both else '', esc(FIELDS['drop']), n, esc(row['id']))
    else:
        head = '<span class="st-pn">%s</span>' % esc(row['id'])
    note = '<p class="st-joker">%s.%s</p>' % (esc(plan_line(row)), ' ' + esc(joker_words(row['first'])) if both else '')
    free = _free_role(n, row, can) if row.get('free_review') else ''
    return '<div class="st-p" role="group" aria-label="%s"><div class="st-who">%s</div>%s%s%s%s%s</div>' % (esc(row['id']), head, _role(n, 'writes', row, 'tasks', can, row['id']), _role(n, 'reviews', row, 'reviews', can, row['id']), free, note, _away(n, row, can))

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
    return '<div class="st-p st-new" role="group" aria-label="Add a person"><div class="st-who"><label class="vh" for="st-new-name">Name of the person to add</label><input type="text" id="st-new-name" name="%s" placeholder="Add a person: their name" autocomplete="off"><select class="st-sel" name="%s" aria-label="What they do first">%s</select><button class="btn" type="submit">Add</button></div>%s%s</div>' % (esc(FIELDS['person'] % n), esc(FIELDS['first'] % n), ''.join(('<option value="%s">%s</option>' % (v, w) for v, w in FIRSTS)), _role(n, 'writes', blank, 'tasks', True, fresh=True), _role(n, 'reviews', blank, 'reviews', True, fresh=True))
SESSIONS_TIP = 'Sessions at once is compared with the week the pace was measured: 1 is as measured, and changes nothing. Above 1 is forced, like a typed pace: the plan expects that many times the pace, while a measured pace already holds whatever they ran side by side.'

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
    parts.append('<p class="st-tip">%s %s</p>' % (esc(tip), esc(SESSIONS_TIP)))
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

def _review_rate(row):
    used = row.get('review_used')
    return None if used is None else used * (row.get('review_sessions') or 1)

def _rate_words(row):
    n = row.get('review_sessions') or 1
    return _pace(row['review_used']) if n <= 1 else '%s × %d' % (_pace(row['review_used']), n)

def target_words(plan, target):
    if not isinstance(target, (int, float)) or isinstance(target, bool) or target <= 0:
        return None
    writers = len(writers_in_plan(plan))
    week = target * writers
    a_day = week / _working_days(plan)
    said = '%s %s: %s a week, %s reviews a day' % (num(writers), 'writer' if writers == 1 else 'writers', _pace(week), _pace(round(a_day, 1)))
    everyone = team_rows(plan)
    rows = [r for r in everyone if r['reviews']]
    if not rows:
        return said + '. Nobody reviews, so review is not held back by people.'
    known = [r for r in rows if r.get('review_used') is not None]
    if known:
        total = round(sum((_review_rate(r) for r in known)), 1)
        said += '; the team reviews %s a day' % _pace(total)
        if len(known) > 1 or any(((r.get('review_sessions') or 1) > 1 for r in known)):
            said += ' (%s)' % ' + '.join((_rate_words(r) for r in known))
        if len(known) < len(rows):
            said += ', besides %s with no pace' % num(len(rows) - len(known))
        gap = round(a_day - total, 1)
        if gap > 0:
            said += '. That is %s a day short' % _pace(gap)
        free = [r for r in everyone if r.get('free_review')]
        if free:
            said += ', before the writers who review while they write' if any((r['free_review'].get('together') for r in free)) else ', before the writers who review when they have nothing to write'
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
    everyone = team_rows(plan)
    rows = [r for r in everyone if r['reviews']]
    if not rows:
        return "Nobody on this team reviews, so the reviewers' target asks nothing of anyone."
    days = _working_days(plan)
    week = target * len(rows)
    a_day = round(week / days, 1)
    said = '%s %s: %s a week, %s a day' % (num(len(rows)), 'reviewer' if len(rows) == 1 else 'reviewers', _pace(week), _pace(a_day))
    known = [r for r in rows if r.get('review_used') is not None]
    if known:
        now = round(sum((_review_rate(r) for r in known)), 1)
        said += '; they pass %s a day now' % _pace(now)
        if len(known) < len(rows):
            said += ' (%s with no pace)' % num(len(rows) - len(known))
        gap = round(a_day - now, 1)
        said += ', %s a day short of it' % _pace(gap) if gap > 0 else ', %s a day above it' % _pace(-gap) if gap < 0 else ', exactly the target'
    else:
        said += '; no reviewer has a pace'
    said += '.'
    free = [r for r in everyone if r.get('free_review')]
    if free:
        together = any((r['free_review'].get('together') for r in free))
        said += ' The %s who only %s also %s %s; they are not asked for reviews a week.' % ('one' if len(free) == 1 else num(len(free)), 'writes' if len(free) == 1 else 'write', 'reviews' if len(free) == 1 else 'review', 'while they write' if together else 'when they have nothing to write')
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
    when = 'in turn with their writing' if got.get('together') else 'when they have nothing to write'
    if used is None:
        return 'reviews %s, each review taking the hours set below (from the setting)' % when
    where = 'the pace given in the setting' if got.get('from') == 'given' else "the reviewers' mean, from the setting"
    return 'reviews %s a day %s: %s' % (_pace(used), when, where)

def _writers_pace_html(plan, rows, value, can):
    mean = reviewers_mean(rows)
    hint = "%s, the reviewers' mean" % _pace(mean) if mean is not None else "the reviewers' mean"
    if not can:
        return '<p class="st-h">%s</p>' % esc('When writers review, each reviews %s a day.' % (_pace(value) if value is not None else hint))
    return '<p class="st-h st-with"><label for="st-writers_review_pace">When writers review, each reviews</label><input class="st-n st-wide" id="st-writers_review_pace" name="%s" type="number" inputmode="decimal" min="0" step="any" value="%s" placeholder="%s"><span>a day (empty: %s)</span></p>' % (esc(FIELDS['writers_review_pace']), esc('' if value is None else _raw(value)), esc(hint), esc(hint))

def _pick(name, value, options, can):
    if not can:
        return '<b class="st-v" id="st-%s">%s</b>' % (name, esc(next((w for v, w, _ in options if v == value), value)))
    return '<select class="st-sel" id="st-%s" name="%s" data-says="st-say-%s">%s</select>' % (name, esc(FIELDS[name]), name, ''.join(('<option value="%s"%s data-said="%s">%s</option>' % (esc(v), ' selected' if v == value else '', esc(s), esc(w)) for v, w, s in options)))

def _rule(name, label, control, said, more=(), extra='', labelled=True):
    head = '<label for="st-%s">%s</label>' % (name, esc(label)) if labelled else '<span class="st-rn">%s</span>' % esc(label)
    folded = '<details class="st-more"><summary>more</summary><ul>%s</ul></details>' % ''.join(('<li><b>%s:</b> %s</li>' % (esc(w), esc(s)) for w, s in more)) if more else ''
    return '<div class="st-rule"><div class="st-rl">%s%s</div><p class="st-h" id="st-say-%s">%s</p>%s%s</div>' % (head, control, name, esc(said), extra, folded)

def _choice(name, label, value, options, can, extra=''):
    said = next((s for v, _w, s in options if v == value), '')
    return _rule(name, label, _pick(name, value, options, can), said, [(w, s) for _v, w, s in options], extra, labelled=can)

def _box(name, value, can, low='1', step='1', required=True, unit=''):
    tail = '<span>%s</span>' % esc(unit) if unit else ''
    if not can:
        return '<b class="st-v" id="st-%s">%s</b>%s' % (name, esc('none' if value is None else _plain(value)), tail)
    return '<input class="st-n" id="st-%s" name="%s" type="number" inputmode="decimal" min="%s" step="%s" value="%s"%s>%s' % (name, esc(FIELDS[name]), low, step, esc('' if value is None else _raw(value)), ' required' if required else '', tail)

def searched_html(plan):
    o = plan.get('order_search')
    if not isinstance(o, dict) or not o.get('text'):
        return ''
    return '<p class="st-h"><b>This plan:</b> %s</p>' % esc(str(o['text']))

def _rules(ctx, can):
    plan = ctx.plan
    params = plan.get('parameters') or {}
    vals = team_values(params)
    rows = team_rows(plan)
    mode = hand_out_of(plan, rows)
    out = [_choice('start_when', 'A task may start', vals['start_when'], START_WHENS, can), _choice('hand_out', 'A task nobody is named for goes to', mode, HAND_OUTS, can, extra='<p class="st-h">%s</p>' % _areas_html(plan, mode).strip() if mode == 'areas' else ''), _choice('order_search', 'Order of the work', vals['order_search'], order_searches(plan), can, extra=searched_html(plan)), _choice('writers_review', 'Who reviews', vals['writers_review'], WRITERS_REVIEWS, can, extra=_writers_pace_html(plan, rows, vals['writers_review_pace'], can)), _choice('review_own', 'May a person review their own task?', vals['review_own'], REVIEW_OWNS, can), _choice('review_order', 'Which review goes next', vals['review_order'], REVIEW_ORDERS, can), _rule('review_wait_limit_days', 'Days a review may wait', _box('review_wait_limit_days', vals['review_wait_limit_days'], can, unit='working days'), HELP['review_wait_limit_days'], labelled=can)]
    if any((r['reviews'] and r.get('review_used') is None for r in rows)) or not any((r['reviews'] for r in rows)) or any((r.get('free_review') and r['free_review'].get('used') is None for r in rows)):
        out.append(_rule('review_hours', 'Hours for one review', _box('review_hours', vals['review_hours'], can, low='0.1', step='any', unit='hours'), HELP['review_hours'], labelled=can))
    if not paces_in_use(rows):
        out.append(_rule('in_hand', 'Tasks one person holds at once', _box('in_hand', vals['in_hand'], can, unit='tasks'), HELP['in_hand'], labelled=can))
    out.append('<div class="st-rule"><div class="st-rl"><span class="st-rn">Writers\' target</span>%s</div></div>' % _target(plan, vals['target_per_week'], can))
    out.append('<div class="st-rule"><div class="st-rl"><span class="st-rn">Reviewers\' target</span>%s</div></div>' % _review_target(plan, vals['review_target_per_week'], can))
    return '<div class="st-rules">%s</div>' % ''.join(out)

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
    free = [r for r in rows if r.get('free_review')]
    if free:
        said += '; %s who only %s also %s %s' % ('the one' if len(free) == 1 else 'the %s' % num(len(free)), 'writes' if len(free) == 1 else 'write', 'reviews' if len(free) == 1 else 'review', 'while they write' if any((r['free_review'].get('together') for r in free)) else 'when they have nothing to write')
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

def _auto_pace(row, short):
    default = row['review_default'][0] if short == 'review' and row.get('review_default') else None
    if not row['writes' if short == 'write' else 'reviews']:
        return default
    if row.get(short + '_pace') is not None:
        return row.get(short + '_measured')
    used = row.get(short + '_used')
    return used if used is not None else default

def live_facts(ctx, rows):
    from . import web_reviews
    from .web_flow import dates as flow_dates
    from .web_flow import facts_of
    plan = ctx.plan
    if not plan.get('ok'):
        return None
    f = facts_of(ctx)
    if f is None or not (f['write'] or f['review']):
        return None
    ch = ctx.memo('bottlenecks.chart', lambda: web_reviews._chart_facts(ctx, f))
    days = flow_dates(ctx, f)
    if not days or not ch['weeks']:
        return None
    params = plan.get('parameters') or {}
    names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    working = params.get('working_days') or (plan.get('axis') or {}).get('working_days') or names[:5]
    aw, am = (f['all_written'], f['all_merged'])
    end = am if ch['has_merge'] else aw
    sched = plan.get('schedule') or {}
    common = params.get('writers_review_pace')
    people = [{'n': str(i), 'id': r['id'], 'w': _auto_pace(r, 'write'), 'r': _auto_pace(r, 'review'), 'wm': r.get('write_measured') is not None, 'rm': r.get('review_measured') is not None, 'wp': r.get('write_sessions') or 1, 'rp': r.get('review_sessions') or 1, 'fp': r.get('free_sessions') or 1} for i, r in enumerate(rows)]
    wide = ch['widest']
    return {'days': [d.isoformat() for d in days], 'weekdays': sorted(((names.index(d) + 1) % 7 for d in working if d in names)), 'holidays': sorted((str(d) for d in params.get('holidays') or [])), 'wd': ch['wd'], 'to_write': ch['total'] - ch['pre'], 'to_merge': ch['total'], 'pre': ch['pre'], 'has_merge': bool(ch['has_merge']), 'plan_days': end['day'] + 1 if end and end.get('day') is not None else None, 'plan_end': (sched.get('all_merged' if ch['has_merge'] else 'all_written') or {}).get('text') or (end or {}).get('text'), 'pile_most': wide['waiting'] if wide else None, 'start_when': params.get('start_when', 'merged'), 'weeks': [[w['b'], w['W'], w['M']] for w in ch['weeks']], 'written_day': aw['day'] if aw else None, 'merged_day': am['day'] if am else None, 'rate_w': float(ch['rate_w']) / ch['wd'], 'rate_m': float(ch['rate_m']) / ch['wd'], 'common_free': common if isinstance(common, (int, float)) and (not isinstance(common, bool)) else None, 'rule': team_values(params)['writers_review'], 'people': people, 'most': PARALLEL_MOST}

def _live(ctx, rows):
    try:
        facts = live_facts(ctx, rows)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError, ZeroDivisionError):
        facts = None
    if facts is None:
        return ''
    return LIVE_HTML % dumps(facts).replace('<', '\\u003c')
KEPT = 'What you change here is kept while the app runs. It is not written to the team file yet (a later step), so a restart plans from the files as they are: put a change you want to keep in the --team file.'

def settings_page(ctx):
    can = bool(ctx.meta.get('can_change'))
    parts = []
    refused = ctx.meta.get('refused')
    if refused:
        parts.append(callout('warn', refused, 'Not saved'))
    rows = team_rows(ctx.plan)
    parts.append(_lead(ctx.plan, rows))
    found = ctx.meta.get('statuses')
    statuses = '<details class="st-more st-big"%s><summary>Show how each tracker status is read%s</summary>%s</details>' % ('' if found else ' open', ' (%s statuses)' % num(len(found)) if found else '', _statuses(ctx, can))
    cards = [card('The team', _team(ctx, can)), card('How the work flows', _rules(ctx, can)), card('Days nobody works', _holidays(ctx, can)), card('Tracker statuses', statuses)]
    if can:
        first = '<button class="vh" type="submit" tabindex="-1" aria-hidden="true">Save</button>'
        save = '<div class="st-save"><button class="btn btn-primary" type="submit">Calculate again</button><p id="st-state" role="status">This plans the work again with these values. On a board of 2,000 tasks it takes a few seconds; this page comes back by itself.</p><p>%s</p></div>' % esc(KEPT)
        form = '<form class="st-form" id="st-form" method="post" action="/settings">%s%s%s</form>' % (first, ''.join(cards), save)
        live = _live(ctx, rows)
        parts.append('<div class="st-two">%s%s</div>' % (live, form) if live else form)
    else:
        parts.append(''.join(cards))
        parts.append(callout('info', 'Only the person who started the app can change these.'))
    return Page('Settings', ''.join(parts), subtitle='Who writes, who reviews, how fast and how many sessions at once; how the work flows; how the tracker is read.', active='settings')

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
