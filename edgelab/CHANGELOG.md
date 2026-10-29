# EdgeLab changelog

Newest first. Each release has a number and a name; the number is what the header shows next to "EdgeLab",
so you can always tell which release the website is running. When a change ships, add it under a new number
here and bump `__version__` in `edgelab/__init__.py`.

## 0.5.3 — Top signals only · 2026-10-29

- **Only top signals (80+) are shown by default** in Classic and the Deck. Everything below 80 sits in a collapsed "Research" section, clearly marked as not trade calls. "Closed recently" lists top signals only.
- Why: since the new score, copies scoring 80+ won 72% at +0.92% a trade; those below 80 won 41% at −0.23%. The list felt mostly losing because the weak signals far outnumbered the good ones.
- Fix: a test that depended on the time of day could block server updates.

## 0.5.2 — New EL Signals, in test · 2026-10-25

- **Consensus shorts (EL Signal, testing):** when 3+ traders with a proven recent copy record turn net short the same coin, EdgeLab shorts it for 24 hours. Research: +2.6% average, 70% won over 7 weeks, while random shorts on the same coins lost and BTC rose.
- **Funding-fade basket (EL Signal, testing):** every 3 days, among the 100 most liquid coins, long the 20 with the most negative funding and short the 20 with the most positive. Research: settings like these stayed profitable on an unseen year (Sharpe 1.5–2.0), though the exact pick did not pass. Shown as one basket panel.
- **Both are forward-tested live** at score 70 and don't alert. Each moves to 85 and starts alerting on its own once 30+ live results average above +0.3% and stay steady.
- Momentum across coins was also tested and failed the unseen year, so it was not added.

## 0.5.1 — EL Signals and Trader Signals · 2026-10-25

