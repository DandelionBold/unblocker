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
from .plan import changes_for
from .report import esc
from .shapes import natural_key
from .web_core import Page, _working, callout, card, clip, copy_button, crumbs, date_of, dumps, empty, href, href_reviewer, href_task, idle_stretches, jira_search, keys_text, link_person, link_task, meter, month_calendar, num, pager, plan_months, review_by_another, square, stat, state_pill, state_word, stats, table, tabs, week_groups, MONTH_NAMES
CSS = '\n.pp-say{margin-bottom:0;font:var(--w-mid) var(--type-panel)/var(--lh-title) var(--serif);color:var(--ink);\n  max-width:var(--measure-lead)}\n.pp-now > * + *{margin-top:var(--sp-lg)}\n.pp-note{margin:0;font-size:var(--type-floor);color:var(--ink2);max-width:var(--measure-lead)}\n.pp-bar{display:flex;gap:var(--sp-sm);flex-wrap:wrap;align-items:center;font-size:var(--type-floor)}\n.pp-bar a{color:var(--ink2)}\n.pp-bar a[aria-current="page"]{color:var(--ink);font-weight:var(--w-bold)}\n.pp-wk + .pp-wk{margin-top:var(--sp-lg)}\n.pp-by{font-size:var(--type-floor);color:var(--ink2);white-space:nowrap}\n.tbl td .mtr{min-width:10rem}\n.pp-copy{display:flex;gap:var(--sp-sm);flex-wrap:wrap;align-items:center;font-size:var(--type-floor);\n  color:var(--ink2)}\n/* their map */\n.pp-pbs{display:flex;gap:var(--sp-xs);flex-wrap:wrap;align-items:center;margin:0 0 var(--sp-sm)}\n.pp-pb{font:var(--w-mid) var(--type-floor)/1.2 var(--sans);color:var(--ink);background:var(--card);\n  border:var(--bw-hair) solid var(--rule2);border-radius:var(--r-pill);padding:var(--sp-xs) var(--sp-sm);\n  text-decoration:none;white-space:nowrap}\n.pp-pb:hover{background:var(--sunk)}\n.pp-pb[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);color:var(--card)}\n.pp-more{display:contents}\n.pp-more > summary{font-size:var(--type-floor);color:var(--accent);cursor:pointer;padding:var(--sp-xs)}\n.pp-more[open] > summary{flex-basis:100%}\n.pp-mapw{display:flex;gap:var(--sp-lg);align-items:flex-start;flex-wrap:wrap}\n.pp-map{flex:1 1 26rem;min-width:0;max-height:30rem;overflow:auto;border:var(--bw-hair) solid var(--rule);\n  border-radius:var(--r-box);background:var(--card)}\n.pp-map svg{display:block}\n.pp-k{cursor:pointer}\n.pp-k *{pointer-events:all}\n.pp-k:focus-visible .sq{stroke:var(--accent);stroke-width:3}\nsvg.lit .pp-k:not(.on){opacity:.18}\n#pp-lines line{stroke:var(--ink2);stroke-width:1.5}\n#pp-lines line.pp-lp{stroke:var(--accent);stroke-width:2.5}\n#pp-ring{fill:none;stroke:var(--accent);stroke-width:2.5}\n.pp-card{flex:0 1 20rem;min-width:min(20rem,100%);background:var(--card);border:var(--bw-hair) solid var(--rule);\n  border-radius:var(--r-box);padding:var(--sp-m) var(--sp-lg);font-size:var(--type-floor)}\n.pp-card p{margin:0}\n.pp-card > * + *{margin-top:var(--sp-sm)}\n.pp-ct{font-weight:var(--w-mid);color:var(--ink);overflow-wrap:anywhere}\n.pp-card dl{display:grid;grid-template-columns:auto 1fr;gap:var(--sp-xs) var(--sp-sm);margin:var(--sp-sm) 0 0}\n.pp-card dt{color:var(--ink2)}\n.pp-card dd{margin:0}\n.pp-key{display:flex;gap:var(--sp-sm);flex-wrap:wrap;margin:var(--sp-sm) 0 0;font-size:var(--type-floor);color:var(--ink2)}\n.pp-key span{display:inline-flex;gap:var(--sp-xs);align-items:center}\n/* paths as lanes */\n.pp-lanes{list-style:none;margin:var(--sp-sm) 0 0;padding:0}\n.pp-lane{padding:var(--sp-m) 0;border-top:var(--bw-hair) solid var(--rule)}\n.pp-lane.on{box-shadow:inset 3px 0 0 var(--accent);padding-left:var(--sp-sm)}\n.pp-lh{display:flex;gap:var(--sp-xs) var(--sp-sm);flex-wrap:wrap;align-items:center;font-size:var(--type-floor);color:var(--ink2)}\n.pp-lh a.pp-la{font-weight:var(--w-bold);color:var(--accent)}\n.pp-lr{list-style:none;display:flex;flex-wrap:wrap;gap:var(--sp-sm) 0;margin:var(--sp-sm) 0 0;padding:0}\n.pp-lr li{display:flex;align-items:flex-start}\n.pp-lr li + li::before{content:"";width:var(--sp-sm);height:0;margin-top:7px;border-top:var(--bw-hair) solid var(--ink2)}\n.pp-lr a{display:flex;flex-direction:column;align-items:center;gap:2px;text-decoration:none;\n  font:var(--type-floor)/1.1 var(--mono);color:var(--accent);padding:0 2px}\n.pp-lr a:hover span{text-decoration:underline}\n.pp-lr svg{display:block}\n/* calendar */\n.pp-months{font-size:var(--type-floor);color:var(--ink2);margin:0 0 var(--sp-sm)}\n.pp-months a[aria-current]{font-weight:var(--w-bold);color:var(--ink)}\n.pp-day{margin-top:var(--sp-lg)}\n/* team timeline */\n.pp-tlbox{overflow-x:auto;border:var(--bw-hair) solid var(--rule);border-radius:var(--r-box);background:var(--card)}\n.pp-tl{border-collapse:separate;border-spacing:2px;font-size:var(--type-floor)}\n.pp-tl th{font-weight:var(--w-mid);color:var(--ink2);text-align:center;white-space:nowrap;padding:0 2px}\n.pp-tl th.pp-tn{position:sticky;left:0;z-index:1;background:var(--card);text-align:left;padding:0 var(--sp-sm)}\n.pp-tl th.pp-tw{text-align:left;border-left:var(--bw-hair) solid var(--rule2);padding-left:var(--sp-xs)}\n.pp-tl td{width:1.6rem;min-width:1.6rem;height:1.6rem;padding:0;text-align:center;border-radius:3px;\n  background:var(--sunk)}\n.pp-tl td a{display:block;line-height:1.6rem;color:var(--ink);text-decoration:none;font-variant-numeric:tabular-nums}\n.pp-tl td a:hover{outline:var(--bw-hair) solid var(--accent)}\n.pp-tl td.t-work{background:color-mix(in srgb,var(--good) 30%,var(--card));font-weight:var(--w-bold)}\n.pp-tl td.t-wait{background:color-mix(in srgb,var(--warn) 30%,var(--card))}\n.pp-tl td.t-off{background:repeating-linear-gradient(135deg,var(--sunk) 0 4px,transparent 4px 8px)}\n.pp-tl tr.pp-tsep th{padding-top:var(--sp-sm);text-align:left}\n.pp-tk{display:flex;gap:var(--sp-m);flex-wrap:wrap;margin:var(--sp-sm) 0 0;font-size:var(--type-floor);color:var(--ink2)}\n.pp-tk i{display:inline-block;width:1rem;height:1rem;border-radius:3px;vertical-align:-3px;margin-right:var(--sp-xs);\n  background:var(--sunk)}\n.pp-tk i.t-work{background:color-mix(in srgb,var(--good) 30%,var(--card))}\n.pp-tk i.t-wait{background:color-mix(in srgb,var(--warn) 30%,var(--card))}\n.pp-tk i.t-off{background:repeating-linear-gradient(135deg,var(--sunk) 0 4px,transparent 4px 8px);\n  border:var(--bw-hair) solid var(--rule)}\n/* pace */\n.pp-pace{margin:var(--sp-sm) 0 0;font-size:var(--type-floor);color:var(--ink2);max-width:var(--measure-lead)}\n.pp-pace b{color:var(--ink);margin-right:var(--sp-xs)}\n.pp-pad{padding:var(--sp-sm) var(--sp-md) var(--sp-sm)}\n.pc{margin:0}\n.pc-nav{display:flex;flex-wrap:wrap;align-items:center;gap:var(--sp-xs) var(--sp-sm);margin:0 0 var(--sp-sm)}\n.pc-hint{font-size:var(--type-floor);color:var(--ink2)}\n.pc-sc{overflow-x:auto;overflow-y:hidden;cursor:grab;border:var(--bw-hair) solid var(--rule);\n  border-radius:var(--r-box);background:var(--card);overscroll-behavior-x:contain}\n.pc-sc.pc-drag{cursor:grabbing;user-select:none}\n.pc-write{--pc-c:var(--accent)}\n.pc-review{--pc-c:var(--warn)}\n.pc-in{position:relative;padding:3rem 0 0;min-width:100%}\n.pc-plot{position:relative;height:11rem;border-bottom:var(--bw-hair) solid var(--rule2)}\n.pc-pr,.pc-fr{position:absolute;top:-3rem;bottom:0;left:0}\n.pc-fr{right:0}\n.pc-pr{background:var(--sunk);border-right:var(--bw-hair) solid var(--rule2)}\n.pc-pr .pc-b,.pc-pr .pc-n,.pc-fr .pc-b,.pc-fr .pc-n{position:absolute}\n.pc-rn{position:absolute;top:.3rem;left:.4rem;font:var(--w-bold) var(--type-floor)/1.2 var(--sans);\n  color:var(--ink2);white-space:nowrap}\n.pc-pr .pc-rn{white-space:normal;right:.4rem}\n.pc-fr .pc-rn{left:1.2rem;color:color-mix(in srgb,var(--pc-c) 70%,var(--ink))}\n.pc-b{bottom:0;box-sizing:border-box;border-left:2px solid transparent;background-clip:padding-box;\n  border-radius:2px 2px 0 0}\n.pc-k{background-color:var(--pc-c)}\n.pc-k.pc-d{opacity:.75}\n.pc-b.pc-0{height:2px !important;background-color:var(--rule2);opacity:1}\n.pc-b.pc-pw{background-color:color-mix(in srgb,var(--ink2) 40%,var(--card));border-left-width:4px}\n.pc-b.pc-pw.pc-pd{background-color:color-mix(in srgb,var(--ink2) 75%,var(--card))}\n.pc-b.pc-pw.pc-pd:hover{background-color:var(--ink)}\n.pc-b.pc-pw.pc-pd.pc-0{background-color:var(--rule2)}\n.pc-b.pc-cut{border-top:3px double var(--ink)}\n.pc-n{text-align:center;font:var(--w-mid) var(--type-floor)/1.1 var(--sans);color:var(--ink);\n  white-space:nowrap;font-variant-numeric:tabular-nums}\n.pc-n-cut{z-index:2}\n.pc-now{position:absolute;top:-3rem;bottom:-1.4rem;border-left:3px solid var(--ink);z-index:3}\n.pc-now span{position:absolute;top:1.5rem;left:4px;font:var(--w-bold) var(--type-floor)/1.2 var(--sans);\n  color:var(--ink);background:var(--card);padding:0 3px;white-space:nowrap}\n.pc-line{position:absolute;left:0;right:0;z-index:2;\n  border-top:var(--bw-strong) dashed color-mix(in srgb,var(--pc-c) 70%,var(--ink))}\n.pc-line span{position:absolute;font:var(--w-mid) var(--type-floor)/1.2 var(--sans);\n  color:color-mix(in srgb,var(--pc-c) 70%,var(--ink));background:var(--card);padding:0 var(--sp-xs);white-space:nowrap}\n.pc-zoom{display:flex;align-items:center;gap:var(--sp-sm);flex:1 1 20rem;max-width:32rem;\n  border:var(--bw-hair) solid var(--rule);border-radius:var(--r-box);padding:var(--sp-xs) var(--sp-sm)}\n.pc-zb{min-width:2.6rem;justify-content:center;font-weight:700;font-size:var(--type-panel)}\n.pc-zb[aria-disabled="true"]{opacity:.45;pointer-events:none}\n.pc-zs{flex:1 1 auto;min-width:0;display:flex;flex-direction:column;gap:2px}\n.pc-zr{width:100%;margin:0;accent-color:var(--accent)}\n.pc-zls{list-style:none;margin:0;padding:0;display:flex;justify-content:space-between;gap:var(--sp-xs)}\n.pc-zv{font-size:var(--type-floor);color:var(--ink2);text-decoration:none;padding:2px 0;border-bottom:2px solid transparent}\n.pc-zv:hover{color:var(--ink)}\n.pc-zv.pc-zon{color:var(--ink);font-weight:700;border-bottom-color:var(--accent)}\n.pc-key{display:flex;gap:var(--sp-xs) var(--sp-lg);flex-wrap:wrap;margin:0 0 var(--sp-sm);font-size:var(--type-floor);color:var(--ink2)}\n.pc-key span{display:inline-flex;gap:var(--sp-xs);align-items:center}\n.pc-key i{display:inline-block;width:1.1rem;height:.7rem;border-radius:2px}\n.pc-kp{background:var(--pc-c)}\n.pc-kpw{background:color-mix(in srgb,var(--ink2) 40%,var(--card));border:var(--bw-hair) solid var(--rule2)}\n.pc-key i.pc-kl{height:0;border-top:var(--bw-strong) dashed color-mix(in srgb,var(--pc-c) 70%,var(--ink));border-radius:0}\n.pc-key i.pc-kt{height:0;border-top:var(--bw-strong) dotted var(--ink);border-radius:0}\n.pc-line span.pc-up{bottom:3px}\n.pc-line span.pc-dn{top:3px}\n.pc-ax{position:relative;height:1.4rem;font-size:var(--type-floor);color:var(--ink2)}\n.pc-ax span{position:absolute;top:2px;white-space:nowrap;border-left:var(--bw-hair) solid var(--rule2);\n  padding-left:2px}\n.pc figcaption{font-size:var(--type-floor);color:var(--ink2);margin-top:var(--sp-xs)}\n.pp-part{margin:var(--sp-lg) 0 var(--sp-sm);font:var(--w-bold) var(--type-panel)/var(--lh-title) var(--serif)}\n/* the team as cards (pp-tc: the tasks page owns tc, its copy bar) */\n.pp-tcs{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(15rem,1fr));\n  gap:var(--sp-sm)}\n.pp-tc{display:flex;flex-direction:column;border:var(--bw-hair) solid var(--rule);border-radius:var(--r-box);\n  padding:var(--sp-sm) var(--sp-md);font-size:var(--type-floor)}\n.pp-tc.pp-tc-j{border-color:var(--accent);box-shadow:inset 3px 0 0 var(--accent)}\n.pp-tc p{margin:0}\n.pp-tc p + p{margin-top:var(--sp-xs)}\n.pp-tc-n{font-weight:var(--w-bold);color:var(--ink)}\n.pp-tc-r,.pp-tc-f{color:var(--ink2)}\n/* where a pace comes from: the last weeks as a strip of bars */\n.ps{display:inline-flex;align-items:flex-end;gap:2px;height:1.1rem;vertical-align:-2px;margin-left:var(--sp-xs)}\n.ps i{display:block;width:5px;min-height:2px;background:var(--accent);opacity:.6;border-radius:1px}\n.ps i:last-child{opacity:1}\n/* the coming weeks: what a row counts */\n.pp-tl th.pp-tn small{display:block;font-weight:var(--w-body);color:var(--ink2);white-space:nowrap}\n.pp-tl tr.pp-t2 th.pp-tn{padding-top:0}\n.pp-tl td.t-zero a{color:var(--ink2);font-weight:var(--w-body)}\n/* the target on the pace chart */\n.pc-line.pc-tgt{border-top-style:dotted;border-color:var(--ink)}\n.pc-line.pc-tgt span{color:var(--ink)}\n.ps.ps-r i{background:var(--warn)}\n/* how full each person\'s time is: a bar divided by kind */\n.fbs{list-style:none;margin:0;padding:0;display:grid;gap:var(--sp-sm)}\n.fbs li{display:grid;grid-template-columns:minmax(6rem,10rem) 1fr;gap:var(--sp-sm);align-items:start}\n.fb-h{margin:var(--sp-m) 0 var(--sp-xs);font:var(--w-bold) var(--type-floor)/1.2 var(--sans);color:var(--ink2)}\n.fb-n{font-size:var(--type-floor);overflow-wrap:anywhere}\n.fbw{min-width:0}\n.fb-a{display:block;text-decoration:none}\n.fb{display:flex;height:.9rem;border-radius:3px;overflow:hidden;background:var(--card);\n  border:var(--bw-hair) solid var(--rule2)}\n.fb i,.fb-key i{display:block;height:100%}\n.fb-key i{display:inline-block;width:1.1rem;height:.7rem;border-radius:2px}\n.fb-write{background:var(--accent)}\n.fb-review{background:var(--warn)}\n.fb-wait{background:repeating-linear-gradient(135deg,var(--rule2) 0 2px,transparent 2px 5px)}\n.fb-left{background:var(--card);box-shadow:inset 0 0 0 1px var(--rule2)}\n.fb-l{margin:2px 0 0;font-size:var(--type-floor);color:var(--ink2)}\n@media (max-width:40rem){.fbs li{grid-template-columns:1fr}}\n/* who is busy until when */\n.wb{position:relative;margin-top:var(--sp-md)}\n.wb-row{position:relative;height:1.3rem;font-size:var(--type-floor);color:var(--ink2)}\n.wb-row span{position:absolute;top:0;white-space:nowrap;padding-left:3px;border-left:var(--bw-hair) solid var(--rule2)}\n.wb-row span.wb-rt{transform:translateX(-100%);border-left:0;border-right:var(--bw-hair) solid var(--rule2);\n  padding:0 3px 0 0}\n.wb-row.wb-mk span{color:var(--ink);font-weight:var(--w-mid);border-color:var(--ink)}\n.wb-row.wb-now span{color:var(--accent);font-weight:var(--w-bold);border-color:var(--accent)}\n.wb-ls{position:relative;margin-top:var(--sp-xs)}\n.wb-lo{list-style:none;margin:0;padding:0}\n.wb-l + .wb-l{margin-top:var(--sp-sm)}\n.wb-h{margin:0 0 2px;font-size:var(--type-floor)}\n.wb-t{position:relative;height:2.6rem;background:var(--sunk);border-radius:3px}\n.wb-s{position:absolute;top:0;bottom:0;border-radius:3px;overflow:hidden;padding:2px var(--sp-xs);\n  font:var(--w-mid) var(--type-floor)/1.15 var(--sans);color:var(--ink);display:flex;align-items:center}\n.wb-s.wb-top{bottom:50%}.wb-s.wb-bot{top:50%}\n.wb-w{background:color-mix(in srgb,var(--good) 45%,var(--card))}\n.wb-r{background:color-mix(in srgb,var(--accent) 35%,var(--card))}\n.wb-e{background:var(--card);border:var(--bw-strong) dashed var(--warn);color:var(--ink)}\n.wb-ln{position:absolute;top:0;bottom:0;width:0;border-left:var(--bw-strong) solid var(--ink);pointer-events:none;z-index:1}\n.wb-ln.wb-lnow{border-left-color:var(--accent)}\n.wb-try{margin:var(--sp-md) 0 0;font-weight:var(--w-mid)}\n'
JS = '\n(function(){\ndocument.addEventListener("DOMContentLoaded",function(){\n  var el=document.getElementById("pp-data");\n  if(!el){return;}\n  var D=JSON.parse(el.textContent),NS="http://www.w3.org/2000/svg";\n  var svg=document.getElementById("pp-svg"),lines=document.getElementById("pp-lines"),\n      box=document.getElementById("pp-map"),cardEl=document.getElementById("pp-card"),\n      ring=document.getElementById("pp-ring");\n  var path=D.path||0,task=D.task||"",su={},k;\n  for(k in D.pl){D.pl[k].forEach(function(q){(su[q]=su[q]||[]).push(k);});}\n  function esc(t){return String(t).replace(/[&<>"]/g,function(c){\n    return {"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;"}[c];});}\n  function line(a,b,c){var A=D.t[a],B=D.t[b];if(!A||!B){return;}\n    var l=document.createElementNS(NS,"line"),h=D.sq/2;\n    l.setAttribute("x1",A[0]+D.sq);l.setAttribute("y1",A[1]+h);\n    l.setAttribute("x2",B[0]);l.setAttribute("y2",B[1]+h);\n    if(c){l.setAttribute("class",c);}lines.appendChild(l);}\n  function split(o,x){return o+" of theirs, "+x+" of other people\'s";}\n  function card(){\n    if(!cardEl){return;}\n    var t=task&&D.t[task];\n    if(!t){cardEl.innerHTML=\'<p class="pp-note">\'+esc(D.hint)+\'</p>\';return;}\n    cardEl.innerHTML=\'<p><a class="tk" href="\'+esc(t[9])+\'">\'+esc(task)+\'</a> \'+\n      \'<span class="cpw"><button class="cp" type="button" data-copy="\'+esc(task)+\n      \'" data-said="Copied \'+esc(task)+\'">Copy key</button><span class="vh" role="status" aria-live="polite"></span></span></p>\'+\n      \'<p class="pp-ct">\'+esc(t[3])+\'</p><p>\'+D.pills[t[2]]+\'</p><p>\'+esc(t[4])+\'</p>\'+\n      \'<dl><dt>Waits for</dt><dd>\'+esc(split(t[5],t[6]))+\'</dd><dt>Opens</dt><dd>\'+\n      esc(split(t[7],t[8]))+\'</dd></dl>\'+\n      \'<p><a href="\'+esc(t[9])+\'">Open the task&#8217;s page</a> &#183; \'+\n      \'<a href="#" data-close="1">Close</a></p>\';\n  }\n  function draw(){\n    var on={},i,p;\n    lines.textContent="";\n    if(path&&D.paths[path-1]){p=D.paths[path-1];\n      for(i=0;i<p.length;i++){on[p[i]]=1;if(i){line(p[i-1],p[i],"pp-lp");}}}\n    if(task&&D.t[task]){(D.pl[task]||[]).forEach(function(q){line(q,task,"");});\n      (su[task]||[]).forEach(function(s){line(task,s,"");});}\n    svg.classList.toggle("lit",!!path);\n    var ks=svg.querySelectorAll(".pp-k");\n    for(i=0;i<ks.length;i++){var kk=ks[i].getAttribute("data-key");\n      ks[i].classList.toggle("on",!!on[kk]);}\n    if(task&&D.t[task]){ring.setAttribute("x",D.t[task][0]-3);ring.setAttribute("y",D.t[task][1]-3);\n      ring.setAttribute("visibility","visible");}else{ring.setAttribute("visibility","hidden");}\n    var bs=document.querySelectorAll(".pp-pb[data-path]");\n    for(i=0;i<bs.length;i++){bs[i].setAttribute("aria-pressed",\n      (+bs[i].getAttribute("data-path")===path)?"true":"false");}\n    var ls=document.querySelectorAll(".pp-lane");\n    for(i=0;i<ls.length;i++){ls[i].classList.toggle("on",+ls[i].getAttribute("data-path")===path);}\n    if(path>10){var m=document.querySelector(".pp-more");if(m){m.open=true;}}\n    card();\n    try{var u=new URL(location.href);u.searchParams.set("tab","map");\n      if(path){u.searchParams.set("path",path);}else{u.searchParams.delete("path");}\n      if(task){u.searchParams.set("task",task);}else{u.searchParams.delete("task");}\n      u.hash="";history.replaceState(null,"",u.toString());}catch(e){}\n  }\n  function show(key){var t=D.t[key];if(!t){return;}\n    box.scrollLeft=Math.max(0,t[0]-box.clientWidth/2);box.scrollTop=Math.max(0,t[1]-box.clientHeight/2);}\n  document.addEventListener("click",function(e){\n    var a=e.target&&e.target.closest?e.target.closest("[data-path],[data-key],[data-close]"):null;\n    if(!a||!document.getElementById("pp-data")){return;}\n    if(e.target.closest(".cpw")){return;}\n    if(e.ctrlKey||e.metaKey||e.shiftKey){return;}\n    e.preventDefault();\n    if(a.hasAttribute("data-close")){task="";draw();return;}\n    var fromLane=!!a.closest(".pp-lanes");\n    if(a.hasAttribute("data-path")){var n=+a.getAttribute("data-path");\n      path=(a.classList.contains("pp-pb")&&n===path&&!a.hasAttribute("data-key"))?0:n;}\n    if(a.hasAttribute("data-key")){task=a.getAttribute("data-key");}\n    draw();\n    if(fromLane){box.scrollIntoView({block:"start"});\n      show(task||(path&&D.paths[path-1]?D.paths[path-1][0]:""));}\n    else if(!a.hasAttribute("data-key")&&path&&D.paths[path-1]){show(D.paths[path-1][0]);}\n  });\n  draw();\n  if(task){show(task);}else if(path&&D.paths[path-1]){show(D.paths[path-1][0]);}\n});\n})();\n(function(){\n/* the pace chart: open at today, drag it with the mouse (a finger scrolls it natively),\n   and the two buttons slide it to the past or to today */\ndocument.addEventListener("DOMContentLoaded",function(){\n  var scs=document.querySelectorAll(".pc-sc[data-pc]");\n  Array.prototype.forEach.call(scs,function(sc){\n    var fig0=sc.closest(".pc");\n    function nowEl(){return sc.querySelector(".pc-now");}\n    function today(){var n=nowEl();return n?Math.max(0,n.offsetLeft-24):0;}\n    sc.scrollLeft=today();\n    /* zoom: the other level waits in the figure\'s template; swap the two, keep today in place */\n    var LV=["months","weeks","days","numbers"],last=0;\n    function cur(){return fig0?fig0.getAttribute("data-level"):"days";}\n    function zoom(to){\n      if(!fig0||cur()===to||LV.indexOf(to)<0){return;}\n      var from=cur(),q=function(l){return fig0.querySelector(\'template.pc-alt[data-level="\'+l+\'"]\');};\n      var tIn=q(to),tOut=q(from),now=sc.querySelector(".pc-in");\n      if(!tIn||!tOut||!now){return;}\n      var n=nowEl(),off=n?n.offsetLeft-sc.scrollLeft:24;\n      var next=tIn.content.querySelector(".pc-in");if(!next){return;}\n      next=document.importNode(next,true);\n      tIn.content.textContent="";tOut.content.textContent="";tOut.content.appendChild(now);\n      sc.appendChild(next);\n      fig0.setAttribute("data-level",to);\n      var i=LV.indexOf(to),zr=fig0.querySelector(".pc-zr");if(zr){zr.value=i;}\n      Array.prototype.forEach.call(fig0.querySelectorAll(".pc-zv"),function(b){\n        var on=b.getAttribute("data-pc-zoom")===to;b.classList.toggle("pc-zon",on);\n        if(on){b.setAttribute("aria-current","true");}else{b.removeAttribute("aria-current");}});\n      Array.prototype.forEach.call(fig0.querySelectorAll("[data-pc-step]"),function(b){\n        var j=i+(+b.getAttribute("data-pc-step"));\n        if(j<0||j>=LV.length){b.setAttribute("aria-disabled","true");}else{b.removeAttribute("aria-disabled");}});\n      n=nowEl();sc.scrollLeft=Math.max(0,(n?n.offsetLeft:0)-off);\n    }\n    function step(d){zoom(LV[Math.max(0,Math.min(LV.length-1,LV.indexOf(cur())+d))]);}\n    Array.prototype.forEach.call(fig0?fig0.querySelectorAll("[data-pc-zoom]"):[],function(b){\n      b.addEventListener("click",function(e){e.preventDefault();zoom(b.getAttribute("data-pc-zoom"));});});\n    Array.prototype.forEach.call(fig0?fig0.querySelectorAll("[data-pc-step]"):[],function(b){\n      b.addEventListener("click",function(e){e.preventDefault();step(+b.getAttribute("data-pc-step"));});});\n    var zr0=fig0?fig0.querySelector(".pc-zr"):null;\n    if(zr0){zr0.hidden=false;zr0.addEventListener("input",function(){zoom(LV[+zr0.value]);});}\n    sc.addEventListener("wheel",function(e){\n      if(!e.ctrlKey||!e.deltaY){return;}\n      e.preventDefault();var t=Date.now();if(t-last<250){return;}last=t;step(e.deltaY<0?1:-1);},{passive:false});\n    var down=false,x0=0,s0=0,moved=false;\n    sc.addEventListener("pointerdown",function(e){\n      if(e.pointerType!=="mouse"||e.button!==0){return;}\n      down=true;moved=false;x0=e.clientX;s0=sc.scrollLeft;sc.classList.add("pc-drag");});\n    sc.addEventListener("pointermove",function(e){\n      if(!down){return;}if(Math.abs(e.clientX-x0)>3){moved=true;}\n      sc.scrollLeft=s0-(e.clientX-x0);});\n    function up(){down=false;sc.classList.remove("pc-drag");}\n    sc.addEventListener("pointerup",up);sc.addEventListener("pointerleave",up);\n    sc.addEventListener("click",function(e){if(moved){e.preventDefault();moved=false;}},true);\n    var fig=sc.closest(".pc");\n    Array.prototype.forEach.call(fig?fig.querySelectorAll("[data-pc-go]"):[],function(b){\n      b.addEventListener("click",function(e){e.preventDefault();\n        var to=b.getAttribute("data-pc-go")==="past"?0:today();\n        try{sc.scrollTo({left:to,behavior:"smooth"});}catch(err){sc.scrollLeft=to;}});});\n  });\n});\n})();\n'
TABS = [('now', 'Now'), ('next', 'Next'), ('waiting', 'Waiting'), ('hours', 'Hour by hour'), ('map', 'Map and paths'), ('calendar', 'Calendar'), ('pace', 'Pace')]
MAP_CELL, MAP_SQ, MAP_PAD = (22, 14, 10)
PATH_BUTTONS = 10
LANES_PAGE = 20
TL_WEEKS = 6
NEXT_ROWS = 10
WEEKS = 4
CUT = 60
_TIME = re.compile('\\s+\\d{1,2}:\\d{2}\\s*[AP]M\\s*$')

