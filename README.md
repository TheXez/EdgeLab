# EdgeLab

A local, read-only research tool for Hyperliquid perpetual futures. It finds traders whose results are statistically real (not luck, not martingale), labels the market context of every trade they take, mines the contexts where they consistently make money, validates those patterns on data the search never saw, and keeps re-checking them as markets change. It answers one question before you take a trade: **have skilled traders historically made money in this exact situation, and how sure are we?**

Claude can operate the whole thing through MCP: run jobs, query the database, check setups, and keep notes in its journal.

It never places trades and never touches keys. Every number it reports is a historical statistic with a confidence interval, not a guarantee.

---

## 1. Get EdgeLab.exe (Windows)

**Option A — build it on your PC (about 5 minutes, once):**
1. Install Python 3.10+ from python.org and tick **"Add python.exe to PATH"**. Python is only needed to build; the finished exe runs without it.
2. Unzip this folder and double-click **`build_exe.bat`**. It installs dependencies, runs the tests, and packages everything.
3. Your app is in `dist\EdgeLab\`. Move that whole folder anywhere (e.g. `C:\EdgeLab`) and double-click **`EdgeLab.exe`**.

**Option B — let GitHub build it (no Python on your PC):** push this folder to a GitHub repo, open the **Actions** tab, run **"Build EdgeLab.exe"**, and download the `EdgeLab-windows` artifact. The workflow also runs the tests and the demo on Windows before packaging.

Keep `EdgeLab.exe` together with its `_internal` folder; the exe needs it. Your database and logs live in a `data` folder next to the exe (settings in `config.json` beside it). Copy both along if you move the app. Re-running `build_exe.bat` preserves them if you run EdgeLab from `dist\EdgeLab`.

Windows SmartScreen may warn about an unrecognized app the first time, since it's unsigned: click **More info → Run anyway**. Some antivirus tools also flag PyInstaller builds; add an exception for the EdgeLab folder if needed.

**Tray icon:** while EdgeLab runs, its icon sits in the Windows notification area (the up-arrow next to the clock; drag it onto the taskbar to keep it visible). Left-click opens the dashboard; right-click shows what it's doing and lets you pause or resume alerts, restart, or quit EdgeLab.

**Updates without rebuilding.** The exe contains Python and the libraries; EdgeLab's own code lives as plain files in the `app\edgelab` folder next to it, and the exe loads it from there. To install an update: unzip it, double-click **`update.bat`**. It stops EdgeLab, copies in the new code, and starts it again in a few seconds; your data and settings are untouched. The version shows next to the EdgeLab name on the dashboard. A rebuild (`build_exe.bat`) is only needed when an update adds a new library; such updates say so, and if one is installed without rebuilding, EdgeLab keeps running the previous version and tells you (dashboard health report and launcher window).

**Rebuilding:** EdgeLab must be closed first (including the copy Claude Desktop keeps running), or Windows refuses to replace its files ("Access is denied ... VCRUNTIME140.dll"). `build_exe.bat` detects this and offers to close it; restart Claude Desktop after the build.

**Using it:** double-click `EdgeLab.exe`. It starts EdgeLab in the background and opens the dashboard in your browser (http://127.0.0.1:8765, visible only on your PC). It keeps running after you close the black window. Double-click again to reopen the dashboard, press S to stop it, or M for the text menu (demo, connect Claude, and so on). Everything below also works from a terminal as `EdgeLab.exe <command>`.

**Running from source instead** (Mac/Linux, or for development):
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m unittest discover tests
python -m edgelab            # same menu; or python -m edgelab <command>
```

## 2. Prove it works: the demo

Menu option 1, or `EdgeLab.exe demo`.

This builds a synthetic market with one planted edge (long after a 24h flush, European session) and 57 traders: 8 skilled, 5 martingale (96% win rate, hidden tail risk), 40 random, 3 lucky, 1 market maker. The expected result, which you should see: all 8 skilled traders verified, every martingale trader rejected despite the win rate, one independent edge found (the planted one, with its ~38 restatements grouped as aliases), and `SUPPORTIVE` vs `NO CLEAR EDGE` on the two checks. Worth running before trusting anything on live data.

