"""Statistics. Deliberately conservative: every "edge" must survive multiple-testing
correction and data it was never fitted on."""
import math

import numpy as np


def wilson_lb(k, n, z=1.96):
    if n == 0:
        return 0.0
    p = k / n
    den = 1 + z * z / n
    centre = p + z * z / (2 * n)
    adj = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - adj) / den


def p_mean_greater(x):
    """One-sided p-value that mean(x) > 0 (t-stat, normal approximation; n >= 30)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n < 3:
        return 1.0
    sd = x.std(ddof=1)
    if sd == 0:
        return 0.0 if x.mean() > 0 else 1.0
    t = x.mean() / (sd / math.sqrt(n))
    return 0.5 * math.erfc(t / math.sqrt(2))


def bh_qvalues(p):
    """Benjamini-Hochberg adjusted q-values."""
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / (np.arange(n) + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(q, 1.0)
    return out


def bootstrap_ci(x, iters=2000, alpha=0.05, seed=7):
    x = np.asarray(x, dtype=float)
    if len(x) < 5:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    means = x[rng.integers(0, len(x), size=(iters, len(x)))].mean(axis=1)
    return (float(np.quantile(means, alpha / 2)), float(np.quantile(means, 1 - alpha / 2)))


def block_means(ret, blocks):
    """Average returns within each block (e.g. coin x day). Trades in the same block share
    the same price path, so they are NOT independent; blocks are the unit of evidence."""
    ret = np.asarray(ret, dtype=float)
    _, inv = np.unique(np.asarray(blocks), return_inverse=True)
    cnt = np.bincount(inv)
    return np.bincount(inv, weights=ret) / cnt


def cluster_p_from_sums(S, N):
    """One-sided p-value that the per-trade mean > 0, with cluster-robust (CR1) standard
    error. S, N: per-block sums of returns and trade counts. Same estimand as the cluster
    bootstrap CI, so p-values and intervals agree."""
    S, N = np.asarray(S, float), np.asarray(N, float)
    keep = N > 0
    S, N = S[keep], N[keep]
    B = len(S)
    if B < 3:
        return 1.0
    mean = S.sum() / N.sum()
    var = B / (B - 1) * ((S - mean * N) ** 2).sum() / N.sum() ** 2
    if var <= 0:
        return 0.0 if mean > 0 else 1.0
    return 0.5 * math.erfc((mean / math.sqrt(var)) / math.sqrt(2))


def cluster_t(ret, blocks):
    """Cluster-robust t-statistic of the per-trade mean (no underflow, unlike tiny p-values)."""
    ret = np.asarray(ret, dtype=float)
    _, inv = np.unique(np.asarray(blocks), return_inverse=True)
    S, N = np.bincount(inv, weights=ret), np.bincount(inv).astype(float)
    B = len(S)
    if B < 3:
        return 0.0
    mean = S.sum() / N.sum()
    var = B / (B - 1) * ((S - mean * N) ** 2).sum() / N.sum() ** 2
    return float(mean / math.sqrt(var)) if var > 0 else 0.0


def cluster_p(ret, blocks):
    ret = np.asarray(ret, dtype=float)
    _, inv = np.unique(np.asarray(blocks), return_inverse=True)
    return cluster_p_from_sums(np.bincount(inv, weights=ret), np.bincount(inv))


def cluster_bootstrap_ci(ret, blocks, iters=2000, alpha=0.05, seed=7):
    """CI for the per-trade mean that respects clustering: resample whole blocks (coin-days),
    then take the per-trade mean of the resampled set."""
    ret = np.asarray(ret, dtype=float)
    _, inv = np.unique(np.asarray(blocks), return_inverse=True)
    S = np.bincount(inv, weights=ret)
    N = np.bincount(inv).astype(float)
    B = len(S)
    if B < 5:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, B, size=(iters, B))
    means = S[idx].sum(axis=1) / N[idx].sum(axis=1)
    return (float(np.quantile(means, alpha / 2)), float(np.quantile(means, 1 - alpha / 2)))


def summarize(ret, ci=False, blocks=None):
    ret = np.asarray(ret, dtype=float)
    n = len(ret)
    if n == 0:
        return {"n": 0}
    if blocks is not None:
        bm = block_means(ret, blocks)
        n_eff = len(bm)
    else:
        bm, n_eff = ret, n
    wins = ret[ret > 0]
    losses = ret[ret <= 0]
    gp, gl = wins.sum(), -losses.sum()
    wr = len(wins) / n
    s = {
        "n": int(n),
        "independent_blocks": int(n_eff),
        "win_rate": round(float(wr), 4),
        "win_rate_lb95": round(wilson_lb(wr * n_eff, n_eff), 4),
        "expectancy_pct": round(float(ret.mean() * 100), 4),
        "median_pct": round(float(np.median(ret) * 100), 4),
        "avg_win_pct": round(float(wins.mean() * 100), 4) if len(wins) else 0.0,
        "avg_loss_pct": round(float(losses.mean() * 100), 4) if len(losses) else 0.0,
        "worst_pct": round(float(ret.min() * 100), 4),
        "profit_factor": round(float(gp / gl), 3) if gl > 0 else None,
        "p_value": round(cluster_p(ret, blocks) if blocks is not None else p_mean_greater(ret), 6),
    }
    if ci:
        lo, hi = cluster_bootstrap_ci(ret, blocks) if blocks is not None else bootstrap_ci(ret)
        s["expectancy_ci95_pct"] = [round(lo * 100, 4), round(hi * 100, 4)]
    return s
