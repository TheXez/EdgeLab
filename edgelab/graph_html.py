"""The Graph view, shared by the classic page and the Deck: a live money map of every streamed coin, polled
every 2 s from /api/flow. Nodes are coins; arcs with travelling particles are wallets seen leaving one coin for
another; spiking coins pulse. Each page maps the --g* tokens onto its own palette."""

CSS = r"""
.ping{font:600 12px ui-monospace,"SF Mono",Menlo,Consolas,monospace;padding:1px 6px;border-radius:5px;border:1px solid currentColor;opacity:.9}
.ping.good{color:var(--long,var(--up))}.ping.ok{color:var(--warn)}.ping.bad{color:var(--short,var(--down))}
.gbar{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:0 0 12px}
.gwin{display:inline-flex;gap:2px;background:var(--gp);border:1px solid var(--gl);border-radius:8px;padding:2px}
.gwin button{background:none;border:0;color:var(--gm);padding:6px 12px;border-radius:6px;cursor:pointer;font:inherit;font-weight:600;font-size:13px;min-height:32px}
@media (pointer:coarse){.gwin button{min-height:44px}.grow{padding:10px 0}}
#gTl line{vector-effect:non-scaling-stroke}
.gwin button[aria-pressed="true"]{background:var(--gi);color:inherit}
.ghint{color:var(--gm);font-size:13px;max-width:70ch}
.gkpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:0 0 10px}
.gkpi div{background:var(--gp);border:1px solid var(--gl);border-radius:10px;padding:10px 12px;min-width:0}
.gkpi span{display:block;font-size:11.5px;letter-spacing:.05em;text-transform:uppercase;color:var(--gm)}
.gkpi b{font-size:20px;font-weight:600;white-space:nowrap;font-variant-numeric:tabular-nums}
.gnote{color:var(--gm);font-size:13px;margin:0 0 12px;max-width:100ch}
.gmoney{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:14px;align-items:start}
.gwrap{position:relative;border-radius:12px;overflow:hidden;background:#0B0D11;height:clamp(380px,62vh,680px);touch-action:manipulation}
.gwrap canvas{display:block;width:100%;height:100%;cursor:crosshair}
.gtip{position:absolute;pointer-events:none;background:rgba(20,23,28,.94);color:#E6E8EB;border:1px solid var(--gl);border-radius:8px;padding:8px 10px;font-size:12.5px;line-height:1.4;max-width:260px;z-index:3}
.gtip b{font-weight:700}
.gsel{position:absolute;left:10px;top:10px;background:rgba(20,23,28,.9);color:#E6E8EB;border:1px solid var(--gl);border-radius:8px;padding:6px 10px;font-size:12.5px;z-index:3}
.gsel button{background:none;border:0;color:var(--ga);cursor:pointer;font:inherit;font-weight:600;padding:0 0 0 8px}
.gleg{position:absolute;right:10px;bottom:8px;color:#9AA1AB;font-size:11.5px;display:flex;gap:12px;z-index:2}
.gleg i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:4px;vertical-align:-1px}
.gside{display:flex;flex-direction:column;gap:12px;min-width:0;max-height:clamp(380px,62vh,680px);overflow-y:auto;overflow-x:hidden;scrollbar-width:thin}
.gpanel{background:var(--gp);border:1px solid var(--gl);border-radius:10px;padding:10px 12px;min-width:0;overflow:hidden;flex:none}
.gside h4{margin:0 0 6px;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--gm);font-weight:600}
.grow{display:grid;grid-template-columns:minmax(40px,auto) minmax(40px,1fr) auto;gap:8px;align-items:center;padding:3px 0;font-size:13px;cursor:pointer;min-width:0}
.grow:hover .gc{color:var(--ga)}
.grow .gc{font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.grow .gb{position:relative;height:8px;background:var(--gi);border-radius:2px;overflow:hidden}
.grow .gb i{position:absolute;top:0;bottom:0;left:0;border-radius:0}.grow .gb i.gin{background:var(--gu)}.grow .gb i.gout{background:var(--gd)}.grow .gb i.gspk{background:var(--gw)}
.grow .gv{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;min-width:0}.grow .gv small{display:block;color:var(--gm);font-size:11px;white-space:normal;max-width:150px}
.gtl{margin:14px 0 0;background:var(--gp);border:1px solid var(--gl);border-radius:10px;padding:10px 12px}
.gtl h4{margin:0 0 6px;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--gm);font-weight:600}
.gtlax{display:flex;justify-content:space-between;font-size:11px;color:var(--gm);margin-top:2px}
#gTl{width:100%;height:58px;display:block}
.gtlnote{margin:0 0 6px;font-size:12.5px;line-height:1.45;color:var(--gm)}.gtlnote b{color:var(--gw);font-weight:600}
.gtlwrap{position:relative;padding-top:18px}
.gtlpins span{position:absolute;top:0;transform:translateX(-50%);font-size:11px;font-weight:600;color:var(--gw);white-space:nowrap}
.gtlmax{position:absolute;left:0;top:18px;font-size:11px;color:var(--gm);background:var(--gp);padding:0 4px 0 0;z-index:1}
.gtl svg{width:100%;height:64px;display:block}
.gh{font-size:15px;font-weight:600;margin:18px 0 8px;color:inherit}.gh small{display:block;font-weight:400;font-size:13px;color:var(--gm);max-width:90ch}
.gmap{position:relative;height:clamp(240px,40vh,440px);border-radius:10px;overflow:hidden;background:var(--gp)}
.gt{position:absolute;box-sizing:border-box;border:1px solid var(--gi);padding:4px 6px;overflow:hidden;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;line-height:1.15}
.gt b{font-weight:700}.gt span{font-size:12px;opacity:.9}.gt:hover{outline:2px solid var(--ga);outline-offset:-2px;z-index:2}
.gempty{color:var(--gm);margin:4px 0 0;font-size:13px}
@media (max-width:900px){.gmoney{grid-template-columns:1fr}.gwrap{height:auto;aspect-ratio:1/1}.gside{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));max-height:none;overflow:visible}}
"""