def _day(text):
    return _TIME.sub('', text or '')

def _count(n, word, many=None):
    return '%s %s' % (num(n), word if n == 1 else many or word + 's')

def _sched(ctx):
    return ctx.plan.get('schedule') or {}

def _owner(ctx, k):
    return ((_sched(ctx).get('tasks') or {}).get(k) or {}).get('owner')

def _start(ctx, k):
    return (_sched(ctx).get('tasks') or {}).get(k) or {}

def _title(ctx, k):
    return (ctx.plan['graph']['tasks'].get(k) or {}).get('title') or ''

def _mine(ctx, pid):

    def make():
        path = (_sched(ctx).get('developers') or {}).get(pid, {}).get('path') or []
        at = {k: i for i, k in enumerate(path)}
        keys = [k for k in ctx.open if _owner(ctx, k) == pid]
        keys.sort(key=lambda k: (at.get(k, 1 << 30), natural_key(k)))
        by = {'ready': [], 'doing': [], 'review': [], 'waiting': []}
        for k in keys:
            by.setdefault(ctx.states[k], []).append(k)
        return (keys, by)
    return ctx.memo('pp-mine:' + pid, make)

def _paths(ctx, pid):
    return [(i, p) for i, (who, p) in enumerate(brief.team_paths(ctx.plan, ctx.people)) if who == pid]

