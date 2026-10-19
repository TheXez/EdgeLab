"""The Graph view, shared by the classic page and the Deck: where volume and money are going across every
streamed coin, polled every 2.5 s from /api/flow. Each page maps the --g* tokens onto its own palette."""

CSS = r"""
.gbar{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:0 0 12px}
.gwin{display:inline-flex;gap:2px;background:var(--gp);border:1px solid var(--gl);border-radius:8px;padding:2px}
.gwin button{background:none;border:0;color:var(--gm);padding:6px 12px;border-radius:6px;cursor:pointer;font:inherit;font-weight:600;font-size:13px;min-height:32px}
.gwin button[aria-pressed="true"]{background:var(--gi);color:inherit}
.ghint{color:var(--gm);font-size:13px;max-width:70ch}
.gkpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:0 0 6px}
.gkpi div{background:var(--gp);border:1px solid var(--gl);border-radius:10px;padding:10px 12px;min-width:0}
.gkpi span{display:block;font-size:11.5px;letter-spacing:.05em;text-transform:uppercase;color:var(--gm)}
.gkpi b{font-size:20px;font-weight:600;white-space:nowrap;font-variant-numeric:tabular-nums}
.gh{font-size:15px;font-weight:600;margin:18px 0 8px;color:inherit}.gh small{display:block;font-weight:400;font-size:13px;color:var(--gm);max-width:90ch}
.gmap{position:relative;height:clamp(260px,46vh,520px);border-radius:10px;overflow:hidden;background:var(--gp)}
.gt{position:absolute;box-sizing:border-box;border:1px solid var(--gi);padding:4px 6px;overflow:hidden;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;line-height:1.15}
.gt b{font-weight:700}.gt span{font-size:12px;opacity:.9}.gt:hover{outline:2px solid var(--ga);outline-offset:-2px;z-index:2}
.gcols{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:0 28px}
.grow{display:grid;grid-template-columns:minmax(56px,auto) 1fr auto;gap:8px;align-items:center;padding:4px 0;font-size:13.5px}
.grow .gc{font-weight:700;overflow:hidden;text-overflow:ellipsis}
.grow .gb{position:relative;height:14px;background:var(--gp);border-radius:2px;overflow:hidden}
.grow .gb i{position:absolute;top:0;bottom:0;border-radius:0}.grow .gb i.gpos{left:50%;background:var(--gu)}.grow .gb i.gneg{right:50%;background:var(--gd)}
.grow .gb::after{content:"";position:absolute;left:50%;top:0;bottom:0;border-left:1px solid var(--gl)}
.grow .gv{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;min-width:7ch}.grow .gv small{display:block;color:var(--gm);font-size:11.5px}
.gsank{width:100%;max-width:760px;height:auto;display:block}.gsank text{font-size:11px;fill:currentColor}.gsank .gm{fill:var(--gm)}
.gempty{color:var(--gm);margin:6px 0 0;max-width:60ch}
"""

HTML = r"""
    <div class="gbar">
      <div class="gwin" role="group" aria-label="Window">
        <button data-gwin="1m">1m</button><button data-gwin="5m" aria-pressed="true">5m</button><button data-gwin="1h">1h</button><button data-gwin="24h">24h</button>
      </div>
      <span class="ghint" id="gHint">Loading…</span>
    </div>
    <div class="gkpi" id="gKpi"></div>
    <h3 class="gh">Volume map <small>Each tile is a coin, sized by the value traded in the window. Color is net taker flow: buyers lifting offers minus sellers hitting bids, as a share of that volume. Hover for details.</small></h3>
    <div id="gMap" class="gmap" role="img" aria-label="Volume map"></div>
    <div class="gcols">
      <div><h3 class="gh">Net taker flow <small>Coins with the most net buying and the most net selling in dollars. OI is the change in open interest over the window: rising means new money entering, falling means leaving.</small></h3><div id="gFlow"></div></div>
      <div><h3 class="gh">Attention rotation <small>Each coin's share of all volume in this window against the equal window before it: which coins are gaining or losing the market's attention.</small></h3><div id="gRot"></div></div>
    </div>
    <h3 class="gh">Where tracked traders moved <small>The same tracked trader closed or reduced one coin and opened or added another within 15 minutes, weighted by the smaller leg. Exchanges don't report money moving between coins, so this is the only coin-to-coin flow EdgeLab draws.</small></h3>
    <div id="gTrad"></div>
"""

