"""Pattern mining with an adversarial validator.

1. Discovery: search direction x (1..max_conditions) context conditions over the OLDER
   part of verified traders' trades. Every test is counted.
2. FDR: Benjamini-Hochberg over ALL tests; only q <= fdr_q with a solid win-rate lower
   bound survive.
3. Holdout: survivors must stay positive on the most recent slice, which the search
   never saw. Plus month-by-month consistency.
4. Decay: active patterns are re-checked on trades that happened after validation;
   decaying ones are flagged, then retired. Nothing is ever deleted - the history of
   what failed is part of the memory.
"""
import hashlib
import itertools
import json

import numpy as np
import pandas as pd

from .db import journal, now_ms
from .features import FEATURES, drift_benchmark
from .stats import bh_qvalues, cluster_p, cluster_t, cluster_p_from_sums, summarize, wilson_lb


BLOCK_MS = 86_400_000  # one coin-day = one independent observation


def _S(sub, ci=False):
    """Raw stats (what you would have earned) plus drift-adjusted 'excess' stats (the edge
    over simply being long/short that coin that week). Significance comes from excess."""
    s = summarize(sub["ret"].values, ci=ci, blocks=sub["block"].values)
    if s["n"]:
        x = summarize(sub["xret"].values, ci=ci, blocks=sub["block"].values)
        s["excess_pct"] = x["expectancy_pct"]
        s["excess_p_value"] = x["p_value"]
        if ci:
            s["excess_ci95_pct"] = x["expectancy_ci95_pct"]
    return s


