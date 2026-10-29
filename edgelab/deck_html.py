"""EdgeLab Deck: the alternative dashboard. Same data and API as the classic page, laid out as a flight deck:
a live tape on top, an icon rail, three working columns (Now / Focus / Evidence) and the log as a pull-up tray.
On phones the rail becomes a bottom bar and the columns become tabs."""

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg%20xmlns=%22http://www.w3.org/2000/svg%22%20viewBox=%220%200%2064%2064%22%3E%3Crect%20width=%2264%22%20height=%2264%22%20rx=%2214%22%20fill=%22%231C1F24%22/%3E%3Ctext%20x=%2231%22%20y=%2243%22%20text-anchor=%22middle%22%20font-family=%22Red%20Hat%20Display,Segoe%20UI,Arial,sans-serif%22%20font-weight=%22800%22%20font-size=%2231%22%20fill=%22%23E6E8EB%22%20letter-spacing=%22-1%22%3EEL%3C/text%3E%3Ccircle%20cx=%2253%22%20cy=%2212%22%20r=%225%22%20fill=%22%236DBA95%22/%3E%3C/svg%3E">
<title>EdgeLab Deck</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Red+Hat+Display:wght@500;600;700;800&family=Red+Hat+Text:wght@400;500;600&family=Red+Hat+Mono:wght@400;500;600&display=swap" media="print" onload="this.media='all'">
<style>
:root{
  /* Graphite: neutral charcoal, accents desaturated a third of the way to grey; results still read, nothing glows */
  --bg:#15171A; --panel:#1C1F24; --panel-2:#23272D; --line:#2E333B; --fg:#E6E8EB; --muted:#9AA1AB; --faint:#828B98;
  --accent:#8FA7C4; --up:#6DBA95; --down:#D98074; --warn:#CDAE6A;
  --display:"Red Hat Display",system-ui,sans-serif; --text:"Red Hat Text",system-ui,sans-serif; --mono:"Red Hat Mono",ui-monospace,"SF Mono",Menlo,Consolas,monospace;
  --r:10px; --rail:72px; --tape:40px; --tray:44px; color-scheme:dark;
}
@media (prefers-color-scheme: light){
  :root{--bg:#F3F5F8;--panel:#FFFFFF;--panel-2:#EDF1F6;--line:#D9DFE8;--fg:#121A26;--muted:#5B6678;--faint:#8A95A6;--accent:#2F6FE4;--up:#1E8E5A;--down:#C8473A;--warn:#9A6A12;color-scheme:light}
}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 var(--text);font-variant-numeric:tabular-nums;-webkit-text-size-adjust:100%}
a{color:var(--accent);text-decoration:none}
button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.up{color:var(--up)}.down{color:var(--down)}.warn{color:var(--warn)}.muted{color:var(--muted)}.kind{font:500 11px var(--mono);color:var(--faint)}
.tape{position:sticky;top:0;z-index:5;height:var(--tape);display:flex;align-items:center;gap:18px;padding:0 max(16px,env(safe-area-inset-right,0px)) 0 max(16px,env(safe-area-inset-left,0px));
      background:var(--panel);border-bottom:1px solid var(--line);font:13px/1 var(--mono);color:var(--muted);overflow:hidden;white-space:nowrap}