- **Two signal tabs:** EL Signals (EdgeLab's own volume setups) and Trader Signals (copies of top traders), in Classic's tab bar and as a switch on the Deck's Signals column. Each has its own list, closed trades and sources.
- **Walk-forward tuning of EdgeLab's own setups:** about 5,000 settings each for all 13 testable setups, picked on Oct 2024 – Oct 2025 and judged on the unseen Oct 2025 – Oct 2026. None passed (average > +0.05% after fees, steady across days, not carried by a few big days), so EL Signals are shown for research and don't alert. The tab says so.
- Fix: the highlighted tab in Classic now follows your click.

## 0.5.0 — Scores that mean winning · 2026-10-23

- **New trader-copy score**, built only on what predicted winning copies in a walk-forward test (traders judged on their past, then measured on Sep–Oct): the trader's last 60 days of results after fees (up to +30, down to −30), how long they hold (+10 for hours, −25 under 15 minutes), a fresh entry (−20 if late), and no shorts while BTC trends up (−15). In that test, copies scoring 80+ won 72% and averaged +3.4%; copies scoring 50 or less won 49% and averaged +0.2%.
- **No more points** for other top traders agreeing, position size, the trader's record on that coin, market-context patterns or live evidence: none of them predicted results. They are still shown and graded.
- **Volume setups never reach the top tier:** over 2 years of history almost none made money after fees. Hammer bounce and trend-matched momentum show at 70, the rest at 45; none alert.
- Open signals are re-scored once on the new scale.

## 0.4.11 — Scan fix · 2026-10-23

- **Fix: the volume-setup scan crashed** whenever a setup had 1 to 4 closed live signals (its alert text asked for an average that doesn't exist yet), which stopped that candle's scan for the remaining coins. It happened at least 7 times since Oct 22.

## 0.4.10 — Kronos, recorded only · 2026-10-23

- **Kronos forecast on trader-copy alerts:** every new copy alert gets Kronos's 4-hour price forecast (open-source candlestick model, github.com/shiyu-coder/Kronos, MIT), shown on the card as "recorded only". It does **not** change any score.
- **Graded like the other signs:** "Does the evidence help?" gains a Kronos row comparing copies where it agreed with the trader against copies where it didn't.
- Why recorded only: an offline test on ~12,000 moments since Aug 2025 found Kronos loses money on its own after fees and doesn't help the volume setups, but copies did better when it agreed (+1.20% vs +0.65%), not yet statistically solid.

## 0.4.9 — Honest alert prices · 2026-10-22

- **Fix: trader-copy alerts are priced at the live price.** The price recorded when an alert fired came from the last stored market snapshot, which for some coins was hours old; copies then looked up to 15% better (or worse) than a real copier could have done. Alerts now use the live trade stream, or no price at all rather than a stale one. Copy results recorded before this version are unreliable.
- **Research export** (`/api/research`): every closed signal with the conditions when it fired, for winner/loser analysis.

## 0.4.8 — Snappier · 2026-10-21

- **No more hourly slowdowns:** the hourly re-score rebuilt and re-labeled all ~580,000 trades from gigabytes of minute candles, which slowed the whole site for several minutes each hour. It now rebuilds only traders whose history changed, and everything once a day.
- **Old-candle cleanup** works coin by coin through the index instead of scanning the whole candle table.
- **Pages paint sooner:** data requests go out together instead of one after another, and web fonts no longer hold up the first paint.

## 0.4.7 — Connection quality · 2026-10-20

- **Connection quality next to Online** in Classic and the Deck: the round trip to the server in milliseconds, the median of the last 5 checks (every 10 seconds). Green under 150 ms, amber under 400 ms, red above that or when a check fails. Hover it for details.

## 0.4.6 — Faster charts · 2026-10-20

- **Charts open faster in the Deck:** the chart library loads while the page is idle and alongside the chart data, and a chart you reopen within 10 seconds comes from memory.
- **1h and 4h charts for every coin:** they are built from the 15-minute candles every coin has; before, coins EdgeLab doesn't follow closely showed almost nothing at 1h and 4h.
- **Classic header:** Online/Offline sits next to the version instead of on its own line; what EdgeLab is doing right now is in the data line on the Signals tab.
- **No duplicate signal cards:** a trader adding to the same position no longer creates a second card.
- **Health:** requests slower than 1.5 seconds are written to the log, so slow spots can be traced.

## 0.4.5 — Paper trades you can study · 2026-10-20

- **Paper trades are easy to find and open:** a "My paper trades" section sits right under the top signals in both Classic and the Deck. Tap any row to open the trade with its chart (Classic) or its details (Deck).
- **Everything is saved when you take one:** the score and checks, the trade plan, the live evidence when the signal fired and again when you clicked, the market regime, minutes since the signal, how far price had already moved, and the coin's market (1h and 24h change, open interest, funding, taker flow, top traders).
- **Winners vs losers:** once 4 or more paper trades have closed, the section compares what your winners had against your losers, by measure, by source and by market regime.

## 0.4.4 — Graph on Android · 2026-10-20

- **Graph on phones:** new data every 5 seconds instead of 2 (the animation keeps running in between), the volume map rebuilt only when it is on screen, more moving dots now that they are cheap to draw, and the animation can no longer stop after one bad frame.
- **Frame-rate readout on phones:** the Graph's status line says how many frames a second your phone is drawing.
- **Deck:** the details chart stops downloading and redrawing while its column is hidden.

## 0.4.3 — One Signals tab in Classic · 2026-10-20

- **Classic: Signals and Opportunities are one tab.** Each signal card now also holds why it scores what it does, the trade plan, the risks and Ask Claude. Your paper trades, what closed recently with the alert record, and the live market follow below.
- **The faster Graph from 0.4.2 applies to Classic too** (they share the same map).
- **Fix:** one broken card can no longer keep the whole list from showing.

## 0.4.2 — Lighter Deck · 2026-10-20

- **Graph runs smoothly on phones:** no blur glows on touch devices, 30 frames a second, fewer moving dots drawn in a few batches, a Neural layout that settles instead of moving forever, and the volume map rebuilt every 6 seconds instead of every 2.
- **Deck: one Signals tab** instead of Now, Signals and Focus. It lists the open signals best first with their evidence, then what closed recently. Tapping a signal opens its details beside the list, or full screen with a back button on a phone.
- **"Does the evidence help?"** moved to the Lab column.

## 0.4.1 — Hardening · 2026-10-20

- **Faster:** pages and data are compressed (about 3x smaller), finished-trade summaries are cached for a minute, the slowest database query went from about 0.6 s to milliseconds, and the pages stop polling while the tab is hidden.
- **Steadier live feed:** trader alerts and their network checks run on their own thread, so they never stall the live trade stream; the money-rotation and spike tracking keep running when nobody has the Graph open.
- **Safer:** Telegram and WhatsApp keys can no longer end up in the log, backtests run one at a time, bad requests get clear errors, the site can't be framed by other pages, and the chart library is checked against a known fingerprint.
- **Phones and wide screens:** tables no longer cut numbers off on phones, the Deck's Classic button fits, larger tap targets, tap a volume-map tile for its details, and Classic is centered on wide screens.
- **Small fixes:** dark scrollbars and form controls in Classic, notifications can't break the Activity tab on Android, the chart's live dot has its colour in the Deck.

## 0.4.0 — Signals · 2026-10-20

- **Signals tab** (first tab in Classic, rail button in the Deck): volume setups and top-trader copies in one ranked list, each with entry, stop, target, leverage, when it closes, how often it won before, and the live evidence around it.
- **Live evidence on every signal:** open interest, money rotating in or out, top traders' positions, funding, order book depth, Hyperliquid vs Binance price, and taker flow. Each sign that agrees adds 5 points, each one against takes 5 away.
- **"Does the evidence help?"** grades each sign on closed signals, so useless ones show up as noise.
- **Six new setups** backtested on Binance history: four on open interest (new longs, new shorts, flush bounce, squeeze fade) and two on Hyperliquid leading Binance.
- **Market regime filter:** BTC trending up, down or chopping. A setup that lost in the current regime stays quiet.
- **Setups switch themselves off** when their last 30 live signals lose money, and come back when they recover.
- **Alerts for the top tier only** (score 80+), with the evidence in the message.
- **Graph tab:** the rotation strip is now "Money switching coins", with a plain explanation, coin names on the spike pins, a dollar scale and time ticks.

## 0.3.8 — Changelog tab · 2026-10-20

- **Changelog is now a tab** in Classic (next to Activity) and in the Deck rail ("Changes"); clicking the version in the header opens it.
- **Fix:** bold text and code in the changelog showed as boxes, and the intro paragraph broke across lines.

## 0.3.7 — Leveraged ROI · 2026-10-20

- **ROI now includes leverage** on every opportunity card, the Deck feed and focus panel, paper trades and the position viewer. It uses the trader's own leverage when EdgeLab can see their position, otherwise the plan's leverage (the stop costs about half the margin). The raw price move is shown underneath, e.g. "move +0.50% × 17x".

## 0.3.6 — Money map · 2026-10-20

- **Graph tab: live money map.** Every coin as a node, animated arcs showing wallets selling one coin and buying another within the window, volume spikes pulsing on any coin, side panels (Spiking now, Leaving, Entering, Top routes), a per-minute rotation strip, and a volume treemap.
- **Ring / Neural layout toggle** on the money map; labels no longer overlap; spikes show their peak and age.
- **Lab stats screen.** Pick any setup, read what it does in plain words, see wins vs losses, how trades ended, per-coin results, and click any trade to see its candles.
- **Honest compounding.** Signals that fire on many coins at once now share one slice of the account; the goal estimate dropped from an inflated $242 to about $13 a typical week.
- **24h volume vs 7-day average** on every open position.
- **"Collecting data since … · studying … GB"** line on both dashboards.
- **Volume-setup scan on its own thread,** so long jobs and restarts no longer hold signals back.
- **Trader ranking fix:** Hyperliquid account ROI only counts from $1,000 of account value; win rate counts as its lower bound.
- **Truth Social watcher** also alerts on contract addresses in a post.
- **Fixes:** favicon, mark price on coins without a snapshot, sideways scrolling on phones, timeline axis labels, Deck phone bar.
- **This changelog page.**

## 0.3.5 — Live on the server · 2026-10-19

- **Runs 24/7 on the Hetzner server** at jads.gg/edgelab behind a login; every push to GitHub goes live within 2 minutes after the tests pass.
- **EdgeLab Deck,** an alternative layout (live tape, Now / Focus / Evidence columns, log tray), with a Graphite palette; Classic uses it too.
- **Paper trades:** "Take this position" opens a paper copy that closes when the trader closes, with a TradingView chart (1m to 4h, Bollinger bands, live price dot).
- **Opportunity cards** in a position style with the checks behind the score, a one-line plan, and whether a backtested volume setup fits the entry.
- **Volume lab:** 13 volume-spike setups backtested daily, forward-tested live, a goal routine, screener, and charts of every signal.
- **Honest grading:** alerts are scored by what a copier gets (alert price, after fees), and a losing side pauses its alerts.
- **Live log console,** Online/Offline status, faster refreshes.

## 0.3.4 — Alerts, watchers and reliability · 2026-10-14

- The starting point before this round of work: trader discovery and scoring, pattern mining, opportunity alerts, Telegram/WhatsApp/desktop alerts, Truth Social and pump.fun watchers.
