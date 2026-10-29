PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg%20xmlns=%22http://www.w3.org/2000/svg%22%20viewBox=%220%200%2064%2064%22%3E%3Crect%20width=%2264%22%20height=%2264%22%20rx=%2214%22%20fill=%22%231C1F24%22/%3E%3Ctext%20x=%2231%22%20y=%2243%22%20text-anchor=%22middle%22%20font-family=%22Red%20Hat%20Display,Segoe%20UI,Arial,sans-serif%22%20font-weight=%22800%22%20font-size=%2231%22%20fill=%22%23E6E8EB%22%20letter-spacing=%22-1%22%3EEL%3C/text%3E%3Ccircle%20cx=%2253%22%20cy=%2212%22%20r=%225%22%20fill=%22%236DBA95%22/%3E%3C/svg%3E">
<title>EdgeLab</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;500;600;700&display=swap" rel="stylesheet" media="print" onload="this.media='all'">
<style>
:root{
  /* Graphite, same as the Deck: neutral charcoal, accents desaturated; every text colour 4.5:1+ */
  --ink:#15171A; --raise:#1C1F24; --line:#2E333B; --text:#E6E8EB; --muted:#9AA1AB;
  --long:#6DBA95; --short:#D98074; --focus:#8FA7C4; --warn:#CDAE6A;
  --flash:rgba(143,167,196,.16);
  font-family:"Public Sans",system-ui,-apple-system,"Segoe UI",sans-serif;
  font-variant-numeric:tabular-nums;
  color-scheme:dark;
}
@media (prefers-color-scheme: light){
  :root{--ink:#F3F5F8;--raise:#FFFFFF;--line:#DCE1E9;--text:#1B2433;--muted:#5D687A;
        --long:#1E8E5A;--short:#C8473A;--focus:#3E63C9;--warn:#9A6A12;--flash:rgba(62,99,201,.10);color-scheme:light}
}
*{box-sizing:border-box}
body{margin:0;background:var(--ink);color:var(--text);font-size:16px;line-height:1.5;-webkit-text-size-adjust:100%}
button,input,select{font:inherit;color:inherit}
:focus-visible{outline:2px solid var(--focus);outline-offset:2px}
summary,label:has(input),[data-k] summary{cursor:pointer}
/* comfortable targets on touch screens: 44px high, 8px apart */
@media (pointer:coarse){.btn,.btn.small,nav button,.tfbar button{min-height:44px;padding:10px 14px}.tfbar,.controls,.follow-form{gap:8px}}
a{color:var(--focus)}
header{display:flex;align-items:center;gap:28px;padding:14px max(28px,calc((100% - 1280px) / 2 + 28px));border-bottom:1px solid var(--line);flex-wrap:wrap}
.brand{font-weight:700;font-size:17px;letter-spacing:-.01em}
nav{display:flex;gap:4px;max-width:100%;overflow-x:auto;scrollbar-width:none}nav::-webkit-scrollbar{display:none}nav button{white-space:nowrap;flex:none}
nav button{background:none;border:0;padding:8px 14px;border-radius:8px;color:var(--muted);cursor:pointer;font-weight:500}
nav button[aria-current="page"]{background:var(--raise);color:var(--text)}
.status{margin-left:10px;color:var(--muted);font-size:13px;font-weight:500;display:inline-flex;align-items:center;gap:6px;vertical-align:middle}
.dot{width:8px;height:8px;border-radius:50%;background:var(--muted)}
.dot.on{background:var(--long)}
.dot.busy{background:var(--long);animation:pulse 1.2s ease-in-out infinite}
.btn.take{background:var(--long);color:var(--ink);border:0;font-weight:700}
.taken{display:inline-block;margin-top:10px;font-size:13.5px;color:var(--long)}
.tfbar{display:flex;gap:6px;align-items:center;margin:0 0 8px;flex-wrap:wrap}
.paper{border:1px solid var(--line);border-radius:12px;padding:12px 16px;margin:0 0 14px;background:var(--raise)}
.paper table{margin-top:8px}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.35}}
.sig .ev{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}
.sig .ev span{font-size:12.5px;padding:3px 9px;border-radius:99px;border:1px solid var(--line);color:var(--muted)}
.sig .ev .y{color:var(--long);border-color:var(--long)}.sig .ev .n{color:var(--short);border-color:var(--short)}
.sig .fields small{font-size:12px;font-weight:500}
.levnote{display:block;font-size:11.5px;font-weight:500;color:var(--muted);margin-top:1px}
.pos .fields b .chip{display:inline;font-weight:800;font-size:21px;letter-spacing:-.01em}
.pos .fields b .chip.up{color:var(--long)}.pos .fields b .chip.down{color:var(--short)}
.tag.unverified{border-color:var(--short);color:var(--short)}
.pos .scorebig{font-size:22px;font-weight:800;font-variant-numeric:tabular-nums;margin-left:2px}
.checks ul{margin:6px 0 0;padding-left:0;list-style:none;font-size:14px}
.checks li{padding:3px 0}.checks li .pts{color:var(--muted);font-size:12.5px;margin-left:6px}
.planline{margin:10px 0 0;font-size:15px;font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:.01em}
.planline .sep{color:var(--muted);font-weight:400;margin:0 6px}
.console{background:#07090F;border:1px solid var(--line);border-radius:10px;padding:12px 14px;height:min(60vh,520px);overflow:auto;
         font:12.5px/1.5 ui-monospace,Consolas,"Cascadia Mono",monospace;color:#C9D1DB;white-space:pre-wrap;overflow-wrap:anywhere}
.console .t{color:#7E8A9C}.console .m{color:#8FA3BF}.console .W{color:var(--warn)}.console .E{color:var(--short)}.console .n{color:var(--focus)}
main{padding:24px 28px 60px;max-width:1280px;margin:0 auto}
.grid{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:32px}
@media (max-width:900px){.grid{grid-template-columns:minmax(0,1fr)}header{padding:12px 16px}main{padding:16px}}
h2{font-size:15px;font-weight:600;margin:0 0 12px;color:var(--muted)}
.alerts{list-style:none;margin:0;padding:0}
.alert{padding:16px 0;border-bottom:1px solid var(--line)}
.alert.new{animation:flash 2.4s ease-out}
@keyframes flash{from{background:var(--flash)}to{background:transparent}}
.alert p{margin:0;font-size:21px;line-height:1.35;font-weight:500;letter-spacing:-.01em}
.alert .meta{margin-top:6px;color:var(--muted);font-size:13.5px}
.LONG{color:var(--long);font-weight:700}.SHORT{color:var(--short);font-weight:700}
.pos-group{margin-bottom:22px}
.pos-group h3{font-size:14px;font-weight:600;margin:0 0 6px}
table{width:100%;border-collapse:collapse}
th{text-align:left;font-weight:500;color:var(--muted);font-size:13px;padding:6px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:9px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
td.num,th.num{text-align:right}
@media (max-width:600px){td:not(.num),th:not(.num){white-space:normal;overflow-wrap:anywhere}}   /* phones: long labels wrap instead of pushing numbers off screen */
.scroll{overflow-x:auto}
tbody tr.row{cursor:pointer}
tbody tr.row:hover{background:var(--raise)}
.up{color:var(--long)}.down{color:var(--short)}.muted{color:var(--muted)}
.btn{background:var(--raise);border:1px solid var(--line);border-radius:8px;padding:7px 14px;cursor:pointer;font-weight:500;min-height:32px;
     transition:background-color .15s ease,border-color .15s ease,color .15s ease}
.btn:hover{border-color:var(--focus)}.btn.primary:hover{filter:brightness(1.08)}.btn.take:hover{filter:brightness(1.08)}
nav button{transition:background-color .15s ease,color .15s ease}nav button:hover{color:var(--text)}
a.btn{text-decoration:none;color:var(--text);display:inline-flex;align-items:center}
.btn.primary{background:var(--focus);border-color:var(--focus);color:#10192A}
.btn.small{padding:4px 10px;font-size:13px}
.controls{display:flex;gap:22px;align-items:end;flex-wrap:wrap;margin-bottom:8px}
.controls label{display:flex;flex-direction:column;gap:4px;font-size:13px;color:var(--muted)}
.controls input[type=range]{width:160px;accent-color:var(--focus)}
.controls select,.controls input[type=text],.follow-form input{background:var(--raise);border:1px solid var(--line);border-radius:8px;padding:7px 10px}
.hint{color:var(--muted);font-size:13.5px;margin:6px 0 18px;max-width:78ch}
.follow-form{display:flex;gap:8px;margin:18px 0 6px;flex-wrap:wrap}
.follow-form input{flex:1;min-width:220px}
.empty{color:var(--muted);padding:28px 0;max-width:60ch}
.tag{font-size:12.5px;padding:2px 8px;border-radius:99px;border:1px solid var(--line);color:var(--muted)}
.tag.verified{border-color:var(--long);color:var(--long)}
.lede{font-size:17px;max-width:70ch;margin:0 0 6px}
.opp{display:grid;grid-template-columns:auto minmax(0,1fr);gap:4px 18px;padding:18px 0;border-bottom:1px solid var(--line)}
.opp > *:not(.score){grid-column:2;min-width:0;overflow-wrap:anywhere}
.opp .score{grid-column:1;grid-row:1 / span 3;font-size:30px;font-weight:700;line-height:1;min-width:2.2ch;text-align:right;padding-top:2px}
.opp .score small{display:block;font-size:11.5px;font-weight:500;color:var(--muted);margin-top:4px}
.opp h3{margin:0;font-size:21px;font-weight:600;letter-spacing:-.01em}
.opp ul{margin:2px 0 0;padding-left:18px;color:var(--text);font-size:14.5px}
.opp .meta{color:var(--muted);font-size:13.5px}
.opp.dim{opacity:.62}
/* Binance-style position cards */
.pos{border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:0 0 12px;background:var(--raise);list-style:none}
.pos.dim{opacity:.6}
.pos .head{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px;margin-bottom:10px}
.pos .sym{font-size:18px;font-weight:700;letter-spacing:-.01em}
.pos .pill{font-size:12px;font-weight:700;padding:3px 8px;border-radius:6px;color:var(--ink)}
.pos .pill.LONG{background:var(--long)}.pos .pill.SHORT{background:var(--short)}
.pos .who{color:var(--muted);font-size:13px;margin-left:auto}
.pos .fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:10px 14px}
.pos .fields span{display:block;color:var(--muted);font-size:12px}
.pos .fields b{font-size:16px;font-weight:600;font-variant-numeric:tabular-nums}
.pos .pnl b{font-size:20px}
.pos .check{margin:12px 0 0;padding:9px 12px;border-radius:8px;font-size:13.5px;background:var(--ink);border-left:3px solid var(--line)}
.pos .check.yes{border-left-color:var(--long)}.pos .check.no{border-left-color:var(--muted)}
.pos details{margin-top:8px}.pos summary{cursor:pointer;color:var(--muted);font-size:13px}
.pos .plan,.pos .risks,.pos .claude{margin-top:8px}
.bands{font-size:13.5px;color:var(--muted);margin:4px 0 14px}
.plan{margin:8px 0 2px;font-size:14.5px}
.plan small{display:block;color:var(--muted);font-size:12.5px}
.risks{margin:4px 0 0;padding-left:18px;color:var(--warn);font-size:14px}
.claude{margin:10px 0 2px;padding:10px 12px;border-left:3px solid var(--focus);background:var(--raise);white-space:pre-wrap;font-size:14.5px;border-radius:0 8px 8px 0}
.claude b{display:block;margin-bottom:2px}
.heat{position:relative;height:clamp(320px,52vh,560px);border-radius:10px;overflow:hidden;background:var(--raise)}
.tile{position:absolute;box-sizing:border-box;border:1px solid var(--ink);padding:6px 8px;overflow:hidden;cursor:pointer;
      display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;line-height:1.15}
.tile b{font-weight:700}.tile span{font-size:12.5px;opacity:.9}
.tile:hover{outline:2px solid var(--focus);outline-offset:-2px;z-index:2}
th[data-k]{cursor:pointer;user-select:none}th[data-k].sorted{color:var(--text)}
.drawer{position:fixed;inset:0 0 0 auto;width:min(860px,100%);background:var(--ink);border-left:1px solid var(--line);
        overflow-y:auto;padding:24px 28px;transform:translateX(100%);transition:transform .22s ease;z-index:5}
.drawer.open{transform:none}
.drawer:not(.open){visibility:hidden}
html,body{overflow-x:clip}
.drawer h1{font-size:22px;margin:0 0 4px;letter-spacing:-.01em;word-break:break-all}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:14px 18px;margin:18px 0}
.stats div span{display:block;color:var(--muted);font-size:12.5px}
.stats div b{font-size:18px;font-weight:600}
.show{border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin:0 0 18px;background:var(--raise)}
.show h3{margin:0 0 2px;font-size:17px;font-weight:600}
.show .stats{grid-template-columns:repeat(auto-fit,minmax(130px,1fr));margin:12px 0 6px}
.show .stats div b{font-size:22px}
.panes{display:grid;grid-template-columns:2fr 1fr;gap:18px}
@media (max-width:720px){.panes{grid-template-columns:1fr}}
.panes h4{margin:10px 0 2px;font-size:12.5px;color:var(--muted);font-weight:500;text-transform:uppercase;letter-spacing:.04em}
svg.lattice,svg.bars,svg.hist{width:100%;height:150px;display:block}
.reasons{margin:8px 0 0;padding-left:18px;color:var(--warn);font-size:14px}
svg.curve{width:100%;height:120px;display:block;margin:6px 0 18px}
.toast{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:var(--raise);border:1px solid var(--line);
       padding:10px 16px;border-radius:10px;display:none;z-index:9}
@media (prefers-reduced-motion: reduce){.alert.new{animation:none;background:var(--flash)}.drawer{transition:none}.dot.busy{animation:none}.btn,nav button{transition:none}}
.drawer{padding-top:calc(24px + env(safe-area-inset-top));padding-bottom:calc(24px + env(safe-area-inset-bottom))}
main{padding-bottom:calc(60px + env(safe-area-inset-bottom))}
.tvdot{position:absolute;width:10px;height:10px;margin:-5px 0 0 -5px;border-radius:50%;background:var(--long);color:var(--long);pointer-events:none;z-index:2;animation:tvpulse 1.6s ease-out infinite}
.tvdot.down{background:var(--short);color:var(--short)}
@keyframes tvpulse{0%{box-shadow:0 0 0 0 currentColor;opacity:1}100%{box-shadow:0 0 0 14px transparent;opacity:.85}}
@media (prefers-reduced-motion:reduce){.tvdot{animation:none}}
.show .how{font-size:14px;line-height:1.6;margin:12px 0 4px;max-width:96ch}
.show .read{margin:12px 0;padding:10px 14px;border-left:3px solid var(--warn);background:var(--ink);border-radius:0 8px 8px 0;font-size:14px;max-width:96ch}
.exitbar{display:flex;gap:2px;margin:10px 0 4px;border-radius:8px;overflow:hidden;font-size:12.5px;font-weight:600}
.exitbar i{font-style:normal;padding:6px 8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:max-content;color:var(--ink)}
.exitbar .target{background:var(--long)}.exitbar .stop{background:var(--short)}.exitbar .time{background:var(--muted)}
svg.sc{width:100%;height:auto;display:block}svg.sc .ax{font-size:11px;fill:var(--muted)}
table.mini td,table.mini th{padding:5px 8px;font-size:13.5px}
tr.pick{cursor:pointer}tr.pick:hover td{background:var(--ink)}tr.pick.sel td{background:var(--ink)}tr.pick.sel td:first-child{box-shadow:inset 3px 0 0 var(--focus)}
.tradebox{margin:14px 0;padding:12px 14px;border:1px solid var(--line);border-radius:10px;background:var(--ink)}
:root{--gu:var(--long);--gd:var(--short);--gp:var(--raise);--gl:var(--line);--gm:var(--muted);--ga:var(--focus);--gi:var(--ink);--gw:var(--warn)}
__GRAPH_CSS__
</style>
</head>
<body>
<header>
  <div class="brand">EdgeLab <span class="muted" id="ver" style="font-size:12px;font-weight:500"></span>
    <span class="status" role="status"><span class="dot" id="dot"></span><span id="statusText">Connecting…</span><span class="ping" id="ping">… ms</span></span></div>
  <a class="btn small" href="/deck" id="toDeck" title="The alternative layout: live tape, Now / Focus / Evidence columns">Switch to EdgeLab Deck</a>
  <nav aria-label="Views">
    <button data-view="signals" data-kind="setup" aria-current="page">EL Signals</button>
    <button data-view="signals" data-kind="copy">Trader Signals</button>
    <button data-view="markets">Markets</button>
    <button data-view="graph">Graph</button>
    <button data-view="following">Following</button>
    <button data-view="traders">Traders</button>
    <button data-view="lab">Lab</button>
    <button data-view="activity">Activity</button>
    <button data-view="changelog">Changelog</button>
  </nav>
</header>

<main>
  <section id="view-signals">
    <p class="bands" id="dataLine" style="margin:0 0 8px"></p>
    <p class="bands" id="sigRegime" style="margin:0 0 8px"></p>
    <p class="lede" id="sigLede"></p>
    <p class="bands" id="oppLede"></p>
    <ul class="alerts" id="sigTopList"></ul>
    <div id="sigBasket"></div>
    <h2 style="margin-top:22px">My paper trades</h2>
    <div id="paper"></div>
    <details id="sigMoreBox"><summary id="sigMoreSum">Research (below 80)</summary><ul class="alerts" id="sigMore" style="margin-top:10px"></ul></details>
    <h2 style="margin-top:22px">Closed recently (top signals)</h2>
    <div id="record"></div>
    <ul class="alerts" id="opps"></ul>
    <div id="liveMarket"></div>
    <h2 style="margin-top:22px">Does the evidence help?</h2>
    <p class="bands">Every closed signal, split by what each live sign said when it fired. If agreeing signs don't beat
      disagreeing ones over time, that sign is noise.</p>
    <div id="sigGrades"></div>
    <h2 style="margin-top:22px">Sources</h2>
    <p class="bands">Volume setups switch themselves off when their last 30 live signals lose money, and stay quiet in a
      market regime where they lost in the backtest. Copy alerts pause for a side whose recent copies lost.</p>
    <div id="sigSources"></div>
  </section>

  <section id="view-markets" hidden>
    <div class="controls">
      <label>Color by
        <select id="mColor">
          <option value="ch24h">Change, 24 hours</option><option value="ch1h">Change, 1 hour</option>
          <option value="ch5m">Change, 5 minutes</option><option value="buy">Buy pressure, 5 minutes</option>
          <option value="smart">Watched traders' net position</option><option value="funding">Funding rate (yearly)</option>
        </select></label>
      <label>Size by
        <select id="mSize"><option value="vol24">24h volume</option><option value="oi">Open interest</option></select></label>
      <label>Find <input type="text" id="mSearch" placeholder="Coin"></label>
    </div>
    <p class="hint" id="mHint"></p>
    <div id="heat" class="heat" role="img" aria-label="Market heatmap"></div>
    <div class="scroll" style="margin-top:22px"><table id="mTable">
      <thead><tr>
        <th data-k="coin">Coin</th><th class="num" data-k="px">Price</th><th class="num" data-k="ch5m">5 min</th>
        <th class="num" data-k="ch1h">1 hour</th><th class="num" data-k="ch24h">24 hours</th><th class="num" data-k="vol24">Volume 24h</th>
        <th class="num" data-k="oi">Open interest</th><th class="num" data-k="oi_ch1h">OI 1h</th><th class="num" data-k="funding_apr">Funding/yr</th>
        <th class="num" data-k="buy_share_5m">Buyers 5m</th><th class="num" data-k="smart_net">Watched traders</th><th class="num" data-k="smart_trades">Known trades 1h</th>
      </tr></thead><tbody id="mRows"></tbody></table></div>
  </section>

  <section id="view-graph" hidden>
__GRAPH_HTML__
  </section>

  <section id="view-following" hidden>
    <div class="grid">
      <div>
        <h2>Trade alerts</h2>
        <ul class="alerts" id="alerts"></ul>
      </div>
      <div>
        <h2>Open positions</h2>
        <div id="positions"></div>
        <form class="follow-form" id="followForm">
          <input id="followAddr" type="text" placeholder="Follow a wallet: 0x…" aria-label="Wallet address to follow">
          <button class="btn primary" type="submit">Follow</button>
        </form>
        <p class="hint" id="liveNote"></p>
        <button class="btn small" id="notifyBtn" type="button">Notify me of new trades</button>
      </div>
    </div>
  </section>

  <section id="view-traders" hidden>
    <div class="controls">
      <label>Show
        <select id="tier"><option value="verified">Verified traders</option><option value="all">Everyone scored</option></select>
      </label>
      <label>Minimum win rate: <span id="wrOut">0%</span>
        <input type="range" id="minWr" min="0" max="80" step="5" value="0">
      </label>
      <label>Maximum drawdown: <span id="ddOut">any</span>
        <input type="range" id="maxDd" min="5" max="100" step="5" value="100">
      </label>
      <label>Find
        <input type="text" id="search" placeholder="Address or name">
      </label>
    </div>
    <p class="hint">Ranked by an even blend of 30-day ROI, win rate and low drawdown. Verified traders passed every
      statistical and risk check: enough history, real significance, profitable in dollars, and no averaging down or
      oversized losses. Win rate is shown next to the breakeven rate their win/loss ratio needs.</p>
    <div class="scroll"><table>
      <thead><tr><th>Trader</th><th class="num">Score</th><th class="num" title="Hyperliquid's own 30-day account ROI: profit divided by the account's starting value, deposits and open positions included. On small or emptied accounts it explodes, so it only counts toward the score from $1,000 of account value.">ROI 30d (account)</th><th class="num">Win rate</th>
        <th class="num">Win/loss</th><th class="num">Max drawdown</th><th class="num">Trades</th><th></th></tr></thead>
      <tbody id="traderRows"></tbody>
    </table></div>
    <p class="empty" id="tradersEmpty" hidden></p>
  </section>

  <section id="view-lab" hidden>
    <p class="lede">Volume-spike setups: backtested on every 15m candle EdgeLab holds, forward-tested live around the clock, re-tuned daily.</p>
    <p class="hint">Each setup is traded as you would: in at the next candle's open, out at the hold or the stop, one trade per coin at a time, fees included.
      Status comes from history until a setup has enough live signals; after that the live record decides. Rejected setups stay listed so nobody re-discovers them.</p>
    <div id="showcase"></div>
    <div id="goal"></div>
    <div id="labTable"></div>
    <h2 style="margin-top:26px">Backtest</h2>
    <form class="controls" id="btForm" onsubmit="return false">
      <label>Setup <select id="btPattern"></select></label>
      <label>Volume ratio <input type="text" id="btRatio" size="4" placeholder="3"></label>
      <label>Sigma (z) <input type="text" id="btZ" size="4" placeholder="auto"></label>
      <label>Hold <select id="btHold"><option value="">chosen</option><option value="4">1h</option><option value="8">2h</option><option value="16">4h</option><option value="32">8h</option></select></label>
      <label>Stop % <input type="text" id="btStop" size="4" placeholder="5"></label>
      <label>Target % <input type="text" id="btTarget" size="4" placeholder="none"></label>
      <label>Last days <input type="text" id="btDays" size="4" placeholder="all"></label>
      <label>&nbsp;<button id="btRun">Run</button></label>
      <label>Margin % per trade <input type="text" id="cpRisk" size="4" placeholder="10"></label>
      <label>Leverage <input type="text" id="cpLev" size="4" placeholder="5"></label>
      <label>Start $ <input type="text" id="cpStart" size="4" placeholder="10"></label>
      <label>&nbsp;<button id="cpRun">What does $ become in a week?</button></label>
    </form>
    <div id="btOut"></div>
    <h2 style="margin-top:26px">Screener</h2>
    <p class="hint">Ask for any condition on the last closed 15m candle, e.g. <code>rsi &lt; 30, ratio &gt;= 3</code>. Features: ratio (volume vs the prior day), bar_z, z4h (moves in sigmas),
      brk (up/down/none), quiet, wick_low, wick_up, prev_spike, funding, rsi. You get the coins matching right now and how that exact rule traded in history.
      One ad-hoc test has no multiple-testing correction, so its p-value flatters it; every condition you try is another test.</p>
    <form class="controls" id="scForm">
      <label>Conditions <input type="text" id="scCond" size="28" placeholder="rsi < 30, ratio >= 3"></label>
      <label>Side <select id="scSide"><option>LONG</option><option>SHORT</option></select></label>
      <label>Hold <select id="scHold"><option value="4">1h</option><option value="8">2h</option><option value="16" selected>4h</option><option value="32">8h</option></select></label>
      <label>Stop % <input type="text" id="scStop" size="4" placeholder="5"></label>
      <label>Target % <input type="text" id="scTarget" size="4" placeholder="none"></label>
      <label>Last days <input type="text" id="scDays" size="4" placeholder="all"></label>
      <label>&nbsp;<button id="scRun">Screen</button></label>
    </form>
    <div id="scOut"></div>
    <h2 style="margin-top:26px">Live signals</h2>
    <form class="controls" onsubmit="return false">
      <label>Chart <select id="chCoin"><option value="">pick a coin</option></select></label>
      <label>Last <select id="chDays"><option value="1">1 day</option><option value="2" selected>2 days</option><option value="4">4 days</option><option value="7">7 days</option></select></label>
    </form>
    <div id="labChart"></div>
    <div id="labSignals"></div>
  </section>
  <section id="view-changelog" hidden><div class="clog" id="clog"><p class="muted">Loading…</p></div></section>
  <section id="view-activity" hidden>
    <h2>How EdgeLab is doing</h2>
    <div id="health"><p class="muted">Checking…</p></div>
    <h2 style="margin-top:26px">Live log</h2>
    <p class="hint" style="margin-bottom:8px">Exactly what EdgeLab is doing, as it happens. Repeated lines are folded into one with a count.</p>
    <div class="console" id="console" aria-live="polite">Waiting for the log…</div>
    <h2 style="margin-top:26px">Summaries</h2>
    <ul class="alerts" id="activity"></ul>
  </section>
</main>

<aside class="drawer" id="drawer" aria-label="Trader details"></aside>
<div class="toast" id="toast" role="alert"></div>

<script>
const TOKEN = "__TOKEN__";
const BASE = location.pathname.replace(/\/deck\/?$/, "").replace(/\/$/, "");   // "" at the root, "/edgelab" behind a reverse proxy
try { if (localStorage.getItem("edgelab-ui") === "deck" && !location.hash.includes("classic")) location.replace(BASE + "/deck"); } catch (e) {}
document.getElementById("toDeck").href = BASE + "/deck";
document.getElementById("toDeck").onclick = () => { try { localStorage.setItem("edgelab-ui", "deck"); } catch (e) {} };
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const short = a => a ? a.slice(0,6) + "…" + a.slice(-4) : "";
let NICK = {};
const nm = (a, fallback) => NICK[a] || fallback || short(a);
let nickAt = 0;
async function loadNicknames(force){ if (!force && Date.now() - nickAt < 60000) return; try { NICK = await api("/api/nicknames"); nickAt = Date.now(); } catch(e) {} }
const volTxt = v => !v ? "–" : `${v.usd >= 1e9 ? "$" + (v.usd / 1e9).toFixed(2) + "B" : v.usd >= 1e6 ? "$" + (v.usd / 1e6).toFixed(1) + "M" : "$" + (v.usd / 1e3).toFixed(0) + "K"}${v.vs_avg_pct == null ? "" : ` <span class="${v.vs_avg_pct >= 100 ? "up" : v.vs_avg_pct <= -50 ? "down" : "muted"}" style="font-size:12.5px;font-weight:600">${v.vs_avg_pct >= 0 ? "+" : ""}${v.vs_avg_pct}% vs 7d avg</span>`}`;
const money = v => v == null ? "–" : (v < 0 ? "−$" : "$") + Math.abs(v).toLocaleString(undefined,{maximumFractionDigits:0});
const pct = (v, d=1) => v == null ? "–" : v.toFixed(d) + "%";
const signPct = v => v == null ? "–" : `<span class="${v>=0?"up":"down"}">${v>=0?"+":""}${v.toFixed(2)}%</span>`;
const px = p => p == null ? "–" : p >= 100 ? p.toLocaleString("en-US",{maximumFractionDigits:2}) : p >= 1 ? p.toFixed(4) : p.toPrecision(5);
function ago(ts){const s=(Date.now()-ts)/1000;if(s<60)return"just now";if(s<3600)return Math.floor(s/60)+" min ago";
  if(s<86400)return Math.floor(s/3600)+" h ago";return new Date(ts).toLocaleDateString()}
const sideWords = t => esc(t).replace(/\b(LONG|SHORT)\b/g, '<span class="$1">$1</span>');
async function api(path){const r=await fetch(BASE + path);if(!r.ok)throw new Error((await r.json()).error||r.status);return r.json()}
async function post(path, body){const r=await fetch(BASE + path,{method:"POST",headers:{"Content-Type":"application/json","X-Token":TOKEN},body:JSON.stringify(body)});
  const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);return j}
function toast(msg){const t=$("#toast");t.textContent=msg;t.style.display="block";clearTimeout(t._h);t._h=setTimeout(()=>t.style.display="none",3500)}
__GRAPH_JS__

/* ---------- navigation ---------- */
let view = "signals";
let SIGKIND = "setup";   // EL Signals = EdgeLab's own setups; Trader Signals = copies of top traders
document.querySelectorAll("nav button").forEach(b => b.onclick = () => {
  view = b.dataset.view; if (b.dataset.kind) { SIGKIND = b.dataset.kind; lastOppKey = ""; }
  document.querySelectorAll("nav button").forEach(x => x === b ? x.setAttribute("aria-current", "page") : x.removeAttribute("aria-current"));
  document.querySelectorAll("main section").forEach(s => s.hidden = s.id !== "view-" + view);
  refresh(true);
});

/* ---------- status line ---------- */
let lastOverview = null;
async function loadOverview(){
  try{
    const o = await api("/api/overview");
    lastOverview = o;
    if (o.version) $("#ver").innerHTML = `<a href="#" title="What changed in each version" style="color:inherit" onclick="document.querySelector('nav button[data-view=changelog]').click();return false">v${o.version}</a>`;
    const dot = $("#dot");
    dot.className = "dot" + (o.running ? (o.now ? " busy" : " on") : "");
    $("#statusText").innerHTML = !o.running ? "Offline" : '<span class="up" style="font-weight:600">Online</span>';
    const detail = !o.running ? "EdgeLab is offline: start it to resume" : (o.now ? o.now + (o.progress ? ` (${o.progress})` : "")
      : o.live && o.live.coins
        ? `scanning ${o.live.coins} coins, ${o.live.trades_per_min.toLocaleString()} trades/min`
          + (o.history && o.history.done < o.history.total ? ` · history ${o.history.done}/${o.history.total} traders` : "")
          + ` · ${o.verified} verified of ${o.scored}`
        : `watching the market · ${o.verified} verified of ${o.scored} scored`);
    $("#statusText").title = detail;
    $("#dataLine").textContent = [dataLine(o), "Now: " + detail].filter(Boolean).join(" · ");
    $("#liveNote").textContent = o.following > 10
      ? "The first 10 followed traders alert within seconds. Others are checked every 30 seconds."
      : "Followed traders alert within seconds of each trade.";
  }catch(e){ $("#dot").className="dot"; $("#statusText").textContent="Offline"; $("#statusText").title = "Can't reach EdgeLab"; }
}

/* ---------- opportunities ---------- */
function planLine(p){
  if (!p || !p.stop_px) return "";
  const stopFrac = p.stop_pct_from_now ? p.stop_pct_from_now / 100 : null;
  const lev = stopFrac ? Math.max(2, Math.min(20, Math.round(0.5 / stopFrac))) : null;   // stop = half the margin
  const sep = '<span class="sep">·</span>';
  return `<p class="planline">${lev ? lev + "x" + sep : ""}SL ${px(p.stop_px)}${sep}TP ${p.target_px ? px(p.target_px) : "—"}${p.rr_now ? sep + p.rr_now.toFixed(1) + ":1" : ""}${lev ? sep + "2–5% margin" : ""}${p.hold_h ? sep + "≤" + Math.round(p.hold_h) + "h" : ""}</p>`;
}
function planHtml(p, side){
  if (!p) return "";
  const stop = p.stop_pct_from_now == null ? `stop ${px(p.stop_px)} (price is already past it)` : `stop ${px(p.stop_px)} (−${p.stop_pct_from_now.toFixed(2)}%)`;
  const size = p.size_for_1pct_risk ? ` Risking 1% of your account means a position of about ${p.size_for_1pct_risk.toFixed(2)}× your account.` : "";
  const target = p.target_px == null || p.target_pct_from_now == null ? (p.target_px == null ? "no target" : `target ${px(p.target_px)}`) : `target ${px(p.target_px)} (${p.target_pct_from_now >= 0 ? "+" : ""}${p.target_pct_from_now.toFixed(2)}%)`;
  const body = !p.stop_basis
    ? `From ${px(p.entry_now)}: ${stop}, ${target}${p.rr_now ? `, ${p.rr_now.toFixed(2)} : 1 reward to risk` : ""}. Exit after ${p.hold_h}h at the latest, whatever the price.${size}`
    : `From today's price ${px(p.entry_now)}: ${stop}, ${target}${p.rr_now ? `, ${p.rr_now.toFixed(2)} : 1 reward to risk` : ""}.${p.hold_h ? ` They usually hold about ${p.hold_h.toFixed(0)}h.` : ""}${size}
      <br><small>Stop: ${esc(p.stop_basis)}. Target: ${esc(p.target_basis)}. Based on ${p.sample} of their past trades (${Math.round(p.win_rate * 100)}% won). Leverage shown puts the stop at half the margin; 2–5% margin risks 1–2.5% of the account.</small>`;
  return `${planLine(p)}<details><summary>Plan details</summary><p class="plan">${body}</p></details>`;
}
let lastOppTop = 0, lastOppKey = "";
/* ROI with leverage: the big number is the move times the leverage (the trader's own when known, else the plan's);
   the raw price move is shown underneath, so both are always visible. */
const levOf = x => x && x.lev ? x.lev : 1;
const levNote = (x, move) => move == null ? "" : `move ${move >= 0 ? "+" : ""}${move.toFixed(2)}%${x && x.lev ? ` × ${x.lev}x${x.lev_src === "trader" ? " (their leverage)" : ""}` : ""}`;
function oppKey(d){ return JSON.stringify([d.items.map(x => [x.id, x.status, x.taken, x.score, !!(x.details || {}).claude, !!x.setup && x.setup.t]), (d.paper || {}).items && d.paper.items.map(t => [t.id, t.status]), d.record && d.record.paused]); }
function patchOpps(d){
  for (const x of d.items){ const open = x.status === "open", mv = open ? x.now_pct : x.result_pct, v = mv == null ? null : mv * levOf(x);
    const r = document.querySelector(`[data-roi="${x.id}"]`); if (r) r.innerHTML = v == null ? "–" : `<span class="chip ${v >= 0 ? "up" : "down"}">${v >= 0 ? "▲ +" : "▼ "}${v.toFixed(2)}%</span><span class="levnote">${levNote(x, mv)}</span>`;
    const m = document.querySelector(`[data-mark="${x.id}"]`); if (m && open && x.mark) m.textContent = px(x.mark); }
  PAPER = (d.paper && d.paper.items) || [];
  document.querySelectorAll("#paper [data-pnl]").forEach(el => { const t = PAPER.find(p => p.id === +el.dataset.pnl); if (!t) return; const mv = t.status === "open" ? t.now_pct : t.result_pct, v = mv == null ? null : mv * levOf(t); el.innerHTML = v == null ? "–" : `<span class="${v >= 0 ? "up" : "down"}">${v >= 0 ? "+" : ""}${v.toFixed(2)}%</span>`; });
}
const scoreColor = s => `hsl(${Math.round(Math.max(0, Math.min(100, s)) * 1.2)} 65% 58%)`;   // 0 = red, 50 = amber, 100 = green
function checksHtml(x){
  const c = (x.details || {}).checks;
  if (!c || !c.length) return `<details class="checks"><summary>${x.reasons.length} reasonings behind score ${x.score}</summary><ul>${x.reasons.map(t => "<li>✔ " + esc(t) + "</li>").join("")}</ul></details>`;
  const ok = c.filter(k => k.ok).length;
  return `<details class="checks"><summary><b>${ok} out of ${c.length}</b> reasonings behind score ${x.score}</summary><ul>${c.map(k =>
    `<li><span class="${k.ok ? "up" : k.pts < 0 ? "down" : "muted"}">${k.ok ? "✔" : "✖"}</span> <b>${esc(k.name)}</b>: ${esc(k.text)}<span class="pts">${k.pts ? (k.pts > 0 ? "+" : "") + k.pts : ""}</span></li>`).join("")}</ul></details>`;
}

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
function paperHtml(p){
  if (!p || (!p.items.length)) return '<p class="bands">Nothing taken yet. "Take on paper" on any signal opens a paper copy at the price right then; it closes with the trader or the setup, and everything about it is saved so you can see later what your winners had in common.</p>';
  const rec = p.closed ? `${p.closed} closed, ${Math.round(p.profitable * 100)}% profitable, ${p.avg_pct >= 0 ? "+" : ""}${p.avg_pct.toFixed(2)}% average, ${p.sum_pct >= 0 ? "+" : ""}${p.sum_pct.toFixed(2)}% total after fees` : "none closed yet";
  const rows = p.items.slice(0, 12).map(t => { const mv = t.status === "open" ? t.now_pct : t.result_pct, v = mv == null ? null : mv * levOf(t), c = t.context || {}, ok = (c.checks || []).filter(k => k.ok).length;
    return `<tr data-paper="${t.id}" style="cursor:pointer" title="Open this trade"><td data-ts="${t.ts}">${ago(t.ts)}</td><td><span class="${t.side}">${t.side}</span> ${esc(t.coin)}</td><td class="num">${px(t.entry_px)}</td>
      <td class="num" data-pnl="${t.id}">${v == null ? "–" : `<span class="${v >= 0 ? "up" : "down"}">${v >= 0 ? "+" : ""}${v.toFixed(2)}%</span>`}</td><td>${t.status}</td>
      <td class="muted" style="font-size:12.5px">score ${c.score ?? "–"}${c.checks ? `, ${ok}/${c.checks.length} checks` : ""}${c.setup && c.setup.fires && c.setup.fires.length ? ", setup fired" : ""}</td>
      <td><button class="btn small" type="button">View</button></td></tr>`; }).join("");
  return `<div class="paper"><span class="muted">${p.open} open · ${rec}</span>
    <div class="scroll"><table><thead><tr><th>When</th><th>Position</th><th class="num">My entry</th><th class="num">ROI</th><th>Status</th><th>Looked like</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>${insightsHtml(p.insights)}</div>`;
}
let PAPER = [];
function setupCheckHtml(x){
  const s = x.setup;
  if (!s || x.tier === "pattern") return "";   // a setup card is the setup; re-checking a later candle only confuses
  const cand = s.ratio == null ? "" : `This candle: volume ${s.ratio}× its usual, 4h move ${s.z4h == null ? "–" : (s.z4h >= 0 ? "+" : "") + s.z4h + "σ"}${s.rsi == null ? "" : ", RSI " + Math.round(s.rsi)}.`;
  const same = s.fires.filter(f => f.side === x.side), other = s.fires.filter(f => f.side !== x.side);
  if (same.length) return `<div class="check yes"><b>✔ Fits the backtest:</b> ${same.map(f => `${f.side} ${esc(f.name.replace(/_/g, " "))} (${f.status})`).join(", ")} would fire on this candle. ${cand}</div>`;
  if (other.length) return `<div class="check no"><b>✖ Opposite setup:</b> ${other.map(f => `${f.side} ${esc(f.name.replace(/_/g, " "))}`).join(", ")} fires here, against this ${x.side.toLowerCase()}. ${cand}</div>`;
  const need = s.needs.filter(n => n.side === x.side).sort((a, b) => (a.status === "active" ? 0 : 1) - (b.status === "active" ? 0 : 1))[0];
  const req = need ? ` ${esc(need.name.replace(/_/g, " "))} needs volume ≥${need.ratio}×${need.z != null ? ` and a 4h move of ${need.side === "LONG" ? "−" : "+"}${need.z}σ or more` : ""}.` : "";
  return `<div class="check no"><b>✖ No volume setup fires</b> on this candle, so the backtest says nothing about this entry.${req} ${cand}</div>`;
}
const dataLine = o => !o.since ? "" : `Collecting data since ${new Date(o.since).toLocaleDateString(undefined, {day: "numeric", month: "short", year: "numeric"})} · studying ${o.data_bytes >= 1e9 ? (o.data_bytes / 1e9).toFixed(1) + " GB" : Math.round(o.data_bytes / 1e6) + " MB"} of market history · scanned every 15 min, re-tested daily`;
let OPPS = new Map();
async function loadOpportunities(o){
  const [d] = await Promise.all([api("/api/opportunities"), OVP]); o = o || lastOverview;
  OPPS = new Map(d.items.map(x => [x.id, x]));   // the open signals' full detail (checks, plan, risks, Claude)
  d.items = d.items.filter(x => x.status !== "open" && x.score >= 80 && (x.address.startsWith("pattern:") === (SIGKIND === "setup"))).slice(0, 20);   // closed top signals only
  const ov = o || {};
  $("#oppLede").textContent = ov.autowatch
    ? `Watching ${ov.autowatch} top traders on its own (${ov.autowatch_verified} verified). When one opens a position on a Binance coin, it's scored and listed above; top signals alert you on this PC${ov.telegram ? " and on Telegram" : ""}.`
    : "EdgeLab picks traders to watch after it has scored some. That happens after the first download and scoring cycle, usually within the first hour.";
  const hi = ov.history;
  if (hi && hi.total && hi.done < hi.total)
    $("#oppLede").textContent += ` Still downloading trader histories: ${hi.done} of ${hi.total} done, about ${Math.max(1, Math.round((hi.total - hi.done) / 3.5 / 60 * 10) / 10)} h to go. Verified traders and alerts arrive as this fills in.`;
  const lv = ov.live;
  $("#liveMarket").innerHTML = !lv || !lv.coins ? "" : `<h2 style="margin-top:18px">Live market</h2>
    <p class="bands">Every trade on ${lv.coins} coins is checked against ${lv.known_traders} known traders.
      ${lv.active_known_10m ? `${lv.active_known_10m} of them traded in the last 10 minutes:` : "None of them have traded in the last 10 minutes."}</p>
    ${lv.recent.length ? `<div class="scroll"><table><tbody>${lv.recent.map(h => `<tr><td><span data-ts="${h.ts}">${ago(h.ts)}</span></td>
      <td><a href="#" data-addr="${esc(h.address)}">${esc(nm(h.address))}</a></td><td>${h.action} ${esc(h.coin)}</td>
      <td class="num">${money(h.notional)}</td></tr>`).join("")}</tbody></table></div>` : ""}`;
  $("#liveMarket").querySelectorAll("a[data-addr]").forEach(a => a.onclick = ev => {ev.preventDefault(); openTrader(a.dataset.addr)});
  const r = d.record, a = r.alerted;
  const bands = r.by_score.filter(b => b.closed).map(b => `score ${b.band}: ${b.closed} closed, ${Math.round(b.profitable*100)}% profitable, ${b.avg_pct>=0?"+":""}${b.avg_pct.toFixed(2)}% avg`).join("; ");
  $("#record").innerHTML = `<p class="bands">${a.closed
    ? `Alerts so far, copied at the alert price after fees: ${a.closed} closed, ${Math.round(a.profitable*100)}% profitable, ${a.avg_pct>=0?"+":""}${a.avg_pct.toFixed(2)}% average (the traders themselves averaged ${a.trader_avg_pct>=0?"+":""}${(a.trader_avg_pct||0).toFixed(2)}%).`
    : "No alerted trades have closed yet. Every alert is graded by how the trade ended, so this record builds up on its own."}
    ${r.paused.length ? `<br><b>Alerts paused for ${r.paused.map(s => s.toLowerCase() + "s").join(" and ")}:</b> recent copies on that side lost money after fees. They resume once copies turn profitable again.` : ""}
    ${bands ? "<br>By score: " + esc(bands) + "." : ""}</p>`;
  if (!d.items.length){ $("#opps").innerHTML = '<li class="empty">Nothing has closed yet.</li>'; PAPER = (d.paper && d.paper.items) || []; $("#paper").innerHTML = paperHtml(d.paper);
    $("#paper").querySelectorAll("[data-paper]").forEach(b => b.onclick = () => openPaper(+b.dataset.paper)); return; }
  const top = d.items[0].id, key = oppKey(d);
  if (key === lastOppKey) { patchOpps(d); return; }
  lastOppKey = key;
  const wasOpen = new Set([...document.querySelectorAll("#opps details[open][data-k]")].map(e => e.dataset.k));
  PAPER = (d.paper && d.paper.items) || [];
  $("#paper").innerHTML = paperHtml(d.paper);
  $("#paper").querySelectorAll("[data-paper]").forEach(b => b.onclick = () => openPaper(+b.dataset.paper));
  $("#opps").innerHTML = d.items.map(x => {
    const det = x.details || {}, isNew = lastOppTop && x.id > lastOppTop, plan = det.plan || {};
    const open = x.status === "open", move = open ? x.now_pct : x.result_pct, pnl = move == null ? null : move * levOf(x);
    const field = (k, v, cls) => `<div class="${cls || ""}"><span>${k}</span><b>${v}</b></div>`;
    return `<li class="pos ${!open || det.late ? "dim" : ""} ${isNew ? "alert new" : ""}">
      <div class="head"><span class="pill ${x.side}">${x.side}</span><span class="sym">${esc(det.binance_symbol || x.coin)}</span>
        <span class="scorebig" style="color:${scoreColor(x.score)}" title="Score ${x.score} of 100">${x.score}</span>
        <span class="muted" style="font-size:13px">Perp${det.median_hold_h ? ` · usually ~${det.median_hold_h.toFixed(0)}h` : plan.hold_h ? ` · max ${plan.hold_h}h` : ""}</span>
        ${x.pushed ? '<span class="tag">alerted</span>' : ""}
        <span class="who">by <a href="#" data-addr="${esc(x.address)}">${esc(nm(x.address))}</a> · ${x.tier === "verified" ? '<span class="tag verified">verified</span>' : x.tier === "pattern" ? '<span class="tag">volume setup</span>' : '<span class="tag unverified">not verified</span>'} · <span data-ts="${x.ts}">${ago(x.ts)}</span></span></div>
      <div class="fields">
        ${field("Entry price", px(x.entry))}${field("Mark price", `<span data-mark="${x.id}">${open ? px(x.mark) : px(x.exit)}</span>`)}
        ${field(open ? "ROI since entry" : "ROI", `<span data-roi="${x.id}">${pnl == null ? "–" : `<span class="chip ${pnl >= 0 ? "up" : "down"}">${pnl >= 0 ? "▲ +" : "▼ "}${pnl.toFixed(2)}%</span><span class="levnote">${levNote(x, move)}</span>`}</span>`, "pnl")}
        ${field("Stop", plan.stop_px ? px(plan.stop_px) : "–")}${field("Target", plan.target_px ? px(plan.target_px) : "–")}
        ${field("Size", x.notional ? money(x.notional) : "–")}${open ? field("24h volume", volTxt(x.vol24)) : ""}${field("Status", open ? "open" : "closed")}</div>
      ${setupCheckHtml(x)}
      ${checksHtml(x).replace("<details", `<details data-k="c${x.id}"`)}
      ${planHtml(det.plan, x.side).replace("<details", `<details data-k="p${x.id}"`)}
      ${open ? (x.taken ? '<span class="taken">✔ Taken on paper. It closes when they close.</span>'
                        : `<button class="btn take" data-take="${x.id}" style="margin-top:10px">Take this position</button>`) : ""}
      ${det.risks && det.risks.length ? `<ul class="risks">${det.risks.map(t => "<li>" + esc(t) + "</li>").join("")}</ul>` : ""}
      ${det.claude ? `<div class="claude"><b>Claude's take</b>${esc(det.claude)}</div>`
        : (ov.claude ? `<button class="btn small" data-ask="${x.id}" style="margin-top:8px">Ask Claude</button>${det.claude_error ? ` <span class="muted">${esc(det.claude_error)}</span>` : ""}` : "")}
      </li>`;
  }).join("");
  $("#opps").querySelectorAll("details[data-k]").forEach(e => { if (wasOpen.has(e.dataset.k)) e.open = true; });
  $("#opps").querySelectorAll("[data-take]").forEach(b => b.onclick = async () => {
    b.disabled = true; b.textContent = "Taking…";
    try { const r = await post("/api/take", {id: +b.dataset.take}); toast(`Taken at ${px(r.entry_px)}. It closes when they close.`); lastOppTop = 0; await loadOpportunities(lastOverview); }
    catch(e){ toast(e.message); b.disabled = false; b.textContent = "Take this position"; }
  });
  $("#opps").querySelectorAll("[data-ask]").forEach(b => b.onclick = async () => {
    b.disabled = true; b.textContent = "Claude is thinking…";
    try { await post("/api/ask_claude", {id: +b.dataset.ask}); lastOppTop = 0; await loadOpportunities(lastOverview); }
    catch(e){ toast(e.message); b.disabled = false; b.textContent = "Ask Claude"; }
  });
  $("#opps").querySelectorAll("a[data-addr]").forEach(a => a.onclick = ev => {ev.preventDefault(); openTrader(a.dataset.addr)});
  lastOppTop = top;
}

/* ---------- signals: every source, ranked, with the evidence ---------- */
const REGIME = {up: "BTC is trending up", down: "BTC is trending down", chop: "BTC is chopping sideways", unknown: "Market regime not known yet"};
function inTime(ts){ if (!ts) return "–"; const m = Math.round((ts - Date.now()) / 60000);
  return m <= 0 ? "due now" : m < 60 ? `in ${m} min` : `in ${Math.floor(m / 60)}h ${m % 60}m`; }
const sgn = v => v == null ? "–" : (v >= 0 ? "+" : "") + v.toFixed(2) + "%";
function sigCard(x){
  const f = x.factors && x.factors.factors || [], rec = x.record || {};
  const field = (k, v) => `<div><span>${k}</span><b>${v}</b></div>`;
  const roi = x.now_pct == null ? null : x.now_pct * (x.lev || 1);
  return `<li class="pos sig ${x.late ? "dim" : ""}">
    <div class="head"><span class="pill ${x.side}">${x.side}</span><span class="sym">${esc(x.binance || x.coin)}</span>
      <span class="scorebig" style="color:${scoreColor(x.score)}" title="Score ${x.score} of 100">${x.score}</span>
      ${x.top ? '<span class="tag verified">top</span>' : ""}${x.pushed ? '<span class="tag">alerted</span>' : ""}
      <span class="who">${x.kind === "setup" ? "volume setup" : "trader copy"}: ${esc(x.name)} · <span data-ts="${x.ts}">${ago(x.ts)}</span></span></div>
    <div class="fields">
      ${field("Entry", px(x.entry))}
      ${field("Stop", x.stop ? `${px(x.stop)} <small class="muted">${x.stop_pct ? "−" + x.stop_pct.toFixed(1) + "%" : ""}</small>` : "–")}
      ${field("Target", x.target ? `${px(x.target)} <small class="muted">${x.target_pct ? "+" + x.target_pct.toFixed(1) + "%" : ""}</small>` : "hold to the end")}
      ${field("Leverage", x.lev ? x.lev + "x" : "–")}
      ${field(x.kind === "setup" ? "Closes" : "Usual hold ends", inTime(x.expires))}
      ${field("Won before", rec.won == null ? "–" : `${Math.round(rec.won * 100)}% <small class="muted">${rec.n} ${esc(rec.basis)}</small>`)}
      ${field("Now", roi == null ? "–" : `<span class="chip ${roi >= 0 ? "up" : "down"}">${roi >= 0 ? "▲ +" : "▼ "}${roi.toFixed(2)}%</span>`)}</div>
    ${f.length ? `<div class="ev">${f.map(e => `<span class="${e.v > 0 ? "y" : e.v < 0 ? "n" : ""}" title="${esc(e.text)}">${e.v > 0 ? "✔" : e.v < 0 ? "✖" : "·"} ${esc(e.text)}</span>`).join("")}</div>`
               : '<p class="muted" style="margin:8px 0 0;font-size:13.5px">No live evidence was recorded for this one.</p>'}
    ${x.kronos ? `<p class="muted" style="margin:8px 0 0;font-size:13px">Kronos (recorded only, not scored): expects ${x.kronos.pred_4h_pct >= 0 ? "+" : ""}${x.kronos.pred_4h_pct.toFixed(2)}% in 4h, ${x.kronos.agree ? "with" : "against"} this ${x.side.toLowerCase()}.</p>` : ""}
    ${(o => !o ? "" : setupCheckHtml(o) + (((o.details || {}).checks || []).length || o.reasons.length ? checksHtml(o).replace("<details", `<details data-k="c${x.id}"`) : "")
        + planHtml((o.details || {}).plan, o.side).replace("<details", `<details data-k="p${x.id}"`)
        + ((o.details || {}).risks && o.details.risks.length ? `<ul class="risks">${o.details.risks.map(t => "<li>" + esc(t) + "</li>").join("")}</ul>` : "")
        + ((o.details || {}).claude ? `<div class="claude"><b>Claude's take</b>${esc(o.details.claude)}</div>`
           : (lastOverview && lastOverview.claude ? `<button class="btn small" data-ask="${x.id}" style="margin-top:8px">Ask Claude</button>` : ""))
      )(OPPS.get(x.id))}
    ${x.taken ? '<span class="taken">✔ Taken on paper.</span>' : `<button class="btn take" data-take="${x.id}" style="margin-top:10px">Take on paper</button>`}
  </li>`;
}
function gradeCell(s){ return !s || !s.n ? '<td class="num muted">–</td>' : `<td class="num ${s.avg_pct >= 0 ? "up" : "down"}">${sgn(s.avg_pct)} <small class="muted">${s.n} · ${Math.round(s.won * 100)}% won</small></td>`; }
function basketHtml(b){
  if (!b || SIGKIND !== "setup") return "";
  const lv = b.live || {}, fmtc = l => `<span class="${l.now_pct == null ? "muted" : l.now_pct >= 0 ? "up" : "down"}">${esc(l.coin)} ${l.now_pct == null ? "" : sgn(l.now_pct)}</span>`;
  if (!b.legs.length) return `<div class="paper" style="margin-top:14px"><b>Funding-fade basket</b> <span class="muted">· ${b.proven ? "proven" : "testing"} · next basket on the next 3rd UTC day</span>
    <p class="bands" style="margin:6px 0 0">Every 3 days: long the 20 liquid coins with the most negative funding, short the 20 with the most positive. Live record: ${lv.n || 0} closed${lv.mean_pct != null ? `, ${sgn(lv.mean_pct)} average` : ""}.</p></div>`;
  const L = b.legs.filter(l => l.side === "LONG"), S = b.legs.filter(l => l.side === "SHORT");
  return `<div class="paper" style="margin-top:14px"><b>Funding-fade basket</b> <span class="muted">· ${b.proven ? "proven" : "testing, not alerted"} · ${b.legs.length} positions · now ${b.now_avg_pct == null ? "–" : sgn(b.now_avg_pct)} average · closes ${inTime(b.closes)}</span>
    <p class="bands" style="margin:6px 0">Long the most negative funding (shorts crowded), short the most positive (longs crowded), equal size, 3 days. Live record: ${lv.n || 0} closed legs${lv.mean_pct != null ? `, ${sgn(lv.mean_pct)} average` : ""}.</p>
    <p style="margin:4px 0;font-size:14px"><b class="up">LONG</b> ${L.map(fmtc).join(" · ")}</p><p style="margin:4px 0;font-size:14px"><b class="down">SHORT</b> ${S.map(fmtc).join(" · ")}</p></div>`;
}
async function loadSignals(){
  const d = await api("/api/signals");
  const r = d.regime || {};

  $("#sigRegime").textContent = `${REGIME[r.regime] || REGIME.unknown}${r.er != null ? ` (24h efficiency ${r.er})` : ""}. Setups that lost in this regime stay quiet.`;
  d.items = d.items.filter(x => x.kind === SIGKIND);
  $("#sigLede").innerHTML = SIGKIND === "setup"
    ? `<b>EL Signals</b> are EdgeLab's own: volume setups found on the live market, each backtested on 2 years of history. Only setups that still made money on a year they were never tuned on can reach the <b>top</b> tier (${d.top_score}+) and alert your phone. <b>None has passed yet</b> (last test: 13 setups, about 5,000 settings each, Oct 2026), so these are research, not trade calls.`
    : `<b>Trader Signals</b> copy top traders. A copy scores on what predicted winning copies: the trader's last 60 days after fees, how long they hold, a fresh entry, and the market trend. <b>Top</b> (${d.top_score}+) alerts your phone.`;
  $("#sigBasket").innerHTML = basketHtml(d.basket);
  const top = d.items.filter(x => x.top), more = d.items.filter(x => !x.top);
  const wasOpen = new Set([...document.querySelectorAll("#view-signals details[open][data-k]")].map(e => e.dataset.k));
  $("#sigTopList").innerHTML = top.length ? top.map(sigCard).join("")
    : (SIGKIND === "setup" ? '<li class="empty">No EdgeLab setup has passed the unseen-year test yet, so none is top. The ones below are for research.</li>'
       : '<li class="empty">No top trader signal right now. They appear when a trader with a strong recent copy record opens a fresh position.</li>');
  $("#sigMoreSum").textContent = `Research: below 80, not trade calls (${more.length})`;
  $("#sigMore").innerHTML = more.map(sigCard).join("") || '<li class="empty">None open.</li>';
  document.querySelectorAll("#sigTopList details[data-k], #sigMore details[data-k]").forEach(e => { if (wasOpen.has(e.dataset.k)) e.open = true; });
  document.querySelectorAll("#sigTopList [data-ask], #sigMore [data-ask]").forEach(b => b.onclick = async () => {
    b.disabled = true; b.textContent = "Claude is thinking…";
    try { await post("/api/ask_claude", {id: +b.dataset.ask}); await loadOpportunities(lastOverview); await loadSignals(); }
    catch(e){ toast(e.message); b.disabled = false; b.textContent = "Ask Claude"; }
  });
  document.querySelectorAll("#sigTopList [data-take], #sigMore [data-take]").forEach(b => b.onclick = async () => {
    b.disabled = true; b.textContent = "Taking…";
    try { const t = await post("/api/take", {id: +b.dataset.take}); toast(`Taken at ${px(t.entry_px)}.`); loadSignals(); }
    catch(e){ toast(e.message); b.disabled = false; b.textContent = "Take on paper"; }
  });
  const g = d.grades;
  $("#sigGrades").innerHTML = !g.closed ? '<p class="muted">No closed signals with evidence yet. This fills in as signals close.</p>'
    : `<div class="scroll"><table><thead><tr><th>Live sign</th><th class="num">When it agreed</th><th class="num">When it was against</th></tr></thead><tbody>
      ${g.factors.map(f => `<tr><td>${esc(f.name)}</td>${gradeCell(f.agree)}${gradeCell(f.against)}</tr>`).join("")}
      ${g.by_net.map(b => `<tr><td><b>Overall: ${esc(b.bucket)}</b></td>${gradeCell(b)}<td class="num muted">–</td></tr>`).join("")}</tbody></table></div>`;
  const c = d.copies || {}, al = c.alerted || {};
  $("#sigSources").innerHTML = `<div class="scroll"><table><thead><tr><th>Source</th><th>Status</th><th class="num">Live signals</th><th class="num">Last 30</th><th>Quiet when</th></tr></thead><tbody>
    ${(SIGKIND === "setup" ? d.sources : []).map(s => `<tr><td>${s.side ? `<b class="${s.side === "LONG" ? "up" : "down"}" style="font-size:12px">${s.side}</b> ` : ""}${esc(s.name)}</td>
      <td>${esc(s.status || "–")}${s.why ? `<small class="muted" style="display:block;font-size:12px;white-space:normal">${esc(s.why)}</small>` : ""}</td><td class="num">${s.live_n ? `${s.live_n} · ${sgn(s.live_avg_pct)}` : "–"}</td>
      <td class="num">${s.last30_avg_pct == null ? "–" : sgn(s.last30_avg_pct)}</td><td>${s.blocked.length ? s.blocked.map(b => REGIME[b] || b).join(", ") : "–"}</td></tr>`).join("")}
    ${SIGKIND === "copy" ? "" : "<!--"}<tr><td>Trader copies</td><td>${(c.paused || []).length ? "paused for " + c.paused.map(s => s.toLowerCase() + "s").join(", ") : "on"}</td>
      <td class="num">${al.closed ? `${al.closed} · ${sgn(al.avg_pct)}` : "–"}</td><td></td><td></td></tr>${SIGKIND === "copy" ? "" : "-->"}</tbody></table></div>`;
}

/* ---------- markets ---------- */
const MODES = {
  ch24h: {get: c => c.ch24h, scale: 6, fmt: v => (v>=0?"+":"") + v.toFixed(2) + "%"},
  ch1h:  {get: c => c.ch1h, scale: 2.5, fmt: v => (v>=0?"+":"") + v.toFixed(2) + "%"},
  ch5m:  {get: c => c.ch5m, scale: 0.8, fmt: v => (v>=0?"+":"") + v.toFixed(2) + "%"},
  buy:   {get: c => c.buy_share_5m == null ? null : c.buy_share_5m - 50, scale: 20, fmt: v => (v + 50).toFixed(0) + "% buyers"},
  smart: {get: c => c.smart_net || null, scale: null, fmt: v => (v>=0?"net long ":"net short ") + money(Math.abs(v))},
  funding: {get: c => c.funding_apr, scale: 40, fmt: v => (v>=0?"+":"") + v.toFixed(1) + "%/yr"},
};
let mData = [], mSort = {k: "vol24", dir: -1}, mAt = null;
function tint(v, scale){
  if (v == null || isNaN(v)) return "var(--raise)";
  const t = Math.max(-1, Math.min(1, v / scale)), p = Math.round(Math.abs(t) * 78 + 6);
  return `color-mix(in srgb, ${t >= 0 ? "var(--long)" : "var(--short)"} ${p}%, var(--raise))`;
}
async function loadMarkets(){
  const d = await api("/api/markets");
  mAt = d.at;
  mData = d.coins.map(c => Object.assign(c, {
    smart_net: (c.smart_pos.long_usd || 0) - (c.smart_pos.short_usd || 0),
    smart_trades: (c.smart_buys_1h || 0) + (c.smart_sells_1h || 0)}));
  renderMarkets();
}
function renderMarkets(){
  const mode = MODES[$("#mColor").value], sizeK = $("#mSize").value, q = $("#mSearch").value.trim().toUpperCase();
  const fresh = mAt && Date.now() / 1000 - mAt < 60;
  const warm = mData.some(c => c.ch1h != null) ? "" : " The 5-minute and 1-hour changes fill in once EdgeLab has been running that long.";
  $("#mHint").textContent = !mData.length
    ? "Waiting for the first market snapshot. This appears within a minute of EdgeLab starting."
    : `${mData.length} coins listed on both Hyperliquid and Binance, updated live${fresh ? "" : " (last update over a minute ago; is EdgeLab running?)"}. Green means up${$("#mColor").value === "buy" ? " / mostly buyers" : ""}, coral means down. Click any coin for EdgeLab's read on it.${warm}`;
  const scale = mode.scale || Math.max(1, ...mData.map(c => Math.abs(c.smart_net || 0)));
  const shown = mData.filter(c => (c[sizeK] || 0) > 0 && (!q || c.coin.includes(q)))
                     .sort((a, b) => b[sizeK] - a[sizeK]).slice(0, q ? 200 : 80);
  const heat = $("#heat"), W = heat.clientWidth || 1000, H = heat.clientHeight || 420;
  const rects = squarify(shown.map(c => Math.pow(c[sizeK], 0.6)), 0, 0, W, H);
  heat.innerHTML = shown.map((c, i) => { const r = rects[i], v = mode.get(c), big = r.w > 70 && r.h > 40;
    return `<div class="tile" data-coin="${esc(c.coin)}" title="${esc(c.coin)}: ${v == null ? "no data yet" : mode.fmt(v)}"
      style="left:${r.x}px;top:${r.y}px;width:${r.w}px;height:${r.h}px;background:${tint(v, scale)};font-size:${Math.max(10, Math.min(22, Math.sqrt(r.w * r.h) / 6))}px">
      ${r.w > 34 && r.h > 18 ? `<b>${esc(c.coin)}</b>` : ""}${big ? `<span>${v == null ? "–" : mode.fmt(v)}</span>` : ""}</div>`; }).join("");
  heat.querySelectorAll(".tile").forEach(t => t.onclick = () => openCoin(t.dataset.coin));
  const rows = mData.filter(c => !q || c.coin.includes(q)).sort((a, b) => {
    const x = a[mSort.k], y = b[mSort.k];
    if (x == null) return 1; if (y == null) return -1;
    return (typeof x === "string" ? x.localeCompare(y) : x - y) * mSort.dir; });
  document.querySelectorAll("#mTable th[data-k]").forEach(th => th.classList.toggle("sorted", th.dataset.k === mSort.k));
  const pc = v => v == null ? '<span class="muted">–</span>' : signPct(v);
  $("#mRows").innerHTML = rows.map(c => { const sp = c.smart_pos;
    return `<tr class="row" data-coin="${esc(c.coin)}"><td><b>${esc(c.coin)}</b></td><td class="num">${px(c.px)}</td>
      <td class="num">${pc(c.ch5m)}</td><td class="num">${pc(c.ch1h)}</td><td class="num">${pc(c.ch24h)}</td>
      <td class="num">${money(c.vol24)}</td><td class="num">${money(c.oi)}</td><td class="num">${pc(c.oi_ch1h)}</td>
      <td class="num">${c.funding_apr == null ? "–" : c.funding_apr.toFixed(1) + "%"}</td>
      <td class="num">${c.buy_share_5m == null ? "–" : c.buy_share_5m.toFixed(0) + "%"}</td>
      <td class="num">${sp.long_n || sp.short_n ? `<span class="LONG">${sp.long_n}</span> / <span class="SHORT">${sp.short_n}</span>` : '<span class="muted">–</span>'}</td>
      <td class="num">${c.smart_trades || '<span class="muted">0</span>'}</td></tr>`; }).join("");
  $("#mRows").querySelectorAll("tr.row").forEach(tr => tr.onclick = () => openCoin(tr.dataset.coin));
}
document.querySelectorAll("#mTable th[data-k]").forEach(th => th.onclick = () => {
  mSort = {k: th.dataset.k, dir: mSort.k === th.dataset.k ? -mSort.dir : (th.dataset.k === "coin" ? 1 : -1)}; renderMarkets(); });
["#mColor", "#mSize"].forEach(sel => $(sel).onchange = renderMarkets);
$("#mSearch").oninput = renderMarkets;
window.addEventListener("resize", () => { if (view === "markets") renderMarkets(); });

async function openCoin(coin){
  const c = mData.find(x => x.coin === coin); if (!c) return;
  const dr = $("#drawer"), sp = c.smart_pos;
  const pc = v => v == null ? "–" : signPct(v);
  dr.innerHTML = `<button class="btn small" id="closeDrawer">Close</button>
    <h1 style="margin-top:16px">${esc(coin)} <span class="muted" style="font-size:15px;font-weight:400">${c.binance ? esc(c.binance) + " on Binance" : ""}</span></h1>
    <div class="stats">
      <div><span>Price</span><b>${px(c.px)}</b></div><div><span>5 min / 1 hour</span><b>${pc(c.ch5m)} / ${pc(c.ch1h)}</b></div>
      <div><span>24 hours</span><b>${pc(c.ch24h)}</b></div><div><span>Volume 24h</span><b>${money(c.vol24)}</b></div>
      <div><span>Open interest (1h)</span><b>${money(c.oi)} <small>${pc(c.oi_ch1h)}</small></b></div>
      <div><span>Funding / buyers 5m</span><b>${c.funding_apr == null ? "–" : c.funding_apr.toFixed(1) + "%/yr"} / ${c.buy_share_5m == null ? "–" : c.buy_share_5m.toFixed(0) + "%"}</b></div>
    </div>
    <h2>EdgeLab's read right now</h2><div id="coinRead"><p class="muted">Checking the pattern engine…</p></div>
    <h2 style="margin-top:20px">Watched traders in ${esc(coin)}</h2>
    ${sp.holders.length ? `<table><tbody>${sp.holders.map(h => `<tr><td><a href="#" data-addr="${esc(h.address)}">${esc(nm(h.address))}</a>
      ${h.tier === "verified" ? '<span class="tag verified">verified</span>' : ""}</td><td><span class="${h.side}">${h.side}</span></td>
      <td class="num">${money(h.usd)}</td></tr>`).join("")}</tbody></table>`
      : '<p class="muted">None of the traders EdgeLab watches hold a position here right now.</p>'}
    <h2 style="margin-top:20px">Known traders' trades, last hour</h2>
    ${c.smart_recent.length ? `<table><tbody>${c.smart_recent.map(h => `<tr><td>${ago(h.ts)}</td>
      <td><a href="#" data-addr="${esc(h.address)}">${esc(nm(h.address))}</a></td><td>${h.action}</td><td class="num">${money(h.usd)}</td></tr>`).join("")}</tbody></table>`
      : '<p class="muted">None in the last hour.</p>'}`;
  dr.classList.add("open");
  $("#closeDrawer").onclick = () => dr.classList.remove("open"); $("#closeDrawer").focus();
  dr.querySelectorAll("a[data-addr]").forEach(a => a.onclick = ev => {ev.preventDefault(); openTrader(a.dataset.addr)});
  try{
    const r = await api("/api/coin_check?coin=" + encodeURIComponent(coin));
    const line = (side, x) => `<p style="margin:6px 0"><span class="${side.toUpperCase()}">${side.toUpperCase()}</span>: ${esc(x.verdict)}${x.n ? `<br><span class="muted">Verified traders in this context: ${x.n} trades, ${pct((x.win_rate||0)*100,0)} won, ${x.raw_pct >= 0 ? "+" : ""}${(x.raw_pct||0).toFixed(2)}% average${x.excess_pct != null ? `, ${(x.excess_pct>=0?"+":"")}${x.excess_pct.toFixed(2)}% beyond market drift` : ""}.</span>` : ""}</p>`;
    $("#coinRead").innerHTML = line("long", r.long) + line("short", r.short)
      + `<p class="muted" style="font-size:13px">Context: ${Object.entries(r.context).filter(([k, v]) => v !== "na").map(([k, v]) => esc(k.replace("_", " ")) + " " + esc(v)).join(", ")}.</p>`;
  }catch(e){ $("#coinRead").innerHTML = `<p class="muted">Not available yet: ${esc(e.message)}</p>`; }
}

/* ---------- following ---------- */
let lastTradeId = 0, firstLoad = true, notify = false;
async function loadAlerts(){
  const ev = await api("/api/events?kind=trade&since=" + lastTradeId);
  if (!ev.length && firstLoad){ $("#alerts").innerHTML = `<li class="empty">No trades yet. Follow a trader from the Traders tab
     or paste a wallet address. Their opens, adds, reductions and closes will appear here as they happen.</li>`; firstLoad=false; return; }
  if (!ev.length) return;
  if (firstLoad) $("#alerts").innerHTML = "";
  const list = $("#alerts");
  list.querySelector(".empty")?.remove();
  ev.slice().reverse().forEach(e => {
    const d = e.data || {};
    const li = document.createElement("li");
    li.className = "alert" + (firstLoad ? "" : " new");
    li.innerHTML = `<p>${sideWords(e.text)}</p><div class="meta" title="${new Date(e.ts).toLocaleString()}">
      <span data-ts="${e.ts}">${ago(e.ts)}</span>. ${d.binance_symbol ? "On Binance as " + esc(d.binance_symbol) : "Not listed on Binance"}.</div>`;
    list.prepend(li);
    if (!firstLoad && notify && Notification.permission === "granted") { try { new Notification("EdgeLab", {body: e.text}); } catch (err) {} }   // Android Chrome only allows service-worker notifications
  });
  while (list.children.length > 80) list.lastChild.remove();
  lastTradeId = Math.max(lastTradeId, ...ev.map(e => e.id));
  firstLoad = false;
}
async function loadWatchlist(){
  const w = await api("/api/watchlist");
  if (!w.traders.length){ $("#positions").innerHTML = `<p class="empty">You're not following anyone yet.</p>`; return; }
  $("#positions").innerHTML = w.traders.map(t => {
    const ps = w.positions.filter(p => p.address === t.address);
    const name = esc(nm(t.address, t.label));
    const rows = ps.map(p => `<tr><td><span class="${p.side}">${p.side}</span> ${esc(p.coin)}</td>
      <td class="num">${money(p.value)}</td><td class="num">${px(p.entry)}</td><td class="num">${px(p.mark)}</td>
      <td class="num">${signPct(p.move_since_entry_pct)}</td><td class="num">${p.leverage ? p.leverage + "×" : "–"}</td>
      <td>${p.binance ? "" : '<span class="muted">not on Binance</span>'}</td></tr>`).join("");
    return `<div class="pos-group"><h3><a href="#" data-addr="${esc(t.address)}">${name}</a>
      <span class="muted">${t.account_value ? " account " + money(t.account_value) : ""}</span>
      <button class="btn small" data-unfollow="${t.address}" style="margin-left:8px">Unfollow</button></h3>
      ${ps.length ? `<div class="scroll"><table><thead><tr><th>Position</th><th class="num">Size</th><th class="num">Entry</th>
      <th class="num">Now</th><th class="num">Since entry</th><th class="num">Lev.</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`
      : '<p class="muted" style="margin:0">No open positions.</p>'}</div>`;
  }).join("");
  $("#positions").querySelectorAll("a[data-addr]").forEach(a => a.onclick = ev => {ev.preventDefault(); openTrader(a.dataset.addr)});
  bindUnfollow($("#positions"), loadWatchlist);
}
function bindUnfollow(root, after){
  root.querySelectorAll("[data-unfollow]").forEach(b => b.onclick = async ev => {
    ev.stopPropagation();
    try{ await post("/api/unfollow", {address: b.dataset.unfollow}); toast("Unfollowed " + short(b.dataset.unfollow)); after(); }
    catch(e){ toast(e.message) }
  });
}
$("#followForm").onsubmit = async ev => {
  ev.preventDefault();
  try{ await post("/api/follow", {address: $("#followAddr").value}); $("#followAddr").value=""; toast("Following. Positions load within 30 seconds."); refresh(true);}
  catch(e){ toast(e.message) }
};
$("#notifyBtn").onclick = async () => {
  if (!("Notification" in window)) return toast("This browser doesn't support notifications.");
  const p = await Notification.requestPermission();
  notify = p === "granted";
  $("#notifyBtn").textContent = notify ? "Notifications on" : "Notifications blocked in browser settings";
};

/* ---------- traders ---------- */
let traderCache = [];
async function loadTraders(){
  traderCache = await api("/api/traders?tier=" + $("#tier").value);
  renderTraders();
}
function renderTraders(){
  const minWr = +$("#minWr").value / 100, maxDd = +$("#maxDd").value, q = $("#search").value.trim().toLowerCase();
  $("#wrOut").textContent = $("#minWr").value + "%";
  $("#ddOut").textContent = maxDd >= 100 ? "any" : maxDd + "%";
  const rows = traderCache.filter(t => (t.win_rate ?? 0) >= minWr && (maxDd >= 100 || (t.dd_pct != null && t.dd_pct <= maxDd))
    && (!q || t.address.includes(q) || (t.name || "").toLowerCase().includes(q)));
  $("#tradersEmpty").hidden = rows.length > 0;
  $("#tradersEmpty").textContent = traderCache.length
    ? "No traders match these filters. Loosen the win rate or drawdown limits."
    : ($("#tier").value === "verified"
       ? "No verified traders yet. EdgeLab needs enough trade history to verify anyone; this usually takes a few hours of collecting after the first start. Switch to Everyone scored to see progress."
       : "Nobody has been scored yet. EdgeLab is still downloading trade history.");
  $("#traderRows").innerHTML = rows.map(t => `<tr class="row" data-addr="${esc(t.address)}">
    <td>${esc(nm(t.address, t.name))} ${t.tier === "verified" ? '<span class="tag verified">verified</span>' : ""}</td>
    <td class="num"><b>${t.score}</b></td>
    <td class="num" title="${t.account == null ? "" : "Account value now: $" + Math.round(t.account).toLocaleString()}">${t.roi_month == null ? "–" : signPct(t.roi_month)}${t.account != null && t.account < 1000 ? ' <span class="muted" style="font-size:11.5px">tiny acct</span>' : ""}</td>
    <td class="num">${pct((t.win_rate ?? 0) * 100, 0)} <span class="muted">/ ${t.breakeven == null ? "–" : pct(t.breakeven * 100, 0)}</span></td>
    <td class="num">${t.payoff == null ? "–" : t.payoff.toFixed(1) + "×"}</td>
    <td class="num">${t.dd_pct == null ? money(-t.dd_usd) : pct(t.dd_pct)}</td>
    <td class="num">${t.trades}</td>
    <td>${t.following ? `<button class="btn small" data-unfollow="${t.address}">Unfollow</button>` : `<button class="btn small" data-follow="${t.address}">Follow</button>`}</td></tr>`).join("");
  $("#traderRows").querySelectorAll("tr.row").forEach(tr => tr.onclick = ev => {
    if (ev.target.dataset.follow || ev.target.dataset.unfollow) return;
    openTrader(tr.dataset.addr);
  });
  bindUnfollow($("#traderRows"), loadTraders);
  $("#traderRows").querySelectorAll("[data-follow]").forEach(b => b.onclick = async () => {
    try{ await post("/api/follow", {address: b.dataset.follow}); toast("Following " + short(b.dataset.follow)); loadTraders(); }
    catch(e){ toast(e.message) }
  });
}
["#minWr","#maxDd","#search"].forEach(s => $(s).oninput = renderTraders);
$("#tier").onchange = loadTraders;

/* ---------- trader drawer ---------- */
function curveSvg(pts){
  if (pts.length < 2) return '<p class="muted">Not enough closed trades for a chart yet.</p>';
  const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(0, ...ys), y1 = Math.max(0, ...ys);
  const X = x => 4 + (x - x0) / (x1 - x0 || 1) * 592, Y = y => 116 - (y - y0) / (y1 - y0 || 1) * 112;
  const d = pts.map((p, i) => (i ? "L" : "M") + X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1)).join(" ");
  const end = ys[ys.length - 1];
  return `<svg class="curve" viewBox="0 0 600 120" preserveAspectRatio="none" role="img" aria-label="Cumulative realized profit">
    <line x1="0" x2="600" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--line)"/>
    <path d="${d}" fill="none" stroke="${end >= 0 ? "var(--long)" : "var(--short)"}" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
}
/* ---------- paper position viewer (TradingView Lightweight Charts) ---------- */
let tvLib = null;
function loadTv(){
  if (window.LightweightCharts) return Promise.resolve(window.LightweightCharts);
  tvLib = tvLib || new Promise((ok, no) => { const s = document.createElement("script");
    s.src = "https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js";
    s.integrity = "sha384-OK7vELvjHdhUFi31JYioPIcRHTROLdcDa6ZsNWgvgLaKj+9JqhU0Ad8g4wz3CXjA"; s.crossOrigin = "anonymous";
    s.onload = () => ok(window.LightweightCharts); s.onerror = () => no(new Error("chart library didn't load")); document.head.appendChild(s); });
  return tvLib;
}
const cssVar = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const store = {get: k => { try { return localStorage.getItem(k); } catch (e) { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} }};
let tvChart = null, tvTimer = null, dotTimer = null, tf = store.get("tf") || "15m", bbOn = store.get("bb") !== "off";
setTimeout(() => loadTv().catch(() => {}), 1500);   // warm the chart library, so the first chart doesn't wait for it
function stopTv(){ clearInterval(tvTimer); tvTimer = null; clearInterval(dotTimer); dotTimer = null; if (tvChart) { try { tvChart.remove(); } catch (e) {} tvChart = null; } }
async function openPaper(id){
  const t = PAPER.find(x => x.id === id);
  if (!t) return;
  const dr = $("#drawer"), open = t.status === "open", move = open ? t.now_pct : t.result_pct, roi = move == null ? null : move * levOf(t), c = t.context || {};
  const ok = (c.checks || []).filter(k => k.ok).length, fired = c.setup && c.setup.fires && c.setup.fires.length ? c.setup.fires.map(f => f.name.replace(/_/g, " ")).join(", ") : null;
  dr.innerHTML = `<button class="btn small" id="closeDrawer">Close</button>
    <div class="head" style="display:flex;align-items:center;gap:10px;margin-top:16px;flex-wrap:wrap"><span class="pill ${t.side}" style="font-size:12px;font-weight:700;padding:3px 8px;border-radius:6px;color:var(--ink);background:var(${t.side === "LONG" ? "--long" : "--short"})">${t.side}</span>
      <span style="font-size:20px;font-weight:700">${esc(t.coin)}USDT</span><span class="muted">Perp · paper</span>
      <span id="pvRoi" style="margin-left:auto;font-size:24px;font-weight:800" class="${roi == null ? "muted" : roi >= 0 ? "up" : "down"}">${roi == null ? "–" : (roi >= 0 ? "▲ +" : "▼ ") + roi.toFixed(2) + "%"}</span></div>
    <div class="stats" style="grid-template-columns:repeat(auto-fit,minmax(120px,1fr));margin:14px 0 10px">
      <div><span>Entry</span><b>${px(t.entry_px)}</b></div><div><span>${open ? "Mark" : "Exit"}</span><b id="pvMark">${open ? "…" : px(t.exit_px)}</b></div><div><span>Status</span><b>${open ? "open" : "closed"}</b></div>
      <div><span>Stop</span><b class="down">${px(t.stop_px)}</b></div><div><span>Target</span><b class="up">${px(t.target_px)}</b></div><div><span>Opened</span><b style="font-size:14px">${new Date(t.ts).toLocaleString()}</b></div><div><span>24h volume</span><b id="pvVol" style="font-size:15px">…</b></div></div>
    <div class="tfbar" id="tfbar">${["1m", "3m", "5m", "15m", "1h", "4h"].map(x => `<button class="btn small ${x === tf ? "primary" : ""}" data-tf="${x}">${x}</button>`).join("")}
      <button class="btn small" id="tvAuto" title="Fit the price scale and the time range to the data again">Auto</button><span class="muted" id="tvLive" style="font-size:12px"></span>
      <label style="margin-left:auto;font-size:13px;color:var(--muted);display:flex;align-items:center;gap:6px"><input type="checkbox" id="bbOn" ${bbOn ? "checked" : ""}> Bollinger (20, 2)</label></div>
    <div id="tv" style="height:clamp(280px,52vh,600px);border:1px solid var(--line);border-radius:10px;overflow:hidden"></div>
    ${(f => f && f.factors && f.factors.length ? `<div class="sig"><div class="ev">${f.factors.map(e => `<span class="${e.v > 0 ? "y" : e.v < 0 ? "n" : ""}">${e.v > 0 ? "✔" : e.v < 0 ? "✖" : "·"} ${esc(e.text)}</span>`).join("")}</div></div>` : "")(c.factors && c.factors.factors && c.factors.factors.length ? c.factors : c.factors_at_signal)}
    <p class="hint" style="margin-top:10px">When you took it: score ${c.score ?? "–"}${c.checks ? `, ${ok} of ${c.checks.length} checks passed` : ""}${c.verdict ? `, market ${esc(String(c.verdict).split(":")[0].toLowerCase())}` : ""}${fired ? `, ${esc(fired)} fired` : ", no volume setup fired"}${c.move_pct_at_take != null ? `, price ${c.move_pct_at_take >= 0 ? "+" : ""}${c.move_pct_at_take}% from the trader's entry` : ""}.${t.note ? " Note: " + esc(t.note) : ""}</p>`;
  dr.classList.add("open");
  api(`/api/volume24?coin=${encodeURIComponent(t.coin)}`).then(v => { const el = $("#pvVol"); if (el) el.innerHTML = volTxt(v && v.usd ? v : null); }).catch(() => {});
  $("#closeDrawer").onclick = () => { dr.classList.remove("open"); stopTv(); };
  $("#tfbar").querySelectorAll("[data-tf]").forEach(b => b.onclick = () => { tf = b.dataset.tf; store.set("tf", tf);
    $("#tfbar").querySelectorAll("[data-tf]").forEach(x => x.classList.toggle("primary", x.dataset.tf === tf)); renderPaperChart(t); });
  $("#bbOn").onchange = e => { bbOn = e.target.checked; store.set("bb", bbOn ? "on" : "off"); renderPaperChart(t); };
  renderPaperChart(t);
}
function bollinger(cs, n = 20, k = 2){
  const up = [], mid = [], lo = [];
  for (let i = n - 1; i < cs.length; i++){
    const w = cs.slice(i - n + 1, i + 1).map(c => c[4]), m = w.reduce((a, b) => a + b, 0) / n, sd = Math.sqrt(w.reduce((a, b) => a + (b - m) ** 2, 0) / n), time = Math.floor(cs[i][0] / 1000);
    mid.push({time, value: m}); up.push({time, value: m + k * sd}); lo.push({time, value: m - k * sd});
  }
  return {up, mid, lo};
}
async function renderPaperChart(t){
  const open = t.status === "open", roi = (open ? t.now_pct : t.result_pct) == null ? null : (open ? t.now_pct : t.result_pct) * levOf(t);
  stopTv();
  $("#tv").innerHTML = '<p class="muted" style="padding:12px">Loading…</p>';
  const minDays = {"1m": 1, "3m": 1, "5m": 2, "15m": 3, "1h": 10, "4h": 30}[tf];
  const days = Math.min(60, Math.max(minDays, Math.ceil((Date.now() - t.ts) / 86400000) + 1));
  let d;
  try { d = await api(`/api/chart?coin=${encodeURIComponent(t.coin)}&days=${days}&tf=${tf}`);
        if (!d.candles.length) d = await api(`/api/chart?coin=${encodeURIComponent(t.coin)}&days=60&tf=${tf}`); }
  catch (e) { $("#tv").innerHTML = `<p class="muted" style="padding:12px">${esc(e.message)}</p>`; return; }
  if (!d.candles.length) { $("#tv").innerHTML = `<p class="muted" style="padding:12px">No ${tf} candles for this coin yet${tf.endsWith("m") && tf !== "15m" ? " (1-minute history only builds up from the day EdgeLab started storing it)" : ""}.</p>`; return; }
  $("#tv").innerHTML = "";
  const last = d.candles[d.candles.length - 1];
  if (open && last) $("#pvMark").textContent = px(last[4]);
  const fake = {candles: d.candles, bar_ms: d.bar_ms, signals: [{id: t.id, pattern: "paper", side: t.side, signal_t: t.ts, entry_px: t.entry_px, stop_px: t.stop_px, target_px: t.target_px, exit_ts: t.closed_ts, status: t.status, exit_px: t.exit_px, ret_pct: t.result_pct}]};
  let LW;
  try { LW = await loadTv(); } catch (e) { $("#tv").innerHTML = candleSvg(fake); return; }
  const el = $("#tv"), long = cssVar("--long"), short = cssVar("--short"), muted = cssVar("--muted"), line = cssVar("--line"), focus = cssVar("--focus");
  const chart = LW.createChart(el, {autoSize: true, layout: {background: {color: "transparent"}, textColor: muted, fontFamily: "inherit"},
    grid: {vertLines: {color: line}, horzLines: {color: line}},
    rightPriceScale: {borderColor: line, autoScale: true, scaleMargins: {top: 0.12, bottom: 0.12}},   // candles centred with breathing room
    timeScale: {borderColor: line, timeVisible: true, secondsVisible: false, rightOffset: 4},
    handleScale: {axisPressedMouseMove: true}, crosshair: {mode: 0}});
  const s = chart.addCandlestickSeries({priceLineVisible: true, priceLineStyle: 2, priceLineWidth: 1, priceLineColor: long, lastValueVisible: true, upColor: long, downColor: short, borderUpColor: long, borderDownColor: short, wickUpColor: long, wickDownColor: short,
    priceFormat: {type: "price", precision: t.entry_px >= 100 ? 2 : t.entry_px >= 1 ? 4 : 6, minMove: t.entry_px >= 100 ? 0.01 : t.entry_px >= 1 ? 0.0001 : 0.000001}});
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
  clearInterval(dotTimer); dotTimer = setInterval(placeDot, 1000);   // the price scale can rescale without an event; keep the dot honest
  lastBar = (b => ({time: Math.floor(b[0] / 1000), open: b[1], close: b[4]}))(d.candles[d.candles.length - 1]); placeDot(); setTimeout(placeDot, 350);
  const lvls = [t.entry_px, t.stop_px, t.target_px, t.exit_px].filter(v => v != null);
  s.applyOptions({autoscaleInfoProvider: orig => { const r = orig(); if (!r || !r.priceRange) return r;   // auto-scale to the candles,
    const lo = Math.min(r.priceRange.minValue, ...lvls), hi = Math.max(r.priceRange.maxValue, ...lvls);   // and keep SL/TP in view
    const span = r.priceRange.maxValue - r.priceRange.minValue;                                           // unless they are far away
    return (hi - lo) <= 2.5 * span ? {...r, priceRange: {minValue: lo, maxValue: hi}} : r; }});
  const recent = () => {   // the last bars that fit comfortably at this width (about 7 px each), price scale back to auto
    const n = d.candles.length, want = Math.max(40, Math.min(160, Math.floor(el.clientWidth / 7)));
    chart.priceScale("right").applyOptions({autoScale: true});
    if (n > want + 10) chart.timeScale().setVisibleLogicalRange({from: n - want, to: n + 4}); else chart.timeScale().fitContent(); };
  $("#tvAuto").onclick = recent;
  const pl = (price, color, title, style) => price != null && s.createPriceLine({price, color, lineWidth: 2, lineStyle: style ?? 0, axisLabelVisible: true, title});
  pl(t.entry_px, focus, "Entry"); pl(t.stop_px, short, "SL", 2); pl(t.target_px, long, "TP", 2); if (!open) pl(t.exit_px, muted, "Exit", 1);
  const near = ms => { const sec = Math.floor(ms / 1000), B = d.bar_ms / 1000; return Math.floor(sec / B) * B; };
  const marks = [{time: near(t.ts), position: t.side === "LONG" ? "belowBar" : "aboveBar", color: focus, shape: t.side === "LONG" ? "arrowUp" : "arrowDown", text: `${t.side} ${px(t.entry_px)}`}];
  if (!open && t.closed_ts) marks.push({time: near(t.closed_ts), position: t.side === "LONG" ? "aboveBar" : "belowBar", color: roi >= 0 ? long : short, shape: "circle", text: `Exit ${roi >= 0 ? "+" : ""}${(roi ?? 0).toFixed(2)}%`});
  s.setMarkers(marks.sort((a, b) => a.time - b.time));
  if (bbOn && d.candles.length >= 20){
    const bb = bollinger(d.candles), opt = {lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false};
    chart.addLineSeries({...opt, color: focus, lineStyle: 2}).setData(bb.mid);
    chart.addLineSeries({...opt, color: muted}).setData(bb.up);
    chart.addLineSeries({...opt, color: muted}).setData(bb.lo);
  }
  recent();
  requestAnimationFrame(recent);          // once more after the drawer's slide-in finishes sizing the container
  setTimeout(recent, 300);
  tvChart = chart;
  // live: every 5 s fetch the bars from the last one on (the forming bar comes from the trade stream's 1m candles)
  let lastT = last[0];
  tvTimer = setInterval(async () => {
    if (!document.body.contains(el)) return stopTv();      // the drawer moved on to something else
    try {
      const u = await api(`/api/chart?coin=${encodeURIComponent(t.coin)}&days=1&tf=${tf}&since=${lastT - d.bar_ms}`);
      for (const k of u.candles) { if (k[0] < lastT) continue; s.update({time: Math.floor(k[0] / 1000), open: k[1], high: k[2], low: k[3], close: k[4]}); lastT = k[0]; lastBar = {time: Math.floor(k[0] / 1000), open: k[1], close: k[4]}; }
      placeDot();
      const c = u.candles[u.candles.length - 1];
      if (c && open) { $("#pvMark").textContent = px(c[4]); const r = (c[4] / t.entry_px - 1) * 100 * (t.side === "LONG" ? 1 : -1) * levOf(t);
        const el2 = $("#pvRoi"); if (el2) { el2.textContent = (r >= 0 ? "▲ +" : "▼ ") + r.toFixed(2) + "%"; el2.className = r >= 0 ? "up" : "down"; } }
      $("#tvLive").textContent = "live · " + new Date().toLocaleTimeString();
    } catch (e) { $("#tvLive").textContent = "paused: " + e.message; }
  }, 5000);
}

let liveTimer = null;
async function openTrader(addr){
  stopTv();
  const dr = $("#drawer");
  dr.innerHTML = '<p class="muted">Loading…</p>'; dr.classList.add("open");
  let d;
  try { d = await api("/api/trader?address=" + addr); }
  catch(e){ dr.innerHTML = `<button class="btn small" onclick="document.getElementById('drawer').classList.remove('open')">Close</button>
    <p style="margin-top:16px">Couldn't load this trader: ${esc(e.message)}</p>`; return; }
  const r = d.report, m = r.metrics || {};
  dr.innerHTML = `<button class="btn small" id="closeDrawer">Close</button>
    <h1 style="margin-top:16px" id="trName">${esc(nm(addr, r.name))}</h1>
    <div class="muted" style="font-size:13px;word-break:break-all">${addr}</div>
    <a style="font-size:13px" href="https://app.hyperliquid.xyz/explorer/address/${esc(addr)}" target="_blank" rel="noopener">Open in Hyperliquid explorer</a>
    <p style="margin:12px 0 0">${r.tier === "verified" ? '<span class="tag verified">verified</span>' : '<span class="tag">' + esc(r.tier || "not scored") + "</span>"}
      <button class="btn small ${d.following ? "" : "primary"}" id="followToggle" style="margin-left:8px">${d.following ? "Unfollow" : "Follow"}</button>
      <button class="btn small" id="renameBtn" style="margin-left:4px">${NICK[addr] ? "Rename" : "Add nickname"}</button></p>
    <form id="renameForm" class="follow-form" hidden style="margin-top:10px">
      <input id="renameInput" type="text" maxlength="40" placeholder="Nickname, e.g. BTC swing guy" aria-label="Nickname" value="${esc(NICK[addr] || "")}">
      <button class="btn primary" type="submit">Save</button>
      ${NICK[addr] ? '<button class="btn" type="button" id="renameClear">Remove nickname</button>' : ""}
    </form>
    ${r.error ? `<p class="hint">EdgeLab hasn't scored this wallet yet. It downloads followed wallets first; scores appear after the next scoring pass (hourly). Live positions show below as soon as they're checked.</p>` : ""}
    ${r.reasons && r.reasons.length ? `<ul class="reasons">${r.reasons.map(x => "<li>" + esc(x) + "</li>").join("")}</ul>` : ""}
    <div class="stats">
      <div><span title="Hyperliquid's account ROI, not the sum of the trades below">ROI 30 days (account)</span><b>${m.roi_month_pct == null ? "–" : signPct(m.roi_month_pct)}</b>${m.account_value != null && m.account_value < 1000 ? `<span class="muted" style="font-size:12px">account is $${Math.round(m.account_value)}: % is meaningless</span>` : ""}</div>
      <div><span>Win rate / breakeven</span><b>${pct((m.win_rate ?? 0) * 100, 0)} / ${m.breakeven_win_rate == null ? "–" : pct(m.breakeven_win_rate * 100, 0)}</b></div>
      <div><span>Avg win / avg loss</span><b>${m.payoff == null ? "–" : m.payoff.toFixed(1) + "×"}</b></div>
      <div><span>Max drawdown</span><b>${money(-(m.max_drawdown_usd || 0))}</b></div>
      <div><span>Realized profit</span><b>${money(m.total_pnl_usd)}</b></div>
      <div><span>Trades (per day)</span><b>${m.n ?? "–"} (${m.trades_per_day ?? "–"})</b></div>
    </div>
    <h2>Realized profit over time</h2>${curveSvg(d.curve)}
    <h2>Live account <span class="muted" id="liveAge" style="font-weight:400"></span></h2>
    <div id="liveAcct"><p class="muted">Loading their live positions from Hyperliquid…</p></div>
    ${d.breakdown ? `<h2 style="margin-top:20px">How they trade</h2>
      <p class="hint" style="margin:0 0 8px">${Object.entries(d.breakdown.sides).map(([k, v]) => `${k === "long" ? "Longs" : "Shorts"}: ${v.n} trades, ${Math.round(v.win_rate*100)}% won, ${v.avg_pct>=0?"+":""}${v.avg_pct.toFixed(2)}% average, ${money(v.pnl)}`).join(". ")}.
      ${d.breakdown.winner_mae_p80_pct != null ? `Their winning trades usually go ${d.breakdown.winner_mae_median_pct.toFixed(2)}% against them first (80% stay within ${d.breakdown.winner_mae_p80_pct.toFixed(2)}%).` : ""}
      Typical hold: ${d.breakdown.median_hold_h.toFixed(1)}h.</p>
      <div class="scroll"><table><thead><tr><th>Coin</th><th class="num">Trades</th><th class="num">Won</th><th class="num">Average</th><th class="num">Profit</th></tr></thead>
      <tbody>${d.breakdown.coins.map(c => `<tr><td>${esc(c.coin)}</td><td class="num">${c.n}</td><td class="num">${Math.round(c.win_rate*100)}%</td>
        <td class="num">${signPct(c.avg_pct)}</td><td class="num">${money(c.pnl)}</td></tr>`).join("")}</tbody></table></div>` : ""}
    <h2 style="margin-top:22px">Recent trades</h2>
    <div class="scroll"><table><thead><tr><th>Closed</th><th>Trade</th><th class="num">Size</th><th class="num">Entry → exit</th><th class="num">Result</th></tr></thead>
    <tbody>${d.recent.map(t => `<tr><td>${ago(t.closed)}</td><td><span class="${t.side.toUpperCase()}">${t.side.toUpperCase()}</span> ${esc(t.coin)}</td>
      <td class="num">${money(t.size)}</td><td class="num">${px(t.entry)} → ${px(t.exit)}</td>
      <td class="num">${signPct(t.ret * 100)} <span class="muted">${money(t.pnl)}</span></td></tr>`).join("")}</tbody></table></div>`;
  $("#closeDrawer").onclick = () => { dr.classList.remove("open"); clearInterval(liveTimer); };
  $("#closeDrawer").focus();
  clearInterval(liveTimer);
  const loadLive = async () => {
    if (!dr.classList.contains("open")) return clearInterval(liveTimer);
    try{
      const L = await api("/api/trader_live?address=" + addr);
      $("#liveAge") && ($("#liveAge").textContent = "updated " + new Date(L.fetched_at * 1000).toLocaleTimeString());
      $("#liveAcct").innerHTML = `<p class="hint" style="margin:0 0 8px">Account ${money(L.account_value)}, positions ${money(L.position_value)}, margin used ${money(L.margin_used)}.</p>`
        + (L.positions.length ? `<div class="scroll"><table><thead><tr><th>Position</th><th class="num">Size</th><th class="num">Entry → now</th>
          <th class="num">Since entry</th><th class="num">Unrealized</th><th class="num">Lev.</th><th class="num">Liq. distance</th></tr></thead>
          <tbody>${L.positions.map(p => `<tr><td><span class="${p.side}">${p.side}</span> ${esc(p.coin)}${p.binance ? "" : ' <span class="muted">not on Binance</span>'}</td>
          <td class="num">${money(p.value)}</td><td class="num">${px(p.entry)} → ${px(p.mark)}</td><td class="num">${signPct(p.move_pct)}</td>
          <td class="num"><span class="${p.upnl >= 0 ? "up" : "down"}">${money(p.upnl)}</span> <span class="muted">${p.roe_pct.toFixed(0)}% ROE</span></td>
          <td class="num">${p.leverage ? p.leverage + "×" : "–"}</td><td class="num">${p.liq_dist_pct == null ? "–" : p.liq_dist_pct.toFixed(1) + "%"}</td></tr>`).join("")}</tbody></table></div>`
          : '<p class="muted">No open positions right now.</p>');
    }catch(e){ $("#liveAcct").innerHTML = `<p class="muted">${esc(e.message)}</p>`; }
  };
  loadLive(); liveTimer = setInterval(loadLive, 10000);
  $("#renameBtn").onclick = () => { $("#renameForm").hidden = false; $("#renameInput").focus(); $("#renameInput").select(); };
  const saveName = async name => {
    try { await post("/api/nickname", {address: addr, name}); await loadNicknames(true);
          toast(name ? "Saved: " + name : "Nickname removed"); openTrader(addr); refresh(true); }
    catch(e){ toast(e.message) }
  };
  $("#renameForm").onsubmit = ev => { ev.preventDefault(); saveName($("#renameInput").value.trim()); };
  if ($("#renameClear")) $("#renameClear").onclick = () => saveName("");
  $("#followToggle").onclick = async () => {
    try{ await post(d.following ? "/api/unfollow" : "/api/follow", {address: addr}); toast(d.following ? "Unfollowed" : "Following " + short(addr)); openTrader(addr); refresh(true); }
    catch(e){ toast(e.message) }
  };
}
document.addEventListener("keydown", e => { if (e.key === "Escape") { $("#drawer").classList.remove("open"); clearInterval(liveTimer); stopTv(); } });

/* ---------- activity ---------- */
async function loadHealth(){
  const h = await api("/api/health");
  $("#health").innerHTML = `<ul class="reasons" style="color:var(--text);margin:0 0 12px">${h.diagnosis.map(x => "<li>" + esc(x) + "</li>").join("")}</ul>
    <div class="grid" style="gap:24px"><div><table><tbody>${h.funnel.map(([k, v]) => `<tr><td>${esc(k)}</td><td class="num"><b>${v.toLocaleString()}</b></td></tr>`).join("")}</tbody></table></div>
    <div><table><thead><tr><th>Why traders don't qualify</th><th class="num">Traders</th></tr></thead><tbody>
    ${h.why_not_qualified.length ? h.why_not_qualified.map(([k, v]) => `<tr><td>${esc(k)}</td><td class="num">${v}</td></tr>`).join("") : '<tr><td class="muted">Nobody scored yet</td><td></td></tr>'}</tbody></table>
    <p class="hint">Last 24 hours: ${h.last_24h.trade_alerts} trade alerts, ${Object.values(h.last_24h.opportunities).reduce((a, b) => a + b, 0)} opportunities, ${h.last_24h.alerts_sent} alerts sent.
    Live scan: ${h.live.coins || 0} coins, ${h.live.known_traders || 0} known traders.</p>
    <p class="hint">Database: ${esc(h.database.path)} (${h.database.mb} MB)</p></div></div>`;
}
/* ---------- lab: knowledge base, backtest, live signals ---------- */
const fmtP = p => Object.entries(p).map(([k, v]) => `${k}=${v}`).join(" ");
const st = s => s ? `${s.n ?? 0}${s.n >= 5 ? ` / ${signPct(s.mean_pct)} / ${Math.round(s.win_rate * 100)}%` : ""}` : "–";
/* ---------- setup stats screen: one setup, explained, every trade inspectable ---------- */
let SC = null, scTrade = null, scAll = false;
const sgnPct = (v, d = 2) => v == null ? "–" : (v >= 0 ? "+" : "") + v.toFixed(d) + "%";
const dshort = ms => new Date(ms).toLocaleDateString(undefined, {day: "numeric", month: "short"});
function axisY(lo, hi, H, T, B){ return v => T + (hi - v) / (hi - lo || 1) * (H - T - B); }
function scatterSvg(s){
  const tr = s.trades; if (!tr.length) return '<p class="muted">No trades.</p>';
  const W = 640, H = 200, L = 52, R = 10, T = 10, B = 24, t0 = s.first_t, t1 = s.last_t;
  const ys = tr.map(x => x.ret_pct), lo = Math.min(0, ...ys) * 1.08, hi = Math.max(0.05, ...ys) * 1.15;
  const X = t => L + (t - t0) / (t1 - t0 || 1) * (W - L - R), Y = axisY(lo, hi, H, T, B);
  const ticks = [...new Set([hi / 1.15, 0, s.avg_loss_pct, lo / 1.08].filter(v => v != null).map(v => +v.toFixed(2)))];
  return `<svg class="sc" viewBox="0 0 ${W} ${H}" role="img" aria-label="Every trade over time: result after fees">
    ${ticks.map(v => `<line x1="${L}" x2="${W - R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" stroke="var(--line)" ${v === 0 ? "" : 'stroke-dasharray="2 4"'}/><text x="${L - 6}" y="${(Y(v) + 4).toFixed(1)}" text-anchor="end" class="ax">${sgnPct(v, 1)}</text>`).join("")}
    <text x="${L}" y="${H - 6}" class="ax">${dshort(t0)}</text><text x="${W - R}" y="${H - 6}" text-anchor="end" class="ax">${dshort(t1)}</text>
    ${tr.map((x, i) => `<circle data-i="${i}" cx="${X(x.t).toFixed(1)}" cy="${Y(x.ret_pct).toFixed(1)}" r="${i === scTrade ? 6 : 3.6}" fill="${x.ret_pct > 0 ? "var(--long)" : "var(--short)"}" fill-opacity="${i === scTrade ? 1 : .8}" stroke="${i === scTrade ? "var(--text)" : "var(--raise)"}" stroke-width="${i === scTrade ? 2 : 1}" style="cursor:pointer"><title>${esc(x.coin)} · ${new Date(x.t).toLocaleString()} · ${x.why} · ${sgnPct(x.ret_pct)}</title></circle>`).join("")}</svg>`;
}
function histSvg2(s){
  const ys = s.trades.map(x => x.ret_pct); if (!ys.length) return "";
  const lo = Math.floor(Math.min(...ys)), hi = Math.ceil(Math.max(...ys)), w = Math.max(0.25, (hi - lo) / 18);
  const bins = []; for (let v = lo; v < hi + 1e-9; v += w) bins.push({lo: v, n: ys.filter(y => y >= v && y < v + w).length});
  const W = 400, H = 180, L = 8, B = 24, T = 18, m = Math.max(1, ...bins.map(b => b.n)), bw = (W - L * 2) / bins.length;
  return `<svg class="sc" viewBox="0 0 ${W} ${H}" role="img" aria-label="How trade results are distributed">
    ${bins.map((b, i) => { const h = b.n / m * (H - T - B), x = L + i * bw; return `<rect x="${(x + 1).toFixed(1)}" y="${(H - B - h).toFixed(1)}" width="${Math.max(1, bw - 2).toFixed(1)}" height="${h.toFixed(1)}" rx="2" fill="${b.lo + w / 2 > 0 ? "var(--long)" : "var(--short)"}" fill-opacity=".85"><title>${sgnPct(b.lo, 2)} to ${sgnPct(b.lo + w, 2)}: ${b.n} trades</title></rect>${b.n && b.n === m ? `<text x="${(x + bw / 2).toFixed(1)}" y="${(H - B - h - 5).toFixed(1)}" text-anchor="middle" class="ax">${b.n}</text>` : ""}`; }).join("")}
    <text x="${L}" y="${H - 6}" class="ax">${sgnPct(lo, 0)}</text><text x="${W / 2}" y="${H - 6}" text-anchor="middle" class="ax">result per trade</text><text x="${W - L}" y="${H - 6}" text-anchor="end" class="ax">${sgnPct(hi, 0)}</text></svg>`;
}
function cumSvg(s){
  const d = s.by_day; if (d.length < 2) return "";
  const W = 640, H = 180, L = 52, R = 10, T = 10, B = 24, vs = d.map(x => x.cum_pct), lo = Math.min(0, ...vs), hi = Math.max(0, ...vs);
  const X = i => L + i / (d.length - 1) * (W - L - R), Y = axisY(lo, hi, H, T, B), path = vs.map((v, i) => (i ? "L" : "M") + X(i).toFixed(1) + " " + Y(v).toFixed(1)).join(" ");
  return `<svg class="sc" viewBox="0 0 ${W} ${H}" role="img" aria-label="Running total of every trade's result">
    ${[...new Set([hi, 0, lo].map(v => Math.round(v) || 0))].map(v => `<line x1="${L}" x2="${W - R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" stroke="var(--line)" ${v === 0 ? "" : 'stroke-dasharray="2 4"'}/><text x="${L - 6}" y="${(Y(v) + 4).toFixed(1)}" text-anchor="end" class="ax">${sgnPct(v, 0)}</text>`).join("")}
    <path d="${path} L${X(d.length - 1).toFixed(1)} ${Y(0).toFixed(1)} L${X(0).toFixed(1)} ${Y(0).toFixed(1)} Z" fill="var(--long)" fill-opacity=".10"/>
    <path d="${path}" fill="none" stroke="var(--long)" stroke-width="2"/>
    ${d.map((x, i) => `<rect x="${(X(i) - (W - L - R) / d.length / 2).toFixed(1)}" y="${T}" width="${((W - L - R) / d.length).toFixed(1)}" height="${H - T - B}" fill="transparent"><title>${x.day}: ${x.trades} trades, day ${sgnPct(x.pct)}, total ${sgnPct(x.cum_pct)}</title></rect>`).join("")}
    <text x="${L}" y="${H - 6}" class="ax">${d[0].day}</text><text x="${W - R}" y="${H - 6}" text-anchor="end" class="ax">${d[d.length - 1].day}</text></svg>`;
}
function showcaseHtml(s){
  if (!s || !s.pattern) return "";
  const a = s.all || {}, h = s.holdout || {}, dsc = s.discovery || {}, n = s.trades.length, ex = s.exits || {};
  const win = s.avg_win_pct, loss = s.avg_loss_pct, be = win != null && loss != null ? Math.abs(loss) / (Math.abs(loss) + win) : null;
  const perLoss = win && loss ? Math.max(1, Math.round(Math.abs(loss) / win)) : null;
  const pTxt = a.p_day == null ? "–" : a.p_day < 0.001 ? "< 0.001" : a.p_day;
  const tile = (k, v, sub) => `<div><span>${k}</span><b>${v}</b>${sub ? `<span>${sub}</span>` : ""}</div>`;
  const pct = k => n ? Math.round((ex[k] || 0) / n * 100) : 0;
  const side = s.side === "LONG" ? "buy" : "sell short";
  const sorted = s.trades.map((x, i) => ({...x, i})).reverse(), rows = scAll ? sorted : sorted.slice(0, 25);
  return `<div class="show">
    <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
      <label class="muted" style="font-size:13px">Setup <select id="scPick">${(s.setups || []).map(x => `<option value="${x.name}" ${x.name === s.pattern ? "selected" : ""}>${esc(x.name.replace(/_/g, " "))} (${x.status})</option>`).join("")}</select></label>
      <h3 style="margin:0"><span class="${s.side}">${s.side}</span> ${esc(s.pattern.replace(/_/g, " "))} <span class="tag ${s.status === "active" ? "verified" : ""}">${esc(s.status)}</span></h3></div>
    <p class="how"><b>When it fires.</b> ${esc(s.rule)}. The candle also needs at least ${s.ratio}× the coin's usual 15-minute volume.<br>
      <b>How it trades.</b> ${side[0].toUpperCase() + side.slice(1)} at the next candle's open. Out at ${s.target_pct ? `<span class="up">${sgnPct(s.target_pct, 1)}</span> (take profit), ` : ""}<span class="down">−${s.stop_pct}%</span> (stop) or after ${s.hold_h}h, whichever comes first. Fees of 0.1% per trade are already taken off.<br>
      <b>Tested on.</b> ${s.coins} coins, ${s.first_t ? dshort(s.first_t) + " to " + dshort(s.last_t) : "no trades yet"}, every signal taken, one trade per coin at a time. Results are % of the position, before leverage.</p>
    <div class="stats">${tile("Trades", a.n ?? 0, `${a.per_day ?? 0} a day on ${s.coins_traded} coins`)}
      ${tile("Won", a.win_rate == null ? "–" : Math.round(a.win_rate * 100) + "%", be == null ? "" : `needs ${Math.round(be * 100)}% to break even`)}
      ${tile("Average trade", sgnPct(a.mean_pct, 3), "after fees, before leverage")}
      ${tile("Total", sgnPct(a.sum_pct, 1), "every trade added up, no compounding")}
      ${tile("Unseen days", h.n ? `${Math.round(h.win_rate * 100)}% won` : "–", h.n ? `${h.n} trades, ${sgnPct(h.mean_pct, 3)} avg. The search never saw these days.` : "")}
      ${tile("Luck check", `p ${pTxt}`, "chance a no-edge setup does this well")}</div>
    ${win != null && loss != null ? `<div class="read"><b>Read this first.</b> Wins are small and frequent, losses are rare and big: the average win is <span class="up">${sgnPct(win)}</span>, the average loss <span class="down">${sgnPct(loss)}</span>, so one loss wipes out about ${perLoss} wins. It made money because it won ${Math.round(a.win_rate * 100)}% of the time against the ${Math.round(be * 100)}% it needed. If live trading wins less than ${Math.round(be * 100)}%, it loses.</div>` : ""}
    <div class="exitbar" title="How the trades ended">${["target", "stop", "time"].filter(k => ex[k]).map(k => `<i class="${k}" style="flex:${ex[k]}">${k === "target" ? "Hit take profit" : k === "stop" ? "Stopped out" : "Closed at time limit"} ${pct(k)}%</i>`).join("")}</div>
    <div class="panes"><div><h4>Every trade <span class="muted" style="text-transform:none;letter-spacing:0">· each dot is one trade, click one to see it</span></h4>${scatterSvg(s)}
      <h4>Running total <span class="muted" style="text-transform:none;letter-spacing:0">· hover a day for its trades</span></h4>${cumSvg(s)}</div>
    <div><h4>How results spread</h4>${histSvg2(s)}
      <h4>Coins it traded most</h4><div class="scroll"><table class="mini"><thead><tr><th>Coin</th><th class="num">Trades</th><th class="num">Won</th><th class="num">Total</th></tr></thead><tbody>
      ${(s.by_coin || []).map(c => `<tr><td>${esc(c.coin)}</td><td class="num">${c.n}</td><td class="num">${Math.round(c.won * 100)}%</td><td class="num">${signPct(c.sum_pct)}</td></tr>`).join("")}</tbody></table></div></div></div>
    <div id="scDetail"></div>
    <h4>Trades <span class="muted" style="text-transform:none;letter-spacing:0">· newest first, click a row to see it on the chart</span></h4>
    <div class="scroll"><table class="mini"><thead><tr><th>When</th><th>Coin</th><th>How it ended</th><th class="num">Entry</th><th class="num">Exit</th><th class="num">Result</th></tr></thead><tbody>
      ${rows.map(x => `<tr data-i="${x.i}" class="pick ${x.i === scTrade ? "sel" : ""}"><td>${new Date(x.t).toLocaleString(undefined, {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"})}</td><td>${esc(x.coin)}</td><td>${x.why === "target" ? "take profit" : x.why === "stop" ? "stop" : "time limit"}</td><td class="num">${px(x.entry)}</td><td class="num">${px(x.exit)}</td><td class="num">${signPct(x.ret_pct)}</td></tr>`).join("")}</tbody></table></div>
    ${n > 25 ? `<button class="btn small" id="scMore" style="margin-top:8px">${scAll ? "Show the latest 25" : `Show all ${n}`}</button>` : ""}
    <p class="bands" style="margin-top:12px">Discovery (oldest 70% of days): ${dsc.n ?? 0} trades, ${sgnPct(dsc.mean_pct, 3)} avg. Unseen (newest 30%): ${h.n ?? 0} trades, ${sgnPct(h.mean_pct, 3)} avg. A setup that only works in the first half was fitted to noise.</p>
  </div>`;
}
function renderShowcase(){
  $("#showcase").innerHTML = showcaseHtml(SC);
  const pick = $("#scPick"); if (pick) pick.onchange = () => loadShowcase(pick.value);
  const more = $("#scMore"); if (more) more.onclick = () => { scAll = !scAll; renderShowcase(); };
  $("#showcase").querySelectorAll("[data-i]").forEach(el => el.addEventListener("click", () => showTrade(+el.dataset.i)));
  if (scTrade != null) showTrade(scTrade, true);
}
async function loadShowcase(name){
  $("#showcase").style.opacity = .5;
  try { SC = await api("/api/showcase?pattern=" + encodeURIComponent(name)); scTrade = null; scAll = false; renderShowcase(); }
  catch (e) { toast(e.message); } finally { $("#showcase").style.opacity = 1; }
}
async function showTrade(i, keep){
  const x = SC.trades[i]; if (!x) return;
  if (scTrade !== i || !keep) { scTrade = i; if (!keep) { renderShowcase(); return; } }
  const el = $("#scDetail"); if (!el) return;
  const sg = SC.side === "LONG" ? 1 : -1, stopPx = x.entry * (1 - sg * SC.stop_pct / 100), tgtPx = SC.target_pct ? x.entry * (1 + sg * SC.target_pct / 100) : null;
  const mins = Math.round((x.exit_t - x.t) / 60000), dur = mins >= 60 ? `${Math.floor(mins / 60)}h ${mins % 60}m` : `${mins}m`;
  el.innerHTML = `<div class="tradebox"><p style="margin:0 0 6px"><b>${esc(x.coin)}</b>, ${new Date(x.t).toLocaleString()}: the signal candle closed, EdgeLab ${SC.side === "LONG" ? "bought" : "sold short"} at <b>${px(x.entry)}</b> on the next open. ${x.why === "target" ? `Price reached the take profit at ${px(tgtPx)}` : x.why === "stop" ? `Price hit the stop at ${px(stopPx)}` : `Neither level was hit, so it closed at the ${SC.hold_h}h limit at ${px(x.exit)}`} after ${dur}. Result after fees: <b class="${x.ret_pct >= 0 ? "up" : "down"}">${sgnPct(x.ret_pct)}</b>.</p><div id="scChart"><p class="muted">Loading candles…</p></div></div>`;
  try {
    const d = await api(`/api/chart?coin=${encodeURIComponent(x.coin)}&tf=15m&since=${x.t - 8 * 3600000}&until=${x.exit_t + 3 * 3600000}`);
    d.signals = [{pattern: SC.pattern, side: SC.side, signal_t: x.t, entry_px: x.entry, stop_px: stopPx, target_px: tgtPx, exit_ts: x.exit_t, closed_ts: x.exit_t, exit_px: x.exit, ret_pct: x.ret_pct, status: "closed"}];
    const c = $("#scChart"); if (c) c.innerHTML = d.candles.length > 1 ? candleSvg(d) : '<p class="muted">Candles for that window are no longer stored.</p>';
  } catch (e) { const c = $("#scChart"); if (c) c.innerHTML = `<p class="muted">${esc(e.message)}</p>`; }
}
async function loadLab(){
  const d = await api("/api/lab");
  if (!SC) api("/api/showcase").then(s => { if (!SC && s && s.pattern) { SC = s; renderShowcase(); } }).catch(() => {});
  const g = d.goal, gb = g && g.best, gs = gb && (gb.live || gb.history);
  $("#goal").innerHTML = !g ? "" : `<p class="bands" style="font-size:14.5px;color:var(--text)"><b>Goal: ${esc(g.target)}.</b> ${g.achieved
    ? `<span class="up">Reached on the live record by ${esc(g.achieved_by.join(", "))}.</span>`
    : gs ? `Not reached. Best honest sizing so far: ${esc(gb.pattern.replace(/_/g, " "))} with ${gs.risk_pct}% margin at ${gs.leverage}x turns $${gs.start_usd} into $${gs.median_end_usd} in a typical week (bad week $${(gs.start_usd * gs.p10_multiple).toFixed(2)}, ruin ${Math.round(gs.chance_of_ruin * 100)}%), ${gb.live ? "measured on live signals" : "on history; live signals so far: " + gb.live_trades}. ${g.setups_tried} setups tried, re-tried daily.`
    : "Not enough data to size any setup yet."}</p>`;
  const rows = d.patterns.map(p => `<tr><td><b><span class="${p.side}">${p.side}</span> ${esc(p.name.replace(/_/g, " "))}</b><span class="muted" style="display:block;font-size:12.5px;white-space:normal;max-width:36ch">${esc(p.description)}</span></td>
    <td><span class="tag ${p.status === "active" ? "verified" : ""}">${esc(p.status)}</span><span class="muted" style="display:block;font-size:12px;white-space:normal;max-width:26ch">${esc(p.why || "")}</span></td>
    <td style="font-size:13px;white-space:normal;max-width:14ch">${esc(fmtP(p.params || {}))}</td>
    <td class="num">${st(p.history?.all)}</td><td class="num">${st(p.history?.holdout)}</td><td class="num">${st(p.live)}${p.live?.open ? ` <span class="muted">(+${p.live.open} open)</span>` : ""}</td></tr>`);
  $("#labTable").innerHTML = d.patterns.length ? `<div class="scroll"><table><thead><tr><th>Setup</th><th>Status</th><th>Parameters</th>
    <th class="num">Backtest: trades / avg / won</th><th class="num">Holdout</th><th class="num">Live</th></tr></thead><tbody>${rows.join("")}</tbody></table></div>`
    : '<p class="empty">Nothing measured yet. The daily setup search fills this in (or run "EdgeLab.exe mine").</p>';
  const sel = $("#btPattern");
  if (!sel.options.length) d.patterns.forEach(p => sel.add(new Option(p.name.replace(/_/g, " "), p.name)));
  $("#labSignals").innerHTML = d.signals.length ? `<p class="hint">${d.open} open, ${d.closed} closed. Every match is recorded, whatever the setup's status; only active ones alert.</p>
    <div class="scroll"><table><thead><tr><th>When</th><th>Setup</th><th>Coin</th><th>Side</th><th class="num">Entry</th><th class="num">Stop</th><th class="num">Target</th><th>Status</th><th class="num">Result</th></tr></thead><tbody>
    ${d.signals.map(s => `<tr class="row" data-coin="${esc(s.coin)}"><td data-ts="${s.ts}">${ago(s.ts)}</td><td>${esc(s.pattern.replace(/_/g, " "))}</td><td>${esc(s.coin)}</td><td class="${s.side}">${s.side}</td>
      <td class="num">${px(s.entry_px)}</td><td class="num">${px(s.stop_px)}</td><td class="num">${px(s.target_px)}</td><td>${esc(s.status)}</td><td class="num">${s.ret_pct == null ? "–" : signPct(s.ret_pct)}</td></tr>`).join("")}</tbody></table></div>`
    : '<p class="empty">No live signals yet. They appear within a minute of a 15m candle closing on a volume spike.</p>';
  const cs = $("#chCoin"), cur = cs.value, coins = [...new Set([...d.signals.map(s => s.coin), ...PAPER.map(p => p.coin)])].sort();
  if (coins.join() !== cs.dataset.coins) {
    cs.dataset.coins = coins.join();
    cs.innerHTML = '<option value="">pick a coin</option>' + coins.map(c => `<option>${esc(c)}</option>`).join("");
    cs.value = coins.includes(cur) ? cur : "";
  }
}
const statBox = (t, s) => `<div><span>${t}</span><b>${s.n ?? 0} trades</b><span>${s.n >= 5 ? `${s.mean_pct >= 0 ? "+" : ""}${s.mean_pct}% avg, ${Math.round(s.win_rate * 100)}% won, p=${s.p_day}` : "too few"}</span></div>`;
$("#btRun").onclick = async () => {
  const q = new URLSearchParams({pattern: $("#btPattern").value});
  for (const [k, id] of [["ratio", "#btRatio"], ["z", "#btZ"], ["hold", "#btHold"], ["stop", "#btStop"], ["target", "#btTarget"], ["days", "#btDays"]]) if ($(id).value) q.set(k, $(id).value);
  $("#btOut").innerHTML = '<p class="muted">Running…</p>';
  try {
    const r = await api("/api/backtest?" + q);
    const a = r.all || {};
    if (!a.n) { $("#btOut").innerHTML = '<p class="empty">No trades for these parameters.</p>'; return; }
    $("#btOut").innerHTML = `<p class="hint" style="margin-top:0">${esc(fmtP(r.params))} on ${r.coins} coins. ${a.per_day} trades a day, total ${a.sum_pct >= 0 ? "+" : ""}${a.sum_pct}%, worst trade ${a.worst_pct}%${a.ci95_pct ? `, 95% range of the average ${a.ci95_pct[0]}% to ${a.ci95_pct[1]}%` : ""}.</p>
      <div class="stats">${statBox("All", a)}${statBox("Discovery (oldest 70%)", r.discovery || {})}${statBox("Holdout (newest 30%)", r.holdout || {})}</div>
      ${curveSvg(r.by_day.map((x, i) => [i, x.cum_pct]))}
      <details><summary class="muted">By day</summary><div class="scroll"><table><thead><tr><th>Day</th><th class="num">Trades</th><th class="num">Day</th><th class="num">Cumulative</th></tr></thead>
      <tbody>${r.by_day.slice().reverse().map(x => `<tr><td>${x.day}</td><td class="num">${x.trades}</td><td class="num">${signPct(x.pct)}</td><td class="num">${signPct(x.cum_pct)}</td></tr>`).join("")}</tbody></table></div></details>`;
  } catch (e) { $("#btOut").innerHTML = `<p class="empty">${esc(e.message)}</p>`; }
};
$("#cpRun").onclick = async () => {
  const q = new URLSearchParams({pattern: $("#btPattern").value});
  for (const [k, id] of [["ratio", "#btRatio"], ["z", "#btZ"], ["hold", "#btHold"], ["stop", "#btStop"], ["target", "#btTarget"], ["risk", "#cpRisk"], ["leverage", "#cpLev"], ["start", "#cpStart"]]) if ($(id).value) q.set(k, $(id).value);
  $("#btOut").innerHTML = '<p class="muted">Running…</p>';
  try {
    const r = await api("/api/compound?" + q);
    if (!r.weeks) { $("#btOut").innerHTML = '<p class="empty">Too few trades to compound.</p>'; return; }
    const m = x => `${x.toFixed(2)}x ($${(r.start_usd * x).toFixed(2)})`;
    $("#btOut").innerHTML = `<p class="hint" style="margin-top:0">Taking every signal (${r.trades_per_week} a week) with ${r.risk_pct}% of the balance as margin at ${r.leverage}x, over ${r.weeks} rolling weeks of history, fees included, liquidation = margin lost.</p>
      <div class="stats"><div><span>Typical week</span><b>${m(r.median_multiple)}</b></div><div><span>Bad week (1 in 10)</span><b>${m(r.p10_multiple)}</b></div><div><span>Good week (1 in 10)</span><b>${m(r.p90_multiple)}</b></div>
      <div><span>Best week ever</span><b>${m(r.best_multiple)}</b></div><div><span>Chance of 10x</span><b>${Math.round(r.chance_of_10x * 100)}%</b></div><div><span>Chance of doubling</span><b>${Math.round(r.chance_of_doubling * 100)}%</b></div>
      <div><span>Chance of a losing week</span><b>${Math.round(r.chance_of_loss * 100)}%</b></div><div><span>Chance of ruin (−80%)</span><b>${Math.round(r.chance_of_ruin * 100)}%</b></div><div><span>Worst single trade</span><b>−${r.max_single_loss_pct_of_balance}% of balance</b></div></div>`;
  } catch (e) { $("#btOut").innerHTML = `<p class="empty">${esc(e.message)}</p>`; }
};
/* ---------- screener: any condition on the last closed candle, traded like the setups ---------- */
function parseConds(text){
  const out = {};
  for (const m of text.matchAll(/([a-z_0-9]+)\s*(>=|<=|==|!=|>|<)\s*([^\s,;]+)/gi)) out[m[1].toLowerCase()] = [m[2], m[3]];
  return out;
}
$("#scForm").onsubmit = () => { $("#scRun").click(); return false; };
$("#scRun").onclick = async () => {
  const cond = parseConds($("#scCond").value);
  if (!Object.keys(cond).length) { $("#scOut").innerHTML = '<p class="empty">Write at least one condition, e.g. rsi &lt; 30, ratio &gt;= 3.</p>'; return; }
  const q = new URLSearchParams({cond: JSON.stringify(cond), side: $("#scSide").value, hold: $("#scHold").value});
  for (const [k, id] of [["stop", "#scStop"], ["target", "#scTarget"], ["days", "#scDays"]]) if ($(id).value) q.set(k, $(id).value);
  $("#scOut").innerHTML = '<p class="muted">Screening…</p>';
  try {
    const r = await api("/api/screen?" + q), a = r.all || {}, p = r.params;
    const f = v => v == null ? "–" : typeof v === "string" ? esc(v) : v.toFixed(2);
    const now = r.matches_now.length ? `<div class="scroll"><table><thead><tr><th>Coin</th><th class="num">Close</th><th class="num">Volume ×</th><th class="num">RSI</th><th class="num">4h σ</th><th>Candle</th></tr></thead><tbody>
      ${r.matches_now.map(m => `<tr class="row" data-coin="${esc(m.coin)}"><td><b>${esc(m.coin)}</b></td><td class="num">${px(m.close)}</td><td class="num">${f(m.ratio)}</td><td class="num">${f(m.rsi)}</td><td class="num">${f(m.z4h)}</td><td data-ts="${m.t}">${ago(m.t)}</td></tr>`).join("")}</tbody></table></div>`
      : '<p class="muted">No coin’s last closed candle matches right now.</p>';
    $("#scOut").innerHTML = `<p class="hint" style="margin-top:0"><span class="${r.side}">${r.side}</span> when ${esc(r.conditions.join(" and "))}; hold ${p.hold / 4}h, stop ${p.stop}%${p.target ? `, target ${p.target}%` : ""}, on ${r.coins} coins. ${esc(r.caveat)}</p>
      <h2>Matching now (${r.matches_now.length})</h2>${now}
      <h2 style="margin-top:22px">How this rule traded in history</h2>
      ${a.n ? `<p class="bands">${a.per_day} trades a day, total ${a.sum_pct >= 0 ? "+" : ""}${a.sum_pct}%, worst trade ${a.worst_pct}%${a.ci95_pct ? `, 95% range of the average ${a.ci95_pct[0]}% to ${a.ci95_pct[1]}%` : ""}.</p>
        <div class="stats">${statBox("All", a)}${statBox("Discovery (oldest 70%)", r.discovery || {})}${statBox("Holdout (newest 30%)", r.holdout || {})}</div>${curveSvg((r.by_day || []).map((x, i) => [i, x.cum_pct]))}`
        : '<p class="empty">No historical trades for this condition.</p>'}`;
  } catch (e) { $("#scOut").innerHTML = `<p class="empty">${esc(e.message)}</p>`; }
};
/* ---------- signal chart: 15m candles with entries, stops, targets and exits drawn ---------- */
function candleSvg(d){
  const C = d.candles, S = d.signals, B = d.bar_ms, n = C.length;
  if (n < 2) return '<p class="muted">No 15m candles for this coin in that window.</p>';
  const cw = 6, L = 8, R = 70, T = 16, BT = 26, H = 280, W = L + n * cw + R;
  let lo = Math.min(...C.map(c => c[3])), hi = Math.max(...C.map(c => c[2]));
  for (const s of S) for (const v of [s.entry_px, s.stop_px, s.target_px, s.exit_px]) if (v != null) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
  const pad = (hi - lo) * 0.06 || 1; lo -= pad; hi += pad;
  const Y = p => (T + (hi - p) / (hi - lo) * (H - T - BT)).toFixed(1), t0 = C[0][0], last = C[n - 1][0] + B;
  const X = t => L + Math.min(Math.max(Math.round((t - t0) / B), 0), n - 1) * cw + cw / 2;
  let out = "", slots = {};
  for (let i = 0; i <= 4; i++) { const p = lo + (hi - lo) * i / 4, y = Y(p);
    out += `<line x1="${L}" x2="${W - R + 4}" y1="${y}" y2="${y}" stroke="var(--line)"/><text x="${W - R + 8}" y="${+y + 4}" font-size="11" fill="var(--muted)">${px(p)}</text>`; }
  for (let i = 0; i < n; i += 16) { const dt = new Date(C[i][0]), lbl = dt.getHours() === 0 ? dt.toLocaleDateString(undefined, {month: "short", day: "numeric"}) : dt.toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"});
    out += `<text x="${L + i * cw}" y="${H - 8}" font-size="11" fill="var(--muted)">${lbl}</text>`; }
  for (let i = 0; i < n; i++) { const [t, o, h, l, c] = C[i], x = L + i * cw + cw / 2, col = c >= o ? "var(--long)" : "var(--short)";
    out += `<line x1="${x}" x2="${x}" y1="${Y(h)}" y2="${Y(l)}" stroke="${col}"/><rect x="${x - 2}" y="${Y(Math.max(o, c))}" width="4" height="${Math.max(1, Math.abs(Y(o) - Y(c))).toFixed(1)}" fill="${col}"/>`; }
  for (const s of S) {
    const xe = X(s.signal_t + B), xx = X(s.closed_ts || Math.min(s.exit_ts, last)), ye = Y(s.entry_px), col = s.side === "LONG" ? "var(--long)" : "var(--short)";
    const name = esc(s.pattern.replace(/_/g, " ")), res = s.ret_pct == null ? "open" : `${s.ret_pct >= 0 ? "+" : ""}${s.ret_pct.toFixed(2)}%`;
    const k = Math.round(xe / 90) + s.side, dy = 12 * ((slots[k] = (slots[k] || 0) + 1) - 1);   // signals close together: stack their labels
    out += `<g><title>${s.side} ${name}: entry ${px(s.entry_px)}, stop ${px(s.stop_px)}${s.target_px ? `, target ${px(s.target_px)}` : ""}, ${res}</title>
      <line x1="${xe}" x2="${xx}" y1="${Y(s.stop_px)}" y2="${Y(s.stop_px)}" stroke="var(--short)" stroke-dasharray="4 3"/>
      ${s.target_px ? `<line x1="${xe}" x2="${xx}" y1="${Y(s.target_px)}" y2="${Y(s.target_px)}" stroke="var(--long)" stroke-dasharray="4 3"/>` : ""}
      <line x1="${xe}" x2="${xx}" y1="${ye}" y2="${ye}" stroke="${col}" stroke-dasharray="1 3" opacity=".8"/>
      ${s.side === "LONG" ? `<path d="M${xe} ${+ye + 3} l5 8 h-10 z" fill="${col}"/>` : `<path d="M${xe} ${+ye - 3} l5 -8 h-10 z" fill="${col}"/>`}
      <text x="${xe + 7}" y="${+ye + (s.side === "LONG" ? 12 + dy : -6 - dy)}" font-size="11" fill="${col}">${name}</text>
      ${s.exit_px != null ? `<circle cx="${xx}" cy="${Y(s.exit_px)}" r="4.5" fill="${s.ret_pct >= 0 ? "var(--long)" : "var(--short)"}" stroke="var(--ink)" stroke-width="1.5"/>
        <text x="${xx + 7}" y="${+Y(s.exit_px) + 4}" font-size="11" font-weight="600" fill="${s.ret_pct >= 0 ? "var(--long)" : "var(--short)"}">${res}</text>` : ""}</g>`;
  }
  return `<div class="scroll" id="chartScroll"><svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="15m candles with signals, newest on the right">${out}</svg></div>
    <p class="bands">Triangle: entry, at the candle after the signal. Dashed coral: stop. Dashed green: take-profit. Dotted: entry price while the trade is on. Dot: exit, labelled with the result after fees. Swipe or scroll sideways for earlier candles.</p>`;
}
async function showChart(){
  const coin = $("#chCoin").value;
  if (!coin) { $("#labChart").innerHTML = ""; return; }
  $("#labChart").innerHTML = '<p class="muted">Loading…</p>';
  try {
    const d = await api(`/api/chart?coin=${encodeURIComponent(coin)}&days=${$("#chDays").value}`);
    if ($("#chCoin").value !== coin) return;
    $("#labChart").innerHTML = candleSvg(d);
    requestAnimationFrame(() => { const sc = $("#chartScroll"); if (sc) sc.scrollLeft = sc.scrollWidth; });   // newest candles first
  } catch (e) { $("#labChart").innerHTML = `<p class="empty">${esc(e.message)}</p>`; }
}
$("#chCoin").onchange = $("#chDays").onchange = showChart;
const pickCoin = e => { const tr = e.target.closest("tr[data-coin]"); if (!tr) return;
  const cs = $("#chCoin"); if (![...cs.options].some(o => o.value === tr.dataset.coin)) cs.add(new Option(tr.dataset.coin));
  cs.value = tr.dataset.coin; showChart(); $("#labChart").scrollIntoView({behavior: "smooth", block: "nearest"}); };
$("#labSignals").onclick = $("#scOut").onclick = pickCoin;
const LOGLINE = /^(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d),\d+ (\S+) (INFO|WARNING|ERROR) (.*)$/;
let logStuck = false;
async function loadConsole(){
  const lines = await api("/api/log?n=400");
  const rows = [];
  for (const raw of lines){
    const m = LOGLINE.exec(raw);
    const r = m ? {t: m[2], who: m[3].replace(/^edgelab\./, ""), lvl: m[4][0], msg: m[5]} : {t: "", who: "", lvl: "I", msg: raw};
    const key = r.who + "|" + r.msg.replace(/\d+/g, "#").slice(0, 60);           // same job, different numbers = one line
    const last = rows[rows.length - 1];
    if (last && last.key === key){ last.n++; last.t = r.t; last.msg = r.msg; } else rows.push({...r, key, n: 1});
  }
  const el = $("#console"), atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
  el.innerHTML = rows.map(r => `<span class="t">${esc(r.t)}</span> <span class="m">${esc(r.who.padEnd(12))}</span> <span class="${r.lvl === "W" ? "W" : r.lvl === "E" ? "E" : ""}">${esc(r.msg)}</span>${r.n > 1 ? ` <span class="n">×${r.n}</span>` : ""}`).join("\n")
    || "No log yet. The daemon writes data/daemon.log as it works.";
  if (atBottom || !logStuck) el.scrollTop = el.scrollHeight;
  logStuck = !atBottom;
}
async function loadActivity(){
  loadHealth().catch(() => {});
  loadConsole().catch(() => {});
  const ev = await api("/api/events?kind=system");
  $("#activity").innerHTML = ev.length ? ev.map(e => `<li class="alert"><p style="font-size:16px">${esc(e.text)}</p>
    <div class="meta"><span data-ts="${e.ts}">${ago(e.ts)}</span></div></li>`).join("")
    : '<li class="empty">Nothing yet. Summaries of each job appear here as EdgeLab works.</li>';
}

/* ---------- refresh loop: calm, every 5 s; the trader list every 30 s ---------- */
let lastTraders = 0;
let OVP = Promise.resolve();   // the overview in flight: other loads fetch alongside it and only wait for it to render
async function refresh(force){
  OVP = Promise.all([loadOverview(), loadNicknames()]);
  try{
    const jobs = [loadAlerts()];
    if (view === "signals") jobs.push(loadOpportunities(lastOverview).catch(e => console.warn(e)).then(() => loadSignals().catch(e => console.warn("signals", e))));   // the list shows even if a card fails
    await Promise.all(jobs);
    if (view === "following") await loadWatchlist();
    if (view === "markets") await loadMarkets();
    if (view === "traders" && (force || Date.now() - lastTraders > 30000)) { await loadTraders(); lastTraders = Date.now(); }
    if (view === "activity") await loadActivity();
    if (view === "changelog" && (force || !$("#clog").dataset.v)) { $("#clog").innerHTML = (await api("/api/changelog")).html; $("#clog").dataset.v = 1; }
    if (view === "lab" && (force || Date.now() - lastTraders > 30000)) { await loadLab(); lastTraders = Date.now(); }
  }catch(e){ /* status line already reports connection problems */ }
  await OVP;
  document.querySelectorAll("[data-ts]").forEach(s => s.textContent = ago(+s.dataset.ts));
}
refresh(true);
setInterval(() => { if (!document.hidden) refresh(); }, 5000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
setInterval(() => { if (view === "graph" && !document.hidden && Date.now() - (G.polled || 0) >= gPoll() - 100) { G.polled = Date.now(); loadGraph(); } }, 1000);   // the Graph moves with the tape
</script>
</body>
</html>
"""

from .graph_html import CSS as _GCSS, HTML as _GHTML, JS as _GJS
PAGE = PAGE.replace("__GRAPH_CSS__", _GCSS).replace("__GRAPH_HTML__", _GHTML).replace("__GRAPH_JS__", _GJS)