## 3. First live run

```bash
EdgeLab.exe discover            # shortlist traders from the Hyperliquid leaderboard
EdgeLab.exe backfill --limit 40 # download their fills (repeat; ~1 req/sec)
EdgeLab.exe market              # candles + funding for traded coins
EdgeLab.exe rebuild             # trades -> context labels -> trader scores
EdgeLab.exe traders --tier all  # see who passed and why others didn't
EdgeLab.exe mine                # discover -> FDR -> holdout -> decay check
EdgeLab.exe patterns
EdgeLab.exe check BTC long      # the check mark, using the live context
```

Expect the first mining run to find few or no patterns. That's normal: you need a few hundred traders backfilled and enough verified ones before the statistics have power. Let the daemon run.

## 4. Autonomous mode: opportunities and alerts

**Trader histories download continuously**, as fast as Hyperliquid's rate limit allows (EdgeLab budgets by the exchange's own request-weight rules and keeps a reserve so live alerts are never delayed). Every 25 new traders are scored immediately, and the status line shows progress ("History downloaded for 120 of 551 traders"). A first full pass over ~550 traders takes roughly 2 to 3 hours; after that, each trader is refreshed every 3 hours.

**Faster data (optional, paid).** Hyperliquid's free API allows 1,200 request-weight per minute per IP, which caps how fast histories download. To make the most of it, EdgeLab downloads 90 days of history per trader and skips leaderboard accounts that trade their balance more than 300 times a month (market makers, which would be excluded anyway). GoldRush (goldrush.dev) offers a drop-in replacement with no rate limits that also serves fills beyond Hyperliquid's 10,000-per-wallet history limit. With a key (menu option "Faster data", or `EdgeLab.exe goldrush-setup`; it tests the key before saving), EdgeLab routes all requests through GoldRush, downloads with 4 parallel workers, and removes the 10-trader cap on instant alerts. Restart EdgeLab after setting it. Leave the key empty to stay on the free API. Check GoldRush's pricing page for current costs.

**Health report.** The Activity tab opens with "How EdgeLab is doing": the funnel from leaderboard list to verified traders, the most common reasons traders don't qualify, live-scan coverage, opportunities in the last 24 hours, and a plain-language diagnosis. Also available as `EdgeLab.exe health` and as the `health` tool for Claude.

**Trader tiers.** Verified traders passed every check. Promising traders are profitable in dollars, consistent across both halves of their history, free of risky behavior, and show some statistical evidence (q ≤ 0.25), but aren't proven yet; they are watched, and their opportunities alert only at a higher score (75+) and are labeled as unproven. Traders need 25 trades over 14 days to be scored at all and 50 over 30 days to be verified.

**If something goes wrong,** EdgeLab logs the error to `data\daemon.log`, notes it in the Activity tab, and restarts itself after 10 seconds.

