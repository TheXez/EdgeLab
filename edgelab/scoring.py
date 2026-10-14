"""Decide which traders show statistically real, repeatable skill.

Tiers:
  verified      passes every gate incl. FDR-adjusted significance -> used for pattern mining
  candidate     profitable but fails at least one gate (reasons recorded)
  rejected      unprofitable or dangerous behavior
  insufficient  not enough trades / history yet
  mm_hft        market-maker / HFT profile, not replicable by a discretionary trader
"""
import json

import numpy as np
import pandas as pd

from .db import now_ms
from .features import drift_benchmark
from .stats import bh_qvalues, cluster_p

DAY = 86_400_000


def _metrics(g):
    g = g.sort_values("entry_time")
    r = g["ret"].values
    n = len(r)
    span = (g["entry_time"].max() - g["entry_time"].min()) / DAY
    hold_min = (g["exit_time"] - g["entry_time"]).values / 60_000
    wins, losses = r[r > 0], r[r <= 0]
    blocks = g["coin"].values + ":" + (g["entry_time"].values // DAY).astype(str)

    notional = g["entry_notional"].values
    gp, gl = wins.sum(), -losses.sum()
    pnl = g["pnl"].values - g["fees"].values
    total = pnl.sum()
    top3 = np.sort(pnl)[::-1][:3].sum()
    cum = np.cumsum(r)
    dd = float((np.maximum.accumulate(np.concatenate([[0], cum]))[1:] - cum).max()) if n else 0.0
    half = n // 2
    # dollar equity curve on realized PnL, in exit order (a trade's PnL lands when it closes)
    gx = g.sort_values("exit_time")
    cum_usd = np.cumsum(gx["pnl"].values - gx["fees"].values)
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum_usd]))[1:]
    dd_usd = float((peak - cum_usd).max()) if n else 0.0
    wr = len(wins) / n
    payoff_v = float(wins.mean() / -losses.mean()) if len(wins) and len(losses) and losses.mean() < 0 else None
    breakeven = 1 / (1 + payoff_v) if payoff_v else None
    months = pd.to_datetime(g["entry_time"], unit="ms").dt.to_period("M")
    mexp = g.groupby(months.values)["ret"].mean()
    hw = np.median(hold_min[r > 0]) if len(wins) else np.nan
    hl = np.median(hold_min[r <= 0]) if len(losses) else np.nan
    return {
        "n": n,
        "span_days": round(float(span), 1),
        "trades_per_day": round(n / max(span, 1), 2),
        "median_hold_min": round(float(np.median(hold_min)), 2),
        "win_rate": float(len(wins) / n),
        "expectancy": float(r.mean()),
        "profit_factor": float(gp / gl) if gl > 0 else float("inf"),
        "payoff": payoff_v,                    # avg win / avg loss
        "breakeven_win_rate": breakeven,       # win rate needed to break even at this payoff
        "max_drawdown_usd": round(dd_usd, 2),
        "p_value": cluster_p(g["xret"].values, blocks),  # excess over drift, cluster-robust
        "excess_expectancy": float(g["xret"].mean()),
        "independent_blocks": int(len(set(blocks))),
        "total_pnl_usd": round(float(total), 2),
        "notional_weighted_ret": float(total / notional.sum()) if notional.sum() > 0 else 0.0,
        "top3_share": float(top3 / total) if total > 0 else 1.0,
        "avg_down_ratio": float((g["n_adds_against"] > 0).mean()),
        "loser_hold_ratio": float(hl / hw) if hw and hw > 0 and not np.isnan(hl) else None,
        "worst_loss_to_avg_win": float(-r.min() / wins.mean()) if len(wins) and r.min() < 0 else 0.0,
        "max_drawdown_sum_ret": round(dd, 4),
        "liquidations": int(g["liquidated"].sum()),
        "first_half_exp": float(r[:half].mean()) if half else None,
        "second_half_exp": float(r[half:].mean()) if half else None,
        "months_positive_frac": round(float((mexp > 0).mean()), 3),
        "coins": g["coin"].value_counts().head(5).to_dict(),
        "long_share": round(float((g["direction"] == "long").mean()), 3),
    }