JS = r"""
/* ---------- graph: volume and money flow across every streamed coin ---------- */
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
const gUsd = v => v == null ? "–" : (v < 0 ? "−$" : "$") + (Math.abs(v) >= 1e9 ? (Math.abs(v) / 1e9).toFixed(2) + "B" : Math.abs(v) >= 1e6 ? (Math.abs(v) / 1e6).toFixed(1) + "M" : Math.abs(v) >= 1e3 ? (Math.abs(v) / 1e3).toFixed(0) + "K" : Math.abs(v).toFixed(0));
const gPct = (v, d = 1) => v == null ? "–" : (v >= 0 ? "+" : "") + v.toFixed(d) + "%";
const gPx = p => p == null ? "–" : p >= 100 ? p.toLocaleString("en-US", {maximumFractionDigits: 2}) : p >= 1 ? p.toFixed(4) : p.toPrecision(5);
const gTint = (v, scale) => v == null || isNaN(v) ? "var(--gp)" : `color-mix(in srgb, ${v >= 0 ? "var(--gu)" : "var(--gd)"} ${Math.round(Math.min(1, Math.abs(v) / scale) * 78 + 6)}%, var(--gp))`;
const gWinWords = {"1m": "the last minute", "5m": "the last 5 minutes", "1h": "the last hour", "24h": "the last 24 hours"};
document.querySelectorAll("[data-gwin]").forEach(b => b.onclick = () => { gWin = b.dataset.gwin; document.querySelectorAll("[data-gwin]").forEach(x => x.setAttribute("aria-pressed", String(x === b))); loadGraph(); });
async function loadGraph(){
  if (gBusy) return; gBusy = true;
  try { renderGraph(await api("/api/flow?window=" + gWin)); }
  catch (e) { $("#gHint").textContent = "Can't load: " + e.message; }
  finally { gBusy = false; }
}
function gRows(items, val, label, scale){
  return items.map(c => { const v = val(c), p = Math.min(50, Math.abs(v) / scale * 50);
    return `<div class="grow"><span class="gc">${esc(c.coin)}</span><div class="gb"><i class="${v >= 0 ? "gpos" : "gneg"}" style="width:${p.toFixed(1)}%"></i></div><b class="gv">${label(c, v)}</b></div>`; }).join("");
}
function renderGraph(d){
  const cs = d.coins.filter(c => c.vol > 0), words = gWinWords[d.window] || d.window;
  const tot = cs.reduce((a, c) => a + c.vol, 0), ptot = cs.reduce((a, c) => a + c.pvol, 0), net = cs.reduce((a, c) => a + c.buy - c.sell, 0), live = cs.reduce((a, c) => a + c.buy + c.sell, 0);
  const rated = cs.filter(c => c.net_pct != null), buying = rated.filter(c => c.net_pct > 0).length;
  const partial = d.live && d.covered_min < d.minutes ? ` Live data covers ${d.covered_min < 60 ? Math.round(d.covered_min) + " min" : (d.covered_min / 60).toFixed(1) + " h"} of it so far.` : "";
  $("#gHint").textContent = !d.live ? "No live stream in this process: sizes come from the last market snapshot, flow is not measured."
    : !cs.length ? "Waiting for the first trades of the live stream."
    : `${cs.length} coins, ${words}, refreshed every few seconds.${partial}`;
  $("#gKpi").innerHTML = `<div><span>Volume, ${esc(d.window)}</span><b>${gUsd(tot)}</b></div>
    <div><span>Net taker flow</span><b class="${net >= 0 ? "up" : "down"}">${gUsd(net)}${live ? ` <small style="font-size:13px">(${gPct(net / live * 100)})</small>` : ""}</b></div>
    <div><span>Coins net bought</span><b>${rated.length ? Math.round(buying / rated.length * 100) + "%" : "–"}</b></div>
    <div><span>Tracked-trader moves</span><b>${d.rotation.pairs.length}</b></div>`;
  // 1. the map
  const map = $("#gMap"), W = map.clientWidth || 1000, H = map.clientHeight || 400;
  const shown = cs.slice().sort((a, b) => b.vol - a.vol).slice(0, 90), rects = squarify(shown.map(c => Math.pow(c.vol, 0.6)), 0, 0, W, H);
  map.innerHTML = shown.map((c, i) => { const r = rects[i], big = r.w > 64 && r.h > 38;
    const tip = `${c.coin}: ${gPx(c.px)} · change ${gPct(c.ch, 2)} · volume ${gUsd(c.vol)} · net flow ${c.net_pct == null ? "–" : gPct(c.net_pct) + " (" + gUsd(c.buy - c.sell) + ")"} · OI ${gUsd(c.oi)} (${gPct(c.oi_ch, 2)}) · funding ${c.funding_apr == null ? "–" : c.funding_apr.toFixed(1) + "%/yr"}`;
    return `<div class="gt" title="${esc(tip)}" style="left:${r.x}px;top:${r.y}px;width:${r.w}px;height:${r.h}px;background:${gTint(c.net_pct, 30)};font-size:${Math.max(10, Math.min(20, Math.sqrt(r.w * r.h) / 6))}px">
      ${r.w > 34 && r.h > 18 ? `<b>${esc(c.coin)}</b>` : ""}${big ? `<span>${c.net_pct == null ? "–" : gPct(c.net_pct, 0)}</span>` : ""}</div>`; }).join("");
  // 2. net taker flow, diverging, with the OI change
  const byNet = cs.filter(c => c.buy + c.sell > 0).sort((a, b) => (b.buy - b.sell) - (a.buy - a.sell));
  const inflow = byNet.slice(0, 8).filter(c => c.buy > c.sell), outflow = byNet.slice(-8).reverse().filter(c => c.sell > c.buy);
  const fscale = Math.max(1, ...byNet.map(c => Math.abs(c.buy - c.sell)));
  const flab = (c, v) => `${gUsd(v)}<small>${c.oi_ch == null ? "OI –" : "OI " + gPct(c.oi_ch, 2)}</small>`;
  $("#gFlow").innerHTML = byNet.length ? gRows(inflow, c => c.buy - c.sell, flab, fscale) + gRows(outflow, c => c.buy - c.sell, flab, fscale)
    : '<p class="gempty">No taker flow measured yet.</p>';
  // 3. attention rotation: share of volume now vs the previous window
  const rot = cs.map(c => ({coin: c.coin, now: c.vol / tot * 100, prev: ptot ? c.pvol / ptot * 100 : null})).filter(c => c.prev != null && (c.now >= 0.2 || c.prev >= 0.2))
    .map(c => Object.assign(c, {d: c.now - c.prev})).sort((a, b) => b.d - a.d);
  const rscale = Math.max(0.1, ...rot.map(c => Math.abs(c.d)));
  const rlab = (c, v) => `${c.now.toFixed(1)}%<small>was ${c.prev.toFixed(1)}%, ${gPct(v)} pts</small>`;
  $("#gRot").innerHTML = ptot && rot.length ? gRows(rot.slice(0, 6).filter(c => c.d > 0), c => c.d, rlab, rscale) + gRows(rot.slice(-6).reverse().filter(c => c.d < 0), c => c.d, rlab, rscale)
    : `<p class="gempty">Needs two full windows of live data (${d.window} now and ${d.window} before it) to compare.</p>`;
  // 4. observed moves by tracked traders: the only A→B flow
  $("#gTrad").innerHTML = gSankey(d.rotation);
}
function gSankey(r){
  const pairs = r.pairs, mins = r.minutes >= 60 ? (r.minutes / 60) + " h" : r.minutes + " min";
  if (!pairs.length) return `<p class="gempty">No tracked trader moved money between coins in the last ${mins}${r.events ? ` (${r.events} of their trades seen, none was a close in one coin followed by an open in another within ${r.gap_min} minutes)` : " (no trades by tracked traders in that time)"}.</p>`;
  const L = new Map(), R = new Map();
  for (const p of pairs) { L.set(p.from, (L.get(p.from) || 0) + p.usd); R.set(p.to, (R.get(p.to) || 0) + p.usd); }
  const tot = pairs.reduce((a, p) => a + p.usd, 0), W = 440, gap = 8, rows = Math.max(L.size, R.size), H = Math.max(120, rows * 26), k = (H - gap * (rows - 1)) / tot;
  const place = m => { const out = new Map(); let y = 0;
    for (const [c, v] of [...m].sort((a, b) => b[1] - a[1])) { out.set(c, {y, h: v * k, used: 0, v}); y += v * k + gap; } return out; };
  const ln = place(L), rn = place(R), x1 = 112, x2 = W - 112;
  const bands = pairs.map(p => { const a = ln.get(p.from), b = rn.get(p.to), th = p.usd * k;
    const ya = a.y + a.used + th / 2, yb = b.y + b.used + th / 2; a.used += th; b.used += th;
    return `<path d="M${x1} ${ya.toFixed(1)} C${(x1 + x2) / 2} ${ya.toFixed(1)}, ${(x1 + x2) / 2} ${yb.toFixed(1)}, ${x2} ${yb.toFixed(1)}" fill="none" stroke="var(--ga)" stroke-opacity=".45" stroke-width="${Math.max(1.5, th).toFixed(1)}"><title>${esc(p.from)} → ${esc(p.to)}: ${gUsd(p.usd)} · ${p.n} move${p.n > 1 ? "s" : ""} by ${p.traders} trader${p.traders > 1 ? "s" : ""}</title></path>`; }).join("");
  const node = (m, x, anchor, dx) => [...m].map(([c, n]) => `<rect x="${x}" y="${n.y.toFixed(1)}" width="6" height="${Math.max(2, n.h).toFixed(1)}" rx="2" fill="${anchor === "end" ? "var(--gd)" : "var(--gu)"}"/>
    <text x="${x + dx}" y="${(n.y + n.h / 2 + 4).toFixed(1)}" text-anchor="${anchor}"><tspan font-weight="700">${esc(c)}</tspan> <tspan class="gm">${gUsd(n.v)}</tspan></text>`).join("");
  return `<svg class="gsank" viewBox="0 0 ${W} ${H + 18}" aria-label="Moves between coins by tracked traders">
    <text x="${x1 - 6}" y="${H + 14}" text-anchor="end" class="gm">out of</text><text x="${x2 + 12}" y="${H + 14}" class="gm">into</text>
    ${bands}${node(ln, x1 - 6, "end", -10)}${node(rn, x2, "start", 12)}</svg>`;
}
"""