def _next_new(ctx, pid):
    path = (_sched(ctx).get('developers') or {}).get(pid, {}).get('path') or []
    for k in path:
        if k in ctx.open and ctx.states.get(k) in ('ready', 'waiting'):
            return k
    return None

def _before(ctx, pid, k):
    out = {}
    for q in sorted(ctx.plan['graph']['tasks'][k].get('preds') or [], key=natural_key):
        if q not in ctx.open:
            continue
        if ctx.states.get(q) == 'review':
            kind = 'review'
        else:
            who = _owner(ctx, q)
            kind = 'own' if who == pid else who or ''
        out.setdefault(kind, []).append(q)
    return out

def _kinds(before):
    others = sorted((k for k in before if k not in ('review', 'own')), key=natural_key)
    return [k for k in ['review'] + others + ['own'] if k in before]

def _wait_html(ctx, pid, k):
    before = _before(ctx, pid, k)
    if not before:
        return 'waits for nothing'
    total = sum((len(v) for v in before.values()))
    bits = []
    for kind in _kinds(before):
        keys = before[kind]
        first = link_task(keys[0]) + (' and %s more' % num(len(keys) - 1) if len(keys) > 1 else '')
        if kind == 'review':
            bits.append('%s in review (%s)' % (num(len(keys)), first))
        elif kind == 'own':
            bits.append('%s of their own (%s)' % (num(len(keys)), first))
        elif kind:
            bits.append("%s of %s's (%s)" % (num(len(keys)), esc(kind), first))
        else:
            bits.append('%s nobody holds (%s)' % (num(len(keys)), first))
    return 'waits for %s: %s' % (_count(total, 'task'), ', '.join(bits))

def _why_words(ctx, pid, k):
    before = _before(ctx, pid, k)
    if 'review' in before:
        return 'once code in review is merged'
    others = [p for p in _kinds(before) if p not in ('review', 'own') and p]
    if others:
        return 'once %s finish%s the work it waits for' % (' and '.join(others), 'es' if len(others) == 1 else '')
    if 'own' in before:
        return 'after their own earlier work'
    return ''

def _by(ctx, pid, k):
    who = (ctx.plan['graph']['tasks'].get(k) or {}).get('assignee')
    if who == pid:
        return '<span class="pp-by">Tracker</span>'
    if who:
        return '<span class="pp-by">Plan (tracker: %s)</span>' % esc(who)
    return '<span class="pp-by">Plan&#8217;s pick</span>'

def _figures(ctx, pid):
    keys, by = _mine(ctx, pid)
    return {'held': len(keys), 'doing': len(by['doing']), 'review': len(by['review']), 'ready': len(by['ready']), 'waiting': len(by['waiting'])}

def _reviews(ctx, pid):
    if pid not in (_sched(ctx).get('reviewers') or {}):
        return []
    from .web_reviewers import review_facts
    facts = ctx.memo('reviewers.facts', lambda: review_facts(ctx.plan, ctx.states, ctx.open))
    return facts.get(pid) or []

def _both(ctx, pid):
    return pid in ctx.people.devs and is_joker(ctx.people, pid) and (pid in (_sched(ctx).get('reviewers') or {}))

def _today(ctx):
    days = (ctx.plan.get('axis') or {}).get('days') or []
    return days[0]['date'] if days else None

def _reviews_on(ctx, pid, iso):
    return [r for r in _reviews(ctx, pid) if date_of(ctx.plan, r['start']) == iso]

def people_page(ctx):
    people = ctx.people
    sub = 'What each person does, and what holds them.'
    if not people.devs:
        return Page('People', empty('No developer is in this plan', 'Add the developers on the settings page and the plan is made again with them.', '<a class="btn" href="%s">Open settings</a>' % href('/settings')), subtitle=sub, active='people')
    rows = []
    free = 0
    for pid in people.devs:
        f = _figures(ctx, pid)
        free += f['ready']
        nxt = _next_new(ctx, pid)
        when = esc(_day(_start(ctx, nxt).get('start_text'))) if nxt else 'Nothing new planned'
        rows.append([link_person(people, pid), num(f['held']), num(f['doing']), num(f['review']), num(f['ready']), num(f['waiting']), num(len(_paths(ctx, pid))), when])
    total_open = sum((_figures(ctx, p)['held'] for p in people.devs))
    say = "%s of the team's %s can start now." % (_count(free, 'task'), _count(total_open, 'task')) if free else 'Nobody can start a new task now: every open task waits for another.'
    body = ['<p class="pp-say">%s</p>' % esc(say), _busy_until(ctx), _full_block(ctx), _team_cards(ctx), _timeline(ctx), table('One row per developer. The counts are the tasks the plan gives them.', ['Person', 'Tasks', 'Started', 'In review', 'Can start', 'Blocked', 'Paths', 'Next new task starts'], rows, num=(1, 2, 3, 4, 5, 6))]
    return Page('People', ''.join(body), subtitle=sub, active='people')

def _review_words(ctx, pid):
    rows = _reviews(ctx, pid)
    if not rows:
        return ''
    today = len(_reviews_on(ctx, pid, _today(ctx)))
    last = _day(rows[-1].get('end_text'))
    return '%s %s in all%s.' % ('Today they pass %s;' % _count(today, 'review') if today else 'They pass no review today;', num(len(rows)), ', the last done %s' % last if last else '')

def _headline(ctx, pid):
    f = _figures(ctx, pid)
    if _both(ctx, pid) and _reviews(ctx, pid):
        said = _review_words(ctx, pid)
        if not f['held']:
            return 'They write nothing in this plan: reviews come first and fill their days. ' + said
        return said + ' ' + _task_headline(ctx, pid, f)
    return _task_headline(ctx, pid, f)

def _task_headline(ctx, pid, f):
    if not f['held']:
        return 'The plan gives them no open task.'
    if f['ready']:
        out = '%s can start now.' % _count(f['ready'], 'task')
        if f['doing']:
            out += ' They have %s started.' % num(f['doing'])
        return out
    lead = "Nothing new can start after today's tasks." if f['doing'] else 'Nothing of theirs can start now.'
    nxt = _next_new(ctx, pid)
    if not nxt:
        return lead + ' Everything else of theirs is started or in review.'
    when = _start(ctx, nxt).get('start_text')
    why = _why_words(ctx, pid, nxt)
    if not when:
        return lead
    return '%s Their next start is %s%s.' % (lead, _day(when), ', ' + why if why else '')

def _task_rows(ctx, pid, keys, pill=True):
    rows = []
    for k in keys:
        row = [link_task(k, _title(ctx, k), CUT)]
        if pill:
            row.append(state_pill(ctx.states[k]))
        rows.append(row + [_by(ctx, pid, k)])
    return rows
NOW_ROWS = 10

def _their_reviews_now(ctx, pid):
    rows = _reviews(ctx, pid)
    if not (_both(ctx, pid) and rows):
        return ''
    from .web_reviewers import _tab_now as reviews_now
    return reviews_now(ctx, pid, rows, '/reviewers/' + pid)

def _tab_now(ctx, pid):
    _keys, by = _mine(ctx, pid)
    parts = [_their_reviews_now(ctx, pid)]
    if not _keys and parts[0]:
        parts.append('<p class="pp-note">The plan gives them no task to write: every day goes to reviews.</p>')
        return '<div class="pp-now">%s</div>' % ''.join(parts)
    for state, word, none in (('doing', 'Started', 'Nothing of theirs is started.'), ('review', 'In review', 'Nothing of theirs waits for a reviewer.'), ('ready', 'Can start now', 'Nothing of theirs can start now. The waiting tab says what holds them.')):
        keys = by[state]
        inner = table('%s: %s' % (word, _count(len(keys), 'task')), ['Task', 'Theirs by'], _task_rows(ctx, pid, keys[:NOW_ROWS], pill=False), wrap=(0,), hide_caption=True, empty_html='<p class="pp-note" style="padding:var(--sp-lg)">%s</p>' % esc(none))
        more = '<a href="%s">See all %s</a>' % (href('/tasks', who=pid, state=state), num(len(keys))) if len(keys) > NOW_ROWS else ''
        foot = "The first %s in the plan's order." % num(NOW_ROWS) if more else ''
        parts.append(card('%s (%s)' % (word, num(len(keys))), inner, actions=more, foot=foot, flush=True))
    return '<div class="pp-now">%s</div>' % ''.join(parts)

def _tab_next(ctx, pid):
    path = (_sched(ctx).get('developers') or {}).get(pid, {}).get('path') or []
    keys = [k for k in path if k in ctx.open][:NEXT_ROWS]
    all_link = '<a href="%s">See all of theirs on the tasks page</a>' % href('/tasks', who=pid)
    revs = _next_reviews(ctx, pid)
    if revs and (not keys):
        return revs + '<p class="pp-note">The plan gives them no task to write.</p>'
    if not keys:
        return empty('The plan gives them nothing next', 'Every task of theirs is finished, or none was given to them.', all_link)
    rows = []
    for k in keys:
        s = _start(ctx, k)
        rows.append([link_task(k, _title(ctx, k), CUT), esc(_day(s.get('start_text'))) or '', state_pill(ctx.states[k]), _wait_html(ctx, pid, k), _by(ctx, pid, k)])
    copy = '<p class="pp-copy">%s %s</p>' % (copy_button(_next_text(ctx, pid), 'Copy their next %s' % num(len(keys)), 'Copied their next %s' % num(len(keys))), copy_button(jira_search(keys), 'Copy as a tracker search', 'Copied the tracker search'))
    return revs + copy + card("Their next %s, in the plan's order" % _count(len(keys), 'task'), table("Their next tasks in the plan's order", ['Task', 'Planned start', 'State', 'Waits for', 'Theirs by'], rows, wrap=(0, 3), hide_caption=True), actions=all_link, flush=True)

def _next_reviews(ctx, pid):
    if not _both(ctx, pid):
        return ''
    today = _today(ctx)
    rows = [r for r in _reviews(ctx, pid) if date_of(ctx.plan, r['start']) != today][:NEXT_ROWS]
    if not rows:
        return ''
    graph = ctx.plan['graph']['tasks']
    cells = [[esc(r['start_text']) or num(None), link_task(r['key'], (graph.get(r['key']) or {}).get('title'), CUT), link_person(ctx.people, r['author']) if r['author'] else 'nobody named'] for r in rows]
    return card('Their next %s after today' % _count(len(rows), 'review'), table('Their next reviews in order', ['Starts', 'Task', 'Whose code'], cells, wrap=(1,), hide_caption=True), actions='<a href="%s">Their whole review queue</a>' % href('/reviewers/' + pid, tab='queue'), flush=True)

def _next_keys(ctx, pid):
    path = (_sched(ctx).get('developers') or {}).get(pid, {}).get('path') or []
    return [k for k in path if k in ctx.open][:NEXT_ROWS]

def _next_text(ctx, pid):
    return keys_text(ctx.plan, _next_keys(ctx, pid))

def _tab_waiting(ctx, pid):
    _keys, by = _mine(ctx, pid)
    blocked = by['waiting']
    if not blocked and _both(ctx, pid) and _reviews(ctx, pid):
        from .web_reviewers import held_reviews
        held = held_reviews(ctx.plan, _reviews(ctx, pid))
        return empty('No task of theirs is blocked', 'They write %s. Of their reviews, %s wait for a merge before them.' % ('nothing in this plan' if not _keys else 'no blocked task', num(len(held))), '<a href="%s">See the reviews that wait</a>' % href('/reviewers/' + pid, tab='held'))
    if not blocked:
        return empty('Nothing of theirs is blocked', 'Every open task of theirs is started, in review or can start now.', '<a href="%s">See what they can start</a>' % href('/people/' + pid, tab='now'))
    counts = {}
    for k in blocked:
        for kind in _before(ctx, pid, k):
            counts[kind] = counts.get(kind, 0) + 1
    order = sorted(counts, key=lambda c: (-counts[c], 0 if c == 'review' else 2 if c == 'own' else 1, natural_key(c)))
    total = len(blocked)
    rows = []
    for c in order:
        if c == 'review':
            who = 'Code in review <a href="%s">(the queue)</a>' % href('/reviews')
        elif c == 'own':
            who = 'Their own earlier work'
        elif c:
            who = "%s's work" % link_person(ctx.people, c)
        else:
            who = 'Work the plan gives nobody'
        rows.append([who, num(counts[c]), meter(counts[c], total, '%s of %s blocked' % (num(counts[c]), num(total)))])
    top = order[0]
    what = {'review': 'code in review', 'own': 'their own earlier work', '': 'work the plan gives nobody'}.get(top, "%s's work" % top)
    lead = 'What holds them most is %s: %s of their %s blocked tasks wait for it.' % (what, num(counts[top]), num(total))
    return '<p class="pp-say">%s</p>' % esc(lead) + card('What their %s blocked tasks wait for' % num(total), table('What stands directly before their blocked tasks', ['Waiting on', 'Tasks', 'Share of their blocked tasks'], rows, num=(1,), hide_caption=True), foot='A task with several kinds of work before it counts once under each, so the rows can add up to more than %s.' % num(total), flush=True)

def _their_paths(ctx, pid):
    return [p for _i, p in _paths(ctx, pid)]

def _open_links(ctx, k, side):
    return sorted((q for q in ctx.plan['graph']['tasks'][k].get(side) or [] if q in ctx.open), key=natural_key)

def _split(ctx, pid, keys):
    own = sum((1 for q in keys if _owner(ctx, q) == pid))
    return (own, len(keys) - own)

def _layout(ctx, pid):

    def make():
        keys, _by = _mine(ctx, pid)
        graph = ctx.plan['graph']['tasks']
        levels = sorted({graph[k].get('level') or 0 for k in keys})
        col = {lv: i for i, lv in enumerate(levels)}
        rows, pos = ({}, {})
        for k in keys:
            c = col[graph[k].get('level') or 0]
            r = rows.get(c, 0)
            rows[c] = r + 1
            pos[k] = (MAP_PAD + c * MAP_CELL, MAP_PAD + r * MAP_CELL)
        w = MAP_PAD * 2 + max(1, len(levels)) * MAP_CELL - (MAP_CELL - MAP_SQ)
        h = MAP_PAD * 2 + max([1] + list(rows.values())) * MAP_CELL - (MAP_CELL - MAP_SQ)
        return (pos, w, h)
    return ctx.memo('pp-layout:' + pid, make)

