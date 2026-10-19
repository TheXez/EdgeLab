# EdgeLab changelog

Newest first. Each release has a number and a name; the number is what the header shows next to "EdgeLab",
so you can always tell which release the website is running. When a change ships, add it under a new number
here and bump `__version__` in `edgelab/__init__.py`.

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