.tape b{color:var(--fg);font-weight:500}
.tape .on{display:inline-flex;align-items:center;gap:6px;color:var(--up)}.tape .on.off{color:var(--muted)}
.tape .on i{width:7px;height:7px;border-radius:50%;background:currentColor;box-shadow:0 0 6px currentColor;animation:pulse 1.6s ease-in-out infinite}
.tape .on.off i{animation:none;box-shadow:none}
@keyframes pulse{50%{opacity:.35}}
.tape .goal{margin-left:auto;display:inline-flex;align-items:center;gap:8px}
.tape .bar{width:120px;height:6px;background:var(--line);border-radius:3px;overflow:hidden}.tape .bar i{display:block;height:100%;width:0;background:var(--accent)}
.tape .sw{border:1px solid var(--line);border-radius:6px;padding:4px 9px;color:var(--fg);font:500 12px var(--text)}
.frame{display:grid;grid-template-columns:var(--rail) 1fr;min-height:calc(100% - var(--tape))}
.rail{position:sticky;top:var(--tape);align-self:start;height:calc(100vh - var(--tape));display:flex;flex-direction:column;align-items:center;gap:6px;padding:14px 0;border-right:1px solid var(--line);background:var(--panel)}
.rail .logo{font:800 15px var(--display);letter-spacing:-.02em;margin-bottom:10px}
.rail button{position:relative;width:56px;height:56px;border-radius:12px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;color:var(--muted);font:500 11px var(--text)}
.rail button svg{width:20px;height:20px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.rail button[aria-current="page"]{background:var(--panel-2);color:var(--fg);box-shadow:inset 3px 0 0 var(--accent)}
.rail .badge{position:absolute;top:6px;right:8px;background:var(--accent);color:var(--panel);font:700 10px var(--mono);padding:1px 5px;border-radius:99px}
.deck{display:grid;grid-template-columns:minmax(300px,360px) minmax(0,1fr) minmax(280px,340px);min-width:0}
.deck.solo .col{max-width:1100px;width:100%;justify-self:center;border-right:0}
.deck.solo #tv{height:clamp(320px,60vh,720px)}
.deck.solo .kb{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr))}
.col{min-width:0;border-right:1px solid var(--line);padding:16px;display:flex;flex-direction:column;gap:14px}
.col:last-child{border-right:0}
.col h2{font:600 12px var(--text);letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:0;display:flex;align-items:center;gap:8px}
.col h2 .n{color:var(--faint);font-family:var(--mono);letter-spacing:0;text-transform:none}
.feed{display:flex;flex-direction:column;gap:6px}
.row{display:grid;grid-template-columns:auto 1fr auto;gap:8px 12px;align-items:center;padding:10px 12px;border-radius:var(--r);background:var(--panel);border:1px solid transparent;text-align:left;width:100%}
.row:hover{border-color:var(--line)}
.row[aria-pressed="true"]{border-color:var(--accent);background:var(--panel-2)}
.row.dim{opacity:.6}
.row.setup{border-left:3px solid var(--accent)}
.side{font:700 11px var(--mono);letter-spacing:.06em;padding:3px 7px;border-radius:5px;color:var(--panel)}
.side.LONG{background:var(--up)}.side.SHORT{background:var(--down)}
.row .sym{font:700 15px var(--display);letter-spacing:-.01em;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.row .meta{grid-column:2;color:var(--muted);font:13px var(--text);display:flex;gap:8px;flex-wrap:wrap;min-width:0}
.row .score{font:700 18px var(--mono);justify-self:end}
.row .roi{grid-column:3;grid-row:2;justify-self:end;font:500 13px var(--mono)}
.empty{color:var(--muted);padding:18px 0;max-width:48ch}
.kinds{display:flex;gap:6px}.kinds button{flex:1;background:var(--panel);border:1px solid var(--line);color:var(--muted);border-radius:8px;padding:9px 10px;font:600 13px var(--text);min-height:40px}
.kinds button[aria-pressed="true"]{color:var(--fg);border-color:var(--accent);background:var(--panel-2)}
.back{display:none;background:none;border:1px solid var(--line);color:var(--fg);border-radius:6px;padding:6px 10px;margin-right:8px;font:600 13px var(--text);letter-spacing:0;text-transform:none;min-height:36px}
@media (max-width:760px){.back{display:inline-block}}
.focus{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px;display:flex;flex-direction:column;gap:14px;min-width:0}
.focus .head{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.focus .title{font:800 24px var(--display);letter-spacing:-.02em}
.focus .by{color:var(--muted);font-size:13px}
.focus .big{margin-left:auto;font:800 28px var(--mono)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:10px 14px}
.kpis div{min-width:0}.kpis span{display:block;font:500 11px var(--text);letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}.kpis b{font:600 17px var(--mono)}
.verdict{display:grid;grid-template-columns:auto 1fr;gap:12px;align-items:start;padding:12px 14px;border-radius:var(--r);background:var(--panel-2);border-left:3px solid var(--faint)}
.verdict.yes{border-left-color:var(--up)}
.verdict .mark{width:28px;height:28px;border-radius:8px;background:var(--line);color:var(--muted);display:grid;place-items:center;font:800 15px var(--mono)}
.verdict.yes .mark{background:var(--up);color:var(--panel)}
.verdict p{margin:0;font-size:14px}
.checks{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}
.chk{display:flex;align-items:center;gap:8px;padding:8px 10px;border-radius:8px;background:var(--panel-2);font-size:13px;min-width:0}
.chk i{width:18px;height:18px;border-radius:50%;display:grid;place-items:center;font:700 11px var(--mono);flex:none;background:var(--line);color:var(--muted)}
.chk.ok i{background:var(--up);color:var(--panel)}.chk.bad i{background:var(--down);color:var(--panel)}
.chk span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
@media (max-width:1100px){.checks{grid-template-columns:1fr}.chk span{white-space:normal}}
.planbar{display:flex;border:1px solid var(--line);border-radius:var(--r);overflow:hidden;font:600 14px var(--mono);flex-wrap:wrap}
.planbar div{flex:1 1 90px;padding:8px 10px;border-right:1px solid var(--line);min-width:0}
.planbar div:last-child{border-right:0}
.planbar span{display:block;font:500 10px var(--text);letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.tfs{display:flex;gap:4px;align-items:center;flex-wrap:wrap}
.tfs button{padding:5px 9px;border-radius:6px;font:600 12px var(--mono);color:var(--muted);min-height:30px}
.tfs button[aria-pressed="true"]{background:var(--panel-2);color:var(--fg)}
#tv{height:clamp(260px,46vh,560px);border-radius:var(--r);background:var(--bg);border:1px solid var(--line);overflow:hidden}
.actions{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.take{background:var(--up);color:var(--panel);font:700 15px var(--display);padding:12px 18px;border-radius:10px;min-height:44px}
.ghost{border:1px solid var(--line);padding:11px 16px;border-radius:10px;min-height:44px;font-weight:600}
.risks{margin:0;padding-left:18px;color:var(--warn);font-size:13.5px}
.claude{padding:10px 12px;border-left:3px solid var(--accent);background:var(--panel-2);white-space:pre-wrap;font-size:14px;border-radius:0 8px 8px 0}
.kb{display:flex;flex-direction:column;gap:6px}
.kbrow{display:grid;grid-template-columns:1fr auto;gap:4px 10px;padding:9px 12px;border-radius:var(--r);background:var(--panel)}
.kbrow .name{font:600 14px var(--text)}
.kbrow .st{font:600 11px var(--mono);padding:2px 7px;border-radius:5px;border:1px solid var(--line);color:var(--muted);justify-self:end;align-self:start}
.kbrow .st.active{border-color:var(--up);color:var(--up)}.kbrow .st.candidate{border-color:var(--warn);color:var(--warn)}
.kbrow .stat{grid-column:1/3;display:flex;gap:12px;color:var(--muted);font:12.5px var(--mono);flex-wrap:wrap}
.paper{background:var(--panel);border-radius:var(--r);padding:12px;display:flex;flex-direction:column;gap:8px}
.paper .r{display:grid;grid-template-columns:auto 1fr auto;gap:10px;align-items:center;font:13.5px var(--text)}
.paper .r b{font:600 13px var(--mono)}
.paper button.r{width:100%;background:none;border:0;padding:4px 0;color:inherit;text-align:left;cursor:pointer;min-height:36px}
.paper button.r:hover span:nth-child(2){text-decoration:underline}
.ins summary{cursor:pointer;color:var(--muted);font-size:13px}.ins table{width:100%;font:12.5px var(--mono);margin-top:6px}.ins td{padding:3px 4px}.ins .num{text-align:right}
.goalcard{background:linear-gradient(135deg,var(--panel-2),var(--panel));border:1px solid var(--line);border-radius:var(--r);padding:14px}
.goalcard .t{font:700 15px var(--display)}.goalcard .p{margin:6px 0 0;color:var(--muted);font-size:13px}
.tray{position:sticky;bottom:0;z-index:4;background:var(--panel);border-top:1px solid var(--line)}
.tray summary{list-style:none;height:var(--tray);display:flex;align-items:center;gap:14px;padding:0 16px;cursor:pointer;font:13px var(--mono);color:var(--muted);overflow:hidden;white-space:nowrap}
.tray summary::-webkit-details-marker{display:none}
.tray summary b{color:var(--fg);font-weight:500}
.logpre{margin:0;padding:10px 16px 14px;max-height:34vh;overflow:auto;font:12.5px/1.6 var(--mono);color:#C9D1DB;background:#07090F;white-space:pre-wrap;overflow-wrap:anywhere}
.logpre .t{color:#6B7788}.logpre .n{color:var(--accent)}.logpre .W{color:var(--warn)}.logpre .E{color:var(--down)}
.toast{position:fixed;bottom:calc(76px + env(safe-area-inset-bottom,0px));left:50%;transform:translateX(-50%);background:var(--panel-2);border:1px solid var(--line);padding:10px 16px;border-radius:10px;display:none;z-index:9}
@media (max-width:1100px){.deck{grid-template-columns:minmax(280px,340px) minmax(0,1fr)}#tpData,#tpVer{display:none}}
@media (max-width:900px){#tpScan{display:none}}
@media (max-width:760px){
  .frame{grid-template-columns:1fr}
  .rail{position:fixed;top:auto;bottom:0;left:0;right:0;height:auto;flex-direction:row;justify-content:space-around;padding:6px max(8px,env(safe-area-inset-right,0px)) calc(6px + env(safe-area-inset-bottom,0px)) max(8px,env(safe-area-inset-left,0px));border-right:0;border-top:1px solid var(--line);z-index:6}
  .rail .logo{display:none}.rail button{width:auto;min-width:0;flex:1;height:52px}.rail button[aria-current="page"]{box-shadow:inset 0 -3px 0 var(--accent)}
  .deck{grid-template-columns:1fr}.col{border-right:0;padding:14px 16px 90px}
  .tray{display:none}.tape .goal,.tape .cdw{display:none}.tape{gap:10px}#toLog{margin-left:auto}.checks{grid-template-columns:1fr 1fr}.focus .title{font-size:21px}
}
@media (prefers-reduced-motion:reduce){.tape .on i{animation:none}}
.tvdot{position:absolute;width:10px;height:10px;margin:-5px 0 0 -5px;border-radius:50%;background:var(--up);color:var(--up);pointer-events:none;z-index:2;animation:tvpulse 1.6s ease-out infinite}
.tvdot.down{background:var(--down);color:var(--down)}
@media (pointer:coarse){.tfs button{min-height:44px}.tape .sw{padding:7px 12px}}
@keyframes tvpulse{0%{box-shadow:0 0 0 0 currentColor;opacity:1}100%{box-shadow:0 0 0 14px transparent;opacity:.85}}
@media (prefers-reduced-motion:reduce){.tvdot{animation:none}}
:root{--gu:var(--up);--gd:var(--down);--gp:var(--panel);--gl:var(--line);--gm:var(--muted);--ga:var(--accent);--gi:var(--bg);--gw:var(--warn)}
.col .gh{font:600 15px var(--text);text-transform:none;letter-spacing:0;color:var(--fg);display:block}
__GRAPH_CSS__
</style>
</head>
<body>
<div class="tape">
  <span class="on off" id="tpOn"><i></i><span id="tpState">Connecting</span></span><span class="ping" id="ping">… ms</span>
  <span id="tpScan"></span><span id="tpVer"></span><span id="tpData"></span><span class="cdw" title="EdgeLab checks every coin for volume setups the moment each 15-minute candle closes">next scan in <b id="cd">--:--</b></span>
  <span class="goal" id="tpGoal"></span>
  <a class="sw" id="toLog" href="changelog" title="What changed in each version" style="text-decoration:none"></a>
  <button class="sw" id="toClassic" title="Back to the classic dashboard">Classic</button>
</div>
<div class="frame">
  <nav class="rail" aria-label="Sections">
    <div class="logo">EL</div>
    <button data-col="now" aria-current="page"><svg viewBox="0 0 24 24"><path d="M3 12h4l3-8 4 16 3-8h4"/></svg>Signals<span class="badge" id="nowBadge" hidden></span></button>
    <button data-col="graph"><svg viewBox="0 0 24 24"><rect x="3" y="3" width="8" height="10" rx="1"/><rect x="13" y="3" width="8" height="5" rx="1"/><rect x="13" y="10" width="8" height="11" rx="1"/><rect x="3" y="15" width="8" height="6" rx="1"/></svg>Graph</button>
    <button data-col="ev"><svg viewBox="0 0 24 24"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>Lab</button>
    <button data-col="changes"><svg viewBox="0 0 24 24"><path d="M6 3h9l4 4v14H6zM9 10h7M9 14h7M9 18h4"/></svg>Changes</button>
    <button data-col="log"><svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M12 15h5"/></svg>Log</button>
  </nav>
  <div>
  <main class="deck">
    <section class="col" data-col="now" data-active="true">
      <div class="kinds" role="tablist"><button data-kind="setup" aria-pressed="true">EL Signals</button><button data-kind="copy" aria-pressed="false">Trader Signals</button></div>
      <h2><span id="sigKindName">EL Signals</span> <span class="n" id="sigN">best first</span></h2>
      <p class="muted" id="sigRegime" style="margin:0;font-size:13px"></p>
      <div class="feed" id="sigFeed"><p class="empty">Loading…</p></div>
      <button class="ghost" id="sigResearch" hidden style="align-self:flex-start;background:none;border:1px solid var(--line);color:var(--muted);border-radius:8px;padding:8px 12px;font:500 13px var(--text)"></button>
      <div class="paper" id="sigBasket" hidden></div>
      <h2 style="margin-top:8px">My paper trades <span class="n" id="paperN"></span></h2>
      <div class="paper" id="paper"></div>
      <h2 style="margin-top:8px">Closed recently, top only <span class="n" id="feedN"></span></h2>
      <div class="feed" id="feed"></div>
    </section>
    <section class="col" data-col="focus">
      <h2><button class="back" id="focusBack">← Signals</button>Details <span class="n" id="focusKind"></span></h2>
      <div class="focus" id="focus"><p class="empty">Pick a signal.</p></div>
    </section>
    <section class="col" data-col="graph">
      <h2>Graph <span class="n">where volume and money are going</span></h2>
      <div>
__GRAPH_HTML__
      </div>
    </section>
    <section class="col ev" data-col="ev">
      <h2>Evidence <span class="n" id="kbN"></span></h2>
      <div class="kb" id="kb"><p class="empty">Loading…</p></div>
      <div class="goalcard" id="goal" hidden></div>
      <h2 style="margin-top:8px">Does the evidence help? <span class="n">closed signals by what each live sign said</span></h2>
      <div id="sigGrades"></div>
    </section>
    <section class="col" data-col="changes">
      <h2>Changelog <span class="n">what changed in each version</span></h2>
      <div class="clog" id="clog"><p class="empty">Loading…</p></div>
    </section>
    <section class="col" data-col="log">
      <h2>Log <span class="n">exactly what EdgeLab is doing</span></h2>
      <pre class="logpre" id="logm" style="border-radius:10px"></pre>
    </section>
  </main>
  <details class="tray"><summary><b>Log</b> <span id="logLast"></span><span style="margin-left:auto">▲</span></summary><pre class="logpre" id="logd"></pre></details>
  </div>
</div>
<div class="toast" id="toast" role="alert"></div>

<script>
const TOKEN = "__TOKEN__";
const BASE = location.pathname.replace(/\/deck\/?$/, "").replace(/\/$/, "");   // "" at the root, "/edgelab" behind a reverse proxy
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const fmt = p => p == null ? "–" : p >= 100 ? p.toLocaleString("en-US",{maximumFractionDigits:2}) : p >= 1 ? p.toFixed(4) : p.toPrecision(5);
const volTxt = v => !v ? "–" : `${v.usd >= 1e9 ? "$" + (v.usd / 1e9).toFixed(2) + "B" : v.usd >= 1e6 ? "$" + (v.usd / 1e6).toFixed(1) + "M" : "$" + (v.usd / 1e3).toFixed(0) + "K"}<span class="${v.vs_avg_pct >= 100 ? "up" : v.vs_avg_pct <= -50 ? "down" : "muted"}" style="display:block;font:600 12px var(--mono)">${v.vs_avg_pct == null ? "" : (v.vs_avg_pct >= 0 ? "+" : "") + v.vs_avg_pct + "% vs 7d avg"}</span>`;
const money = v => v == null ? "–" : "$" + Math.abs(v).toLocaleString(undefined,{maximumFractionDigits:0});
const pct = (v, d=2) => v == null ? "–" : `<span class="${v >= 0 ? "up" : "down"}">${v >= 0 ? "▲ +" : "▼ "}${v.toFixed(d)}%</span>`;
function ago(ts){const s=(Date.now()-ts)/1000;if(s<60)return"just now";if(s<3600)return Math.floor(s/60)+" min ago";if(s<86400)return Math.floor(s/3600)+" h ago";return new Date(ts).toLocaleDateString()}
async function api(p){const r=await fetch(BASE + p);if(!r.ok)throw new Error((await r.json()).error||r.status);return r.json()}
async function post(p,b){const r=await fetch(BASE + p,{method:"POST",headers:{"Content-Type":"application/json","X-Token":TOKEN},body:JSON.stringify(b)});const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);return j}
function toast(m){const t=$("#toast");t.textContent=m;t.style.display="block";clearTimeout(t._h);t._h=setTimeout(()=>t.style.display="none",3500)}
const store={get:k=>{try{return localStorage.getItem(k)}catch(e){return null}},set:(k,v)=>{try{localStorage.setItem(k,v)}catch(e){}}};
__GRAPH_JS__
let NICK = {}, OV = {}, ITEMS = [], PAPER = [], sel = null, feedKey = "", dotTimer = null, tf = store.get("tf") || "15m", tvChart = null, tvTimer = null;
$("#toClassic").onclick = () => { store.set("edgelab-ui", "classic"); location.href = BASE + "/"; };

/* ---- tape ---- */
async function loadOverview(){
  try { OV = await api("/api/overview"); } catch (e) { $("#tpOn").className = "on off"; $("#tpState").textContent = "Offline"; return; }
  $("#tpOn").className = "on" + (OV.running ? "" : " off"); $("#tpState").textContent = OV.running ? (OV.now ? "Online · " + OV.now : "Online") : "Offline";
  $("#tpScan").innerHTML = OV.live && OV.live.coins ? `scanning <b>${OV.live.coins}</b> coins · <b>${(OV.live.trades_per_min || 0).toLocaleString()}</b> trades/min` : "";
  if (OV.version) { const l = $("#toLog"); l.textContent = "v" + OV.version; l.href = BASE + "/changelog"; l.onclick = e => { e.preventDefault(); showCol("changes"); }; }
  $("#tpVer").innerHTML = `<b>${OV.verified}</b> verified · <b>${OV.scored}</b> scored`;
  if (OV.since) $("#tpData").innerHTML = `since <b>${new Date(OV.since).toLocaleDateString(undefined, {day: "numeric", month: "short"})}</b> · <b>${OV.data_bytes >= 1e9 ? (OV.data_bytes / 1e9).toFixed(1) + " GB" : Math.round(OV.data_bytes / 1e6) + " MB"}</b> studied`;
}
setInterval(() => { const s = 900 - Math.floor(Date.now() / 1000) % 900; $("#cd").textContent = String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0"); }, 1000);

/* ---- feed ---- */
const nm = a => NICK[a] || (a.startsWith("pattern:") ? "volume setup: " + a.slice(8).replace(/_/g, " ") : a.slice(0, 6) + "…" + a.slice(-4));
const REGIME = {up: "BTC trending up", down: "BTC trending down", chop: "BTC chopping sideways", unknown: "Market regime not known yet"};
let SIGKIND = "setup", showResearch = false;
document.getElementById("sigResearch").onclick = () => { showResearch = !showResearch; loadSignals().catch(() => {}); };
document.querySelectorAll(".kinds button").forEach(b => b.onclick = () => { SIGKIND = b.dataset.kind;
  document.querySelectorAll(".kinds button").forEach(x => x.setAttribute("aria-pressed", String(x === b))); picked = false; feedKey = ""; loadSignals().catch(() => {}); loadFeed().catch(() => {}); });
const sgnp = v => v == null ? "–" : (v >= 0 ? "+" : "") + v.toFixed(2) + "%";
async function loadSignals(){
  const d = await api("/api/signals"), r = d.regime || {};
  $("#sigRegime").textContent = `${REGIME[r.regime] || REGIME.unknown}${r.er != null ? ` (efficiency ${r.er})` : ""}. Top signals (${d.top_score}+) alert your phone; setups that lost in this regime stay quiet.`;
  d.items = d.items.filter(x => x.kind === SIGKIND);
  $("#sigKindName").textContent = SIGKIND === "setup" ? "EL Signals" : "Trader Signals";
  const bk = d.basket, bel = $("#sigBasket"); bel.hidden = SIGKIND !== "setup" || !bk;
  if (bk && SIGKIND === "setup") { const lv = bk.live || {};
    bel.innerHTML = `<div class="r" style="display:block"><b>Funding-fade basket</b> <span class="kind">${bk.proven ? "proven" : "testing, not alerted"}</span><br>
      <span class="muted" style="font-size:13px">${bk.legs.length ? `${bk.legs.length} positions · now ${bk.now_avg_pct == null ? "–" : sgnp(bk.now_avg_pct)} avg` : "next basket on the next 3rd UTC day"} · live ${lv.n || 0} closed${lv.mean_pct != null ? `, ${sgnp(lv.mean_pct)}` : ""}</span>
      ${bk.legs.length ? `<br><span style="font-size:13px"><b class="up">L</b> ${bk.legs.filter(l => l.side === "LONG").map(l => esc(l.coin)).join(" ")}<br><b class="down">S</b> ${bk.legs.filter(l => l.side === "SHORT").map(l => esc(l.coin)).join(" ")}</span>` : ""}</div>`; }
  $("#sigN").textContent = `${d.items.filter(x => x.top).length} top · ${d.items.length} open`;
  const research = d.items.filter(x => !x.top);
  d.items = d.items.filter(x => x.top || showResearch);   // top signals only, unless research is opened
  $("#sigResearch").textContent = research.length ? (showResearch ? `Hide research (${research.length} below 80)` : `Show research (${research.length} below 80, not trade calls)`) : "";
  $("#sigResearch").hidden = !research.length;
  $("#sigFeed").innerHTML = d.items.length ? d.items.map(x => { const f = (x.factors && x.factors.factors) || [], rec = x.record || {};
    const yes = f.filter(e => e.v > 0), no = f.filter(e => e.v < 0);
    return `<button class="row ${x.kind === "setup" ? "setup" : ""} ${x.top ? "" : "dim"}" data-id="${x.id}" aria-pressed="${x.id === sel}" title="${esc(f.map(e => (e.v > 0 ? "✔ " : e.v < 0 ? "✖ " : "· ") + e.text).join("\n"))}">
      <span class="side ${x.side}">${x.side}</span><span class="sym">${esc(x.binance || x.coin)}</span><span class="score">${x.score}</span>
      <span class="meta">${esc(x.name)} · ${x.lev ? x.lev + "x" : "–"} · stop ${x.stop_pct ? "−" + x.stop_pct.toFixed(1) + "%" : "–"} · won ${rec.won == null ? "–" : Math.round(rec.won * 100) + "%"} · <span class="up">✔${yes.length}</span> <span class="down">✖${no.length}</span></span>
      <span class="roi">${x.now_pct == null ? "" : pct(x.now_pct * (x.lev || 1))}</span></button>`; }).join("")
    : `<p class="empty">No top signal right now (80+).${SIGKIND === "setup" ? " EL Signals are still in test, so none is top yet." : " They appear when a trader with a strong recent record opens a fresh position."}</p>`;
  bindRows($("#sigFeed"));
  if (!picked && d.items.length && sel !== d.items[0].id) { sel = d.items[0].id; renderFeedSel(); renderFocus(true); }   // the best signal, until you pick one
  const g = d.grades;
  $("#sigGrades").innerHTML = !g.closed ? '<p class="empty">Fills in as signals close.</p>'
    : `<table style="width:100%;font:13px var(--mono)"><tbody>${g.factors.concat(g.by_net.map(b => ({name: "Overall: " + b.bucket, agree: b}))).map(f =>
      `<tr><td style="font-family:var(--text)">${esc(f.name)}</td><td class="${(f.agree || {}).avg_pct >= 0 ? "up" : "down"}">${f.agree && f.agree.n ? sgnp(f.agree.avg_pct) + " (" + f.agree.n + ")" : "–"}</td>
      <td class="${(f.against || {}).avg_pct >= 0 ? "up" : "down"}">${f.against && f.against.n ? sgnp(f.against.avg_pct) + " (" + f.against.n + ")" : ""}</td></tr>`).join("")}</tbody></table>
      <p class="muted" style="font-size:12px">Left: when the sign agreed. Right: when it was against.</p>`;
}
async function loadFeed(){
  if (Date.now() - (loadFeed.nickAt || 0) > 60000) { try { NICK = await api("/api/nicknames"); loadFeed.nickAt = Date.now(); } catch (e) {} }
  const d = await api("/api/opportunities");
  ITEMS = d.items; PAPER = d.paper ? d.paper.items : [];
  const open = ITEMS.filter(x => x.status === "open").length, closed = ITEMS.filter(x => x.status !== "open" && x.score >= 80 && (x.tier === "pattern") === (SIGKIND === "setup")).slice(0, 20);
  $("#feedN").textContent = closed.length ? `last ${closed.length}` : "";
  const b = $("#nowBadge"); b.textContent = open; b.hidden = !open;
  if (!ITEMS.length) { $("#feed").innerHTML = '<p class="empty">Nothing has closed yet.</p>'; return; }
  if (sel == null || !ITEMS.some(x => x.id === sel)) sel = ITEMS[0].id;
  const key = SIGKIND + JSON.stringify(ITEMS.map(x => [x.id, x.status, x.taken, x.score, !!(x.details || {}).claude]));
  if (key === feedKey) {   // nothing structural changed: patch the moving numbers in place
    for (const x of ITEMS) { const el = document.querySelector(`.row[data-id="${x.id}"] .roi`); if (el) { const mv = x.status === "open" ? x.now_pct : x.result_pct; el.innerHTML = mv == null ? "" : pct(mv * levOf(x)); } }
    renderPaper(d.paper); renderFocus(false); return;
  }
  feedKey = key;
  if (!closed.length) { $("#feed").innerHTML = '<p class="empty">Nothing has closed yet.</p>'; bindRows($("#feed")); renderPaper(d.paper); renderFocus(false); return; }
  $("#feed").innerHTML = closed.map(x => { const open = x.status === "open", mv = open ? x.now_pct : x.result_pct, roi = mv == null ? null : mv * levOf(x), isSetup = x.tier === "pattern";
    return `<button class="row ${isSetup ? "setup" : ""} ${open ? "" : "dim"}" data-id="${x.id}" aria-pressed="${x.id === sel}">
      <span class="side ${x.side}">${x.side}</span><span class="sym">${esc((x.details || {}).binance_symbol || x.coin)}</span><span class="score" style="color:${scoreColor(x.score)}">${x.score}</span>
      <span class="meta"><span class="kind">${isSetup ? "volume setup" : x.tier === "verified" ? "verified" : "trader"}</span>${esc(nm(x.address))} · <span data-ts="${x.ts}">${ago(x.ts)}</span>${open ? "" : " · closed"}</span>
      <span class="roi">${roi == null ? "" : pct(roi)}</span></button>`; }).join("");
  bindRows($("#feed"));
  renderPaper(d.paper);
  renderFocus(false);
}
const scoreColor = s => `hsl(${Math.round(Math.max(0, Math.min(100, s)) * 1.2)} 65% 58%)`;
/* ROI with leverage: the big number is the move times the leverage (the trader's own when known, else the plan's);
   the raw price move is shown underneath, so both are always visible. */
const levOf = x => x && x.lev ? x.lev : 1;
const levNote = (x, move) => move == null ? "" : `move ${move >= 0 ? "+" : ""}${move.toFixed(2)}%${x && x.lev ? ` × ${x.lev}x${x.lev_src === "trader" ? " (their leverage)" : ""}` : ""}`;
let picked = false;
function bindRows(root){ root.querySelectorAll(".row[data-id]").forEach(r => r.onclick = () => { picked = true; sel = +r.dataset.id; renderFeedSel(); renderFocus(true);
  if (matchMedia("(max-width:760px)").matches) showCol("focus"); }); }
function renderFeedSel(){ document.querySelectorAll(".row[data-id]").forEach(r => r.setAttribute("aria-pressed", String(+r.dataset.id === sel))); }

/* ---- focus ---- */
let focusId = null;
function planLev(p){ const f = p && p.stop_pct_from_now ? p.stop_pct_from_now / 100 : null; return f ? Math.max(2, Math.min(20, Math.round(0.5 / f))) : null; }
function renderFocus(force){
  const x = ITEMS.find(i => i.id === sel); if (!x) return;
  if (!force && focusId === x.id) { const open = x.status === "open", roi = (open ? x.now_pct : x.result_pct) == null ? null : (open ? x.now_pct : x.result_pct) * levOf(x); const b = $("#pvRoi"); if (b) b.innerHTML = roi == null ? "–" : pct(roi) + `<small style="display:block;font:500 12px var(--mono);color:var(--muted);text-align:right">${levNote(x, open ? x.now_pct : x.result_pct)}</small>`; const m = $("#pvMark"); if (m && x.mark) m.textContent = fmt(x.mark); return; }
  focusId = x.id;
  const det = x.details || {}, plan = det.plan || {}, open = x.status === "open", move = open ? x.now_pct : x.result_pct, roi = move == null ? null : move * levOf(x), isSetup = x.tier === "pattern";
  const checks = det.checks || [], ok = checks.filter(k => k.ok).length, s = x.setup, lev = planLev(plan);
  const same = s ? s.fires.filter(f => f.side === x.side) : [], other = s ? s.fires.filter(f => f.side !== x.side) : [];
  const cand = s && s.ratio != null ? ` This candle: volume ${s.ratio}× its usual, 4h move ${s.z4h == null ? "–" : (s.z4h >= 0 ? "+" : "") + s.z4h + "σ"}${s.rsi == null ? "" : ", RSI " + Math.round(s.rsi)}.` : "";
  const verdict = isSetup ? `<div class="verdict yes"><div class="mark">✔</div><p><b>Volume setup.</b> ${esc(x.reasons[0] || "")}${x.reasons[2] ? " " + esc(x.reasons[2]) : ""}</p></div>`
    : same.length ? `<div class="verdict yes"><div class="mark">✔</div><p><b>Fits the backtest.</b> ${same.map(f => `${f.side} ${esc(f.name.replace(/_/g, " "))} (${f.status})`).join(", ")} would fire on this candle.${cand}</p></div>`
    : other.length ? `<div class="verdict"><div class="mark">✖</div><p><b>Opposite setup.</b> ${other.map(f => `${f.side} ${esc(f.name.replace(/_/g, " "))}`).join(", ")} fires here, against this ${x.side.toLowerCase()}.${cand}</p></div>`
    : s ? `<div class="verdict"><div class="mark">✖</div><p><b>No volume setup fires</b> on this candle, so the backtest says nothing about this entry.${cand}</p></div>` : "";
  $("#focusKind").textContent = isSetup ? "volume setup" : "trader position";
  $("#focus").innerHTML = `<div class="head"><span class="side ${x.side}">${x.side}</span><span class="title">${esc(det.binance_symbol || x.coin)}</span>
      <span class="by">${isSetup ? "" : "by "}${esc(nm(x.address))} · ${isSetup ? "" : (x.tier === "verified" ? "verified" : "not verified") + " · "}<span data-ts="${x.ts}">${ago(x.ts)}</span>${open ? "" : " · closed"}</span>
      <span class="big" id="pvRoi">${roi == null ? "–" : pct(roi)}<small style="display:block;font:500 12px var(--mono);color:var(--muted);text-align:right">${levNote(x, move)}</small></span></div>
    <div class="kpis"><div><span>Entry</span><b>${fmt(x.entry)}</b></div><div><span>${open ? "Mark" : "Exit"}</span><b id="pvMark">${fmt(open ? x.mark : x.exit)}</b></div>
      <div><span>Stop</span><b class="down">${fmt(plan.stop_px)}</b></div><div><span>Target</span><b class="up">${fmt(plan.target_px)}</b></div>
      <div><span>Size</span><b>${x.notional ? money(x.notional) : "–"}</b></div><div><span>24h volume</span><b>${volTxt(x.vol24)}</b></div><div><span>Score</span><b style="color:${scoreColor(x.score)}">${x.score}</b></div></div>
    ${verdict}
    ${det.kronos ? `<p class="muted" style="margin:0;font-size:13px">Kronos (recorded only, not scored): expects ${det.kronos.pred_4h_pct >= 0 ? "+" : ""}${det.kronos.pred_4h_pct.toFixed(2)}% in 4h, ${det.kronos.agree ? "with" : "against"} this ${x.side.toLowerCase()}.</p>` : ""}
    ${isSetup && det.factors && det.factors.factors && det.factors.factors.length ? `<div><h2 style="margin:0 0 8px">Live evidence <span class="n">${det.factors.agree} agree · ${det.factors.against} against, when it fired</span></h2>
      <div class="checks">${det.factors.factors.map(k => `<div class="chk ${k.v > 0 ? "ok" : k.v < 0 ? "bad" : ""}"><i>${k.v > 0 ? "✔" : k.v < 0 ? "−" : "·"}</i><span>${esc(k.text)}</span></div>`).join("")}</div></div>` : ""}
    ${checks.length ? `<div><h2 style="margin:0 0 8px">${ok} of ${checks.length} checks <span class="n">why it scores ${x.score}</span></h2>
      <div class="checks">${checks.map(k => `<div class="chk ${k.ok ? "ok" : k.pts < 0 ? "bad" : ""}" title="${esc(k.text)}"><i>${k.ok ? "✔" : k.pts < 0 ? "−" : "·"}</i><span><b>${esc(k.name)}</b> · ${esc(k.text)}</span></div>`).join("")}</div></div>`
      : `<div><h2 style="margin:0 0 8px">${x.reasons.length} reasonings <span class="n">behind score ${x.score}</span></h2><div class="checks">${x.reasons.map(t => `<div class="chk ok"><i>✔</i><span>${esc(t)}</span></div>`).join("")}</div></div>`}
    ${plan.stop_px ? `<div class="planbar">${lev ? `<div><span>Leverage</span>${lev}x</div>` : ""}<div><span>Stop</span>${fmt(plan.stop_px)}</div><div><span>Target</span>${plan.target_px ? fmt(plan.target_px) : "—"}</div>${plan.rr_now ? `<div><span>R:R</span>${plan.rr_now.toFixed(1)}:1</div>` : ""}${lev ? `<div><span>Margin</span>2–5%</div>` : ""}${plan.hold_h ? `<div><span>Max hold</span>≤${Math.round(plan.hold_h)}h</div>` : ""}</div>` : ""}
    ${det.risks && det.risks.length ? `<ul class="risks">${det.risks.map(t => "<li>" + esc(t) + "</li>").join("")}</ul>` : ""}
    <div class="tfs">${["1m","3m","5m","15m","1h","4h"].map(t => `<button data-tf="${t}" aria-pressed="${t === tf}">${t}</button>`).join("")}<button id="tvAuto" style="margin-left:auto">Auto</button><span class="kind" id="tvLive"></span></div>
    <div id="tv"></div>
    ${det.claude ? `<div class="claude"><b>Claude's take</b>\n${esc(det.claude)}</div>` : ""}
    <div class="actions">${open ? (x.taken ? '<span class="up">✔ Taken on paper. It closes when they close.</span>' : `<button class="take" id="takeBtn">Take this position</button>`) : '<span class="muted">Closed.</span>'}
      ${OV.claude && !det.claude ? `<button class="ghost" id="askBtn">Ask Claude</button>` : ""}<span class="kind">paper trade · closes when ${isSetup ? "the setup exits" : "they close"}</span></div>`;
  document.querySelectorAll("[data-tf]").forEach(b => b.onclick = () => { tf = b.dataset.tf; store.set("tf", tf); document.querySelectorAll("[data-tf]").forEach(z => z.setAttribute("aria-pressed", String(z.dataset.tf === tf))); renderChart(x); });
  const tb = $("#takeBtn"); if (tb) tb.onclick = async () => { tb.disabled = true; tb.textContent = "Taking…"; try { const r = await post("/api/take", {id: x.id}); toast(`Taken at ${fmt(r.entry_px)}. It closes when they close.`); focusId = null; await loadFeed(); } catch (e) { toast(e.message); tb.disabled = false; tb.textContent = "Take this position"; } };
  const ab = $("#askBtn"); if (ab) ab.onclick = async () => { ab.disabled = true; ab.textContent = "Claude is thinking…"; try { await post("/api/ask_claude", {id: x.id}); focusId = null; await loadFeed(); } catch (e) { toast(e.message); ab.disabled = false; ab.textContent = "Ask Claude"; } };
  renderChart(x);
}

/* ---- chart (TradingView Lightweight Charts, SVG fallback) ---- */
let tvLib = null;
function loadTv(){ if (window.LightweightCharts) return Promise.resolve(window.LightweightCharts);
  tvLib = tvLib || new Promise((ok, no) => { const s = document.createElement("script"); s.src = "https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"; s.integrity = "sha384-OK7vELvjHdhUFi31JYioPIcRHTROLdcDa6ZsNWgvgLaKj+9JqhU0Ad8g4wz3CXjA"; s.crossOrigin = "anonymous"; s.onload = () => ok(window.LightweightCharts); s.onerror = () => no(new Error("chart library didn't load")); document.head.appendChild(s); });
  return tvLib; }
setTimeout(() => loadTv().catch(() => {}), 1500);   // warm the chart library, so the first chart doesn't wait for it
function stopTv(){ clearInterval(tvTimer); tvTimer = null; clearInterval(dotTimer); dotTimer = null; if (tvChart) { try { tvChart.remove(); } catch (e) {} tvChart = null; } }
async function renderChart(x){
  stopTv(); const el = $("#tv"); if (!el) return; el.innerHTML = '<p class="empty" style="padding:12px">Loading…</p>';
  const lib = loadTv(); lib.catch(() => {});   // library and data load at the same time
  const det = x.details || {}, plan = det.plan || {}, sgn = x.side === "LONG" ? 1 : -1;
  const minDays = {"1m": 1, "3m": 1, "5m": 2, "15m": 3, "1h": 10, "4h": 30}[tf], days = Math.min(60, Math.max(minDays, Math.ceil((Date.now() - x.ts) / 86400000) + 1));
  let d; try { d = await api(`/api/chart?coin=${encodeURIComponent(x.coin)}&days=${days}&tf=${tf}`); if (!d.candles.length) d = await api(`/api/chart?coin=${encodeURIComponent(x.coin)}&days=60&tf=${tf}`); } catch (e) { el.innerHTML = `<p class="empty" style="padding:12px">${esc(e.message)}</p>`; return; }
  if (!d.candles.length) { el.innerHTML = `<p class="empty" style="padding:12px">No ${tf} candles for this coin yet.</p>`; return; }
  if (!$("#tv")) return;
  let LW; try { LW = await lib; } catch (e) { el.innerHTML = '<p class="empty" style="padding:12px">Chart library unavailable offline.</p>'; return; }
  el.innerHTML = "";
  const up = css("--up"), dn = css("--down"), muted = css("--muted"), line = css("--line"), accent = css("--accent");
  const chart = LW.createChart(el, {autoSize: true, layout: {background: {color: "transparent"}, textColor: muted, fontFamily: "Red Hat Mono, monospace"}, grid: {vertLines: {color: line}, horzLines: {color: line}},
    rightPriceScale: {borderColor: line, autoScale: true, scaleMargins: {top: .12, bottom: .12}}, timeScale: {borderColor: line, timeVisible: true, secondsVisible: false, rightOffset: 4}, crosshair: {mode: 0}});
  const prec = x.entry >= 100 ? 2 : x.entry >= 1 ? 4 : 6;
  const s = chart.addCandlestickSeries({priceLineVisible: true, priceLineStyle: 2, priceLineWidth: 1, priceLineColor: up, lastValueVisible: true, upColor: up, downColor: dn, borderUpColor: up, borderDownColor: dn, wickUpColor: up, wickDownColor: dn, priceFormat: {type: "price", precision: prec, minMove: Math.pow(10, -prec)}});
  s.setData(d.candles.map(k => ({time: Math.floor(k[0] / 1000), open: k[1], high: k[2], low: k[3], close: k[4]})));
  // the live price dot, pinned to the last bar like TradingView's; follows every update, scroll and resize
  el.style.position = "relative";
  const dot = document.createElement("div"); dot.className = "tvdot"; el.appendChild(dot);
  let lastBar = null;
  const placeDot = () => { if (!lastBar) return; const x = chart.timeScale().timeToCoordinate(lastBar.time), y = s.priceToCoordinate(lastBar.close);
    if (x == null || y == null) { dot.style.display = "none"; return; } dot.style.display = ""; dot.style.left = x + "px"; dot.style.top = y + "px";
    dot.className = "tvdot" + (lastBar.close >= lastBar.open ? "" : " down"); };
  chart.timeScale().subscribeVisibleLogicalRangeChange(placeDot);
  new ResizeObserver(placeDot).observe(el);
  clearInterval(dotTimer); dotTimer = setInterval(() => { if (el.offsetParent && !document.hidden) placeDot(); }, 1000);   // the price scale can rescale without an event; keep the dot honest
  lastBar = (b => ({time: Math.floor(b[0] / 1000), open: b[1], close: b[4]}))(d.candles[d.candles.length - 1]); placeDot(); setTimeout(placeDot, 350);
  const lvls = [x.entry, plan.stop_px, plan.target_px, x.exit].filter(v => v != null);
  s.applyOptions({autoscaleInfoProvider: o => { const r = o(); if (!r || !r.priceRange) return r; const lo = Math.min(r.priceRange.minValue, ...lvls), hi = Math.max(r.priceRange.maxValue, ...lvls), span = r.priceRange.maxValue - r.priceRange.minValue; return (hi - lo) <= 2.5 * span ? {...r, priceRange: {minValue: lo, maxValue: hi}} : r; }});
  const pl = (p, c, t, st) => p != null && s.createPriceLine({price: p, color: c, lineWidth: 2, lineStyle: st ?? 0, axisLabelVisible: true, title: t});
  pl(x.entry, accent, "Entry"); pl(plan.stop_px, dn, "SL", 2); pl(plan.target_px, up, "TP", 2); if (x.status !== "open") pl(x.exit, muted, "Exit", 1);
  const near = ms => Math.floor(ms / d.bar_ms) * d.bar_ms / 1000;
  const marks = [{time: near(x.ts), position: sgn === 1 ? "belowBar" : "aboveBar", color: accent, shape: sgn === 1 ? "arrowUp" : "arrowDown", text: `${x.side} ${fmt(x.entry)}`}];
  try { s.setMarkers(marks); } catch (e) {}
  const recent = () => { const n = d.candles.length, want = Math.max(40, Math.min(160, Math.floor(el.clientWidth / 7))); chart.priceScale("right").applyOptions({autoScale: true}); if (n > want + 10) chart.timeScale().setVisibleLogicalRange({from: n - want, to: n + 4}); else chart.timeScale().fitContent(); };
  $("#tvAuto").onclick = recent; recent(); setTimeout(recent, 300); tvChart = chart;
  let lastT = d.candles[d.candles.length - 1][0];
  tvTimer = setInterval(async () => { if (!document.body.contains(el)) return stopTv(); if (!el.offsetParent || document.hidden) return;   // column hidden: no work
    try { const u = await api(`/api/chart?coin=${encodeURIComponent(x.coin)}&days=1&tf=${tf}&since=${lastT - d.bar_ms}`);
      for (const k of u.candles) { if (k[0] < lastT) continue; s.update({time: Math.floor(k[0] / 1000), open: k[1], high: k[2], low: k[3], close: k[4]}); lastT = k[0]; lastBar = {time: Math.floor(k[0] / 1000), open: k[1], close: k[4]}; }
      placeDot();
      const c = u.candles[u.candles.length - 1]; if (c && x.status === "open") { const m = $("#pvMark"); if (m) m.textContent = fmt(c[4]); const mv = (c[4] / x.entry - 1) * 100 * sgn, r = mv * levOf(x); const b = $("#pvRoi"); if (b) b.innerHTML = pct(r) + `<small style="display:block;font:500 12px var(--mono);color:var(--muted);text-align:right">${levNote(x, mv)}</small>`; }
      $("#tvLive").textContent = "live · " + new Date().toLocaleTimeString(); } catch (e) { $("#tvLive").textContent = "paused: " + e.message; } }, 5000);
}

/* ---- evidence ---- */
/* winners vs losers among your closed paper trades (from opportunities.paper_insights) */
function insightsHtml(ins){
  if (!ins) return "";
  const f = v => v == null ? "–" : v;
  return `<details class="ins"><summary>What your ${ins.winners} winners had vs your ${ins.losers} losers</summary>
    <div class="scroll"><table><thead><tr><th>When you took it</th><th class="num">Winners</th><th class="num">Losers</th></tr></thead><tbody>
    ${ins.measures.map(m => `<tr><td>${esc(m.measure)}</td><td class="num">${f(m.winners)}</td><td class="num">${f(m.losers)}</td></tr>`).join("")}
    ${ins.groups.map(g => g.rows.map(r => `<tr><td>${esc(g.by)}: ${esc(r.value)}</td><td class="num" colspan="2">${r.n} trades · ${Math.round(r.won * 100)}% won · ${r.avg_pct >= 0 ? "+" : ""}${r.avg_pct}%</td></tr>`).join("")).join("")}
    </tbody></table></div><p class="muted" style="font-size:12.5px;margin:6px 0 0">Plain averages: treat them as hints until there are a few dozen closed trades.</p></details>`;
}
function renderPaper(p){
  if (!p || !p.items.length) { $("#paper").innerHTML = '<p class="empty" style="padding:0">Nothing taken yet. "Take this position" on any signal opens a paper copy; everything about it is saved so you can see later what your winners had in common.</p>'; $("#paperN").textContent = ""; return; }
  $("#paperN").textContent = p.closed ? `${p.closed} closed · ${Math.round(p.profitable * 100)}% · ${p.avg_pct >= 0 ? "+" : ""}${p.avg_pct.toFixed(2)}%` : `${p.open} open`;
  $("#paper").innerHTML = p.items.slice(0, 8).map(t => { const mv = t.status === "open" ? t.now_pct : t.result_pct, v = mv == null ? null : mv * levOf(t);
    return `<button class="r" data-popp="${t.opp_id}"><span class="side ${t.side}">${t.side}</span><span>${esc(t.coin)} <span class="kind">${t.status === "open" ? ago(t.ts) : "closed"}</span></span><b>${v == null ? "–" : pct(v)}</b></button>`; }).join("") + insightsHtml(p.insights);
  $("#paper").querySelectorAll("[data-popp]").forEach(b => b.onclick = () => { const id = +b.dataset.popp;
    if (!ITEMS.some(x => x.id === id)) return toast("That trade is older than the list shown here.");
    picked = true; sel = id; renderFeedSel(); renderFocus(true); if (matchMedia("(max-width:760px)").matches) showCol("focus"); });
}
async function loadLab(){
  const d = await api("/api/lab");
  const rank = {active: 0, candidate: 1, insufficient: 2, rejected: 3};
  const ps = d.patterns.slice().sort((a, b) => (rank[a.status] ?? 9) - (rank[b.status] ?? 9));
  $("#kbN").textContent = `${d.patterns.length} setups, re-tried daily`;
  $("#kb").innerHTML = ps.length ? (view === "ev" ? ps : ps.slice(0, 8)).map(p => { const a = (p.history || {}).all || {}, lv = p.live || {};
    return `<div class="kbrow"><span class="name">${esc(p.name.replace(/_/g, " "))}</span><span class="st ${p.status}">${p.status}</span>
      <span class="stat"><span>${a.n ?? 0} trades</span>${a.n >= 5 ? `<span>${Math.round(a.win_rate * 100)}% won</span><span class="${a.mean_pct >= 0 ? "up" : "down"}">${a.mean_pct >= 0 ? "+" : ""}${a.mean_pct}%</span>` : ""}${lv.n ? `<span>live ${lv.n}: ${lv.mean_pct >= 0 ? "+" : ""}${lv.mean_pct}%</span>` : ""}</span></div>`; }).join("")
    : '<p class="empty" style="padding:0">Nothing measured yet. The daily setup search fills this in.</p>';
  const g = d.goal, gb = g && g.best, gs = gb && (gb.live || gb.history);
  if (g) { $("#goal").hidden = false; $("#goal").innerHTML = `<div class="t">Goal: ${esc(g.target)}</div><p class="p">${g.achieved ? `Reached on the live record by ${esc(g.achieved_by.join(", "))}.` : gs ? `Not reached. Best honest sizing: ${esc(gb.pattern.replace(/_/g, " "))}, ${gs.risk_pct}% margin at ${gs.leverage}x, $${gs.median_end_usd} in a typical week (bad week $${(gs.start_usd * gs.p10_multiple).toFixed(2)}, ruin ${Math.round(gs.chance_of_ruin * 100)}%), ${gb.live ? "on live signals" : "on history; live so far: " + gb.live_trades}.` : "Not enough data to size any setup yet."}</p>`;
    $("#tpGoal").innerHTML = gs ? `goal $${gs.start_usd}→$${g.target_multiple * gs.start_usd} <span class="bar"><i style="width:${Math.min(100, Math.round((gs.median_multiple - 1) / (g.target_multiple - 1) * 100))}%"></i></span> <b>$${gs.median_end_usd}</b> typical week` : ""; }
}

/* ---- log ---- */
const LOGLINE = /^(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d),\d+ (\S+) (INFO|WARNING|ERROR) (.*)$/;
async function loadLog(){
  const full = view === "log" || document.querySelector(".tray").open;   // otherwise only the last line, for the tray
  const lines = await api("/api/log?n=" + (full ? 400 : 1)), rows = [];
  for (const raw of lines){ const m = LOGLINE.exec(raw); const r = m ? {t: m[2], who: m[3].replace(/^edgelab\./, ""), lvl: m[4][0], msg: m[5]} : {t: "", who: "", lvl: "I", msg: raw};
    const key = r.who + "|" + r.msg.replace(/\d+/g, "#").slice(0, 60), last = rows[rows.length - 1];
    if (last && last.key === key){ last.n++; last.t = r.t; last.msg = r.msg; } else rows.push({...r, key, n: 1}); }
  const html = rows.map(r => `<span class="t">${esc(r.t)}</span> <span class="muted">${esc(r.who.padEnd(12))}</span> <span class="${r.lvl === "W" ? "W" : r.lvl === "E" ? "E" : ""}">${esc(r.msg)}</span>${r.n > 1 ? ` <span class="n">×${r.n}</span>` : ""}`).join("\n") || "No log yet.";
  for (const id of ["logd", "logm"]) { const el = document.getElementById(id), atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 40; el.innerHTML = html; if (atBottom) el.scrollTop = el.scrollHeight; }
  const last = rows[rows.length - 1]; if (last) $("#logLast").textContent = `${last.t} ${last.who} · ${last.msg.slice(0, 90)}`;
}

/* ---- columns / phone tabs ---- */
let view = "now";
function showCol(name){
  // Now = the overview (three columns on a wide screen, Now + Focus on a narrower one, one column on a phone).
  // Focus = the selected position alone, full width, big chart. Lab = the evidence alone, every setup. Log = the log alone.
  view = name;
  document.querySelectorAll(".rail button[data-col]").forEach(b => b.setAttribute("aria-current", b.dataset.col === (name === "focus" ? "now" : name) ? "page" : "false"));
  const phone = matchMedia("(max-width:760px)").matches, narrow = matchMedia("(max-width:1100px)").matches;
  document.querySelectorAll(".col[data-col]").forEach(c => { const k = c.dataset.col;
    const on = name === "now" ? (phone ? k === "now" : narrow ? (k === "now" || k === "focus") : !["log", "changes", "graph"].includes(k)) : k === name;
    c.style.display = on ? "flex" : "none";
    c.style.gridColumn = on && name !== "now" && !phone ? "1 / -1" : ""; });
  document.querySelector(".deck").classList.toggle("solo", name !== "now");
  if (name === "ev") loadLab().catch(() => {});
  if (name === "graph") loadGraph();
  if (name === "changes" && !$("#clog").dataset.v) api("/api/changelog").then(d => { $("#clog").innerHTML = d.html; $("#clog").dataset.v = 1; }).catch(() => {});
  window.scrollTo({top: 0});
}
document.querySelectorAll(".rail button[data-col]").forEach(b => b.onclick = () => showCol(b.dataset.col));
$("#focusBack").onclick = () => showCol("now");
window.addEventListener("resize", () => showCol(view));
async function refresh(){
  const ov = loadOverview().catch(() => {});   // alongside the feed, not before it
  try { await loadFeed(); } catch (e) { $("#feed").innerHTML = `<p class="empty">${esc(e.message)}</p>`; }
  loadLog().catch(() => {});
  loadSignals().catch(() => {});
  await ov;
  document.querySelectorAll("[data-ts]").forEach(s => s.textContent = ago(+s.dataset.ts));
}
showCol("now"); refresh(); loadLab().catch(() => {});
setInterval(() => { if (!document.hidden) refresh(); }, 5000);
setInterval(() => { if (!document.hidden) loadLab().catch(() => {}); }, 60000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
document.querySelector(".tray").addEventListener("toggle", () => loadLog().catch(() => {}));
setInterval(() => { if (view === "graph" && !document.hidden && Date.now() - (G.polled || 0) >= gPoll() - 100) { G.polled = Date.now(); loadGraph(); } }, 1000);
</script>
</body>
</html>
"""

from .graph_html import CSS as _GCSS, HTML as _GHTML, JS as _GJS
PAGE = PAGE.replace("__GRAPH_CSS__", _GCSS).replace("__GRAPH_HTML__", _GHTML).replace("__GRAPH_JS__", _GJS)