HTML = r"""
    <div class="gbar">
      <div class="gwin" role="group" aria-label="Window">
        <button data-gwin="1m">1m</button><button data-gwin="5m" aria-pressed="true">5m</button><button data-gwin="15m">15m</button><button data-gwin="1h">1h</button>
      </div>
      <div class="gwin" role="group" aria-label="Layout" title="Ring: coins keep their place. Neural: coins that trade money with each other pull together, idle coins drift to the rim.">
        <button data-glay="ring" aria-pressed="true">Ring</button><button data-glay="neural">Neural</button>
      </div>
      <span class="ghint" id="gHint">Loading…</span>
    </div>
    <div class="gkpi" id="gKpi"></div>
    <p class="gnote">Arcs are wallets seen selling one coin and buying another within the window (every trade on the stream names its two wallets). A sell can be a new short and a buy can close one, so read it as rotation of trading activity, not only of long money. Market makers and dust are left out. Pulsing rings are coins suddenly trading far above their usual pace.</p>
    <div class="gmoney">
      <div class="gwrap" id="gWrap"><canvas id="gCanvas" aria-label="Money map: coins and the flows between them"></canvas><div class="gtip" id="gTip" hidden></div><div class="gsel" id="gSel" hidden></div>
        <div class="gleg"><span><i style="background:var(--gu)"></i>more entering</span><span><i style="background:var(--gd)"></i>more leaving</span><span><i style="background:var(--gw)"></i>volume spike</span></div></div>
      <aside class="gside">
        <div class="gpanel"><h4>Spiking now</h4><div id="gSpk"></div></div>
        <div class="gpanel"><h4>Leaving now</h4><div id="gOut"></div></div>
        <div class="gpanel"><h4>Entering now</h4><div id="gIn"></div></div>
        <div class="gpanel"><h4>Top routes</h4><div id="gRoutes"></div></div>
      </aside>
    </div>
    <div class="gtl"><h4>Money switching coins · last hour</h4>
      <p class="gtlnote" id="gTlNote"></p>
      <div class="gtlwrap"><span class="gtlmax" id="gTlMax"></span><div class="gtlpins" id="gTlPins"></div>
        <svg id="gTl" viewBox="0 0 600 58" preserveAspectRatio="none"></svg></div>
      <div class="gtlax"><span>60 min ago</span><span>45</span><span>30</span><span>15</span><span>now</span></div></div>
    <h3 class="gh">Volume map <small>Each tile is a coin, sized by the value traded in the window. Color is net taker flow: buyers lifting offers minus sellers hitting bids, as a share of that volume. Hover or tap a tile for details.</small></h3>
    <p class="gtlnote" id="gMapTip" aria-live="polite"></p>
    <div id="gMap" class="gmap" role="img" aria-label="Volume map"></div>
"""

