"""
Self-contained HTML "Mission Control" dashboard (Phase 5 evidence).

No external libraries: the plan JSON and benchmark JSON are embedded in the
page and drawn with inline SVG + vanilla JavaScript, so the file opens offline
in any browser and can be screenshotted for the report.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ParcelPilot Mission Control</title>
<style>
:root{
  --bg:#f4f3ef; --surface:#fcfcfb; --surface-2:#efeee9; --border:#dedcd4;
  --ink:#0b0b0b; --ink-2:#52514e; --ink-3:#8a887f; --grid:#e6e4dc;
  --s1:#2a78d6; --s2:#eb6834; --s3:#1baf7a; --s4:#eda100; --s5:#e87ba4; --s6:#008300; --s7:#6250d6; --s8:#e34948;
  --seq-0:#eaf2fc; --seq-1:#b9d3f3; --seq-2:#7fb0ea; --seq-3:#3f86dc; --seq-4:#1d5fae; --seq-5:#123e74;
  --good:#0a7d32; --bad:#c0262d; --accent:#2a78d6;
  color-scheme:light;
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --bg:#111110; --surface:#1a1a19; --surface-2:#232321; --border:#33332f;
  --ink:#f0efec; --ink-2:#c3c2b7; --ink-3:#8f8d84; --grid:#2c2c29;
  --s1:#3987e5; --s2:#d95926; --s3:#199e70; --s4:#c98500; --s5:#d55181; --s6:#0ca30c; --s7:#9085e9; --s8:#e66767;
  --seq-0:#1c2633; --seq-1:#1f3a5c; --seq-2:#245089; --seq-3:#2f6dbd; --seq-4:#5c93db; --seq-5:#a3c4ef;
  --good:#3fbf6a; --bad:#f06a6a; --accent:#3987e5; color-scheme:dark;}}
:root[data-theme="dark"]{
  --bg:#111110; --surface:#1a1a19; --surface-2:#232321; --border:#33332f;
  --ink:#f0efec; --ink-2:#c3c2b7; --ink-3:#8f8d84; --grid:#2c2c29;
  --s1:#3987e5; --s2:#d95926; --s3:#199e70; --s4:#c98500; --s5:#d55181; --s6:#0ca30c; --s7:#9085e9; --s8:#e66767;
  --seq-0:#1c2633; --seq-1:#1f3a5c; --seq-2:#245089; --seq-3:#2f6dbd; --seq-4:#5c93db; --seq-5:#a3c4ef;
  --good:#3fbf6a; --bad:#f06a6a; --accent:#3987e5; color-scheme:dark;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:1240px;margin:0 auto;padding:24px 16px 64px}
header{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:12px;margin-bottom:20px}
.brand{display:flex;align-items:center;gap:12px}
.logo{width:42px;height:42px;border-radius:12px;background:var(--accent);display:grid;place-items:center}
h1{margin:0;font-size:24px;letter-spacing:-.02em}
.sub{color:var(--ink-2);font-size:13px}
.pipeline{display:flex;flex-wrap:wrap;gap:6px;font-size:12px;color:var(--ink-2)}
.pipeline span{background:var(--surface);border:1px solid var(--border);border-radius:999px;padding:3px 10px}
.pipeline b{color:var(--ink)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:16px}
.kpi{background:var(--surface);border:1px solid var(--border);border-radius:14px;padding:14px 16px}
.kpi .l{font-size:12px;color:var(--ink-2)} .kpi .v{font-size:26px;font-weight:650;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.kpi .h{font-size:12px;color:var(--ink-3)}
.card{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:18px;margin-bottom:16px;min-width:0}
.card h2{margin:0 0 2px;font-size:16px} .card .d{margin:0 0 14px;color:var(--ink-2);font-size:13px}
.tag{font-size:11px;font-weight:600;color:var(--accent);text-transform:uppercase;letter-spacing:.06em}
.grid2{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:16px}
.grid2b{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
@media (max-width:860px){.grid2,.grid2b{grid-template-columns:1fr}}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}
.chip{border:1px solid var(--border);background:var(--surface-2);color:var(--ink);border-radius:999px;padding:4px 12px;font:inherit;font-size:12px;cursor:pointer}
.chip[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);color:#fff}
svg.chart text{fill:var(--ink-2);font-size:11px}
.map{width:100%;aspect-ratio:1/1;max-height:640px;display:block}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}
th{text-align:left;color:var(--ink-2);font-weight:600;border-bottom:1px solid var(--border);padding:6px 8px;white-space:nowrap}
td{border-bottom:1px solid var(--grid);padding:6px 8px;vertical-align:top}
td.n,th.n{text-align:right}
.pill{display:inline-flex;align-items:center;gap:5px;font-size:12px}
.dot{width:9px;height:9px;border-radius:50%;display:inline-block;flex:none}
.ok{color:var(--good);font-weight:600} .late{color:var(--bad);font-weight:600}
.itin{max-height:560px;overflow:auto}
.van{display:flex;height:46px;border-radius:8px;overflow:hidden;background:var(--surface-2);border:1px solid var(--border);gap:2px}
.van div{height:100%;display:grid;place-items:center;font-size:10px;color:#fff;min-width:2px;overflow:hidden;white-space:nowrap}
.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;color:var(--ink-2);margin:8px 0}
.heat td{text-align:right;padding:4px 6px;font-size:12px;border:2px solid var(--surface);white-space:nowrap}
.tip{position:fixed;pointer-events:none;background:var(--surface);color:var(--ink);border:1px solid var(--border);border-radius:10px;padding:8px 10px;font-size:12px;box-shadow:0 6px 24px rgba(0,0,0,.18);display:none;z-index:9;max-width:280px}
.tip b{display:block;margin-bottom:2px}
.algo td:first-child{font-weight:600;white-space:nowrap}
.phase-h{display:flex;align-items:center;gap:12px;margin:34px 0 14px;font-size:19px;letter-spacing:-.01em}
.phase-h span{background:var(--accent);color:#fff;border-radius:8px;padding:3px 10px;font-size:13px;font-weight:700;white-space:nowrap}
footer{color:var(--ink-3);font-size:12px;text-align:center;margin-top:24px}
.themebtn{border:1px solid var(--border);background:var(--surface);color:var(--ink);border-radius:999px;padding:4px 12px;font:inherit;font-size:12px;cursor:pointer}
</style></head>
<body><div class="wrap">
<header>
  <div class="brand">
    <div class="logo"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7l9-4 9 4-9 4-9-4z"/><path d="M3 7v10l9 4 9-4V7"/><path d="M12 11v10"/></svg></div>
    <div><h1>ParcelPilot · Mission Control</h1><div class="sub" id="subtitle"></div></div>
  </div>
  <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
    <div class="pipeline"><span><b>1</b> Merge sort</span><span><b>2</b> 0/1 Knapsack DP</span><span><b>3</b> Dijkstra</span><span><b>4</b> NN-TSP + 2-opt</span></div>
    <button class="themebtn" id="theme">Toggle theme</button>
  </div>
</header>

<section class="kpis" id="kpis"></section>

<!-- ============================ PHASE 1 ============================ -->
<h2 class="phase-h"><span>Phase 1</span>Courier Problem Design and Planning</h2>
<div class="card"><span class="tag">Phase 1 · Design</span><h2>Algorithms used</h2>
  <div class="scroll"><table class="algo">
  <tr><th>Step</th><th>Algorithm</th><th>Complexity</th><th>Why it fits</th></tr>
  <tr><td>1 · Prioritise</td><td>Merge sort on (deadline, −priority, weight)</td><td>O(n log n), stable</td><td>Guaranteed n log n and stable, so ties keep booking order</td></tr>
  <tr><td>2 · Pack</td><td>0/1 knapsack dynamic programming</td><td>O(n·W)</td><td>Exact best value for integer kg capacity; greedy can be up to 50% worse</td></tr>
  <tr><td>3 · Paths</td><td>Dijkstra with a binary heap, from each stop</td><td>O(k·(V+E) log V)</td><td>Non-negative road lengths; sparse graph, k ≪ V</td></tr>
  <tr><td>4 · Route</td><td>Nearest-neighbour TSP, then 2-opt</td><td>O(k²) per pass</td><td>TSP is NP-hard; NN is fast and 2-opt removes crossings</td></tr>
  <tr><td>Verify</td><td>Brute force, Floyd–Warshall, Held–Karp</td><td>exponential / O(V³)</td><td>Reference answers used only in tests</td></tr>
  </table></div>
</div>

<!-- ============================ PHASE 2 ============================ -->
<h2 class="phase-h"><span>Phase 2</span>Package Prioritisation and Box Filling</h2>
<div class="card"><span class="tag">Phase 2.1 · Sorting</span><h2>Dispatch queue (merge sort)</h2>
  <p class="d">The first parcels after sorting by earliest deadline, then higher priority, then lighter weight.</p>
  <div class="scroll"><table id="queue"></table></div>
</div>
<div class="card"><span class="tag">Phase 2.2 · DP evidence</span><h2>Knapsack DP table (trip 1, first rows)</h2>
  <p class="d">dp[i][c] = best value using the first i parcels with capacity c. Darker = more value.</p>
  <div class="scroll"><table class="heat" id="heat"></table></div>
</div>
<div class="card"><span class="tag">Phase 2.3 · Packing plan</span><h2 id="packTitle">Van load</h2>
  <p class="d">Parcels chosen by the knapsack DP, drawn as one bar where each block's width is its weight. Order is the LIFO loading order: left is loaded first (deepest) and is delivered last. Follows the trip selected in Phase 3.</p>
  <div class="legend" id="prioLegend"></div>
  <div class="van" id="van"></div>
  <div class="legend" id="vanCap"></div>
</div>

<!-- ============================ PHASE 3 ============================ -->
<h2 class="phase-h"><span>Phase 3</span>Route Maker and Graph Processing</h2>
<div class="grid2">
  <div class="card"><span class="tag">Phase 3.1 · Graph + route</span><h2>City map and delivery route</h2>
    <p class="d">Grey lines are roads. The highlighted line follows the real Dijkstra road path between stops; numbers show the visiting order.</p>
    <div class="chips" id="tripChips"></div>
    <svg class="map" id="map" role="img" aria-label="Road network with the selected delivery route"></svg>
  </div>
  <div class="card"><span class="tag">Phase 3.2 · Itinerary</span><h2 id="itinTitle">Trip itinerary</h2>
    <p class="d" id="itinSub"></p>
    <div class="itin"><table id="itin"></table></div>
  </div>
</div>
<div class="card"><span class="tag">Phase 3.3 · All trips</span><h2>Day plan</h2>
  <p class="d">Each trip: parcels chosen by DP, route length after nearest neighbour and after 2-opt.</p>
  <div class="scroll"><table id="trips"></table></div>
</div>

<!-- ============================ PHASE 4 ============================ -->
<h2 class="phase-h"><span>Phase 4</span>Performance Testing and Optimization</h2>
<div class="card"><span class="tag">Phase 4.1 · This run</span><h2>Runtime of major steps</h2>
  <p class="d">Wall-clock time per pipeline step for this plan (all trips).</p>
  <div id="steps"></div>
</div>
<div id="benchWrap"></div>

<!-- ============================ PHASE 5 ============================ -->
<h2 class="phase-h"><span>Phase 5</span>Final Report and Demonstration</h2>
<div class="card"><span class="tag">Phase 5 · Result</span><h2>Result explanation</h2>
  <div id="explain" style="color:var(--ink-2)"></div>
</div>
<footer>Generated by ParcelPilot · ADA Capstone · open offline, no external libraries</footer>
</div>
<div class="tip" id="tip"></div>

<script>
const DATA = __DATA__;
const BENCH = __BENCH__;
const $ = s => document.querySelector(s);
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const NS = "http://www.w3.org/2000/svg";
const el = (tag, attrs = {}, parent) => { const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
const clock = m => { const t = Math.round(m) + 480; return String(Math.floor(t/60)%24).padStart(2,"0")+":"+String(t%60).padStart(2,"0"); };
const fmt = (x, d=1) => Number(x).toLocaleString(undefined,{minimumFractionDigits:d,maximumFractionDigits:d});
const PRIO = {EXPRESS:"--s7", PRIORITY:"--s2", STANDARD:"--s3"};
const tip = $("#tip");
function showTip(ev, html){ tip.innerHTML = html; tip.style.display="block";
  const x = Math.min(ev.clientX + 14, innerWidth - tip.offsetWidth - 8), y = Math.min(ev.clientY + 14, innerHeight - tip.offsetHeight - 8);
  tip.style.left = x+"px"; tip.style.top = y+"px"; }
function hideTip(){ tip.style.display="none"; }

// ---------- theme toggle
$("#theme").onclick = () => { const r = document.documentElement;
  const dark = r.dataset.theme ? r.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  r.dataset.theme = dark ? "light" : "dark"; renderAll(); };

// ---------- KPIs
const trips = DATA.trips;
const delivered = trips.reduce((a,t)=>a+t.load_order.length,0);
const onTime = trips.reduce((a,t)=>a+t.stops.reduce((b,s)=>b+s.parcels.filter(p=>!p.late).length,0),0);
const dist = trips.reduce((a,t)=>a+t.route_length,0), nnDist = trips.reduce((a,t)=>a+t.nn_length,0);
const util = trips.reduce((a,t)=>a+t.dp_weight,0)/(trips.length*DATA.capacity);
$("#subtitle").textContent = `${DATA.dataset} · ${DATA.locations.length-1} customers · ${DATA.roads.length} roads · ${DATA.vans} van(s) × ${DATA.capacity} kg`;
$("#kpis").innerHTML = [
  ["Parcels delivered", `${delivered}`, `of ${DATA.sorted_queue.length} booked`],
  ["Trips", `${trips.length} <span style="font-size:14px;color:var(--ink-3)">/ ${DATA.vans} vans</span>`, `${clock(Math.min(...trips.map(t=>t.start)))} – ${clock(Math.max(...trips.map(t=>t.end)))}`],
  ["Total route", `${fmt(dist/10)} km`, `${fmt(dist)} map units`],
  ["On time", `${fmt(100*onTime/Math.max(delivered,1))}%`, `${onTime} of ${delivered} parcels`],
  ["Van utilisation", `${fmt(100*util)}%`, "average load / capacity"],
  ["2-opt saving", `${fmt(100*(nnDist-dist)/nnDist)}%`, "shorter than nearest neighbour"],
].map(([l,v,h])=>`<div class="kpi"><div class="l">${l}</div><div class="v">${v}</div><div class="h">${h}</div></div>`).join("");

// ---------- trip chips
let cur = 0;
$("#tripChips").innerHTML = trips.map((t,i)=>`<button class="chip" data-i="${i}" aria-pressed="${i===0}">Trip ${t.trip} · V${t.van}</button>`).join("");
$("#tripChips").onclick = e => { const b = e.target.closest(".chip"); if(!b) return; cur = +b.dataset.i;
  document.querySelectorAll(".chip").forEach(c=>c.setAttribute("aria-pressed", c===b)); renderTrip(); };

// ---------- map
const L = Object.fromEntries(DATA.locations.map(l=>[l.node_id,l]));
function renderMap(){
  const svg = $("#map"); svg.innerHTML = ""; svg.setAttribute("viewBox","-4 -4 108 108");
  const g = el("g",{transform:"translate(0,100) scale(1,-1)"},svg);
  const defs = el("defs",{},svg);
  const mk = el("marker",{id:"arr",viewBox:"0 0 10 10",refX:"6",refY:"5",markerWidth:"4",markerHeight:"4",orient:"auto-start-reverse"},defs);
  el("path",{d:"M0,0 L10,5 L0,10 z",fill:css("--s1")},mk);
  for (const [u,v] of DATA.roads) el("line",{x1:L[u].x,y1:L[u].y,x2:L[v].x,y2:L[v].y,stroke:css("--grid"),"stroke-width":.45},g);
  const t = trips[cur];
  // other trips' stops, recessive
  const stopsThis = new Set(t.stop_order);
  // route path
  t.stops.forEach(s=>{
    const pts = s.path.map(n=>`${L[n].x},${L[n].y}`).join(" ");
    el("polyline",{points:pts,fill:"none",stroke:css("--surface"),"stroke-width":2.2,"stroke-linejoin":"round"},g);
    el("polyline",{points:pts,fill:"none",stroke:css("--s1"),"stroke-width":1.1,"stroke-linejoin":"round","stroke-linecap":"round","marker-end":"url(#arr)"},g);
  });
  for (const l of DATA.locations){
    if (l.is_depot) continue;
    const on = stopsThis.has(l.node_id);
    const c = el("circle",{cx:l.x,cy:l.y,r:on?1.5:0.9,fill:on?css("--s1"):css("--ink-3"),stroke:css("--surface"),"stroke-width":.5},g);
    const hit = el("circle",{cx:l.x,cy:l.y,r:3,fill:"transparent"},g);
    const stop = t.stops.find(s=>s.node===l.node_id);
    hit.addEventListener("mousemove",ev=>showTip(ev,`<b>${l.name}</b>node ${l.node_id}`+(stop?`<br>ETA ${clock(stop.arrival)} · ${stop.parcels.length} parcel(s)`:"<br>not on this trip")));
    hit.addEventListener("mouseleave",hideTip);
  }
  // order labels (in an unflipped layer)
  t.stop_order.slice(1,-1).forEach((n,i)=>{ const l = L[n];
    const gx = el("g",{},svg);
    el("circle",{cx:l.x,cy:100-l.y,r:2.6,fill:css("--surface"),stroke:css("--s1"),"stroke-width":.5},gx);
    const tx = el("text",{x:l.x,y:100-l.y+1,"text-anchor":"middle","font-size":"2.8","font-weight":"700"},gx);
    tx.style.fill = css("--ink"); tx.textContent = i+1; gx.style.pointerEvents="none"; });
  const d = L[0];
  const hub = el("rect",{x:d.x-2.6,y:100-d.y-2.6,width:5.2,height:5.2,rx:1.2,fill:css("--ink"),stroke:css("--surface"),"stroke-width":.6},svg);
  const ht = el("text",{x:d.x,y:100-d.y-4,"text-anchor":"middle","font-size":"3","font-weight":"700"},svg); ht.textContent="HUB"; ht.style.fill=css("--ink");
  hub.addEventListener("mousemove",ev=>showTip(ev,`<b>${d.name}</b>depot · trips start and end here`)); hub.addEventListener("mouseleave",hideTip);
}

// ---------- itinerary
function renderItin(){
  const t = trips[cur];
  $("#itinTitle").textContent = `Trip ${t.trip} itinerary · van ${t.van}`;
  $("#itinSub").textContent = `Departs ${clock(t.start)}, back ${clock(t.end)} · ${t.load_order.length} parcels · ${t.dp_weight}/${DATA.capacity} kg · ${fmt(t.route_length)} units`;
  let rows = `<tr><th>#</th><th>Stop</th><th class="n">ETA</th><th>Parcels</th></tr>`;
  t.stops.forEach((s,i)=>{
    const ps = s.parcels.length ? s.parcels.map(p=>`<div class="pill"><span class="dot" style="background:var(${PRIO[p.priority]})"></span>${p.parcel_id} · ${p.weight} kg · due ${clock(p.deadline)} <span class="${p.late?"late":"ok"}">${p.late?"✘ late":"✔"}</span></div>`).join("") : `<span style="color:var(--ink-3)">return to hub</span>`;
    rows += `<tr><td>${i+1}</td><td>${s.name}<div style="color:var(--ink-3);font-size:12px">+${fmt(s.leg,2)} units · ${s.path.length-1} road hops</div></td><td class="n">${clock(s.arrival)}</td><td>${ps}</td></tr>`;
  });
  $("#itin").innerHTML = rows;
}

// ---------- packing
$("#prioLegend").innerHTML = Object.entries(PRIO).map(([k,v])=>`<span class="pill"><span class="dot" style="background:var(${v})"></span>${k}</span>`).join("") + `<span class="pill">▲ = fragile</span>`;
function renderPack(){
  const t = trips[cur];
  $("#packTitle").textContent = `Van load · trip ${t.trip} (${t.dp_weight} of ${DATA.capacity} kg, DP value ${t.dp_value} pts)`;
  const van = $("#van"); van.innerHTML = "";
  t.load_order.forEach((p,i)=>{ const d = document.createElement("div");
    d.style.flex = `${p.weight} 0 0`; d.style.background = `var(${PRIO[p.priority]})`;
    d.textContent = p.weight >= 6 ? (p.fragile?"▲ ":"")+p.parcel_id.slice(3) : "";
    d.onmousemove = ev => showTip(ev, `<b>${p.parcel_id}</b>load #${i+1} · ${p.weight} kg · ${p.priority}<br>value ${p.value} pts · due ${clock(p.deadline)}${p.fragile?"<br>fragile - kept on top":""}<br>to ${L[p.destination].name}`);
    d.onmouseleave = hideTip; van.appendChild(d); });
  const free = DATA.capacity - t.dp_weight;
  if (free > 0){ const d = document.createElement("div"); d.style.flex = `${free} 0 0`; d.style.background="transparent"; van.appendChild(d); }
  $("#vanCap").innerHTML = `<span>← loaded first (back of van)</span><span style="margin-left:auto">${free} kg free · door →</span>`;
}

// ---------- DP heatmap
function renderHeat(){
  const T = trips[0].dp_table_preview; if(!T.length){ $("#heat").innerHTML="<tr><td>Table not kept (space-optimised DP used).</td></tr>"; return; }
  const W = T[0].length-1, step = Math.max(1, Math.ceil(W/8)); const cols=[]; for(let c=0;c<=W;c+=step) cols.push(c); if(cols[cols.length-1]!==W) cols.push(W);
  const mx = Math.max(...T.flat()) || 1; const q = DATA.sorted_queue;
  let h = `<tr><th>i</th><th>parcel</th>${cols.map(c=>`<th class="n">c=${c}</th>`).join("")}</tr>`;
  T.forEach((row,i)=>{ h += `<tr><td>${i}</td><td>${i?q[i-1]:"–"}</td>` + cols.map(c=>{ const v=row[c], lvl=Math.min(5,Math.floor(6*v/(mx+1)));
    return `<td style="background:var(--seq-${lvl});color:${lvl>=3?"#fff":"var(--ink)"}">${v}</td>`; }).join("") + "</tr>"; });
  $("#heat").innerHTML = h;
}

// ---------- step bars
function renderSteps(){
  const e = Object.entries(DATA.timings), mx = Math.max(...e.map(x=>x[1])) || 1, tot = e.reduce((a,x)=>a+x[1],0);
  $("#steps").innerHTML = e.map(([k,v])=>`<div style="display:grid;grid-template-columns:150px 1fr 72px;gap:10px;align-items:center;margin:7px 0">
    <span style="color:var(--ink-2);font-size:12px">${k.replace(/_/g," ")}</span>
    <div style="height:14px;background:var(--surface-2);border-radius:4px;overflow:hidden"><div style="height:100%;width:${Math.max(.5,100*v/mx)}%;background:var(--s1);border-radius:0 4px 4px 0"></div></div>
    <span style="text-align:right;font-variant-numeric:tabular-nums;font-size:12px">${fmt(v*1000,2)} ms</span></div>`).join("")
    + `<div style="color:var(--ink-3);font-size:12px;margin-top:8px">Total ${fmt(tot*1000,2)} ms</div>`;
}

// ---------- trips table
function renderTrips(){
  let h = `<tr><th>Trip</th><th>Van</th><th>Window</th><th class="n">Parcels</th><th class="n">Load</th><th class="n">DP value</th><th class="n">Stops</th><th class="n">NN length</th><th class="n">2-opt length</th><th class="n">Saving</th><th class="n">On time</th></tr>`;
  trips.forEach(t=>{ const on = t.stops.reduce((b,s)=>b+s.parcels.filter(p=>!p.late).length,0);
    h += `<tr><td>${t.trip}</td><td>V${t.van}</td><td>${clock(t.start)}–${clock(t.end)}</td><td class="n">${t.load_order.length}</td><td class="n">${t.dp_weight} kg</td><td class="n">${t.dp_value}</td><td class="n">${t.stops.length-1}</td><td class="n">${fmt(t.nn_length,2)}</td><td class="n">${fmt(t.route_length,2)}</td><td class="n">${fmt(100*(t.nn_length-t.route_length)/(t.nn_length||1))}%</td><td class="n ${on===t.load_order.length?"ok":"late"}">${on}/${t.load_order.length}</td></tr>`; });
  $("#trips").innerHTML = h;
}

// ---------- generic line chart (single y axis, hover crosshair)
function lineChart(host, {title, desc, xs, series, xLabel, yLabel, log=false, fmtY=v=>fmt(v,2), ratio=false}){
  const card = document.createElement("div"); card.className="card";
  card.innerHTML = `<span class="tag">Phase 4 · Benchmark</span><h2>${title}</h2><p class="d">${desc}</p>`;
  const legend = document.createElement("div"); legend.className="legend";
  legend.innerHTML = series.length>1 ? series.map((s,i)=>`<span class="pill"><span class="dot" style="background:var(--s${i+1})"></span>${s.name}</span>`).join("") : "";
  card.appendChild(legend); host.appendChild(card);
  const Wd=560, H=280, m={l:58,r:16,t:10,b:40};
  const svg = el("svg",{viewBox:`0 0 ${Wd} ${H}`,width:"100%",role:"img","aria-label":title,class:"chart"}); card.appendChild(svg);
  const all = series.flatMap(s=>s.values).filter(v=>v!=null && v>0);
  let y0 = log? Math.min(...all) : 0, y1 = Math.max(...all);
  if (ratio){ y0 = Math.min(1, Math.floor(Math.min(...all)*50)/50); y1 = Math.max(y0+0.05, Math.ceil(y1*50)/50); }       // ratio charts: 1.00 = optimal baseline
  const ty = v => log? Math.log10(v) : v; let a=ty(y0), b=ty(y1); if(log){a=Math.floor(a); b=Math.ceil(b);} else if(!ratio){ b*=1.08; }
  // x positions are evenly spaced by index (sizes double each step, so this reads like a log axis)
  const X = x => m.l + 12 + xs.indexOf(x)/Math.max(1,xs.length-1)*(Wd-m.l-m.r-24), Y = v => H-m.b - (ty(v)-a)/(b-a||1)*(H-m.t-m.b);
  const ticks = log? Array.from({length:b-a+1},(_, i)=>10**(a+i)) : Array.from({length:5},(_, i)=>a+((b-a)/4)*i);
  ticks.forEach(v=>{ const y = Y(v);
    el("line",{x1:m.l,x2:Wd-m.r,y1:y,y2:y,stroke:css("--grid")},svg);
    const t = el("text",{x:m.l-6,y:y+4,"text-anchor":"end"},svg); t.textContent = fmtY(v); });
  xs.forEach(x=>{ const t = el("text",{x:X(x),y:H-m.b+16,"text-anchor":"middle"},svg); t.textContent = x.toLocaleString(); });
  const xl = el("text",{x:(Wd+m.l)/2,y:H-6,"text-anchor":"middle"},svg); xl.textContent = xLabel;
  const yl = el("text",{x:14,y:(H-m.b+m.t)/2,"text-anchor":"middle",transform:`rotate(-90 14 ${(H-m.b+m.t)/2})`},svg); yl.textContent = yLabel;
  el("line",{x1:m.l,x2:Wd-m.r,y1:H-m.b,y2:H-m.b,stroke:css("--ink-3")},svg);
  series.forEach((s,i)=>{ const col = css(`--s${i+1}`);
    const pts = xs.map((x,j)=>[x,s.values[j]]).filter(p=>p[1]!=null && p[1]>0);
    el("polyline",{points:pts.map(p=>`${X(p[0])},${Y(p[1])}`).join(" "),fill:"none",stroke:col,"stroke-width":2,"stroke-linejoin":"round"},svg);
    pts.forEach(p=>el("circle",{cx:X(p[0]),cy:Y(p[1]),r:4,fill:col,stroke:css("--surface"),"stroke-width":2},svg));
    if (series.length<=4 && pts.length){ const last=pts[pts.length-1]; }
  });
  const cross = el("line",{y1:m.t,y2:H-m.b,stroke:css("--ink-3"),"stroke-dasharray":"3 3",visibility:"hidden"},svg);
  const hit = el("rect",{x:m.l,y:m.t,width:Wd-m.l-m.r,height:H-m.t-m.b,fill:"transparent"},svg);
  hit.addEventListener("mousemove",ev=>{ const r = svg.getBoundingClientRect(); const px = (ev.clientX-r.left)*Wd/r.width;
    let j=0, best=1e9; xs.forEach((x,k)=>{ const d=Math.abs(X(x)-px); if(d<best){best=d;j=k;} });
    cross.setAttribute("x1",X(xs[j])); cross.setAttribute("x2",X(xs[j])); cross.setAttribute("visibility","visible");
    showTip(ev, `<b>${xLabel} = ${xs[j].toLocaleString()}</b>` + series.map((s,i)=>`<div class="pill"><span class="dot" style="background:var(--s${i+1})"></span>${s.name}: ${s.values[j]==null?"–":fmtY(s.values[j])}</div>`).join("")); });
  hit.addEventListener("mouseleave",()=>{ hideTip(); cross.setAttribute("visibility","hidden"); });
}

function renderBench(){
  const host = $("#benchWrap"); host.innerHTML="";
  if(!BENCH){ host.innerHTML = `<div class="card"><h2>Benchmarks</h2><p class="d">Run <code>python main.py benchmark</code> then <code>python main.py report</code> to add the Phase 4 charts here.</p></div>`; return; }
  const grid = document.createElement("div"); grid.className="grid2b"; host.appendChild(grid);
  const ms = v => v==null?null:v*1000, msf = v => v>=100? fmt(v,0)+" ms" : v>=1? fmt(v,1)+" ms" : fmt(v,3)+" ms";
  const S = BENCH.sorting;
  lineChart(grid,{title:"E1 · Sorting time vs parcels",desc:"Log scale. Insertion sort grows as n²; the three n log n sorts stay close together.",xs:S.map(r=>r.n),xLabel:"parcels (n)",yLabel:"time (log scale)",log:true,fmtY:msf,
    series:[["Merge sort","merge"],["Quick sort","quick"],["Heap sort","heap"],["Insertion sort","insertion"],["Python Timsort","timsort"]].map(([n,k])=>({name:n,values:S.map(r=>ms(r[k]))}))});
  const K = BENCH.knapsack;
  lineChart(grid,{title:"E2 · Knapsack time vs parcels (W = 200 kg)",desc:"Both DP versions grow linearly with n·W. Greedy is much faster but gives a worse answer.",xs:K.map(r=>r.n),xLabel:"parcels (n)",yLabel:"time",fmtY:msf,
    series:[{name:"DP, 2-D table",values:K.map(r=>ms(r.dp_2d))},{name:"DP, 1-D optimised",values:K.map(r=>ms(r.dp_1d))},{name:"Greedy approx.",values:K.map(r=>ms(r.greedy))}]});
  const D = BENCH.dijkstra;
  lineChart(grid,{title:"E3 · Dijkstra time vs graph size",desc:"One single-source run, averaged over 5 sources. Grows close to linear because E ≈ 3V.",xs:D.map(r=>r.V),xLabel:"nodes |V|",yLabel:"time",fmtY:msf,
    series:[{name:"Dijkstra (binary heap)",values:D.map(r=>ms(r.dijkstra))}]});
  const T = BENCH.tsp;
  lineChart(grid,{title:"E4 · Route construction time vs stops",desc:"Log scale. Held–Karp (exact) explodes as 2^k, so it only runs up to 11 stops.",xs:T.map(r=>r.k),xLabel:"stops (k)",yLabel:"time (log scale)",log:true,fmtY:msf,
    series:[{name:"Nearest neighbour",values:T.map(r=>ms(r.nn))},{name:"2-opt",values:T.map(r=>ms(r.two_opt))},{name:"Held–Karp exact",values:T.map(r=>ms(r.held_karp))}]});
  const Tq = T.filter(r=>r.nn_ratio!=null);
  lineChart(grid,{title:"E4 · Route quality vs optimal",desc:"Tour length ÷ Held–Karp optimum (1.00 = optimal), averaged over 3 random cities.",xs:Tq.map(r=>r.k),xLabel:"stops (k)",yLabel:"ratio to optimum",ratio:true,fmtY:v=>fmt(v,3),
    series:[{name:"Nearest neighbour",values:Tq.map(r=>r.nn_ratio)},{name:"NN + 2-opt",values:Tq.map(r=>r.two_opt_ratio)}]});
  const K2 = BENCH.knapsack;
  lineChart(grid,{title:"E2 · Greedy packing quality",desc:"Greedy value ÷ DP optimum (1.00 = optimal). The DP is always optimal.",xs:K2.map(r=>r.n),xLabel:"parcels (n)",yLabel:"ratio to optimum",ratio:true,fmtY:v=>fmt(v,3),
    series:[{name:"Greedy ÷ DP optimum",values:K2.map(r=>r.greedy_ratio)}]});
  // pipeline table
  const P = BENCH.pipeline, steps = ["sorting","graph_build","knapsack_dp","dijkstra","tsp_nearest_neighbour","two_opt","simulation"];
  const card = document.createElement("div"); card.className="card";
  card.innerHTML = `<span class="tag">Phase 4 · Benchmark</span><h2>E5 · End-to-end pipeline, small to largest</h2><p class="d">Milliseconds per step; the largest step in each row is in bold.</p>
   <div class="scroll"><table><tr><th>Dataset</th><th class="n">Parcels</th><th class="n">Customers</th><th class="n">Vans</th><th class="n">Trips</th>${steps.map(s=>`<th class="n">${s.replace(/_/g," ").replace("tsp nearest neighbour","nearest nbr")}</th>`).join("")}<th class="n">Total</th><th class="n">On time</th></tr>
   ${P.map(r=>{ const mx=Math.max(...steps.map(s=>r[s])); return `<tr><td>${r.label}</td><td class="n">${r.parcels}</td><td class="n">${r.customers}</td><td class="n">${r.vans}</td><td class="n">${r.trips}</td>${steps.map(s=>`<td class="n" style="${r[s]===mx?"font-weight:700":""}">${fmt(r[s]*1000,1)}</td>`).join("")}<td class="n">${fmt(r.total*1000,1)}</td><td class="n">${fmt(100*r.on_time)}%</td></tr>`;}).join("")}</table></div>`;
  host.appendChild(card);
  if (BENCH.optimisation){
    const O = BENCH.optimisation, c2 = document.createElement("div"); c2.className="card";
    c2.innerHTML = `<span class="tag">Phase 4 · Optimisation</span><h2>E6 · Before vs after optimisation</h2><p class="d">Caching Dijkstra results is exact and needs far fewer searches. The DP window (only the 60 most urgent parcels) is much faster but is a heuristic, so quality can move either way.</p>
     <div class="scroll"><table><tr><th>Dataset</th><th>Variant</th><th class="n">Total time</th><th class="n">Speed-up</th><th class="n">Dijkstra runs</th><th class="n">Trips</th><th class="n">Distance</th><th class="n">On time</th></tr>
     ${O.map(r=>{ const base = O.find(x=>x.label===r.label).total; return `<tr><td>${r.label}</td><td>${r.variant}</td><td class="n">${fmt(r.total*1000,1)} ms</td><td class="n">${fmt(base/r.total,2)}×</td><td class="n">${r.dijkstra_runs}</td><td class="n">${r.trips}</td><td class="n">${fmt(r.distance,0)}</td><td class="n">${fmt(100*r.on_time)}%</td></tr>`;}).join("")}</table></div>`;
    host.appendChild(c2);
  }
}

// ---------- Phase 2.1 dispatch queue
function renderQueue(){
  const P = Object.fromEntries(trips.flatMap(t=>t.load_order).map(p=>[p.parcel_id,p]));
  const rows = DATA.sorted_queue.slice(0,10).map((id,i)=>{ const p=P[id]; if(!p) return `<tr><td>${i+1}</td><td>${id}</td><td colspan="5">not planned</td></tr>`;
    return `<tr><td class="n">${i+1}</td><td>${id}</td><td><span class="pill"><span class="dot" style="background:var(${PRIO[p.priority]})"></span>${p.priority}</span></td><td class="n">${clock(p.deadline)}</td><td class="n">${p.weight} kg</td><td class="n">${p.value}</td><td>${L[p.destination].name}</td></tr>`; }).join("");
  $("#queue").innerHTML = `<tr><th class="n">#</th><th>Parcel</th><th>Service</th><th class="n">Deadline</th><th class="n">Weight</th><th class="n">Value</th><th>Destination</th></tr>${rows}
    <tr><td colspan="7" style="color:var(--ink-3)">… ${DATA.sorted_queue.length-10} more parcels</td></tr>`;
}

// ---------- Phase 5 explanation
function renderExplain(){
  $("#explain").innerHTML = `<p>ParcelPilot planned <b>${delivered}</b> of ${DATA.sorted_queue.length} parcels in <b>${trips.length}</b> trips with ${DATA.vans} van(s).
  Merge sort put the most urgent parcels first. For every trip the knapsack DP picked the most valuable set that fits ${DATA.capacity} kg, which kept vans <b>${fmt(100*util)}%</b> full on average.</p>
  <p>Dijkstra found the real road distance between every pair of stops. Nearest neighbour built each route and 2-opt made it <b>${fmt(100*(nnDist-dist)/nnDist)}%</b> shorter in total.
  The simulated ETAs show <b>${fmt(100*onTime/Math.max(delivered,1))}%</b> of parcels arriving before their deadline.</p>
  <p style="color:var(--ink-3)">Full write-up: README.md · docs/PHASE1_DESIGN.md · docs/FINAL_REPORT.md</p>`;
}

function renderTrip(){ renderMap(); renderItin(); renderPack(); }
function renderAll(){ renderQueue(); renderTrip(); renderHeat(); renderSteps(); renderTrips(); renderBench(); renderExplain(); }
renderAll();
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", renderAll);
</script></body></html>
"""


def build_report(plan_json: dict, bench: Optional[dict], out_path) -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    html = (TEMPLATE
            .replace("__DATA__", json.dumps(plan_json, separators=(",", ":")))
            .replace("__BENCH__", json.dumps(bench, separators=(",", ":")) if bench else "null"))
    out.write_text(html, encoding="utf-8")
    return out