**Every opportunity comes with a trade plan and risks.** The plan is derived from the trader's own history (on that coin if they have 15+ trades there, otherwise all coins): a stop just beyond how far their winning trades usually went against them first, a target at their typical winning move, the reward-to-risk ratio measured from today's price (where you'd actually enter), their typical holding time, and the position size that risks 1% of your account. Risks flag their leverage and liquidation distance, funding working against the trade, a late entry, poor reward-to-risk, or a thin sample.

**WhatsApp alerts (optional), only for opportunities scoring 85+.** Set up with menu option "WhatsApp alerts" or `EdgeLab.exe whatsapp-setup` (it sends a test message before saving). Two ways to deliver: CallMeBot (free personal-use relay; message text passes through their service) or the local bridge that WhatsApp MCP servers run (messages stay on your PC; it uses WhatsApp Web's unofficial protocol, which carries a small risk of account restriction). Each alert includes the reasons, trade plan and risks; you also get the exit when that trader closes, and Claude's take if Claude analysis is on. At most 4 per hour; the threshold is `whatsapp.min_score` in config.json. If your WhatsApp MCP's pairing page also uses port 8765, change EdgeLab's `dashboard_port`.

**Claude's assessment (optional).** With your own Anthropic API key (menu option "Claude analysis", or `EdgeLab.exe claude-setup`), Claude reviews every alerted opportunity (and any scoring 65+) and writes a short verdict: take, consider or skip, the reasoning from the numbers, what would invalidate the trade, and the main risk. It appears on the opportunity, is sent to Telegram if set up, and any opportunity has an "Ask Claude" button. Usage is billed to your Anthropic account; at most 12 automatic assessments per hour by default. In Claude Desktop, the `explain_opportunity` and `trader_profile` tools let Claude pull the same information when you chat.

**Nicknames.** Open any trader and click "Add nickname" (or "Rename") to name the wallet, up to 40 characters. The name is used everywhere: dashboard, desktop/Telegram/WhatsApp alerts, and what Claude sees (Claude can also set one with the `set_nickname` tool). Without a nickname, wallets show their Hyperliquid leaderboard name or a short address. Remove a nickname from the same panel.

**Trader profiles are live.** Opening any trader (followed or not) fetches their account from Hyperliquid and refreshes it every 10 seconds: account value, margin used, and every open position with entry, current price, unrealized PnL, return on equity, leverage and liquidation distance. Below that: their long vs short results, per-coin record, how far their winners typically go against them, and typical holding time.

**Live market scan.** EdgeLab streams every trade on every coin that trades on both Hyperliquid and Binance USDT-M (up to 200 coins) and checks the buyer and seller of each trade against the traders it knows are good (verified, near-verified, auto-watched and followed). When one of them trades anywhere, it fetches that trader's latest fills within a few seconds, works out exactly what they did (opened, added, reduced, closed) and scores it. The Opportunities view shows this live: how many trades per minute are being scanned and which known traders were active in the last 10 minutes. Traders are re-scored every hour, so newly qualifying traders join the scan quickly.

Once running, EdgeLab works on its own. After every scoring cycle it picks the top 30 traders by its ranking and watches them (verified traders first; until enough are verified, it fills the list with near-verified traders and then with profitable traders who just don't have enough history yet; unverified traders never trigger alerts, only dashboard entries). When a watched trader opens a position on a Binance-listed coin, EdgeLab scores the opportunity from 0 to 100 within seconds and lists the reasons:

- whether the trader is verified,
- how many other top traders are in the same trade right now (agreement counts the most),
- this trader's own record on this coin and direction,
- whether the current market context matches a validated setup or a losing one,
- whether price has already run away from their entry (late entries are marked down and never alerted),
- whether the position is unusually large for them.

The score is a transparent ranking, not a probability. Opportunities from verified traders scoring 65 or more trigger an alert: a Windows notification, plus Telegram if you set it up (menu option "Get alerts on your phone", or `EdgeLab.exe telegram-setup`; it walks you through creating a bot in about two minutes). When that trader closes the position, you get an exit alert. At most 6 alerts per hour; all of this is adjustable in config.json under `opportunities`.

Every opportunity is tracked to its outcome, and the Opportunities view shows EdgeLab's own record: how many alerts closed in profit and the average move from the trader's entry to their exit, broken down by score band. After a few weeks this tells you which score levels are worth acting on. Treat early numbers with caution; small samples swing a lot.

## 5. The dashboard

**Following:** trade alerts from traders you follow, written as plain sentences ("0x7c36…19d0 opened LONG SOL: $48,200 at 142.30"), each noting the Binance symbol to copy it on. Next to it, their open positions with entry price, current price, and how far price has moved since they entered, so you can judge how much of the move you'd miss copying now. Paste any wallet address to follow it (Unfollow buttons are on each trader here, in the Traders table, and in each trader's panel), and turn on browser notifications to get alerts while the tab is in the background.

The first 10 followed traders use Hyperliquid's live stream and alert within about 15 seconds of a fill. Hyperliquid limits live per-wallet subscriptions, so any beyond 10 are checked every 30 seconds instead.

**Markets:** a live heatmap of every coin listed on both Hyperliquid and Binance (sized by 24h volume or open interest), colored by your choice of 24-hour, 1-hour or 5-minute change, buy pressure (share of aggressive buying in the last 5 minutes), funding rate, or how the traders EdgeLab watches are net positioned. Below it, a sortable table with price, changes, volume, open interest and its 1-hour change, funding, buy pressure, watched traders long vs short, and known-trader trades in the last hour. Click a coin for EdgeLab's current verdict on a long and a short there, who among the watched traders holds it, and recent known-trader trades. Prices and buy pressure update from the live trade stream; volume, open interest and funding refresh every 30 seconds. The 5-minute and 1-hour changes fill in once EdgeLab has been running that long.

**Traders:** everyone EdgeLab has scored, ranked by an even blend of 30-day ROI, win rate and low drawdown. Filter by minimum win rate and maximum drawdown. Win rate is shown next to each trader's breakeven rate (the win rate their win/loss ratio needs to break even): a trader winning 35% with a 21% breakeven is healthier than one winning 80% with a 78% breakeven. Click anyone for their profit curve, recent trades, open positions, and the exact reasons they did or didn't pass verification.

**Activity:** one plain sentence per finished job, so you can see what EdgeLab has been doing without watching it work. The status line at the top always says what it's doing right now.

**Binance only:** EdgeLab downloads Binance's list of USDT-M perpetuals and analyzes only coins you can trade there (Hyperliquid's kPEPE is Binance's 1000PEPEUSDT, and so on). If Binance's list can't be reached from your location, the filter is skipped and the dashboard says so. Set `markets.binance_only` to false in config.json to analyze everything.

**Lab: volume-spike setups, backtested and forward-tested.** EdgeLab keeps a library of named setups built on sudden volume changes in 15-minute candles (a high-volume capitulation candle after a sharp drop, a blow-off top, a breakout on volume, a spike after a quiet spell, and so on). Every day it backtests each one across a small grid of parameters (volume ratio, 1h/2h/4h hold, 3/5/8% stop, sigma threshold) the way you would trade it: in at the next candle's open, out at the hold or the stop, one trade per coin at a time, fees included. Significance is measured on whole days (every coin moves together on a shock day) and corrected for every combination tried; the chosen parameters must also be positive on the newest 30% of days, which the search never sees. Results, winners and losers, make up the knowledge base shown in the Lab tab (also `EdgeLab.exe volume`, or the `volume_patterns` tool for Claude).

While EdgeLab runs, it checks every coin's last closed 15-minute candle within a minute of the close and records every match as a live signal, whatever the setup's status, then closes it at its stop or hold. That live record is the forward test: once a setup has 30 closed live signals, they decide its status, promoting it or demoting it regardless of what history said. Only `active` setups alert and appear as opportunities (`candidate` ones are positive but unproven and show on the dashboard only; `rejected` ones stay listed so nobody re-discovers them). The Lab tab also runs any setup with any parameters on demand, with a day-by-day equity curve (`EdgeLab.exe backtest capitulation_bounce --z 2 --hold 8 --stop 5`, or the `volume_backtest` tool). Honest expectation: on the first two months of data none of the setups were proven; the capitulation bounce was the only one positive in both halves. The live record is what will settle it.

The scan and the backtests cover every Hyperliquid perp that is also listed on Binance (about 200 coins; `volume.all_binance_coins`), so small, volatile coins where these setups are largest are included. The first pass downloads about 50 days of 15-minute candles per coin and takes 10 to 15 minutes; after that each candle close costs one light request per coin.

**Ask anything: the screener.** The Lab tab (and the `screen` tool for Claude, or `/api/screen`) takes any condition over the last closed 15-minute candle, such as `rsi < 30, ratio >= 3` (features: volume ratio, candle and 4h moves in sigmas, breakout of the 24h range, quiet spell, wicks, prior spike, funding, RSI-14), and answers two things: which coins match right now, and how that exact rule traded in history with the same realistic trade loop as the setups (next open in, stop or target intrabar, hold, fees), split into discovery and holdout with a day-cluster p-value. One ad-hoc condition is one test with no multiple-testing correction, so its p-value is optimistic; every condition tried is another test. Pick a coin from the live signals table to see a 15-minute candle chart with every signal's entry, stop, target and exit drawn (`/api/chart?coin=X&days=N`).

**The one setup to trade every time (as of October 2026).** With take-profit targets in the search, the capitulation bounce became the first setup to pass every statistical bar: a 15-minute candle with 3x or more its usual volume, closing down, after a 4-hour drop of 2.5 sigma or more. Long at the next candle's open, take profit at +2%, stop at -8%, out after 8 hours at the latest. On 42 coins over 63 days: 120 trades, 86% won, +1.09% average after fees, and on the 30% of days the search never saw, 89% won and +1.32%. The high win rate is the exit rule, not magic: many +2% wins pay for a few -8% losses, so skipping the stop even once undoes a month. Expect a trade or two a day across 40 coins, more with all Binance-listed coins on. The live record (Lab tab) is the number to watch; if it drifts below the backtest, the routine demotes the setup on its own.

**The goal routine.** `volume.goal` in config.json names a target (default: $10 to $100 in 7 days, ruin no more than 5% of weeks). Every mining run sizes each setup for the best typical week within that ruin limit, on history and on the live record, and the Lab tab shows the best honest sizing found so far. The goal counts as reached only when the live record of a setup (not a backtest) compounds to the target in a typical week: a search over enough combinations always finds a lucky backtest, so backtests are never allowed to declare success. Reaching it sends a notification and an Activity entry.

## 6. Connect Claude

Easiest: menu option 9 (or `EdgeLab.exe setup-claude`). It adds EdgeLab to Claude Desktop's config with the correct path, keeps your other settings, and saves a backup first. It also prints the matching Claude Code command:
```bash
claude mcp add edgelab -- "C:\EdgeLab\EdgeLab.exe" mcp
```
Manual Claude Desktop setup (Settings → Developer → Edit Config):
```json
{
  "mcpServers": {
    "edgelab": { "command": "C:\\EdgeLab\\EdgeLab.exe", "args": ["mcp"] }
  }
}
```
If you move the EdgeLab folder later, run option 9 again so the path updates.

Fully quit and reopen Claude Desktop. Things to ask Claude:

- "Check EdgeLab status and start it if it isn't running."
- "Show the top 10 ranked traders with drawdown under 20%, and follow the best two."
- "What have the traders I follow done in the last hour?"
- "Show today's opportunities and how EdgeLab's alerts have performed so far."
- "Backfill 20 more traders, rebuild, and tell me how the tiers changed."
- "Why was trader 0x… rejected?"
- "Run check_setup for a SOL short right now and explain the verdict."
- "Look through the journal for what we've tried with funding-based patterns."
- "Query which verified traders have the best expectancy on ETH during the US session."

## 7. How it decides

**Trades** are rebuilt from raw fills as individual entry decisions (LIFO lot matching): each open or add is its own trade, and reductions close the newest entry first, so a trader who holds a core position and trades around it is measured correctly. Order fragments within 15 minutes count as one entry. Return = net PnL ÷ peak position notional, i.e. unlevered. Multiply by leverage for margin ROI; this is what makes a 50x degen and a 2x swing trader comparable.

**Trader tiers.** `verified` requires passing every gate: enough trades and history, a win rate at least 5 points above the breakeven rate for their win/loss ratio, expectancy, profit factor, profit in actual dollars, statistical significance after Benjamini-Hochberg correction across all traders, and positive results in both halves of their history. Wallets whose fill history has gaps, or whose rebuilt PnL doesn't match what Hyperliquid reports, are marked insufficient rather than scored on incomplete data. Behavioral red flags reject outright however good the numbers look: averaging down into losers, holding losers far longer than winners, a worst loss that dwarfs the average win, or PnL concentrated in 3 trades. Market makers/HFT are excluded because their edge isn't replicable by hand.

**Context features** (at entry, using only prior data): session, weekend, trend, volatility regime, 24h move in sigma terms, funding, position in 24h range, OI trend, taker flow.

**Patterns** go through four filters. Discovery searches only the older 70% of data, and every test is counted. False-discovery-rate control is applied across all tests. The holdout (most recent 30%, never searched) must confirm, plus month-by-month consistency. Finally, redundancy collapse: patterns that mostly select the same trades are one edge, and a pattern only counts as independent if it stays profitable after removing trades a stronger edge already explains.

**Beating the market, not riding it.** Every trade is compared with the coin's own drift over the week after entry. A pattern must beat that drift (so "long in a bull market" doesn't count as an edge) and also make money outright. Dashboards and checks show both: raw return (what you'd have made) and excess return (the edge).

**Independence.** Trades in the same coin on the same day share one price path, so 40 traders riding one rally is one observation, not 40. All significance tests and confidence intervals use cluster-robust statistics over coin-day blocks, and the holdout has its own multiple-testing correction. Calibrated on synthetic worlds with no edge: about 8% of them produce one false setup, within the 10% design target. Without this, the miner "found" edges in pure noise during testing; with it, it finds none.

**Decay.** Active patterns are re-scored on trades after validation. Negative forward expectancy → `decaying`, then `retired`. Retired patterns stay in the database as part of the memory.

**check_setup verdicts:** `SUPPORTIVE` (matches a validated pattern and the context CI is above zero), `LEANING POSITIVE`, `NO CLEAR EDGE`, `AGAINST` (CI below zero), `INSUFFICIENT DATA`. It also shows how non-verified traders did in the same context: if they did just as well, the edge is in the market condition, not the trader skill.

## 8. Honest limits

- Hyperliquid serves only each wallet's most recent 10,000 fills, and the leaderboard only shows traders who opted in.
- You see entries and exits, not intentions, stops, or hedges on other venues. A "loss" may be one leg of a hedge.
- Patterns describe what verified traders did in a context, including their own selectivity. A context where they won may not work for every entry within it.
- Past edges decay. The decay monitor catches this after the fact, not before.
- Tuning thresholds after seeing results is itself data mining. The `set_config` tool requires a reason and journals every change so you can see how many knobs were turned.
- This is a research and decision-support tool, not financial advice. Size positions so that the losing streaks every edge produces can't hurt you.

## 9. Layout

```
edgelab/
  config.py      all thresholds (override in config.json)
  db.py          SQLite schema = the memory
  hl_client.py   read-only Hyperliquid client, rate-limited
  ingest.py      leaderboard, fills, candles, funding, OI snapshots
  trades.py      fills -> round-trip trades
  features.py    context labeling (no look-ahead)
  scoring.py     trader skill gates
  stats.py       Wilson bounds, FDR, block bootstrap
  patterns.py    mining, holdout validation, aliasing, decay, check_setup
  pipeline.py    jobs + reports
  daemon.py      real-time stream + scheduler
  mcp_server.py  Claude interface (18 tools)
  menu.py        double-click launch, text menu, Claude setup
  opportunities.py  auto-watch, opportunity scoring, alerts, self-grading
  notify.py      Windows notifications and Telegram
  tracker.py     live trade alerts and position tracking
  dashboard.py   local web dashboard (127.0.0.1 only)
  synthetic.py   test world with a known answer
tests/           unit tests incl. mocked API responses
build_exe.bat    one-click Windows build
.github/         cloud build workflow (Windows)
```