def _why_sentence(ctx, pid, k):
    st = ctx.states.get(k)
    if st == 'ready':
        said = 'Everything before it is merged, so they can start it now.'
    elif st == 'doing':
        said = 'They have started it.'
    elif st == 'review':
        said = 'Their code for it is in review.'
    else:
        why = _why_words(ctx, pid, k)
        said = 'Blocked: it can start %s.' % why if why else 'Blocked by work before it.'
    other = review_by_another(ctx.plan, k)
    return '%s %s' % (said, other) if other else said

def _map_href(pid, path=None, task=None, **query):
    return href(_base(pid), tab='map', path=str(path) if path else None, task=task, **query)

def _base(pid):
    return '/people/' + pid

def _pick(ctx, pid):
    paths = _their_paths(ctx, pid)
    raw = ctx.query.get('path') or ''
    n = int(raw) if raw.isdigit() and 1 <= int(raw) <= len(paths) else 0
    pos = _layout(ctx, pid)[0]
    task = ctx.query.get('task') or ''
    return (n, task if task in pos else '')

def _task_card(ctx, pid, k):
    if not k:
        return '<p class="pp-note">%s</p>' % esc(_HINT)
    graph = ctx.plan['graph']['tasks']
    wo, wx = _split(ctx, pid, _open_links(ctx, k, 'preds'))
    oo, ox = _split(ctx, pid, _open_links(ctx, k, 'succs'))
    return '<p>%s %s</p><p class="pp-ct">%s</p><p>%s</p><p>%s</p><dl><dt>Waits for</dt><dd>%s of theirs, %s of other people&#8217;s</dd><dt>Opens</dt><dd>%s of theirs, %s of other people&#8217;s</dd></dl><p><a href="%s">Open the task&#8217;s page</a> &#183; <a href="%s" data-close="1">Close</a></p>' % (link_task(k), copy_button(k, 'Copy key', 'Copied ' + k), esc(clip(graph[k].get('title') or '', 200)), state_pill(ctx.states.get(k)), esc(_why_sentence(ctx, pid, k)), num(wo), num(wx), num(oo), num(ox), href_task(k), _map_href(pid, ctx.query.get('path') or None))
_HINT = 'Press a square to see the task: what it waits for and what it opens.'

def _square_key():
    return '<p class="pp-key">%s</p>' % ''.join(('<span><svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">%s</svg>%s</span>' % (square(s, 0, 0, 12), esc(state_word(s))) for s in ('ready', 'doing', 'review', 'waiting')))

def _map_block(ctx, pid):
    keys, _by = _mine(ctx, pid)
    pos, w, h = _layout(ctx, pid)
    paths = _their_paths(ctx, pid)
    lit, sel = _pick(ctx, pid)
    graph = ctx.plan['graph']['tasks']
    on = set(paths[lit - 1]) if lit else set()
    half = MAP_SQ / 2

    def seg(a, b, cls=''):
        (x1, y1), (x2, y2) = (pos[a], pos[b])
        return '<line x1="%d" y1="%g" x2="%d" y2="%g"%s/>' % (x1 + MAP_SQ, y1 + half, x2, y2 + half, ' class="%s"' % cls if cls else '')
    lines = []
    if lit:
        p = paths[lit - 1]
        lines += [seg(p[i - 1], p[i], 'pp-lp') for i in range(1, len(p))]
    own_preds = {k: [q for q in _open_links(ctx, k, 'preds') if q in pos] for k in keys}
    if sel:
        lines += [seg(q, sel) for q in own_preds[sel]]
        lines += [seg(sel, s) for s in _open_links(ctx, sel, 'succs') if s in pos]
    sq = []
    for k in keys:
        x, y = pos[k]
        cls = 'pp-k' + (' on' if k in on else '')
        sq.append('<a class="%s" href="%s" data-key="%s" aria-label="%s">%s</a>' % (cls, _map_href(pid, lit or None, k), esc(k), esc('%s, %s' % (k, state_word(ctx.states.get(k)))), square(ctx.states.get(k), x, y, MAP_SQ, label='%s %s' % (k, clip(graph[k].get('title') or '', 80)))))
    rx, ry = pos[sel] if sel else (0, 0)
    svg = '<svg id="pp-svg" class="%s" width="%d" height="%d" viewBox="0 0 %d %d" role="group" aria-label="Their %s as squares"><g id="pp-lines">%s</g>%s<rect id="pp-ring" x="%d" y="%d" width="%d" height="%d" rx="3" visibility="%s"/></svg>' % ('lit' if lit else '', w, h, w, h, esc(_count(len(keys), 'open task')), ''.join(lines), ''.join(sq), rx - 3, ry - 3, MAP_SQ + 6, MAP_SQ + 6, 'visible' if sel else 'hidden')

    def button(n, p):
        return '<a class="pp-pb" href="%s" data-path="%d" aria-pressed="%s">Path %s &#183; %s</a>' % (_map_href(pid, n, sel or None), n, 'true' if n == lit else 'false', num(n), esc(_count(len(p), 'task')))
    btns = [button(n, p) for n, p in enumerate(paths, 1)]
    bar = ''
    if btns:
        more = ''
        if len(btns) > PATH_BUTTONS:
            more = '<details class="pp-more"%s><summary>Show all %s paths</summary>%s</details>' % (' open' if lit > PATH_BUTTONS else '', num(len(btns)), ''.join(btns[PATH_BUTTONS:]))
        bar = '<div class="pp-pbs" role="group" aria-label="Light one path">%s%s%s</div>' % (''.join(btns[:PATH_BUTTONS]), more, ' <a class="pp-pb" href="%s">Light none</a>' % _map_href(pid, None, sel or None) if lit else '')
    data = {'sq': MAP_SQ, 'path': lit, 'task': sel, 'hint': _HINT, 'paths': paths, 'pills': {s: state_pill(s) for s in ('ready', 'doing', 'review', 'waiting')}, 'pl': {k: v for k, v in own_preds.items() if v}, 't': {}}
    for k in keys:
        wo, wx = _split(ctx, pid, _open_links(ctx, k, 'preds'))
        oo, ox = _split(ctx, pid, _open_links(ctx, k, 'succs'))
        x, y = pos[k]
        st = ctx.states.get(k)
        data['t'][k] = [x, y, st if st in data['pills'] else 'waiting', clip(graph[k].get('title') or '', 200), _why_sentence(ctx, pid, k), wo, wx, oo, ox, href_task(k)]
    blob = dumps(data).replace('</', '<\\/')
    lead = '<p class="pp-note">Their %s, left to right by how much comes before each, in the plan&#8217;s order down each column. Light a path to see it run; press a square to see the task.</p>' % esc(_count(len(keys), 'open task'))
    return '%s%s%s<div class="pp-mapw"><div class="pp-map" id="pp-map" tabindex="0" role="region" aria-label="Their map">%s</div><div class="pp-card" id="pp-card" aria-live="polite">%s</div></div>%s<script type="application/json" id="pp-data">%s</script>' % (lead, bar, '', svg, _task_card(ctx, pid, sel), _square_key(), blob)

def _lane(ctx, pid, n, path, lit):
    first = _start(ctx, path[0])
    off, others = brief.path_waits(ctx.plan, pid, path, ctx.open)
    when = _day(first.get('start_text')) or {'doing': 'Started', 'review': 'In review'}.get(ctx.states.get(path[0]), 'not planned')
    items = []
    for k in path:
        items.append('<li><a href="%s#pp-map" data-path="%d" data-key="%s" title="%s"><svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">%s</svg><span>%s</span></a></li>' % (_map_href(pid, n, k), n, esc(k), esc('%s %s' % (k, clip(_title(ctx, k), 80))), square(ctx.states.get(k), 0, 0, 14), esc(k)))
    return '<li class="pp-lane%s" data-path="%d"><div class="pp-lh"><a class="pp-la" href="%s#pp-map" data-path="%d">Path %s</a><span>%s</span><span>first starts %s</span><span>%s</span>%s%s</div><ol class="pp-lr" aria-label="Path %s in order">%s</ol></li>' % (' on' if n == lit else '', n, _map_href(pid, n), n, num(n), esc(_count(len(path), 'task')), esc(when), esc(brief._wait_words(off, others)), copy_button(' '.join(path), 'Copy keys', 'Copied the keys of path %d' % n), copy_button(jira_search(path), 'Copy tracker search', 'Copied the tracker search'), num(n), ''.join(items))