JS = r"""
/* connection quality, shared by both pages: round trip to the server (through the login proxy), median of the last 5 checks */
const PINGS = [];
async function ping(){
  if (document.hidden) return;
  const t0 = performance.now();
  try { const r = await fetch(BASE + "/api/ping", {cache: "no-store"}); PINGS.push(r.ok ? performance.now() - t0 : null); } catch (e) { PINGS.push(null); }
  while (PINGS.length > 5) PINGS.shift();
  const el = document.getElementById("ping"); if (!el) return;
  const ok = PINGS.filter(x => x != null).sort((a, b) => a - b), lost = PINGS.length - ok.length;
  if (!ok.length) { el.textContent = "no connection"; el.className = "ping bad"; el.title = "The last checks didn't reach the server"; return; }
  const ms = Math.round(ok[ok.length >> 1]);
  el.textContent = ms + " ms"; el.className = "ping " + (lost ? "bad" : ms < 150 ? "good" : ms < 400 ? "ok" : "bad");
  el.title = `Connection to the EdgeLab server: ${ms} ms round trip (median of the last ${ok.length} checks, every 10 s)${lost ? `; ${lost} of the last ${PINGS.length} failed` : ""}`;
}
ping(); setInterval(ping, 10000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) ping(); });
/* ---------- graph: the live money map ---------- */
function squarify(vals, X, Y, W, H){
  const tot = vals.reduce((a, b) => a + b, 0) || 1, rects = [];
  let items = vals.map((v, i) => ({i, a: v / tot * W * H})), row = [], x = X, y = Y, w = W, h = H;
  const worst = (r, side) => { const s = r.reduce((a, b) => a + b.a, 0); let mx = 0, mn = Infinity;
    r.forEach(q => { mx = Math.max(mx, q.a); mn = Math.min(mn, q.a) }); return Math.max(side*side*mx/(s*s), (s*s)/(side*side*mn)); };
  const lay = r => { const s = r.reduce((a, b) => a + b.a, 0);
    if (w >= h){ const cw = s / h; let cy = y; r.forEach(q => { const rh = q.a / cw; rects[q.i] = {x, y: cy, w: cw, h: rh}; cy += rh }); x += cw; w -= cw; }
    else { const rh = s / w; let cx = x; r.forEach(q => { const rw = q.a / rh; rects[q.i] = {x: cx, y, w: rw, h: rh}; cx += rw }); y += rh; h -= rh; } };
  while (items.length){ const side = Math.min(w, h), it = items[0];
    if (!row.length || worst(row.concat([it]), side) <= worst(row, side)) { row.push(it); items.shift(); } else { lay(row); row = []; } }
  if (row.length) lay(row);
  return rects;
}
let gWin = "5m", gBusy = false;
const gPoll = () => gLow ? 5000 : 2000;   // ms between data updates
const G = {coins: [], rot: null, nodes: new Map(), edges: [], angle: new Map(), angleKey: "", sel: null, hover: null, parts: [], raf: 0, last: 0, col: {}};
const gReduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
const gLow = matchMedia("(pointer:coarse)").matches || innerWidth < 760;   // phones/tablets: cheap drawing
const gDpr = () => Math.min(gLow ? 1.5 : 2, devicePixelRatio || 1);
const gUsd = v => v == null ? "–" : (v < 0 ? "−$" : "$") + (Math.abs(v) >= 1e9 ? (Math.abs(v) / 1e9).toFixed(2) + "B" : Math.abs(v) >= 1e6 ? (Math.abs(v) / 1e6).toFixed(1) + "M" : Math.abs(v) >= 1e3 ? (Math.abs(v) / 1e3).toFixed(0) + "K" : Math.abs(v).toFixed(0));
const gPct = (v, d = 1) => v == null ? "–" : (v >= 0 ? "+" : "") + v.toFixed(d) + "%";
const gPx = p => p == null ? "–" : p >= 100 ? p.toLocaleString("en-US", {maximumFractionDigits: 2}) : p >= 1 ? p.toFixed(4) : p.toPrecision(5);
const gTint = (v, scale) => v == null || isNaN(v) ? "var(--gp)" : `color-mix(in srgb, ${v >= 0 ? "var(--gu)" : "var(--gd)"} ${Math.round(Math.min(1, Math.abs(v) / scale) * 78 + 6)}%, var(--gp))`;
const gWords = {"1m": "the last minute", "5m": "the last 5 minutes", "15m": "the last 15 minutes", "1h": "the last hour"};
const gCss = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const gSpiking = c => c.spiking_since != null;
document.querySelectorAll("[data-gwin]").forEach(b => b.onclick = () => { gWin = b.dataset.gwin; document.querySelectorAll("[data-gwin]").forEach(x => x.setAttribute("aria-pressed", String(x === b))); loadGraph(); });
async function loadGraph(){
  if (gBusy) return; gBusy = true;
  try { renderGraph(await api("/api/flow?window=" + gWin)); }
  catch (e) { $("#gHint").textContent = "Can't load: " + e.message; }
  finally { gBusy = false; }
}
function gRows(items, val, cls, label, scale){
  return items.map(c => `<div class="grow" data-coin="${esc(c.coin)}"><span class="gc">${esc(c.coin)}</span><div class="gb"><i class="${cls}" style="width:${Math.min(100, Math.abs(val(c)) / scale * 100).toFixed(1)}%"></i></div><b class="gv">${label(c)}</b></div>`).join("");
}
function renderGraph(d){
  const words = gWords[d.window] || d.window, r = d.rotation || {edges: [], coins: {}, total: 0, wallets: 0, excluded: 0, routes: 0, history: []};
  G.coins = d.coins; G.rot = r; G.spikes = d.spikes || [];
  const flows = new Map(Object.entries(r.coins));
  const list = d.coins.map(c => Object.assign(c, {in: (flows.get(c.coin) || {}).in || 0, out: (flows.get(c.coin) || {}).out || 0}));
  const partial = d.live && d.covered_min < d.minutes ? ` Live data covers ${Math.round(d.covered_min)} min of it so far.` : "";
  const spiking = list.filter(gSpiking).sort((a, b) => b.spiking_since - a.spiking_since);
  $("#gHint").textContent = !d.live ? "No live stream in this process: nothing to show. The money map needs the daemon's trade stream."
    : !list.length ? "Waiting for the first trades of the live stream."
    : `${list.length} coins, ${words}, refreshed every ${gPoll() / 1000} s.${partial}${gLow && G.fps ? ` Drawing at ${G.fps} frames a second.` : ""}`;
  $("#gKpi").innerHTML = `<div><span>Rotated, ${esc(d.window)}</span><b>${gUsd(r.total)}</b></div>
    <div><span>Wallets rotating</span><b>${r.wallets}</b></div>
    <div><span>Routes</span><b>${r.routes}</b></div>
    <div><span>Spiking now</span><b class="${spiking.length ? "warn" : ""}">${spiking.length}</b></div>
    <div><span>Left out as market making</span><b>${r.excluded}</b></div>`;
  // side panels
  const vol1 = c => c.vol1 || 0;
  $("#gSpk").innerHTML = spiking.length ? gRows(spiking.slice(0, 6), c => c.spike_peak || 0, "gspk", c => `${(c.spike_peak || 0).toFixed(1)}× peak<small>${gPct(c.ch5m, 2)} in 5m · ${c.net_pct == null ? "" : (c.net_pct >= 0 ? "net buying " : "net selling ") + Math.abs(c.net_pct).toFixed(0) + "% · "}${ago(c.spiking_since)}</small>`, Math.max(3, ...spiking.map(c => c.spike_peak || 0)))
    : `<p class="gempty">No coin is trading far above its usual pace right now (≥3× its normal minute and ≥$20K).</p>`;
  const outs = list.filter(c => c.out > 0).sort((a, b) => b.out - a.out), ins = list.filter(c => c.in > 0).sort((a, b) => b.in - a.in);
  const fscale = Math.max(1, ...outs.map(c => c.out), ...ins.map(c => c.in));
  $("#gOut").innerHTML = outs.length ? gRows(outs.slice(0, 6), c => c.out, "gout", c => `${gUsd(c.out)}<small>net ${gUsd(c.in - c.out)}</small>`, fscale) : '<p class="gempty">Nothing observed leaving yet.</p>';
  $("#gIn").innerHTML = ins.length ? gRows(ins.slice(0, 6), c => c.in, "gin", c => `${gUsd(c.in)}<small>net ${gUsd(c.in - c.out)}</small>`, fscale) : '<p class="gempty">Nothing observed entering yet.</p>';
  $("#gRoutes").innerHTML = r.edges.length ? r.edges.slice(0, 8).map(e => `<div class="grow" data-edge="${esc(e.from)}|${esc(e.to)}"><span class="gc">${esc(e.from)} → ${esc(e.to)}</span><div class="gb"><i class="gin" style="width:${(e.usd / r.edges[0].usd * 100).toFixed(1)}%"></i></div><b class="gv">${gUsd(e.usd)}<small>${e.wallets} wallet${e.wallets > 1 ? "s" : ""}</small></b></div>`).join("")
    : `<p class="gempty">No wallet was seen leaving one coin for another in ${words}.</p>`;
  document.querySelectorAll("#gOut .grow, #gIn .grow, #gSpk .grow").forEach(el => el.onclick = () => gSelect(el.dataset.coin));
  document.querySelectorAll("#gRoutes .grow").forEach(el => el.onclick = () => gSelect(el.dataset.edge.split("|")[0]));
  gTimeline(r, d);
  gLayout(list, r);
  // the volume map below: rebuilding 90 tiles is the costliest part of a poll, so at most every 6 s
  if (Date.now() - (G.mapAt || 0) < (gLow ? 15000 : 6000)) return;
  if (G.mapAt && $("#gMap").getBoundingClientRect().top > innerHeight + 200) return;   // off screen: rebuilt when scrolled to
  G.mapAt = Date.now();
  const cs = list.filter(c => c.vol > 0), map = $("#gMap"), W = map.clientWidth || 1000, H = map.clientHeight || 400;
  const shown = cs.slice().sort((a, b) => b.vol - a.vol).slice(0, 90), rects = squarify(shown.map(c => Math.pow(c.vol, 0.6)), 0, 0, W, H);
  map.innerHTML = shown.map((c, i) => { const rc = rects[i], big = rc.w > 64 && rc.h > 38;
    const tip = `${c.coin}: ${gPx(c.px)} · change ${gPct(c.ch, 2)} · volume ${gUsd(c.vol)} · net flow ${c.net_pct == null ? "–" : gPct(c.net_pct) + " (" + gUsd(c.buy - c.sell) + ")"} · OI ${gUsd(c.oi)} (${gPct(c.oi_ch, 2)}) · funding ${c.funding_apr == null ? "–" : c.funding_apr.toFixed(1) + "%/yr"}`;
    return `<div class="gt" title="${esc(tip)}" style="left:${rc.x}px;top:${rc.y}px;width:${rc.w}px;height:${rc.h}px;background:${gTint(c.net_pct, 30)};font-size:${Math.max(10, Math.min(20, Math.sqrt(rc.w * rc.h) / 6))}px">
      ${rc.w > 34 && rc.h > 18 ? `<b>${esc(c.coin)}</b>` : ""}${big ? `<span>${c.net_pct == null ? "–" : gPct(c.net_pct, 0)}</span>` : ""}</div>`; }).join("");
  map.onclick = e => { const t = e.target.closest(".gt"); if (t) $("#gMapTip").textContent = t.title; };   // touch has no hover
}
function gTimeline(r, d){
  const svg = $("#gTl"), h = r.history || [], now = Date.now(), from = now - 60 * 60000;
  const pts = h.filter(p => p[0] >= from), mx = Math.max(1, ...pts.map(p => p[1]));
  const X = t => ((t - from) / 3600000 * 600).toFixed(1);
  const bars = pts.map(p => `<rect x="${X(p[0])}" y="${(56 - p[1] / mx * 50).toFixed(1)}" width="9" height="${(p[1] / mx * 50).toFixed(1)}" fill="var(--ga)" fill-opacity=".7"><title>${new Date(p[0]).toLocaleTimeString()} · ${gUsd(p[1])} moved from one coin to another (over the ${d.window} before)</title></rect>`).join("");
  const sp = (G.spikes || []).filter(s => s[0] >= from);
  const marks = sp.map(s => `<line x1="${X(s[0])}" x2="${X(s[0])}" y1="0" y2="56" stroke="var(--gw)" stroke-dasharray="2 2"><title>${new Date(s[0]).toLocaleTimeString()} · ${esc(s[1])} traded ${s[2]}× its usual volume</title></line>`).join("");
  svg.innerHTML = `<line x1="0" x2="600" y1="56" y2="56" stroke="var(--gl)"/>${bars}${marks}`;
  // coin names on the pins, biggest spike first; a pin too close to a labeled one stays unlabeled (hover the line)
  const lab = [];
  sp.slice().sort((a, b) => b[2] - a[2]).forEach(s => { const x = (s[0] - from) / 36000; if (lab.every(l => Math.abs(l.x - x) > 7)) lab.push({x, s}); });
  $("#gTlPins").innerHTML = lab.map(l => `<span style="left:${Math.min(96, Math.max(3, l.x)).toFixed(1)}%" title="${esc(l.s[1])} traded ${l.s[2]}× its usual volume at ${new Date(l.s[0]).toLocaleTimeString()}">${esc(l.s[1])} ${l.s[2]}×</span>`).join("");
  $("#gTlMax").textContent = pts.length ? gUsd(mx) : "";
  const gaps = pts.length && pts.length < Math.min(60, d.covered_min || 60) - 5;
  $("#gTlNote").innerHTML = pts.length
    ? `Each bar is one minute: the dollars wallets moved <b>out of one coin and into another</b> (counted over the ${esc(d.window)} before it). A tall bar means many traders switched coins at once. The gold pins mark a coin whose volume suddenly jumped; the label is the coin and how many times its usual volume.${gaps ? " Gaps are minutes when nobody had this view open, so they weren't counted." : ""}`
    : "Fills in while this view is open: one bar per minute of money moving between coins.";
}
/* layout. Ring: every coin on a ring, position fixed by name so nothing jumps; BTC/ETH/SOL/HYPE anchor the quadrants.
   Neural: a damped force layout on the same nodes, warm-started from the ring: routes pull coins together, idle coins drift to the rim. */
function gHash(s){ let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
try { G.layout = localStorage.getItem("edgelab-graph-layout") === "neural" ? "neural" : "ring"; } catch (e) { G.layout = "ring"; }
G.pos = new Map(); G.alpha = 1;
document.querySelectorAll("[data-glay]").forEach(b => { b.setAttribute("aria-pressed", String(b.dataset.glay === G.layout)); b.onclick = () => gSetLayout(b.dataset.glay); });
function gSetLayout(name){
  G.layout = name; G.alpha = 1;
  try { localStorage.setItem("edgelab-graph-layout", name); } catch (e) {}
  document.querySelectorAll("[data-glay]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.glay === name)));
  if (G.nodes.size) gStart();
}
function gLayout(list, r){
  const names = list.map(c => c.coin), key = names.slice().sort().join(",");
  if (key !== G.angleKey) {
    G.angleKey = key; G.angle.clear();
    const anchors = ["BTC", "ETH", "SOL", "HYPE"].filter(a => names.includes(a)), rest = names.filter(n => !anchors.includes(n)).sort((a, b) => gHash(a) - gHash(b));
    const all = rest.slice(); anchors.forEach((a, i) => all.splice(Math.min(all.length, Math.round(i * (rest.length + anchors.length) / anchors.length)), 0, a));
    all.forEach((n, i) => G.angle.set(n, i / all.length * Math.PI * 2 - Math.PI / 2));
  }
  const maxVol = Math.max(1, ...list.map(c => c.vol || 0)), maxFlow = Math.max(1, ...list.map(c => c.in + c.out));
  G.nodes = new Map(list.slice(0, 250).map(c => { const p = G.pos.get(c.coin) || {}; G.pos.set(c.coin, p);   // positions persist across polls
    return [c.coin, Object.assign(c, {p, a: G.angle.get(c.coin), r: 2.5 + Math.sqrt((c.vol || 0) / maxVol) * 14, flow: c.in + c.out, fl: (c.in + c.out) / maxFlow})]; }));
  const maxUsd = Math.max(1, ...r.edges.map(e => e.usd));
  const old = new Map(G.edges.map(e => [e.from + "|" + e.to, e]));
  G.edges = r.edges.filter(e => G.nodes.has(e.from) && G.nodes.has(e.to)).map(e => Object.assign(e, {k: e.usd / maxUsd, acc: (old.get(e.from + "|" + e.to) || {}).acc || Math.random()}));
  const live = new Set(G.edges.map(e => e.from + "|" + e.to));
  G.parts = G.parts.filter(p => live.has(p.e.from + "|" + p.e.to));
  G.alpha = Math.max(G.alpha, gLow ? 0.12 : 0.35);   // new data: let the force layout adjust gently, then settle again
  if (G.sel && !G.nodes.has(G.sel)) gSelect(null);
  gStart();
}
function gSelect(coin){
  G.sel = G.sel === coin ? null : coin; G.labAt = 0;
  const el = $("#gSel"); el.hidden = !G.sel;
  if (G.sel) { el.innerHTML = `Showing only <b>${esc(G.sel)}</b>'s flows<button id="gClear">clear</button>`; $("#gClear").onclick = () => gSelect(null); }
  if (gReduce) gDraw(performance.now());
}
/* canvas */
const gCv = $("#gCanvas"), gCtx = gCv.getContext("2d");
function gSize(){
  const w = $("#gWrap"), dpr = gDpr(), W = w.clientWidth, H = w.clientHeight;
  if (gCv.width !== Math.round(W * dpr) || gCv.height !== Math.round(H * dpr)) { gCv.width = Math.round(W * dpr); gCv.height = Math.round(H * dpr); }
  return {W, H, dpr};
}
function gGeom(){
  const {W, H} = gSize(), phone = W < 480, cx = W / 2, cy = H / 2, R = Math.min(W, H) / 2 - (phone ? 30 : 46);
  for (const n of G.nodes.values()) { const pop = gSpiking(n) ? 0.82 : 1;
    if (G.layout === "ring" || n.p.x == null) { n.p.x = cx + Math.cos(n.a) * R * pop; n.p.y = cy + Math.sin(n.a) * R * pop; n.p.vx = n.p.vy = 0; }
    n.x = n.p.x; n.y = n.p.y; }
  return {W, H, cx, cy, R, phone};
}
function gPhysics(g){
  if (G.layout !== "neural" || G.alpha < 0.01) return;
  const ns = [...G.nodes.values()], a = G.alpha, {cx, cy, R, W, H} = g;
  for (const n of ns) { n.p.fx = 0; n.p.fy = 0; }
  for (let i = 0; i < ns.length; i++) for (let j = i + 1; j < ns.length; j++) {   // every coin pushes every other apart
    const p = ns[i].p, q = ns[j].p; let dx = q.x - p.x, dy = q.y - p.y, d2 = dx * dx + dy * dy;
    if (d2 < 1) { dx = Math.random() - .5; dy = Math.random() - .5; d2 = 1; } if (d2 > 90000) continue;
    const f = 24 * (ns[i].r + ns[j].r) / d2; p.fx -= dx * f; p.fy -= dy * f; q.fx += dx * f; q.fy += dy * f; }
  for (const e of G.edges) {   // routes pull their two coins together, the bigger the route the closer
    const p = G.nodes.get(e.from).p, q = G.nodes.get(e.to).p, dx = q.x - p.x, dy = q.y - p.y, d = Math.hypot(dx, dy) || 1;
    const f = (d - (40 + 110 * (1 - Math.sqrt(e.k)))) / d * (0.04 + 0.16 * e.k); p.fx += dx * f; p.fy += dy * f; q.fx -= dx * f; q.fy -= dy * f; }
  for (const n of ns) {   // coins with flow gather in the middle, idle coins rest on the rim
    const p = n.p, dx = cx - p.x, dy = cy - p.y, d = Math.hypot(dx, dy) || 1;
    if (n.flow > 0 || gSpiking(n)) { p.fx += dx * 0.012; p.fy += dy * 0.012; } else { const f = (d - R) / d * 0.08; p.fx += dx * f; p.fy += dy * f; } }
  for (const n of ns) { const p = n.p; p.vx = (p.vx + p.fx * a) * 0.6; p.vy = (p.vy + p.fy * a) * 0.6;
    const v = Math.hypot(p.vx, p.vy); if (v > 6) { p.vx *= 6 / v; p.vy *= 6 / v; }
    p.x = Math.max(14, Math.min(W - 14, p.x + p.vx)); p.y = Math.max(14, Math.min(H - 14, p.y + p.vy)); n.x = p.x; n.y = p.y; }
  G.alpha *= gLow ? 0.96 : 0.985;
}
function gSettle(){ const g = gGeom(); for (let i = 0; i < 300 && G.alpha >= 0.01; i++) gPhysics(g); }
function gBez(e){ const a = G.nodes.get(e.from), b = G.nodes.get(e.to); return [a.x, a.y, e.cx, e.cy, b.x, b.y]; }
function gPt(p, t){ const u = 1 - t; return [u * u * p[0] + 2 * u * t * p[2] + t * t * p[4], u * u * p[1] + 2 * u * t * p[3] + t * t * p[5]]; }
function gVisible(){ return typeof view !== "undefined" && view === "graph" && !document.hidden; }
function gStart(){
  if (!G.col.up) G.col = {up: gCss("--gu"), down: gCss("--gd"), warn: gCss("--gw"), acc: gCss("--ga"), muted: gCss("--gm")};
  if (gReduce) { gSettle(); gDraw(performance.now()); return; }   // no motion: settle once, draw still
  if (!G.raf && gVisible()) { G.last = performance.now(); G.raf = requestAnimationFrame(gFrame); }
}
function gFrame(ts){
  if (!gVisible()) { G.raf = 0; return; }   // hidden tab: no physics, no particles, nothing drawn
  G.raf = requestAnimationFrame(gFrame);   // scheduled first, so an error in one frame can't stop the animation
  if (gLow && ts - G.last < 32) return;   // 30 fps is plenty on a phone
  const dt = Math.min(0.1, (ts - G.last) / 1000); G.last = ts;
  G.fpsN = (G.fpsN || 0) + 1;
  if (!G.fpsAt) G.fpsAt = ts;
  if (ts - G.fpsAt >= 2000) { G.fps = Math.round(G.fpsN * 1000 / (ts - G.fpsAt)); G.fpsN = 0; G.fpsAt = ts; }
  gPhysics(gGeom());
  if (G.parts.length < (gLow ? 260 : 700)) for (const e of G.edges) { if (G.sel && e.from !== G.sel && e.to !== G.sel) continue;   // particle rate grows with the route
    e.acc += dt * (0.4 + 5 * Math.sqrt(e.k)) * (gLow ? 0.7 : 1); while (e.acc >= 1) { e.acc -= 1; G.parts.push({e, t: 0, s: 0.25 + 0.25 * e.k}); } }
  for (const p of G.parts) p.t += dt * p.s;
  G.parts = G.parts.filter(p => p.t < 1);
  gDraw(ts);
}
function gLabels(g){
  // which coins get a name: selected/hovered, spiking, the anchors, then the biggest flows and sizes; a label that would
  // sit on another tries the inside of the ring instead, and is dropped if that collides too
  const {W, H, cx, cy, phone} = g, fs = phone ? 10 : 11.5, placed = [], out = [];
  const hot = n => G.sel === n.coin || (G.hover && G.hover.n === n);
  const score = n => hot(n) ? 1e12 : gSpiking(n) ? 1e9 + (n.spike_peak || 0) : ["BTC", "ETH", "SOL", "HYPE"].includes(n.coin) ? 1e8 : n.flow + n.r * 1000;
  const cand = [...G.nodes.values()].filter(n => n.flow > 0 || gSpiking(n) || n.r > 9 || hot(n)).sort((a, b) => score(b) - score(a)).slice(0, phone ? 16 : 40);
  for (const n of cand) {
    const spk = gSpiking(n), text = spk ? `${n.coin} ${(n.spike_peak || 0).toFixed(1)}×` : n.coin;
    const sub = phone ? "" : spk ? `${gPct(n.ch5m, 1)} in 5m · ${ago(n.spiking_since)}` : n.flow > 0 ? gUsd(n.in - n.out) : "";
    const w = Math.max(text.length * 0.64, sub.length * 0.55) * fs + 4, h = fs * 1.25 + (sub ? 11 : 0), ang = Math.atan2(n.y - cy, n.x - cx);
    for (const dir of [1, -1]) {
      const lx = n.x + Math.cos(ang) * (n.r + 6) * dir, ly = n.y + Math.sin(ang) * (n.r + 6) * dir, right = Math.cos(ang) * dir >= 0;
      const rc = {x: right ? lx : lx - w, y: ly - h / 2, w, h};
      if (rc.x < 0 || rc.x + w > W || rc.y < 0 || rc.y + h > H) continue;
      if (placed.some(q => rc.x < q.x + q.w && q.x < rc.x + rc.w && rc.y < q.y + q.h && q.y < rc.y + rc.h)) continue;
      placed.push(rc); out.push({n, ox: lx - n.x, oy: ly - n.y, right, text, sub, spk}); break;   // offsets: labels follow moving coins
    }
  }
  return out;
}
function gDraw(ts){
  const g = gGeom(), {W, H, cx, cy, phone} = g, dpr = gDpr(), c = gCtx;
  c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, H);
  const col = G.col, dim = e => G.sel && e.from !== G.sel && e.to !== G.sel;
  // arcs: on the ring they bow toward the centre, in the neural layout they bend a little to one side
  for (const e of G.edges) { const a = G.nodes.get(e.from), b = G.nodes.get(e.to), mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
    if (G.layout === "ring") { e.cx = mx * 0.35 + cx * 0.65; e.cy = my * 0.35 + cy * 0.65; } else { e.cx = mx - (b.y - a.y) * 0.18; e.cy = my + (b.x - a.x) * 0.18; }
    const p = gBez(e), hot = G.hover && G.hover.e === e;
    c.beginPath(); c.moveTo(p[0], p[1]); c.quadraticCurveTo(p[2], p[3], p[4], p[5]);
    c.strokeStyle = col.acc; c.globalAlpha = dim(e) ? 0.04 : hot ? 0.9 : 0.18 + 0.4 * e.k; c.lineWidth = 0.8 + 5 * e.k; c.stroke(); }
  c.globalAlpha = 1;
  // particles travel from the coin money left to the coin it went into
  c.fillStyle = col.up;
  for (let band = 1; band <= 4; band++) {   // brightness bands: 4 fills a frame instead of hundreds of blurred dots
    c.beginPath(); c.globalAlpha = band * 0.23;
    for (const p of G.parts) { const a = Math.sin(p.t * Math.PI); if (Math.min(4, Math.ceil(a * 4)) !== band) continue;
      const [x, y] = gPt(gBez(p.e), p.t), s = 1.4 + 2.2 * p.e.k; c.moveTo(x + s, y); c.arc(x, y, s, 0, 7); }
    c.fill(); }
  c.globalAlpha = 1;
  // nodes
  for (const n of G.nodes.values()) { const net = n.in - n.out, on = n.flow > 0, sel = G.sel === n.coin, spk = gSpiking(n), faded = G.sel && !sel && !G.edges.some(e => !dim(e) && (e.from === n.coin || e.to === n.coin));
    const color = spk ? col.warn : !on ? col.muted : net >= 0 ? col.up : col.down;
    if (spk) { const ph = gReduce ? 0.5 : (ts / 900) % 1, rr = n.r + 6 + ph * 16; c.beginPath(); c.arc(n.x, n.y, rr, 0, 7); c.strokeStyle = col.warn; c.globalAlpha = (1 - ph) * 0.8; c.lineWidth = 2; c.stroke(); c.globalAlpha = 1; }
    c.beginPath(); c.arc(n.x, n.y, n.r + (spk ? 3 : 0), 0, 7); c.fillStyle = color; c.globalAlpha = faded ? 0.15 : on || spk ? 0.95 : 0.45;
    if (!gLow) { c.shadowColor = color; c.shadowBlur = on || spk ? 10 + 14 * n.fl : 0; } c.fill(); c.shadowBlur = 0;
    if (sel || (G.hover && G.hover.n === n)) { c.strokeStyle = "#fff"; c.lineWidth = 1.5; c.stroke(); }
    c.globalAlpha = 1; }
  // labels, never on top of each other
  c.textBaseline = "middle";
  if (!G.labAt || ts - G.labAt > 200 || ts < G.labAt || G.hover) { G.lab = gLabels(g); G.labAt = ts; }
  for (const l of G.lab) { const n = l.n, lx = n.x + l.ox, ly = n.y + l.oy, faded = G.sel && G.sel !== n.coin && !G.edges.some(e => !dim(e) && (e.from === n.coin || e.to === n.coin));
    c.font = `${G.sel === n.coin || l.spk ? "700" : "600"} ${phone ? 10 : 11.5}px system-ui, sans-serif`; c.textAlign = l.right ? "left" : "right";
    c.fillStyle = faded ? "rgba(230,232,235,.25)" : l.spk ? col.warn : "#E6E8EB"; c.fillText(l.text, lx, l.sub ? ly - 5 : ly);
    if (l.sub) { c.font = "500 10px system-ui, sans-serif"; c.fillStyle = faded ? "rgba(154,161,171,.25)" : col.muted; c.fillText(l.sub, lx, ly + 7); } }
}
/* pointer: hover for amounts, click to isolate a coin */
function gHit(x, y){
  let best = null, bd = 1e9;
  for (const n of G.nodes.values()) { const d = Math.hypot(n.x - x, n.y - y); if (d < Math.max(10, n.r + 4) && d < bd) { bd = d; best = {n}; } }
  if (best) return best;
  for (const e of G.edges) { if (G.sel && e.from !== G.sel && e.to !== G.sel) continue; const p = gBez(e);
    for (let t = 0.05; t < 1; t += 0.05) { const [px, py] = gPt(p, t), d = Math.hypot(px - x, py - y); if (d < 6 + 3 * e.k && d < bd) { bd = d; best = {e}; } } }
  return best;
}
function gTipFor(h){
  if (h.n) { const n = h.n; return `<b>${esc(n.coin)}</b> ${gPx(n.px)} · ${gPct(n.ch, 2)} in ${esc(gWin)}<br>volume ${gUsd(n.vol)} · taker net ${n.net_pct == null ? "–" : gPct(n.net_pct, 0)}${n.spike != null ? ` · ${n.spike.toFixed(1)}× usual pace` : ""}${gSpiking(n) ? `<br><b>spiking</b>: peak ${(n.spike_peak || 0).toFixed(1)}× since ${ago(n.spiking_since)} · ${gPct(n.ch5m, 2)} in 5m` : ""}<br>wallets left: ${gUsd(n.out)} · entered: ${gUsd(n.in)} · net ${gUsd(n.in - n.out)}`; }
  const e = h.e; return `<b>${esc(e.from)} → ${esc(e.to)}</b><br>${gUsd(e.usd)} by ${e.wallets} wallet${e.wallets > 1 ? "s" : ""} in ${esc(gWin)}`;
}
gCv.addEventListener("pointermove", ev => { const r = gCv.getBoundingClientRect(), h = gHit(ev.clientX - r.left, ev.clientY - r.top), tip = $("#gTip");
  G.hover = h; tip.hidden = !h; if (h) { tip.innerHTML = gTipFor(h); tip.style.left = Math.min(r.width - 270, ev.clientX - r.left + 14) + "px"; tip.style.top = (ev.clientY - r.top + 14) + "px"; }
  if (gReduce) gDraw(performance.now()); });
gCv.addEventListener("pointerleave", () => { G.hover = null; $("#gTip").hidden = true; if (gReduce) gDraw(performance.now()); });
gCv.addEventListener("click", ev => { const r = gCv.getBoundingClientRect(), h = gHit(ev.clientX - r.left, ev.clientY - r.top);
  if (h && h.n) gSelect(h.n.coin); else if (h && h.e) { const tip = $("#gTip"); tip.hidden = false; tip.innerHTML = gTipFor(h); tip.style.left = Math.min(r.width - 270, ev.clientX - r.left + 14) + "px"; tip.style.top = (ev.clientY - r.top + 14) + "px"; } else gSelect(null); });
new ResizeObserver(() => { if (G.nodes.size) { gSize(); G.alpha = Math.max(G.alpha, 0.3); gDraw(performance.now()); } }).observe($("#gWrap"));
document.addEventListener("visibilitychange", () => { if (!document.hidden && G.nodes.size) gStart(); });
"""