def score_traders(con, cfg):
    s = cfg["skill"]
    df = pd.read_sql_query("SELECT * FROM trades", con)
    if df.empty:
        return {"scored": 0}
    df["xret"] = df["ret"].values - drift_benchmark(con, df)
    # Exchange-reported realized PnL per trader (same markets we analyze), to reconcile against.
    hip3 = cfg.get("markets", {}).get("include_hip3", False)
    fq = "SELECT address, SUM(closed_pnl) p FROM fills" + ("" if hip3 else " WHERE coin NOT LIKE '%:%'") + " GROUP BY address"
    reported = {r["address"]: r["p"] for r in con.execute(fq)}

    gq = f"""WITH x AS (SELECT address, start_position,
                LAG(start_position + CASE WHEN side='B' THEN sz ELSE -sz END)
                OVER (PARTITION BY address, coin ORDER BY time, tid) expected FROM fills
                {"" if hip3 else "WHERE coin NOT LIKE '%:%'"})
             SELECT address, AVG(CASE WHEN expected IS NOT NULL AND
                    abs(start_position-expected) > 1e-6*max(abs(start_position),1) THEN 1.0 ELSE 0.0 END) gap
             FROM x GROUP BY address"""
    gaps = {r["address"]: r["gap"] for r in con.execute(gq)}

    results = []
    for addr, g in df.groupby("address"):
        m = _metrics(g)
        m["fill_gap_pct"] = round(100 * (gaps.get(addr) or 0.0), 2)
        rep = reported.get(addr) or 0.0
        m["reported_pnl_usd"] = round(rep, 2)
        m["pnl_coverage"] = round(float(g["pnl"].sum() / rep), 3) if abs(rep) > 1000 else None
        reasons, tier = [], None
        is_mm = m["trades_per_day"] > s["max_trades_per_day"] or (
            m["median_hold_min"] < s["min_median_hold_minutes"] and m["trades_per_day"] > 20)
        if is_mm and m["n"] >= 30:  # need some sample before calling anyone a market maker
            tier = "mm_hft"
            reasons.append(f"market-maker/HFT profile ({m['trades_per_day']}/day, median hold {m['median_hold_min']} min)")
        elif m["n"] < s["min_trades_to_score"] or m["span_days"] < s["min_span_days_to_score"]:
            tier = "insufficient"
            reasons.append(f"{m['n']} trades over {m['span_days']}d")
        elif m["fill_gap_pct"] > s["max_fill_gap_pct"]:
            tier = "insufficient"
            reasons.append(f"fill history has gaps ({m['fill_gap_pct']}% of fills); run verify_fills")
        elif m["pnl_coverage"] is not None and not (s["min_pnl_coverage"] <= m["pnl_coverage"] <= s["max_pnl_coverage"]):
            tier = "insufficient"
            reasons.append(f"reconstruction captures {m['pnl_coverage']:.0%} of reported PnL (unreliable)")
        results.append([addr, m, tier, reasons])

    # FDR across all traders that have enough data to test
    testable = [x for x in results if x[2] is None]
    q = bh_qvalues([x[1]["p_value"] for x in testable])
    for x, qv in zip(testable, q):
        x[1]["q_value"] = float(qv)

    for x in testable:
        m, reasons = x[1], x[3]
        checks = [
            (m["n"] >= s["min_trades"] and m["span_days"] >= s["min_span_days"],
             f"{m['n']} trades over {m['span_days']}d; verification needs {s['min_trades']} over {s['min_span_days']}d"),
            (m["win_rate"] >= s["min_win_rate"], f"win rate {m['win_rate']:.1%} < {s['min_win_rate']:.0%}"),
            (m["breakeven_win_rate"] is not None and
             m["win_rate"] >= m["breakeven_win_rate"] + s["min_winrate_over_breakeven"],
             f"win rate {m['win_rate']:.0%} too close to breakeven "
             f"{(m['breakeven_win_rate'] or 1):.0%} for its win/loss ratio"),
            (m["expectancy"] >= s["min_expectancy"], f"expectancy {m['expectancy']*100:.3f}% too low"),
            (m["profit_factor"] >= s["min_profit_factor"], f"profit factor {m['profit_factor']:.2f}"),
            (m["top3_share"] <= s["max_top3_share"], f"top-3 trades = {m['top3_share']:.0%} of PnL (luck)"),
            # averaging down is only a red flag with the martingale signature: small wins, outsized losses
            (m["avg_down_ratio"] <= s["max_avg_down_ratio"] or ((m["payoff"] or 0) >= 1.0 and m["worst_loss_to_avg_win"] <= 5),
             f"averages down on {m['avg_down_ratio']:.0%} of entries while wins are small vs losses (martingale pattern)"),
            (m["loser_hold_ratio"] is None or m["loser_hold_ratio"] <= s["max_loser_hold_ratio"],
             f"holds losers {m['loser_hold_ratio']}x longer than winners"),
            (m["worst_loss_to_avg_win"] <= s["max_worst_loss_to_avg_win"],
             f"worst loss = {m['worst_loss_to_avg_win']:.1f}x avg win (tail risk)"),
            (m["q_value"] <= s["max_q_value"], f"not significant after FDR (q={m['q_value']:.3f})"),
            (m["total_pnl_usd"] > 0 and m["notional_weighted_ret"] > 0,
             f"loses money in dollar terms (${m['total_pnl_usd']:,.0f}); wins small, loses big"),
        ]
        if s["require_both_halves_positive"]:
            checks.append(((m["first_half_exp"] or 0) > 0 and (m["second_half_exp"] or 0) > 0,
                           "edge not persistent across both halves of history"))
        failed = [msg for ok, msg in checks if not ok]
        # behavioral red flags disqualify outright, however good the numbers look
        red_flags = [msg for ok, msg in checks[5:9] + checks[10:11] if not ok]
        reasons.extend(failed)
        halves_ok = (m["first_half_exp"] or 0) > 0 and (m["second_half_exp"] or 0) > 0
        if not failed:
            x[2] = "verified"
        elif red_flags or m["expectancy"] <= 0 or m["profit_factor"] <= 1:
            x[2] = "rejected"
        elif (m["total_pnl_usd"] > 0 and halves_ok and m["q_value"] <= s["promising_max_q"]
              and m["profit_factor"] >= 1.15):
            x[2] = "promising"    # clean, profitable, consistent; just not statistically proven yet
        else:
            x[2] = "candidate"

    acct = {r["address"]: (r["account_value"], r["lb_json"]) for r in con.execute(
        "SELECT address, account_value, lb_json FROM traders")}
    for addr, m, tier, reasons in results:
        av, lbj = acct.get(addr, (None, None))
        perf = json.loads(lbj) if lbj else {}
        for w in ("month", "allTime"):
            if w in perf and perf[w].get("roi") is not None:
                m[f"roi_{w}_pct"] = round(float(perf[w]["roi"]) * 100, 2)   # Hyperliquid's own figure
        # drawdown vs estimated capital at the time (current value minus later PnL is unknown,
        # so use current account value as the scale; labeled approximate in the UI)
        m["account_value"] = av
        m["max_drawdown_pct"] = round(100 * m["max_drawdown_usd"] / av, 2) if av and av > 0 else None

    ts = now_ms()
    con.execute("DELETE FROM trader_scores")
    con.executemany("INSERT INTO trader_scores VALUES(?,?,?,?,?,?,?,?,?,?,?)", [
        (a, ts, t, m["n"], m["win_rate"], m["expectancy"],
         None if m["profit_factor"] == float("inf") else m["profit_factor"],
         m["p_value"], m.get("q_value"), json.dumps(m, default=str), json.dumps(r))
        for a, m, t, r in results])
    con.commit()
    tiers = pd.Series([x[2] for x in results]).value_counts().to_dict()
    return {"scored": len(results), "tiers": tiers}