def _lanes_block(ctx, pid):
    paths = _their_paths(ctx, pid)
    lit, _sel = _pick(ctx, pid)
    base = _base(pid)
    sort = ctx.query.get('sort') if ctx.query.get('sort') in ('soonest', 'longest', 'blocked') else 'soonest'
    only = ctx.query.get('start') == '1'
    rows = []
    for n, path in enumerate(paths, 1):
        if only and ctx.states.get(path[0]) not in ('ready', 'doing'):
            continue
        first = _start(ctx, path[0])
        blocked = sum((1 for k in path if ctx.states.get(k) == 'waiting'))
        rows.append((n, path, first, blocked))
    keyf = {'soonest': lambda r: (r[2].get('start') if r[2].get('start') is not None else 1 << 40, r[0]), 'longest': lambda r: (-len(r[1]), r[0]), 'blocked': lambda r: (-r[3], r[0])}[sort]
    rows.sort(key=keyf)
    raw = ctx.query.get('page') or ''
    pages = max(1, -(-len(rows) // LANES_PAGE))
    page = min(int(raw), pages) if raw.isdigit() and int(raw) >= 1 else 1
    shown = rows[(page - 1) * LANES_PAGE:page * LANES_PAGE]
    links = []
    keep = {'path': str(lit) if lit else None}
    for sid, word in (('soonest', 'Soonest first'), ('longest', 'Longest first'), ('blocked', 'Most blocked first')):
        cur = ' aria-current="page"' if sid == sort else ''
        links.append('<a href="%s"%s>%s</a>' % (href(base, tab='map', sort=sid, start='1' if only else None, **keep), cur, word))
    links.append('<a href="%s"%s>%s</a>' % (href(base, tab='map', sort=sort, start=None if only else '1', **keep), ' aria-current="page"' if only else '', 'Show every path' if only else 'Only paths that can start'))
    bar = '<nav class="pp-bar" aria-label="Sort and filter the paths">%s</nav>' % ' · '.join(links)
    if not rows:
        body = empty('No path of theirs can start now', 'The first task of each path waits for other work.', '<a href="%s">Show every path</a>' % href(base, tab='map', sort=sort))
    else:
        body = '<ol class="pp-lanes">%s</ol>' % ''.join((_lane(ctx, pid, n, p, lit) for n, p, _f, _b in shown))
    foot = pager(page, pages, '/people/' + pid, len(rows), 'paths', tab='map', sort=sort, start='1' if only else None) if not lit else _pager_lit(page, pages, pid, len(rows), sort, only, lit)
    note = '<p class="pp-note">A path is a run of their own tasks where each waits for the one before, so they can work straight down it. Press a path to light it on the map.</p>'
    return card('Their %s as lanes' % _count(len(paths), 'path'), note + bar + body + foot)

def _pager_lit(page, pages, pid, total, sort, only, lit):
    if pages <= 1:
        return ''

    def to(n, word, rel):
        if n < 1 or n > pages:
            return '<span class="pg-x" aria-disabled="true">%s</span>' % word
        return '<a class="pg-a" rel="%s" href="%s">%s</a>' % (rel, href(_base(pid), tab='map', sort=sort, start='1' if only else None, path=str(lit), page=str(n)), word)
    return '<nav class="pg" aria-label="Pages">%s<span class="pg-n">Page %s of %s · %s paths</span>%s</nav>' % (to(page - 1, 'Previous', 'prev'), num(page), num(pages), num(total), to(page + 1, 'Next', 'next'))

def _tab_map(ctx, pid):
    keys, _by = _mine(ctx, pid)
    if not keys and _both(ctx, pid) and _reviews(ctx, pid):
        return empty('They write nothing, so no task of theirs is drawn', 'Their days go to %s. Their reviews are drawn in order on their review map.' % _count(len(_reviews(ctx, pid)), 'review'), '<a href="%s">Open their review map</a>' % href('/reviewers/' + pid, tab='queue'))
    if not keys:
        return empty('The plan gives them no open task', 'There is nothing of theirs to draw.', '<a href="%s">See every task</a>' % href('/tasks'))
    out = card('Their map', _map_block(ctx, pid))
    if _their_paths(ctx, pid):
        out += _lanes_block(ctx, pid)
    else:
        out += '<p class="pp-note">No task of theirs waits for another task of theirs, so they have no path: each is taken on its own.</p>'
    return out
_CLOCK = re.compile('(\\d{1,2}:\\d{2}\\s*[AP]M)\\s*$')

def _starts(ctx, pid):

    def make():
        pieces = (_sched(ctx).get('developers') or {}).get(pid, {}).get('pieces') or []
        out, seen = ({}, set())
        for pc in sorted(pieces, key=lambda p: (p.get('start', 0), natural_key(p.get('task') or ''))):
            k = pc.get('task')
            if not k or k in seen or (not isinstance(pc.get('start'), (int, float))):
                continue
            seen.add(k)
            d = date_of(ctx.plan, pc['start'])
            if d:
                out.setdefault(d, []).append((k, pc))
        return out
    return ctx.memo('pp-starts:' + pid, make)

def _idle_days(ctx, pid):

    def make():
        axis = ctx.plan.get('axis') or {}
        per_day = axis.get('minutes_per_day')
        if not per_day:
            return {}
        starts = _starts(ctx, pid)
        pieces = (_sched(ctx).get('developers') or {}).get(pid, {}).get('pieces') or []
        at = {}
        for pc in pieces:
            if isinstance(pc.get('start'), int) and pc['start'] not in at:
                at[pc['start']] = pc.get('task')
        out = {}
        for a, b in idle_stretches(ctx.plan, pid):
            k = at.get(b)
            held = bool(k and k in ctx.open and ('review' in _before(ctx, pid, k)))
            note = 'waiting for review' if held else 'waiting: none of theirs can start yet'
            for i in range(a // per_day, b // per_day + 1):
                d = date_of(ctx.plan, i * per_day)
                if d and d not in starts:
                    out.setdefault(d, note)
        return out
    return ctx.memo('pp-idle:' + pid, make)

def _time_of_text(text):
    m = _CLOCK.search(text or '')
    return m.group(1) if m else ''

def _month_name(m):
    return '%s %s' % (MONTH_NAMES[int(m[5:7]) - 1], m[:4])

def _tab_calendar(ctx, pid):
    plan = ctx.plan
    days_ax = (plan.get('axis') or {}).get('days') or []
    if not days_ax:
        return empty('The plan has no calendar', 'Give the plan a start date on the settings page and each task gets its day.', '<a href="%s">Open settings</a>' % href('/settings'))
    starts, idle = (_starts(ctx, pid), _idle_days(ctx, pid))
    revd = {}
    if _both(ctx, pid):
        for r in _reviews(ctx, pid):
            d = date_of(plan, r['start'])
            if d:
                revd.setdefault(d, []).append(r)
    base = _base(pid)
    raw = ctx.query.get('month') or ''
    month = raw if re.match('^\\d{4}-(0[1-9]|1[0-2])$', raw) else days_ax[0]['date'][:7]
    days = {}
    for d, note in idle.items():
        if d.startswith(month) and d not in revd:
            days[d] = {'items': [], 'note': note, 'kind': 'wait'}
    for d in sorted(set(starts) | set(revd)):
        if d.startswith(month):
            items = [link_task(k) for k, _pc in starts.get(d, [])]
            if d in revd:
                items.insert(0, '<span class="pp-by">%s</span>' % esc(_count(len(revd[d]), 'review')))
            days[d] = {'items': items, 'note': '', 'kind': 'work'}
    day = ctx.query.get('day') or ''
    if not (day.startswith(month) and re.match('^\\d{4}-\\d{2}-\\d{2}$', day)):
        day = next((d for d in sorted(days) if days[d]['kind'] == 'work'), '')
    counts, rcounts = ({}, {})
    for d, got in starts.items():
        counts[d[:7]] = counts.get(d[:7], 0) + len(got)
    for d, got in revd.items():
        rcounts[d[:7]] = rcounts.get(d[:7], 0) + len(got)

    def both(m):
        bits = ([_count(rcounts[m], 'review')] if rcounts.get(m) else []) + ([_count(counts[m], 'task')] if counts.get(m) else [])
        return ', '.join(bits)
    any_m = set(counts) | set(rcounts)
    have = [m for m in plan_months(plan) if m in any_m]
    have += sorted((m for m in any_m if m not in have))
    months = ' · '.join(('<a href="%s"%s>%s (%s)</a>' % (href(base, tab='calendar', month=m), ' aria-current="page"' if m == month else '', esc(_month_name(m)), esc(both(m)) if revd else num(counts[m])) for m in have))
    if rcounts.get(month):
        lead = 'In %s they pass %s and start %s.' % (_month_name(month), _count(rcounts[month], 'review'), _count(counts.get(month, 0), 'task'))
    elif counts.get(month):
        lead = '%s of theirs start in %s.' % (_count(counts[month], 'task'), _month_name(month))
    else:
        lead = 'Nothing of theirs starts in %s.' % _month_name(month)
    head = '<p class="pp-say">%s</p><p class="pp-months">%s</p>' % (esc(lead), 'Months with work: ' + months if months else 'The plan starts nothing of theirs in any month.')
    grid = month_calendar(month, days, base, day or None, plan=plan, label='Their %s' % _month_name(month), tab='calendar')
    detail = ''
    if day and revd.get(day):
        rs = revd[day]
        graph = plan['graph']['tasks']
        said = date.fromisoformat(day).strftime('%a %d %b %Y').replace(' 0', ' ')
        cells = [[esc(_time_of_text(r['start_text'])), link_task(r['key'], (graph.get(r['key']) or {}).get('title'), CUT), link_person(ctx.people, r['author']) if r['author'] else 'nobody named'] for r in rs]
        detail = card('%s: %s to pass' % (said, _count(len(rs), 'review')), table('Their reviews on %s' % said, ['Starts', 'Task', 'Whose code'], cells, wrap=(1,), hide_caption=True), actions=copy_button(keys_text(plan, [r['key'] for r in rs]), 'Copy these keys'), flush=True)
    if day:
        got = starts.get(day, [])
        said = date.fromisoformat(day).strftime('%a %d %b %Y').replace(' 0', ' ')
        if got and detail:
            detail += '<div class="pp-day"></div>'
        if got:
            rows = []
            for k, pc in got:
                m = _CLOCK.search(pc.get('start_text') or '')
                rows.append([esc(m.group(1)) if m else '', link_task(k, _title(ctx, k), CUT), state_pill(ctx.states.get(k)) if k in ctx.open else '', _wait_html(ctx, pid, k) if k in ctx.open else ''])
            keys = [k for k, _pc in got]
            detail += card('%s: %s %s' % (said, _count(len(got), 'task'), 'starts' if len(got) == 1 else 'start'), table('What starts on %s' % said, ['Time', 'Task', 'State', 'Waits for'], rows, wrap=(1, 3), hide_caption=True), actions=copy_button(keys_text(plan, keys), 'Copy these keys'), flush=True)
        elif not detail:
            note = idle.get(day)
            detail = card(said, '<p class="pp-note">%s</p>' % esc('Nothing of theirs starts on this day: %s.' % note if note else 'Nothing of theirs starts on this day.'))
    return head + grid + ('<div class="pp-day">%s</div>' % detail if detail else '')

def _tl_days(ctx):
    days_ax = (ctx.plan.get('axis') or {}).get('days') or []
    idx = [i for g in week_groups(ctx.plan, TL_WEEKS) for i in g]
    if not idx:
        return []
    at = {days_ax[i]['date']: i for i in idx}
    d, last = (date.fromisoformat(days_ax[idx[0]]['date']), date.fromisoformat(days_ax[idx[-1]]['date']))
    out = []
    while d <= last:
        out.append((d, at.get(d.isoformat())))
        d += timedelta(days=1)
    return out

def _reviews_by_day(ctx, rid):
    out = {}
    for r in ((_sched(ctx).get('reviewers') or {}).get(rid) or {}).get('reviews') or []:
        d = date_of(ctx.plan, r.get('start')) if isinstance(r.get('start'), (int, float)) else None
        if d:
            out[d] = out.get(d, 0) + 1
    return out

def _timeline(ctx):
    cal = _tl_days(ctx)
    if not cal:
        return ''
    people = ctx.people
    head1, head2, prev_week = ([], [], None)
    days_ax = (ctx.plan.get('axis') or {}).get('days') or []
    starts = [date.fromisoformat(days_ax[g[0]]['date']) for g in week_groups(ctx.plan, TL_WEEKS) if g]

    def week(d):
        return max(0, sum((1 for s0 in starts if s0 <= d)) - 1)
    for d, _i in cal:
        wk = week(d)
        cls = ' class="pp-tw"' if wk != prev_week else ''
        if wk != prev_week:
            head1.append('<th scope="colgroup" colspan="%d" class="pp-tw">Week of %s</th>' % (sum((1 for x, _ in cal if week(x) == wk)), esc(d.strftime('%d %b').lstrip('0'))))
        prev_week = wk
        head2.append('<th scope="col"%s title="%s">%s<br>%d</th>' % (cls, esc(d.strftime('%A %d %B').replace(' 0', ' ')), d.strftime('%a')[:2], d.day))

    def cells(name, per, idle, link, word, zero=False):
        out = []
        for d, i in cal:
            iso = d.isoformat()
            when = d.strftime('%a %d %b').replace(' 0', ' ')
            if i is None:
                out.append('<td class="t-off" title="%s: day off"></td>' % esc(when))
                continue
            n = per.get(iso, 0)
            one, many = word if isinstance(word, tuple) else (word, word + 's')
            if n:
                cls, text, said = ('t-work', num(n), '%s %s' % (num(n), one if n == 1 else many))
            elif zero:
                cls, text, said = ('t-zero', '0', '0 %s' % many)
            elif iso in idle:
                cls, text, said = ('t-wait', '', idle[iso])
            else:
                cls, text, said = ('', '', 'carries on, nothing new')
            out.append('<td class="%s"><a href="%s" aria-label="%s, %s: %s" title="%s: %s">%s</a></td>' % (cls, link(iso), esc(name), esc(when), esc(said), esc(when), esc(said), text))
        return ''.join(out)
    rows = []
    revs = _sched(ctx).get('reviewers') or {}

    def head(who, unit):
        return '<th scope="row" class="pp-tn">%s<small>%s</small></th>' % (who, esc(unit))
    for pid in people.devs:
        per = {d: len(v) for d, v in _starts(ctx, pid).items()}
        idle = _idle_days(ctx, pid)
        cal_of = lambda iso, p=pid: href(_base(p), tab='calendar', month=iso[:7], day=iso)
        if is_joker(people, pid) and pid in revs:
            done = _reviews_by_day(ctx, pid)
            rows.append('<tr>%s%s</tr>' % (head(link_person(people, pid), 'reviews a day'), cells(pid, done, {}, cal_of, 'review', zero=True)))
            rows.append('<tr class="pp-t2">%s%s</tr>' % (head('', 'tasks started a day'), cells(pid, per, {d: v for d, v in idle.items() if d not in done}, cal_of, 'task started', zero=True)))
            continue
        rows.append('<tr>%s%s</tr>' % (head(link_person(people, pid), 'tasks started a day'), cells(pid, per, idle, cal_of, 'task started')))
    only = [r for r in revs if r not in people.devs]
    if only:
        rows.append('<tr class="pp-tsep"><th class="pp-tn" colspan="%d">Reviewers</th></tr>' % (len(cal) + 1))
        for rid in sorted(only, key=natural_key):
            rows.append('<tr>%s%s</tr>' % (head('<a href="%s">%s</a>' % (href_reviewer(rid), esc(rid)), 'reviews a day'), cells(rid, _reviews_by_day(ctx, rid), {}, lambda iso, r=rid: href('/reviewers/' + r, tab='calendar', month=iso[:7], day=iso), 'review')))
    key = '<p class="pp-tk"><span><i class="t-wait"></i>nothing they can start</span><span><i></i>carrying on with work already started</span><span><i class="t-off"></i>day off</span></p>'
    table_html = '<div class="pp-tlbox" role="region" tabindex="0" aria-label="The team, day by day"><table class="pp-tl"><caption class="vh">The coming %d weeks, one row a person</caption><thead><tr><th class="pp-tn"></th>%s</tr><tr><th class="pp-tn" scope="col">Person</th>%s</tr></thead><tbody>%s</tbody></table></div>' % (TL_WEEKS, ''.join(head1), ''.join(head2), ''.join(rows))
    return card('The coming %d weeks' % TL_WEEKS, table_html + key, foot="Press a day to open that person's calendar on it.")
PACE_DAYS = 40
HELD_PAGE = 30
FIRST_WORDS = {'review': 'reviews first, writes when no review waits', 'write': 'writes first, reviews when nothing can be written'}

def _rate(v):
    v = round(float(v), 1)
    return num(int(v)) if v == int(v) else '%.1f' % v

def _day_index(plan):
    return {d['date']: i for i, d in enumerate((plan.get('axis') or {}).get('days') or [])}

def is_joker(people, pid):
    return people.row(pid).get('role') == 'joker' or (pid in people.devs and pid in people.revs)

def joker_words(people, pid):
    first = people.row(pid).get('first') or 'review'
    return 'writes and reviews: ' + FIRST_WORDS.get(first, FIRST_WORDS['review'])

def written_days(plan, states, pid):
    idx, out = (_day_index(plan), {})
    for k, t in sorted(((plan.get('schedule') or {}).get('tasks') or {}).items()):
        if t.get('owner') != pid or states.get(k) == 'review':
            continue
        m = t.get('written', t.get('done'))
        i = idx.get(date_of(plan, m)) if isinstance(m, (int, float)) else None
        if i is not None:
            out[i] = out.get(i, 0) + 1
    return out

def last_written(plan, states, pid):
    best = None
    for k, t in ((plan.get('schedule') or {}).get('tasks') or {}).items():
        if t.get('owner') != pid or states.get(k) == 'review':
            continue
        m = t.get('written', t.get('done'))
        if isinstance(m, (int, float)) and (best is None or m > best[0]):
            best = (m, _day(t.get('written_text') or t.get('done_text') or ''))
    return best or (None, None)

def reviewed_days(plan, rid):
    idx, out = (_day_index(plan), {})
    for r in (((plan.get('schedule') or {}).get('reviewers') or {}).get(rid) or {}).get('reviews') or []:
        m = r.get('end')
        i = idx.get(date_of(plan, m)) if isinstance(m, (int, float)) else None
        if i is not None:
            out[i] = out.get(i, 0) + 1
    return out

def _pace_shape(people, pid, role):
    p = people.row(pid).get('pace')
    s = p.get('writes' if role == 'write' else 'reviews') if isinstance(p, dict) else None
    return s if isinstance(s, dict) else None

def _short_day(iso):
    try:
        d = date.fromisoformat(str(iso))
    except ValueError:
        return str(iso)
    return '%d %s' % (d.day, MONTH_NAMES[d.month - 1][:3])

def _day_words(iso):
    try:
        d = date.fromisoformat(str(iso))
    except ValueError:
        return str(iso)
    return '%s %d %s' % (('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')[d.weekday()], d.day, MONTH_NAMES[d.month - 1][:3])

def pace_from(people, pid, role):
    s = _pace_shape(people, pid, role)
    unit = 'task' if role == 'write' else 'review'
    if s is None:
        return 'typed in, not measured'
    used, meas = (s.get('used'), s.get('measured'))
    if s.get('from_setting'):
        return 'when they have nothing to write: the pace given in the setting' if s['from_setting'] == 'given' else "when they have nothing to write: the reviewers' mean, from the setting"
    if s.get('forced'):
        return 'forced to %s (%s)' % (_rate(used) if isinstance(used, (int, float)) else num(None), 'measured %s' % _rate(meas) if isinstance(meas, (int, float)) else 'nothing measured')
    if not isinstance(meas, (int, float)):
        return 'typed in, not measured'
    out = 'measured: '
    if isinstance(s.get('count'), int) and s.get('week'):
        out += '%s in the week of %s, ' % (_count(s['count'], unit), _short_day(s['week']))
    return out + '%s a day' % _rate(meas)

def sessions_of(people, pid, role):
    row = people.row(pid)
    role_ = row.get('role')
    if role == 'write':
        n = row.get('parallel') if role_ in ('developer', 'joker') else None
    else:
        n = row.get('review_parallel') if role_ == 'joker' else row.get('parallel') if role_ == 'reviewer' else None
    return n if isinstance(n, int) and (not isinstance(n, bool)) and (n > 1) else 1

def sessions_words(people, pid, role):
    n = sessions_of(people, pid, role)
    if n <= 1:
        return ''
    s = _pace_shape(people, pid, role) or {}
    if isinstance(s.get('measured'), (int, float)):
        of = 'the forced pace' if s.get('forced') else 'the measured pace'
        return 'Forced: %d sessions at once (measured with 1): plans %d × %s.' % (n, n, of)
    if isinstance(s.get('used'), (int, float)) or _given(people, pid, role):
        return 'Forced: %d sessions at once (the pace given is for 1): plans %d × the pace given.' % (n, n)
    return 'Forced: %d sessions at once: plans %d %s side by side, each timed from its own hours.' % (n, n, 'tasks' if role == 'write' else 'reviews')

def _given(people, pid, role):
    row = people.row(pid)
    if role == 'write':
        v = row.get('velocity')
    else:
        v = row.get('review_velocity') if row.get('role') == 'joker' else row.get('velocity')
    return isinstance(v, (int, float)) and (not isinstance(v, bool)) and (v > 0)

def pace_strip(people, pid, role, last=8):
    s = _pace_shape(people, pid, role)
    weeks = [w for w in (s or {}).get('weeks') or [] if isinstance(w, (list, tuple)) and len(w) == 2 and isinstance(w[1], (int, float))][-last:]
    if not weeks:
        return ''
    hi = max((w[1] for w in weeks)) or 1
    said = '; '.join(('week of %s: %s' % (_short_day(w[0]), _rate(w[1])) for w in weeks))
    return '<span class="ps%s" role="img" aria-label="%s">%s</span>' % ('' if role == 'write' else ' ps-r', esc('The last %s weeks, %ss done: %s' % (len(weeks), 'task' if role == 'write' else 'review', said)), ''.join(('<i style="height:%d%%" title="%s"></i>' % (max(8, int(round(100.0 * w[1] / hi))), esc('week of %s: %s' % (_short_day(w[0]), _rate(w[1])))) for w in weeks)))

def target_per_day(plan):
    params = plan.get('parameters') or {}
    t = params.get('target_per_week')
    if not isinstance(t, (int, float)) or isinstance(t, bool) or t <= 0:
        return None
    return float(t) / (len(params.get('working_days') or []) or 5)

def pace(plan, people, states, pid, role):
    row = people.row(pid)
    if role == 'write':
        days, unit = (written_days(plan, states, pid), 'task')
        given = row.get('velocity')
        minutes = None
    else:
        days, unit = (reviewed_days(plan, pid), 'review')
        given = row.get('review_velocity') if row.get('role') == 'joker' else row.get('velocity')
        minutes = row.get('review_minutes')
    shape = _pace_shape(people, pid, role)
    if shape and isinstance(shape.get('used'), (int, float)) and (shape['used'] > 0):
        given = shape['used']
    if isinstance(given, (int, float)) and given > 0:
        rate, is_given = (float(given), True)
    else:
        span = max(days) + 1 if days else 0
        rate, is_given = (sum(days.values()) / span if span else None, False)
    source = pace_from(people, pid, role) if is_given else ''
    if rate is None:
        words = 'no %s of theirs in the plan' % unit
    elif is_given:
        words = '%s %ss a day' % (_rate(rate), unit)
        if role == 'review' and isinstance(minutes, (int, float)):
            words += ', %s a review' % _mins(minutes)
        words += ' (%s)' % source
    else:
        words = 'about %s %ss a day, worked out from the plan: nothing measured or typed in' % (_rate(rate), unit)
    return {'rate': rate, 'given': is_given, 'unit': unit, 'words': words, 'from': source, 'days': days}

def _mins(m):
    m = int(round(m))
    h, m = divmod(m, 60)
    return '%d minutes' % m if not h else '%d h' % h + (' %d min' % m if m else '')
PAST_WK, COMING_W = (4.0, 0.7)
WEEK_W = 2.4
MONTH_W = 5.0
PAST_MIN = 9.0
NUM_W = 2.2
PAST_DAY_W = 1.3
PC_LEVELS = ('months', 'weeks', 'days', 'numbers')
PC_SAID = {'months': 'a rectangle a month', 'weeks': 'a rectangle a week', 'days': 'a bar a day', 'numbers': 'a bar a day with its number on it'}
MIN_COMING = 10
CUT_OVER = 2.5
KIND_WORDS = {'write': 'writing', 'review': 'reviewing'}

def _month_name(iso):
    names = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
    try:
        return '%s %s' % (names[int(str(iso)[5:7]) - 1], str(iso)[:4])
    except (ValueError, IndexError):
        return str(iso)

def past_weeks(people, pid, role):
    s = _pace_shape(people, pid, role)
    out = [(str(w[0]), w[1]) for w in (s or {}).get('weeks') or [] if isinstance(w, (list, tuple)) and len(w) == 2 and isinstance(w[1], (int, float)) and (not isinstance(w[1], bool)) and (w[1] >= 0)]
    return sorted(out)

def past_days(plan, pid, role, past):
    history = (plan.get('parameters') or {}).get('pace_history')
    events = history.get('events') if isinstance(history, dict) else None
    if not pid or not past or (not isinstance(events, list)):
        return []
    try:
        end = date.fromisoformat(str(history.get('measured_on'))[:10])
        first = date.fromisoformat(str(past[0][0])[:10])
    except ValueError:
        return []
    kind = 'written' if role == 'write' else 'reviewed'
    counts = {}
    for e in events:
        if isinstance(e, dict) and e.get('kind') == kind and (e.get('who') == pid):
            day = str(e.get('day'))[:10]
            counts[day] = counts.get(day, 0) + 1
    weekdays, holidays = _working(plan)
    out, d = ([], first)
    while d < end:
        iso = d.isoformat()
        if d.weekday() in weekdays and iso not in holidays or counts.get(iso):
            out.append((iso, counts.get(iso, 0)))
        d += timedelta(days=1)
    return out

def _week_days(plan):
    return len((plan.get('parameters') or {}).get('working_days') or []) or 5

def review_target_per_day(plan):
    params = plan.get('parameters') or {}
    t = params.get('review_target_per_week')
    if not isinstance(t, (int, float)) or isinstance(t, bool) or t <= 0:
        return None
    return float(t) / _week_days(plan)

def target_words(plan, role):
    key = 'target_per_week' if role == 'write' else 'review_target_per_week'
    per_day = target_per_day(plan) if role == 'write' else review_target_per_day(plan)
    if per_day is None:
        return ''
    week = (plan.get('parameters') or {}).get(key)
    return 'the target: %s%s a day (%s a week, asked of each %s)' % (_rate(per_day), '' if role == 'write' else ' reviews', _rate(week), 'writer' if role == 'write' else 'reviewer')

def pace_words(p):
    if p['rate'] is None:
        return ''
    if not p['given']:
        how = 'worked out from the plan'
    else:
        f = p.get('from') or ''
        how = 'measured' if f.startswith('measured') else 'forced' if f.startswith('forced') else 'from the setting, when they have nothing to write' if 'from the setting' in f else 'given in the setting, when they have nothing to write' if 'in the setting' in f else 'typed in'
    return 'their pace: %s a day (%s)' % (_rate(p['rate']), how)

def gap_words(plan, p, role, mean):
    per_day = target_per_day(plan) if role == 'write' else review_target_per_day(plan)
    if per_day is None or p['rate'] is None:
        return ''
    gap_ = mean - per_day
    return 'Each %s is asked for %s %ss a day. The plan has them %s %s a day over the coming 8 weeks: %s.' % ('writer' if role == 'write' else 'reviewer', _rate(per_day), p['unit'], 'write' if role == 'write' else 'pass', _rate(mean), 'on the target' if abs(gap_) < 0.05 else '%s %s the target' % (_rate(abs(gap_)), 'short of' if gap_ < 0 else 'above'))

def pace_chart(plan, p, label, target=None, past=(), key='pc', role=None, nothing='', zoom='days', link=None, pid=None):
    role = role or ('write' if p['unit'] == 'task' else 'review')
    axis = (plan.get('axis') or {}).get('days') or []
    if not axis or p['rate'] is None:
        return ''
    zoom = zoom if zoom in PC_LEVELS else 'days'
    past = list(past)
    daily = past_days(plan, pid, role, past)
    live = _pc_level(plan, p, zoom, past, target, key, role, True, daily)
    others = ''.join(('<template class="pc-alt" data-level="%s">%s</template>' % (lv, '' if lv == zoom else _pc_level(plan, p, lv, past, target, key, role, False, daily)) for lv in PC_LEVELS))
    n = PC_LEVELS.index(zoom)

    def zb(i, word, said):
        to = PC_LEVELS[max(0, min(i, len(PC_LEVELS) - 1))]
        off = not 0 <= i < len(PC_LEVELS)
        return '<a class="btn pc-zb" data-pc-step="%d" href="%s" title="%s" aria-label="%s"%s>%s</a>' % (1 if word == '+' else -1, link(to) if link else '#', said, said, ' aria-disabled="true"' if off else '', word)
    names = ''.join(('<li><a class="pc-zv%s" data-pc-zoom="%s" href="%s" title="%s"%s>%s</a></li>' % (' pc-zon' if lv == zoom else '', lv, link(lv) if link else '#', PC_SAID[lv], ' aria-current="true"' if lv == zoom else '', lv) for lv in PC_LEVELS))
    ctl = '<span class="pc-zoom" role="group" aria-label="Zoom">%s<span class="pc-zs"><input class="pc-zr" type="range" min="0" max="%d" step="1" value="%d" aria-label="Zoom level" hidden><ol class="pc-zls">%s</ol></span>%s</span>' % (zb(n - 1, '&#8722;', 'Zoom out'), len(PC_LEVELS) - 1, n, names, zb(n + 1, '+', 'Zoom in'))
    nav = '<div class="pc-nav">%s%s<a class="btn" href="#%s-today" data-pc-go="today">Today</a><span class="pc-hint">Drag the chart to move in time; Ctrl and the wheel zoom.</span></div>' % (ctl, '<a class="btn" href="#%s-past" data-pc-go="past">The past</a>' % key if past else '', key)
    none = '' if past else '<p class="pp-note">No past to show: the tracker measured no week for them.</p>'
    kind = KIND_WORDS[role]
    keyrow = '<p class="pc-key">%s<span><i class="pc-kp"></i>planned %s</span><span><i class="pc-kl"></i>their pace</span>%s</p>' % ('<span><i class="pc-kpw"></i>measured %s</span>' % ('day or week' if daily else 'week') if past else '', kind, '<span><i class="pc-kt"></i>the target</span>' if target else '')
    foot = 'Grey: what the tracker measured, %s; %s: what the plan has them do from today.' % ("a working day at a time (from the pace history's events) at days and numbers, a week or a month at a time zoomed out" if daily else 'a week at a time', 'teal' if role == 'write' else 'amber') if past else 'What the plan has them do from today, in %s.' % ('teal' if role == 'write' else 'amber')
    return '<figure class="pc pc-%s" data-level="%s">%s%s%s<div class="pc-sc" tabindex="0" role="region" aria-label="%s" data-pc="%s">%s</div>%s<figcaption>%s%s</figcaption></figure>' % (role, zoom, nav, none, keyrow, esc(label + ', scrolls sideways'), esc(key), live, others, esc(foot), ' ' + esc(nothing) if nothing else '')

def _pc_level(plan, p, level, past, target, key, role, ids, daily=()):
    axis = (plan.get('axis') or {}).get('days') or []
    last = max(p['days']) if p['days'] else -1
    days = axis[:max(last + 1, min(MIN_COMING, len(axis)))]
    counts = [p['days'].get(i, 0) for i in range(len(days))]
    wd = _week_days(plan)
    unit = p['unit']
    months = level == 'months'
    weeks = level in ('weeks', 'months')
    if months:
        groups = []
        for i, d in enumerate(days):
            if groups and days[groups[-1][0]]['date'][:7] == d['date'][:7]:
                groups[-1].append(i)
            else:
                groups.append([i])
        cols = [(_month_name(days[g[0]]['date']), sum((counts[i] for i in g)), len(g)) for g in groups]
        merged = {}
        for w, c in past:
            merged[w[:7]] = merged.get(w[:7], 0) + c
        past = [(m + '-01', c) for m, c in sorted(merged.items())]
        per = [float(c) for _w, c in past]
        span = wd * 52 / 12.0
        rate, tgt, pw, cw = (p['rate'] * span, target * span if target else None, MONTH_W, MONTH_W)
    elif weeks:
        cols = [(days[g[0]]['text'], sum((counts[i] for i in g if i < len(days))), len(g)) for g in week_groups(plan) if g and g[0] < len(days)]
        per = [float(c) for _w, c in past]
        rate, tgt, pw, cw = (p['rate'] * wd, target * wd if target else None, WEEK_W, WEEK_W)
    else:
        cols = [(d['text'], c, 1) for d, c in zip(days, counts)]
        per = [c / float(wd) for _w, c in past]
        rate, tgt, pw, cw = (p['rate'], target, PAST_WK, NUM_W if level == 'numbers' else COMING_W)
        if daily:
            past = list(daily)
            per = [float(c) for _d, c in past]
            pw = max(cw, PAST_DAY_W)
    by_day = bool(daily) and (not weeks)
    keep = [c for _t, c, _n in cols] + [rate] + ([tgt] if tgt else [])
    vs = sorted(per)
    cap = CUT_OVER * max([vs[len(vs) // 2] if vs else 0] + keep + [1])
    hi = max([v for v in per if v <= cap] + keep) * 1.3 or 1
    pad = max(0.0, PAST_MIN - pw * len(past)) if months and past else 0.0
    x0 = pad + pw * len(past)
    width = x0 + cw * len(cols) + 1
    olds, ticks = ([], [])
    for n, (week, c) in enumerate(past):
        v, left = (per[n], pad + pw * n)
        cut = v > cap
        h = 100.0 if cut else 100.0 * v / hi
        said = '%s: %s measured' % (_month_name(week) if months else _day_words(week) if by_day else 'week of ' + _short_day(week), _count(int(c), unit) if c == int(c) else '%s %ss' % (_rate(c), unit))
        if by_day:
            olds.append('<i class="pc-b pc-pw pc-pd%s%s" style="left:%.2frem;width:%.2frem;height:%.1f%%" title="%s"></i>' % (' pc-cut' if cut else '', '' if c else ' pc-0', left, pw, h, esc(said)))
            if level == 'numbers' and c:
                olds.append('<span class="pc-n" style="left:%.2frem;width:%.2frem;bottom:calc(%.1f%% + 2px)">%s</span>' % (left, pw, h, num(c)))
            prev = past[n - 1][0] if n else None
            if prev is None or (date.fromisoformat(week) - date.fromisoformat(prev)).days > 1:
                ticks.append('<span style="left:%.2frem">%s</span>' % (left, esc(_short_day(week))))
            continue
        olds.append('<i class="pc-b pc-pw%s" style="left:%.2frem;width:%.2frem;height:%.1f%%" title="%s"></i><span class="pc-n%s" style="left:%.2frem;width:%.2frem;bottom:%s">%s</span>' % (' pc-cut' if cut else '', left, pw, h, esc(said), ' pc-n-cut' if cut else '', left, pw, 'auto;top:2px' if cut else 'calc(%.1f%% + 2px)' % h, esc(_rate(c))))
        if months:
            ticks.append('<span style="left:%.2frem">%s</span>' % (left, esc(_month_name(week))))
        elif not weeks or (len(past) - n) % 2:
            ticks.append('<span style="left:%.2frem">%s</span>' % (left, esc(_short_day(week))))
    news = []
    for i, (txt, c, n) in enumerate(cols):
        left = cw * i
        said = '%s%s: %s' % ('week of ' if weeks and (not months) else '', txt, _count(c, unit))
        if months:
            news.append('<i class="pc-b pc-k pc-wb%s" style="left:%.2frem;width:%.2frem;height:%.1f%%" title="%s"></i><span class="pc-n" style="left:%.2frem;width:%.2frem;bottom:calc(%.1f%% + 2px)">%s</span>' % ('' if c else ' pc-0', left, cw, 100.0 * c / hi, esc(said), left, cw, 100.0 * c / hi, num(c)))
            ticks.append('<span style="left:%.2frem">%s</span>' % (x0 + left, esc(txt)))
        elif weeks:
            news.append('<i class="pc-b pc-k pc-wb%s" style="left:%.2frem;width:%.2frem;height:%.1f%%" title="%s"></i><span class="pc-n" style="left:%.2frem;width:%.2frem;bottom:calc(%.1f%% + 2px)">%s</span>' % ('' if c else ' pc-0', left, cw, 100.0 * c / hi, esc(said), left, cw, 100.0 * c / hi, num(c)))
            if i % 2 == 0:
                ticks.append('<span style="left:%.2frem">%s</span>' % (x0 + left, esc(' '.join(txt.split()[1:3]))))
        else:
            news.append('<i class="pc-b pc-k pc-d%s" style="left:%.2frem;width:%.2frem;height:%.1f%%" title="%s"></i>' % ('' if c else ' pc-0', left, cw, 100.0 * c / hi, esc(said)))
            if level == 'numbers' and c:
                news.append('<span class="pc-n pc-nd" style="left:%.2frem;width:%.2frem;bottom:calc(%.1f%% + 2px)">%s</span>' % (left, cw, 100.0 * c / hi, num(c)))
    if not weeks:
        for g in week_groups(plan):
            if g and g[0] < len(days):
                ticks.append('<span style="left:%.2frem">%s</span>' % (x0 + cw * g[0], esc(' '.join(days[g[0]]['text'].split()[1:3]))))
    per_word = 'a month' if months else 'a week' if weeks else 'a day'
    line_word = pace_words(p)
    tgt_word = target_words(plan, role) if target else ''
    if weeks:
        line_word = 'their pace: %s %s' % (_rate(rate), per_word)
        tgt_word = 'the target: %s %s, asked of each %s' % (_rate(tgt), per_word, 'writer' if role == 'write' else 'reviewer') if target else ''
    up = not tgt or rate >= tgt
    low = (tgt if up else rate) / hi if tgt else 1
    names = ['<div class="pc-line" style="bottom:%.1f%%"><span class="%s" style="left:%.2frem">%s</span></div>' % (100.0 * rate / hi, 'pc-up' if up or low <= 0.15 else 'pc-dn', x0 + 0.4, esc(line_word))]
    if tgt:
        names.append('<div class="pc-line pc-tgt" style="bottom:%.1f%%"><span class="%s" style="left:%.2frem">%s</span></div>' % (100.0 * tgt / hi, 'pc-dn' if up and low > 0.15 else 'pc-up', x0 + 0.4, esc(tgt_word)))
    now = '<div class="pc-now"%s style="left:%.2frem"><span>today, %s</span></div>' % (' id="%s-today"' % key if ids else '', x0, esc(axis[0]['text']))
    region_past = '<div class="pc-pr"%s style="width:%.2frem"><span class="pc-rn">the past: what the tracker measured, by %s</span>%s</div>' % (' id="%s-past"' % key if ids else '', x0, 'month' if months else 'day' if by_day else 'week', ''.join(olds)) if past else ''
    region_plan = '<div class="pc-fr" style="left:%.2frem"><span class="pc-rn">the plan: from today</span>%s</div>' % (x0, ''.join(news))
    aria = '%s, %s: %s; the plan from today, %s; %s.%s' % (KIND_WORDS[role], per_word, '; '.join(('%s: %s' % (_month_name(w) if months else _day_words(w) if by_day else 'week of ' + _short_day(w), _rate(c)) for w, c in past)) or 'no measured week', '; '.join(('%s: %s' % (t, c) for t, c, _n in cols)), line_word, ' ' + tgt_word + '.' if tgt_word else '')
    return '<div class="pc-in" data-level="%s" style="width:%.2frem"><div class="pc-plot" role="img" aria-label="%s">%s%s%s%s</div><div class="pc-ax" aria-hidden="true">%s</div></div>' % (level, width, esc(aria), region_past, region_plan, now, ''.join(names), ''.join(ticks))

def held_by_writer(plan, pid):
    out = []
    for k, t in ((plan.get('schedule') or {}).get('tasks') or {}).items():
        why = t.get('why') or {}
        if t.get('owner') == pid and why.get('held_by') == 'writer' and why.get('began'):
            out.append((k, why))
    out.sort(key=lambda kw: (kw[1]['began'].get('minute') or 0, natural_key(kw[0])))
    return out

def _wait_days(plan, why):
    per = (plan.get('axis') or {}).get('minutes_per_day') or 0
    a, b = ((why.get('could') or {}).get('minute'), (why.get('began') or {}).get('minute'))
    if not per or not isinstance(a, (int, float)) or (not isinstance(b, (int, float))):
        return None
    return (b - a) / per

def _middle(values):
    vs = sorted((v for v in values if v is not None))
    return vs[len(vs) // 2] if vs else None

def pace_line(ctx, pid):
    people = ctx.people
    bits = []
    if is_joker(people, pid):
        bits.append(esc(joker_words(people, pid).capitalize() + '.'))
    if pid in people.devs:
        w = pace(ctx.plan, people, ctx.states, pid, 'write')
        _m, last = last_written(ctx.plan, ctx.states, pid)
        more = sessions_words(people, pid, 'write')
        bits.append(esc('Writes %s.%s%s' % (w['words'], ' ' + more if more else '', ' All theirs written %s.' % last if last else ' The plan has them write nothing.')) + pace_strip(people, pid, 'write'))
    revs = _sched(ctx).get('reviewers') or {}
    if pid in revs or pid in people.revs:
        r = pace(ctx.plan, people, ctx.states, pid, 'review')
        more = sessions_words(people, pid, 'review')
        bits.append(esc('Reviews %s.%s' % (r['words'], ' ' + more if more else '')) + pace_strip(people, pid, 'review'))
    return '<p class="pp-pace"><b>Pace</b> %s</p>' % ' '.join(bits)

def _planned_mean(plan, p):
    n = min(PACE_DAYS, len((plan.get('axis') or {}).get('days') or []))
    return sum((p['days'].get(i, 0) for i in range(n))) / float(n) if n else 0

def when_free_words(plan, states, pid, r):
    days = (plan.get('axis') or {}).get('days') or []
    if not r['days']:
        return 'They review only when they have no task left to write: the plan gives them no review.'
    first, last = (min(r['days']), max(r['days']))
    _m, written = last_written(plan, states, pid)
    why = ', when all theirs is written' if written else ''
    return 'They review only when they have no task left to write: from %s%s. The plan has them pass %s in all, the last on %s.' % (days[first]['text'], why, _count(sum(r['days'].values()), 'review'), days[last]['text'])

def review_part(plan, people, states, pid, key='pr', zoom='days', link=None):
    r = pace(plan, people, states, pid, 'review')
    mean = _planned_mean(plan, r)
    days = (plan.get('axis') or {}).get('days') or []
    last = days[max(r['days'])]['text'] if r['days'] and max(r['days']) < len(days) else None
    free = bool(people.row(pid).get('reviews_when_free'))
    if free:
        on = len(r['days'])
        planned = stat('Reviews a day, on days they review', _rate(sum(r['days'].values()) / float(on)) if on else None, 'over the %s the plan has them review' % _count(on, 'working day') if on else 'the plan gives them no review')
    else:
        planned = stat('Planned, coming 8 weeks', _rate(mean), 'reviews passed a day on average')
    figs = stats([stat('Their pace', _rate(r['rate']) if r['rate'] is not None else None, 'reviews a day, ' + (r['from'] if r['given'] else 'worked out from the plan')), planned, stat('Last review', last, 'the day their last review is done' if last else 'the plan gives them no review')])
    say = when_free_words(plan, states, pid, r) if free else gap_words(plan, r, 'review', mean)
    more = sessions_words(people, pid, 'review')
    if more:
        say = ('%s %s' % (more, say)).strip()
    chart = pace_chart(plan, r, 'Reviews they pass', target=None if free else review_target_per_day(plan), past=past_weeks(people, pid, 'review'), key=key, role='review', zoom=zoom, link=link, pid=pid) or '<p class="pp-note">The plan has no calendar to draw their days on.</p>'
    return figs + ('<p class="pp-say">%s</p>' % esc(say) if say else '') + card('What the plan has them review each day', chart)

def _why_no_writing(ctx, pid, revs):
    if not _mine(ctx, pid)[0]:
        return 'The plan has them write nothing: no open task is theirs.'
    if revs:
        return 'The plan has them write nothing: they review first, and reviews fill their days to the end of the plan.'
    return 'The plan has them write nothing.'

def _tab_pace(ctx, pid):
    plan = ctx.plan
    w = pace(plan, ctx.people, ctx.states, pid, 'write')
    _m, last = last_written(plan, ctx.states, pid)
    held = held_by_writer(plan, pid)
    base = _base(pid)
    mean = _planned_mean(plan, w)
    target = target_per_day(plan)
    zoom = ctx.query.get('zoom') if ctx.query.get('zoom') in PC_LEVELS else 'days'

    def link(level):
        return href(base, tab='pace', zoom=None if level == 'days' else level)
    figs = stats([stat('Their pace', _rate(w['rate']) if w['rate'] is not None else None, 'tasks a day, ' + (w['from'] if w['given'] else 'worked out from the plan')), stat('Planned, coming 8 weeks', _rate(mean), 'tasks written a day on average'), stat('All theirs written', last, 'their last task handed to review' if last else 'the plan has them write nothing'), stat('Start later than they could', len(held), 'their hands were full', link=href(base, tab='pace', held='1') + '#pp-held' if held else None)])
    revs = _reviews(ctx, pid) if _both(ctx, pid) else []
    nothing = '' if w['days'] else _why_no_writing(ctx, pid, revs)
    writing = [figs]
    gap = gap_words(plan, w, 'write', mean) if w['given'] else ''
    more = sessions_words(ctx.people, pid, 'write')
    if more:
        gap = ('%s %s' % (more, gap)).strip()
    if gap:
        writing.append('<p class="pp-say">%s</p>' % esc(gap))
    writing.append(card('What the plan has them write each day', pace_chart(plan, w, 'Tasks they write', target=target, past=past_weeks(ctx.people, pid, 'write'), key='pw', role='write', nothing=nothing, zoom=zoom, link=link, pid=pid) or '<p class="pp-note">%s</p>' % esc(nothing or 'The plan has no calendar to draw their days on.')))
    if revs:
        reviewing = '<h2 class="pp-part">Reviewing</h2>' + review_part(plan, ctx.people, ctx.states, pid, zoom=zoom, link=link)
        writing = '<h2 class="pp-part">Writing</h2>' + ''.join(writing)
        first = ctx.people.row(pid).get('first') or 'review'
        out = [reviewing, writing] if first == 'review' else [writing, reviewing]
    else:
        out = writing
    if held:
        mid = _middle((_wait_days(plan, why) for _k, why in held))
        lead = '%s of their tasks could start earlier than they do: their hands were full with the task before. The middle one waits %s working %s.' % (num(len(held)), _rate(mid or 0), 'day' if mid is not None and round(mid, 1) == 1 else 'days')
        if ctx.query.get('held') == '1':
            pages = max(1, -(-len(held) // HELD_PAGE))
            raw = ctx.query.get('page') or ''
            page = min(int(raw), pages) if raw.isdigit() and int(raw) >= 1 else 1
            shown = held[(page - 1) * HELD_PAGE:page * HELD_PAGE]
            rows = []
            for k, why in shown:
                c = why.get('could') or {}
                d = _wait_days(plan, why)
                rows.append([link_task(k, _title(ctx, k), CUT), esc(c.get('text') or ''), esc((why.get('began') or {}).get('text') or ''), esc(_rate(d)) if d is not None else num(None), link_task(why['before']) if why.get('before') else num(None)])
            tbl = table('Their tasks that wait for their own free hands', ['Task', 'Could start', 'Starts', 'Working days lost', 'After their task'], rows, num=(3,), wrap=(0,), hide_caption=True)
            keys = [k for k, _w in shown]
            foot = pager(page, pages, base, len(held), 'tasks', tab='pace', held='1')
            out.append('<section id="pp-held">%s</section>' % card('Start later than they could', '<p class="pp-note pp-pad">%s</p>' % esc(lead) + tbl, actions=copy_button(keys_text(plan, keys), 'Copy these keys'), foot=foot, flush=True))
        else:
            out.append('<p class="pp-say" id="pp-held">%s <a href="%s#pp-held">See them</a></p>' % (esc(lead), href(base, tab='pace', held='1')))
    elif any(((t.get('why') or {}).get('held_by') for t in (_sched(ctx).get('tasks') or {}).values())):
        out.append('<p class="pp-say">No task of theirs waits for their hands: each starts the moment it can.</p>')
    return ''.join(out)

def _wb_seg(cls, a, b, base, end, text):
    if end <= base or b <= a:
        return ''
    left, width = (100.0 * (a - base) / (end - base), 100.0 * (b - a) / (end - base))
    return '<span class="wb-s %s" style="left:%.2f%%;width:%.2f%%" title="%s">%s</span>' % (cls, left, max(0.6, width), esc(text), esc(text))

def _wb_label(row_cls, at, text):
    return '<div class="wb-row %s"><span%s style="left:%.2f%%">%s</span></div>' % (row_cls, ' class="wb-rt"' if at > 35 else '', at, esc(text))

def _busy_until(ctx):
    plan, people = (ctx.plan, ctx.people)
    aw, am, end = _span(plan)
    axis = plan.get('axis') or {}
    days, per = (axis.get('days') or [], axis.get('minutes_per_day'))
    base = axis.get('t0') or 0
    if not end or end <= base or (not days) or (not per):
        return ''
    revs = _sched(ctx).get('reviewers') or {}

    def at(m):
        return 100.0 * (m - base) / (end - base)

    def rs_of(pid):
        return [x for x in (revs.get(pid) or {}).get('reviews') or [] if isinstance(x.get('start'), (int, float)) and isinstance(x.get('end'), (int, float))]
    bars, writers, last_w, then_review = ([], 0, None, 0)
    for pid in people.devs:
        lw, lt = last_written(plan, ctx.states, pid)
        rs = rs_of(pid) if is_joker(people, pid) else []
        segs = ''
        top, bot = ('wb-top', 'wb-bot') if lw is not None and rs else ('', '')
        if lw is not None:
            writers += 1
            last_w = lw if last_w is None else max(last_w, lw)
            segs += _wb_seg('wb-w ' + top, base, lw, base, end, 'writes, until %s' % lt)
            later = [x for x in rs if x['end'] > lw]
            if later:
                then_review += 1
            if end - lw >= per:
                wk = _weeks_between(plan, lw, end)
                segs += _wb_seg('wb-e ' + top, lw, end, base, end, '%s: %s' % ('no task left to write, reviews' if later else 'no task left', _count(wk, 'week') if wk else 'the last days'))
        if rs:
            lastr = max(rs, key=lambda x: x['end'])
            segs += _wb_seg('wb-r ' + bot, min((x['start'] for x in rs)), lastr['end'], base, end, 'reviews, until %s' % _day(lastr.get('end_text')))
        if segs:
            bars.append((link_person(people, pid), segs))
    for rid in sorted(revs, key=natural_key):
        if rid in people.devs:
            continue
        rs = rs_of(rid)
        if rs:
            lastr = max(rs, key=lambda x: x['end'])
            bars.append(('<a href="%s">%s</a>' % (href_reviewer(rid), esc(rid)), _wb_seg('wb-r', min((x['start'] for x in rs)), lastr['end'], base, end, 'reviews, until %s' % _day(lastr.get('end_text')))))
    if not bars:
        return ''
    if writers and aw and am and (am.get('minute', 0) - aw.get('minute', 0) >= per):
        wk = _weeks_between(plan, aw['minute'], am['minute'])
        said = 'After %s the %s no task left to write. Reviews go on for %s more.' % (aw.get('text') or '', 'writer has' if writers == 1 else '%s writers have' % num(writers), _count(wk, 'week') if wk else 'a few days')
        if then_review:
            said += ' %s of them %s with the reviewers then.' % (num(then_review), 'reviews' if then_review == 1 else 'review') if then_review < writers else ' The writer reviews with the reviewers then.' if writers == 1 else ' They review with the reviewers then.'
    elif aw and am:
        said = 'Writing and reviewing end together: all code is written %s and all merged %s.' % (aw.get('text') or '', am.get('text') or '')
    else:
        said = "Each bar is one person's work from today."
    scale = [_wb_label('wb-now', 0, 'today, %s' % days[0]['text'])]
    months, seen = ([], days[0]['date'][:7])
    for i, d in enumerate(days):
        if d['date'][:7] != seen:
            seen = d['date'][:7]
            m = base + i * per
            if m < end:
                months.append((at(m), seen))
    ticks = ''.join(('<span%s style="left:%.2f%%">%s</span>' % (' class="wb-rt"' if x > 92 else '', x, esc(MONTH_NAMES[int(ym[5:]) - 1][:3])) for x, ym in months))
    scale.append('<div class="wb-row" aria-hidden="true">%s</div>' % ticks)
    lines = ['<i class="wb-ln wb-lnow" style="left:0"></i>']
    for mk, word in ((aw, 'All code written'), (am, 'All merged')):
        if mk and isinstance(mk.get('minute'), (int, float)):
            x = at(mk['minute'])
            scale.append(_wb_label('wb-mk', x, '%s %s' % (word, mk.get('text') or '')))
            lines.append('<i class="wb-ln" style="left:%.2f%%"></i>' % x)
    lanes = ''.join(('<li class="wb-l"><p class="wb-h">%s</p><div class="wb-t">%s</div></li>' % (who, segs) for who, segs in bars))
    try_it = ''
    offered = ctx.memo('changes_for', lambda: [c[0] for c in changes_for(plan)])
    if writers and 'writers_review' in offered:
        try_it = '<p class="wb-try"><a href="%s">What if the writers reviewed then? Try it</a></p>' % href('/bottlenecks', **{'try': 'writers_review'})
    return card('Who is busy until when?', '<p class="pp-say">%s</p><div class="wb">%s<div class="wb-ls">%s<ol class="wb-lo">%s</ol></div></div>%s' % (esc(said), ''.join(scale), ''.join(lines), lanes, try_it))

def _span(plan):
    s = plan.get('schedule') or {}
    aw, am = (s.get('all_written'), s.get('all_merged'))
    ends = [m for m in ((aw or {}).get('minute'), (am or {}).get('minute')) if m is not None]
    for d in (s.get('developers') or {}).values():
        ends += [pc['end'] for pc in d.get('pieces') or [] if isinstance(pc.get('end'), (int, float))]
    for r in (s.get('reviewers') or {}).values():
        ends += [x['end'] for x in r.get('reviews') or [] if isinstance(x.get('end'), (int, float))]
    return (aw, am, max(ends) if ends else 0)

def _weeks_between(plan, a, b):
    per = (plan.get('axis') or {}).get('minutes_per_day') or 0
    week = len((plan.get('parameters') or {}).get('working_days') or []) or 5
    if not per:
        return None
    return int(round((b - a) / per / week))

def _shares(parts, whole):
    if not whole:
        return [0] * len(parts)
    exact = [100.0 * p / whole for p in parts]
    out = [int(e) for e in exact]
    goal = int(round(sum(exact)))
    for i in sorted(range(len(parts)), key=lambda i: -(exact[i] - out[i]))[:max(0, goal - sum(out))]:
        out[i] += 1
    return out

def fullness(plan, pid):
    s = plan.get('schedule') or {}
    dev = (s.get('developers') or {}).get(pid) or {}
    rev = (s.get('reviewers') or {}).get(pid) or {}
    avail = dev.get('available') if isinstance(dev.get('available'), (int, float)) else rev.get('available')
    if not isinstance(avail, (int, float)) or avail <= 0:
        return None
    w = dev.get('busy') if isinstance(dev.get('busy'), (int, float)) else 0
    r = rev.get('busy') if isinstance(rev.get('busy'), (int, float)) else 0
    end = (s.get('end') or {}).get('minute')
    ends = [p['end'] for p in list(dev.get('pieces') or []) + list(rev.get('reviews') or []) if isinstance(p.get('end'), (int, float))]
    t0 = (plan.get('axis') or {}).get('t0') or 0
    empty_ = max(0, avail - w - r)
    last = max(ends) if ends else t0
    left = min(empty_, max(0, end - last)) if isinstance(end, (int, float)) else 0
    wait = empty_ - left
    days = (plan.get('axis') or {}).get('days') or []
    pw, pr, pl, pwt = _shares([w, r, left, wait], avail)
    places = max([n for n in (dev.get('places'), rev.get('places')) if isinstance(n, int) and (not isinstance(n, bool))] or [1])
    return {'available': avail, 'write': w, 'review': r, 'left': left, 'wait': wait, 'pct': {'write': pw, 'review': pr, 'left': pl, 'wait': pwt}, 'places': places, 'left_from': _day(_day_text_of(plan, last)) if left else None, 'from': days[0]['text'] if days else '', 'to': _day((s.get('end') or {}).get('text') or '')}

def _day_text_of(plan, minute):
    d = date_of(plan, minute)
    for x in (plan.get('axis') or {}).get('days') or []:
        if x['date'] == d:
            return x['text']
    return d or ''
FULL_HOW = 'How it is made: the minutes the plan has them writing or reviewing, as a share of the minutes they work on their own calendar from %s to %s, the day all is merged. Full is every one of those minutes taken.'

def full_words(f):
    pct, bits = (f['pct'], [])
    n = f.get('places') or 1
    if n > 1:
        return 'busy %d%% of %d sessions at once: %s' % (pct['write'] + pct['review'], n, full_words(dict(f, places=1)))
    for k, word in (('write', 'writing'), ('review', 'reviewing')):
        if pct[k] or f[k]:
            bits.append('%d%% %s' % (pct[k], word))
    if pct['wait']:
        bits.append('%d%% waiting: none of theirs can start yet' % pct['wait'])
    if pct['left']:
        bits.append('%d%% no task left from %s' % (pct['left'], f['left_from']))
    if not pct['wait'] and (not pct['left']):
        bits.append('busy every working day')
    return ', '.join(bits)

def full_bar(f, link=None, name=''):
    pct = f['pct']
    segs = ''.join(('<i class="fb-%s" style="width:%d%%"></i>' % (k, pct[k]) for k in ('write', 'review', 'wait', 'left') if pct[k]))
    said = full_words(f)
    bar = '<span class="fb" role="img" aria-label="%s">%s</span>' % (esc(said), segs)
    if link:
        bar = '<a class="fb-a" href="%s" aria-label="%s">%s</a>' % (link, esc(name + ': ' + said), bar)
    return '<div class="fbw">%s<p class="fb-l">%s</p></div>' % (bar, esc(said))
FULL_PLACES = ' Someone forced to several sessions at once has their working minutes counted once a session: 3 sessions is three times the minutes to fill.'

def full_how(plan):
    days = (plan.get('axis') or {}).get('days') or []
    sched = plan.get('schedule') or {}
    end = _day((sched.get('end') or {}).get('text') or '')
    said = FULL_HOW % (days[0]['text'] if days else 'the first day', end or 'the end')
    if any((isinstance(x, dict) and (x.get('places') or 1) > 1 for name in ('developers', 'reviewers') for x in (sched.get(name) or {}).values())):
        said += FULL_PLACES
    return said

def _full_block(ctx):
    people = ctx.people
    revs = _sched(ctx).get('reviewers') or {}
    ids = [p for p in people.order if p in people.devs or p in revs]
    ids += [p for p in list(people.devs) + sorted(revs, key=natural_key) if p not in ids]
    groups = {'write': [], 'both': [], 'review': []}
    for pid in ids:
        f = fullness(ctx.plan, pid)
        if f is None:
            continue
        kind = 'both' if pid in people.devs and pid in revs else 'write' if pid in people.devs else 'review'
        link = href(_base(pid)) if pid in people.devs else href_reviewer(pid)
        groups[kind].append('<li><span class="fb-n"><a href="%s">%s</a></span>%s</li>' % (link, esc(pid), full_bar(f, link, pid)))
    out = []
    for kind, head in (('write', 'Who writes'), ('both', 'Who writes and reviews'), ('review', 'Who reviews')):
        if groups[kind]:
            out.append('<h3 class="fb-h">%s</h3><ul class="fbs">%s</ul>' % (head, ''.join(groups[kind])))
    if not out:
        return ''
    key = '<p class="pc-key fb-key"><span><i class="fb-write"></i>writing</span><span><i class="fb-review"></i>reviewing</span><span><i class="fb-wait"></i>waiting: none of theirs can start yet</span><span><i class="fb-left"></i>no task left</span></p>'
    return '<section id="full">%s</section>' % card("How full each person's time is", '<p class="pp-note pp-pad">%s</p><div class="pp-pad">%s%s</div>' % (esc(full_how(ctx.plan)), key, ''.join(out)))

def _team_cards(ctx):
    people = ctx.people
    revs = _sched(ctx).get('reviewers') or {}
    ids = [p for p in people.order if p in people.devs or p in revs or p in people.revs]
    ids += [p for p in list(people.devs) + sorted(revs, key=natural_key) if p not in ids]
    cards = []
    for pid in ids:
        links = []
        if _both(ctx, pid):
            links.append('<a href="%s">All their work</a>' % href(_base(pid)))
            links.append('<a href="%s">Their review queue</a>' % href_reviewer(pid))
        elif pid in people.devs:
            links.append('<a href="%s">Their work</a>' % href(_base(pid)))
        elif pid in revs:
            links.append('<a href="%s">Their reviews</a>' % href_reviewer(pid))
        if is_joker(people, pid):
            role = joker_words(people, pid).capitalize()
        elif pid in people.devs:
            role = 'Writes'
        else:
            role = 'Reviews'
        lines = []
        for kind, word in (('write', 'Writes'), ('review', 'Reviews')):
            if kind == 'write' and pid not in people.devs or (kind == 'review' and pid not in revs and (pid not in people.revs)):
                continue
            p = pace(ctx.plan, people, ctx.states, pid, kind)
            head = '%s %s' % (word, '%s %ss a day' % (_rate(p['rate']), p['unit']) if p['rate'] is not None else p['words'])
            if kind == 'write' and _both(ctx, pid) and (last_written(ctx.plan, ctx.states, pid)[0] is None):
                head += ', but the plan has them write nothing'
            more = sessions_words(people, pid, kind)
            lines.append('<p>%s</p><p class="pp-tc-f">%s%s</p>%s' % (esc(head), esc(p['from'] or 'worked out from the plan'), pace_strip(people, pid, kind), '<p class="pp-tc-f">%s</p>' % esc(more) if more else ''))
        who = link_person(people, pid) if pid in people.devs else '<a href="%s">%s</a>' % (href_reviewer(pid), esc(pid))
        cards.append('<li class="pp-tc%s"><p class="pp-tc-n">%s</p><p class="pp-tc-r">%s</p>%s<p>%s</p></li>' % (' pp-tc-j' if is_joker(people, pid) else '', who, esc(role), ''.join(lines), ' &#183; '.join(links)))
    return card('The team, and where each pace comes from', '<ul class="pp-tcs">%s</ul>' % ''.join(cards), actions='<a href="%s">See the review queue</a>' % href('/reviews') if revs else '')

def _tracker_note(ctx, pid):
    keys, _by_state = _mine(ctx, pid)
    if not keys:
        return ''
    graph = ctx.plan['graph']['tasks']
    theirs = sum((1 for k in keys if graph[k].get('assignee') == pid))
    picked = sum((1 for k in keys if not graph[k].get('assignee')))
    if picked == 0:
        return ''
    if theirs == 0 and picked == len(keys):
        return callout('info', 'None of their %s is assigned to them in the tracker. The plan picked them for these because nobody is assigned: that is a suggestion of who could take them, not an order.' % _count(len(keys), 'task'), 'Tracker and plan')
    return callout('info', '%s of their %s %s theirs in the tracker. The plan picked them for the other %s that nobody is assigned to: that is a suggestion of who could take them, not an order.' % (num(theirs), _count(len(keys), 'task'), 'is' if theirs == 1 else 'are', num(picked)), 'Tracker and plan')

def _tab_hours(ctx, pid, base):
    from .web_flow import person_lanes
    return person_lanes(ctx, pid, base, 'hours')

def person_page(ctx):
    pid = ctx.params['id']
    people = ctx.people
    if pid not in people.devs:
        revs = _sched(ctx).get('reviewers') or {}
        if pid not in people.revs and pid not in revs:
            return None
        n = len((revs.get(pid) or {}).get('reviews') or [])
        return Page(pid, callout('info', 'They review code. The plan gives them %s.' % _count(n, 'review')) + '<p><a class="btn" href="%s">Open their reviewer page</a></p>' % (href_reviewer(pid) if pid in revs else href('/reviews')), subtitle='Reviewer', active='people', crumbs=crumbs([('People', href('/people')), (pid, None)]))
    f = _figures(ctx, pid)
    base = '/people/' + pid
    joker = _both(ctx, pid)
    revs = _reviews(ctx, pid) if joker else []
    figs = [stat(w, f[s], 'tasks', link=href('/tasks', who=pid, state=s)) for s, w in (('doing', 'Started'), ('review', 'In review'), ('ready', 'Can start'), ('waiting', 'Blocked'))]
    if joker:
        figs = [stat('Reviews today', len(_reviews_on(ctx, pid, _today(ctx))), 'reviews they pass', link=href(base, tab='now')), stat('Reviews in all', len(revs), "in the plan's order", link=href('/reviewers/' + pid, tab='queue'))] + figs
    figs = stats(figs)
    tab = ctx.query.get('tab')
    tab = 'map' if tab == 'paths' else tab if tab in dict(TABS) else 'now'
    items = [(t, w, href(base, tab=t, zoom='hours' if t == 'hours' else None)) for t, w in TABS]
    if joker:
        items.append(('reviews', 'Their review queue', href_reviewer(pid)))
    bar = tabs(items, tab, label='Their views')
    body = {'now': _tab_now, 'next': _tab_next, 'waiting': _tab_waiting, 'hours': lambda c, p: _tab_hours(c, p, base), 'map': _tab_map, 'calendar': _tab_calendar, 'pace': _tab_pace}[tab](ctx, pid)
    head = '<p class="pp-say">%s</p>' % esc(_headline(ctx, pid))
    return Page(pid, figs + pace_line(ctx, pid) + head + _tracker_note(ctx, pid) + bar + body, subtitle='%s; %s and %s the plan gives them.' % (joker_words(people, pid).capitalize(), _count(len(revs), 'review'), _count(f['held'], 'open task')) if joker else '%s the plan gives them.' % _count(f['held'], 'open task'), active='people', crumbs=crumbs([('People', href('/people')), (pid, None)]))
ROUTES = [('/people', people_page), ('/people/<id>', person_page)]