def load_dataset(con, cohort="verified", label="copy_ret"):
    """`ret` is the return being mined: copy_ret (copier's, default; trades without 1m coverage
    are dropped) or the trader's own "ret". The trader's return stays in `trader_ret`."""
    q = f"""SELECT t.id, t.address, t.coin, t.direction, t.entry_time, t.exit_time, t.ret, t.pnl, t.fees,
                   {', '.join('f.' + f for f in FEATURES)}, f.mae, f.hold_hours, f.copy_ret, s.tier
            FROM trades t JOIN trade_features f ON f.trade_id=t.id
            LEFT JOIN trader_scores s ON s.address=t.address"""
    df = pd.read_sql_query(q, con)
    df["trader_ret"] = df["ret"]
    df = df[df[label].notna()].reset_index(drop=True)
    df["ret"] = df[label].astype(float)
    df["block"] = df["coin"] + ":" + (df["entry_time"] // BLOCK_MS).astype(str)
    df["bench"] = drift_benchmark(con, df)
    df["xret"] = df["ret"] - df["bench"]
    if cohort == "verified":
        return df[df["tier"] == "verified"].reset_index(drop=True)
    if cohort == "baseline":
        return df[df["tier"].isin(["candidate", "rejected", "insufficient"])].reset_index(drop=True)
    return df


def pattern_id(direction, conds):
    key = direction + "|" + "|".join(f"{k}={v}" for k, v in sorted(conds.items()))
    return hashlib.sha1(key.encode()).hexdigest()[:12]


def describe(direction, conds):
    return f"{direction.upper()} when " + " & ".join(f"{k}={v}" for k, v in sorted(conds.items()))


def _mask(df, direction, conds):
    m = (df["direction"] == direction).to_numpy().copy()
    for k, v in conds.items():
        m &= (df[k] == v).values
    return m


def _months_positive(df):
    if df.empty:
        return 0.0
    mo = pd.to_datetime(df["entry_time"], unit="ms").dt.to_period("M")
    g = df.groupby(mo.values)["xret"].agg(["mean", "count"])
    g = g[g["count"] >= 3]
    return float((g["mean"] > 0).mean()) if len(g) else 0.0


def mine(con, cfg):
    P = cfg["patterns"]
    df = load_dataset(con, "verified", P["label"])
    base = load_dataset(con, "baseline", P["label"])
    if len(df) < P["min_n_discovery"] * 3:
        return {"status": "not enough verified trades", "verified_trades": len(df)}

    cutoff = int(df["entry_time"].quantile(1 - P["holdout_frac"]))
    disc = df[df["entry_time"] < cutoff].reset_index(drop=True)
    hold = df[df["entry_time"] >= cutoff].reset_index(drop=True)
    r = disc["xret"].values  # test edge over market drift, not raw return
    _, codes = np.unique(disc["block"].values, return_inverse=True)

    atoms = []
    for f in P["features"]:
        for v, cnt in disc[f].value_counts().items():
            if v != "na" and cnt >= P["min_n_discovery"]:
                atoms.append((f, v))

    tests = []
    for direction in ("long", "short"):
        for k in range(1, P["max_conditions"] + 1):
            for combo in itertools.combinations(atoms, k):
                if len({f for f, _ in combo}) < k:
                    continue
                conds = dict(combo)
                m = _mask(disc, direction, conds)
                n = int(m.sum())
                if n < P["min_n_discovery"]:
                    continue
                x = r[m]
                N = np.bincount(codes[m])
                Sm = np.bincount(codes[m], weights=x)
                n_eff = int((N > 0).sum())
                if n_eff < P["min_blocks"]:
                    continue
                wr = float((disc["ret"].values[m] > 0).mean())
                tests.append({"direction": direction, "conds": conds, "n": n, "n_eff": n_eff,
                              "mean": float(x.mean()), "p": cluster_p_from_sums(Sm, N),
                              "win_lb": wilson_lb(wr * n_eff, n_eff)})
    if not tests:
        return {"status": "no testable combinations", "verified_trades": len(df)}

    q = bh_qvalues([t["p"] for t in tests])
    for t, qv in zip(tests, q):
        t["q"] = float(qv)
    raw = disc["ret"].values
    for t in tests:
        t["raw_mean"] = float(raw[_mask(disc, t["direction"], t["conds"])].mean())
    # must beat market drift (excess, tested) AND make money in absolute terms (raw)
    survivors = [t for t in tests if t["q"] <= P["fdr_q"] and t["mean"] > 0 and t["raw_mean"] > 0
                 and t["win_lb"] >= P["min_win_rate_lb"]]

    ts = now_ms()
    # Holdout: every survivor is tested, so the holdout needs its own multiple-testing
    # correction (BH across survivors); otherwise ~holdout_max_p of false survivors pass.
    hinfo = []
    for t in survivors:
        hsub = hold[_mask(hold, t["direction"], t["conds"])]
        nb = hsub["block"].nunique()
        hp = cluster_p(hsub["xret"].values, hsub["block"].values) if nb >= 3 else 1.0
        hinfo.append((t, hsub, nb, hp))
    hq = bh_qvalues([h[3] for h in hinfo]) if hinfo else []
    passed, failed_holdout = [], 0
    for (t, hsub, nb, hp), hqv in zip(hinfo, hq):
        full = df[_mask(df, t["direction"], t["conds"])]
        mpos = _months_positive(full)
        ok = (nb >= P["min_n_holdout"] and hsub["xret"].mean() > 0 and hsub["ret"].mean() > 0
              and hqv <= P["holdout_max_p"]
              and mpos >= P["min_months_positive_frac"])
        if not ok:
            failed_holdout += 1
            continue
        bmask = _mask(base, t["direction"], t["conds"])
        dsum = _S(disc[_mask(disc, t["direction"], t["conds"])])
        dsum.update({"q_value": round(t["q"], 6), "holdout_q_value": round(float(hqv), 6),
                     "months_positive_frac": round(mpos, 3),
                     "traders": int(full["address"].nunique()), "coins": full["coin"].value_counts().head(5).to_dict(),
                     "baseline_same_context": _S(base[bmask]),
                     "median_mae_pct": round(float(full["mae"].median() * 100), 3) if full["mae"].notna().any() else None,
                     "median_hold_hours": round(float(full["hold_hours"].median()), 2)})
        hsum = _S(hsub, ci=True)
        score = hsum["excess_ci95_pct"][0]
        t["edge_total"] = float(full["xret"].sum())  # total excess return this rule explains
        passed.append((t, dsum, hsum, score, set(full["id"].tolist())))

    # Collapse redundant patterns: if two patterns mostly select the same trades, they are
    # one edge described two ways. Keep the best-scoring one as leader; the rest are aliases.
    # Leaders are chosen simplest-first (fewest conditions), then by score: a broad rule that
    # holds up is preferred over a narrow slice of it. Overlap = shared / smaller set.
    # A pattern is only an INDEPENDENT edge if it is still profitable after removing the
    # trades already explained by stronger edges (residual test). Otherwise it's an alias.
    df_by_id = df.set_index("id")
    # Leader = simplest rule that explains the most total edge (sum of excess returns), so a
    # broad effect isn't split into slices led by whichever slice looks most precise.
    # (Every candidate here already passed significance; this only picks the description.)
    passed.sort(key=lambda z: (len(z[0]["conds"]), -z[0]["edge_total"]))
    leaders = []  # (entry, ids, aliases)
    resid_alpha = 0.05 / max(len(passed), 1)  # Bonferroni: one residual test per candidate
    for entry in passed:
        ids = entry[4]
        same_dir = [L for L in leaders if L[0][0]["direction"] == entry[0]["direction"]]
        best = max(same_dir, key=lambda L: len(ids & L[1]) / min(len(ids), len(L[1])), default=None)
        if best and len(ids & best[1]) / min(len(ids), len(best[1])) >= P["alias_overlap"]:
            best[2].append(entry)
            continue
        explained = set().union(*[L[1] for L in same_dir]) if same_dir else set()
        rs = df_by_id.loc[sorted(ids - explained)]
        nb = rs["block"].nunique() if len(rs) else 0
        if same_dir and not (nb >= P["min_blocks"] and rs["xret"].mean() > 0 and rs["ret"].mean() > 0
                             and cluster_p(rs["xret"].values, rs["block"].values) <= resid_alpha):
            best[2].append(entry)  # its edge comes from trades a stronger pattern already covers
            continue
        leaders.append((entry, ids, []))

    new_ids = set()

    def upsert(t, dsum, hsum, score, status, note):
        pid = pattern_id(t["direction"], t["conds"])
        new_ids.add(pid)
        old = con.execute("SELECT status, validated_at, created FROM patterns WHERE id=?", (pid,)).fetchone()
        keep_val = old["validated_at"] if old and old["status"] in ("active", "decaying", "alias") else cutoff
        con.execute("""INSERT OR REPLACE INTO patterns VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (pid, t["direction"], json.dumps(t["conds"]), status, old["created"] if old else ts, ts,
                     keep_val, json.dumps(dsum), json.dumps(hsum), None, len(tests), score, note))

    for (t, dsum, hsum, score, _), _, aliases in leaders:
        dsum["aliases"] = [describe(a[0]["direction"], a[0]["conds"]) for a in aliases]
        upsert(t, dsum, hsum, score, "active", describe(t["direction"], t["conds"]))
        for a in aliases:
            upsert(a[0], a[1], a[2], a[3], "alias",
                   describe(a[0]["direction"], a[0]["conds"]) + " (alias of: " + describe(t["direction"], t["conds"]) + ")")
    retired = 0
    for row in con.execute("SELECT id FROM patterns WHERE status IN ('active','decaying','alias')").fetchall():
        if row["id"] not in new_ids:
            con.execute("UPDATE patterns SET status='retired', updated=?, notes=notes||' | retired: failed re-validation' "
                        "WHERE id=?", (ts, row["id"]))
            retired += 1
    con.commit()

    summary = {"verified_trades": len(df), "discovery": len(disc), "holdout": len(hold),
               "tests_run": len(tests), "passed_fdr": len(survivors), "failed_holdout": failed_holdout,
               "passed_holdout": len(passed), "independent_edges": len(leaders), "retired": retired,
               "edges": [{"pattern": describe(e[0]["direction"], e[0]["conds"]), "aliases": len(al),
                          "holdout_ci_lo_pct": e[3]} for e, _, al in leaders[:10]]}
    journal(con, "run", "pattern mining", summary, "mine")
    return summary


def check_decay(con, cfg):
    P = cfg["patterns"]
    df = load_dataset(con, "verified", P["label"])
    ts, changes = now_ms(), []
    for p in con.execute("SELECT * FROM patterns WHERE status IN ('active','decaying','alias')").fetchall():
        conds = json.loads(p["conditions"])
        fwd = df[(df["entry_time"] > p["validated_at"]) & _mask(df, p["direction"], conds)]
        # forward = after the holdout cutoff that validated it; for newly mined patterns
        # this overlaps the holdout, and becomes truly out-of-sample as time passes.
        s = _S(fwd)
        status = p["status"]
        if s.get("independent_blocks", 0) >= P["decay_min_n"] and status != "alias":
            if s["excess_pct"] < 0 and s["independent_blocks"] >= 2 * P["decay_min_n"]:
                status = "retired"
            elif s["excess_pct"] < 0:
                status = "decaying"
            else:
                status = "active"
        con.execute("UPDATE patterns SET fwd_json=?, status=?, updated=? WHERE id=?",
                    (json.dumps(s), status, ts, p["id"]))
        if status != p["status"]:
            changes.append(f"{p['notes']}: {p['status']} -> {status}")
    con.commit()
    if changes:
        journal(con, "alert", "pattern status changes", "\n".join(changes), "decay")
    return {"changes": changes}


def check_setup(con, cfg, coin, direction, context):
    """The 'extra check mark'. context: dict of feature->value (e.g. from current_context)."""
    P = cfg["patterns"]
    df = load_dataset(con, "verified", P["label"])
    base = load_dataset(con, "baseline", P["label"])
    ctx = {k: v for k, v in context.items() if k in FEATURES and v not in (None, "na")}

    matches = []
    for p in con.execute("SELECT * FROM patterns WHERE status IN ('active','alias') AND direction=?", (direction,)):
        conds = json.loads(p["conditions"])
        if all(ctx.get(k) == v for k, v in conds.items()):
            matches.append({"pattern": p["notes"], "holdout": json.loads(p["hold_json"]),
                            "score_ci_lo_pct": p["score"]})

    # Empirical: most specific context with enough samples (drop least-important features first)
    used = dict(ctx)
    order = [f for f in used if f not in P["features"]] + [f for f in reversed(P["features"]) if f in used]
    emp = None
    while True:
        m = _mask(df, direction, used)
        if df.loc[m, "block"].nunique() >= P["check_min_n"] or not used:
            emp = _S(df[m], ci=True)
            break
        used.pop(order.pop(0))
    same_coin = df[_mask(df, direction, used) & (df["coin"] == coin).values]
    bmask = _mask(base, direction, used)

    lo, hi = emp.get("excess_ci95_pct", [np.nan, np.nan]) if emp["n"] else (np.nan, np.nan)
    raw_ok = emp.get("expectancy_pct", 0) > 0
    if emp.get("independent_blocks", 0) < P["check_min_n"]:
        verdict = "INSUFFICIENT DATA"
    elif lo > 0 and not raw_ok:
        verdict = "NO CLEAR EDGE: beat market drift but still lost money in absolute terms"
    elif matches and lo > 0:
        verdict = "SUPPORTIVE: matches validated pattern(s) and beats market drift in this context"
    elif lo > 0:
        verdict = "LEANING POSITIVE: beats market drift in this context, but no fully validated pattern"
    elif hi < 0:
        verdict = "AGAINST: skilled traders underperformed market drift in this context"
    else:
        verdict = "NO CLEAR EDGE"

    return {"coin": coin, "direction": direction, "context": ctx, "verdict": verdict,
            "matched_patterns": matches, "context_used": used,
            "dropped_for_sample_size": [f for f in ctx if f not in used],
            "verified_traders_in_context": emp,
            "verified_same_coin": _S(same_coin),
            "non_verified_in_context": _S(base[bmask]),
            "note": ("expectancy_pct = return per trade, % of notional (unlevered; x leverage for margin ROI); with "
                     "label copy_ret it is what a copier earned entering/exiting a few minutes late, after fees. "
                     "excess_pct = return beyond the coin's own drift that week (the actual edge); verdicts "
                     "and significance use excess, measured on independent coin-day blocks.")}
