"""Read-only Hyperliquid client. No private keys, no order placement: this tool only
observes. Uses the public /info endpoint and the public stats leaderboard."""
import logging
import threading
import time

import requests

log = logging.getLogger("edgelab.hl")


# Hyperliquid's documented info weights (per IP, 1200/minute total).
LIGHT = {"l2Book", "allMids", "clearinghouseState", "orderStatus", "spotClearinghouseState", "exchangeStatus"}
PER_20_ITEMS = {"userFills", "userFillsByTime", "fundingHistory", "recentTrades", "historicalOrders", "userFunding"}
PER_60_ITEMS = {"candleSnapshot"}


class WeightBudget:
    """One budget shared by every client in the process. High-priority work (live lookups,
    position checks) may use all of it; background work (history, market data) leaves a
    reserve, so alerts are never stuck behind bulk downloads."""
    def __init__(self, per_minute=1000, reserve=250):
        self.cap = float(per_minute)
        self.rate = per_minute / 60.0
        self.reserve = reserve
        self.tokens = self.cap
        self.t = time.time()
        self.lock = threading.Lock()

    def _refill(self):
        now = time.time()
        self.tokens = min(self.cap, self.tokens + (now - self.t) * self.rate)
        self.t = now

    def acquire(self, weight, high=False):
        need = weight + (0 if high else self.reserve)
        while True:
            with self.lock:
                self._refill()
                if self.tokens >= need:
                    self.tokens -= weight
                    return
                wait = (need - self.tokens) / self.rate
            time.sleep(min(max(wait, 0.05), 5))

    def charge(self, weight):     # extra weight known only after the response (items returned)
        with self.lock:
            self._refill()
            self.tokens -= weight

    def penalize(self):            # got HTTP 429: back off hard
        with self.lock:
            self.tokens = min(self.tokens, -self.cap / 4)


BUDGET = WeightBudget()


class HLClient:
    def __init__(self, cfg, high_priority=False):
        self.url = cfg["api_url"]
        self.lb_url = cfg["leaderboard_url"]
        self.high = high_priority
        self.s = requests.Session()
        self.s.headers["Content-Type"] = "application/json"
        key = (cfg.get("data_provider") or {}).get("goldrush_api_key")
        self.unmetered = bool(key)            # GoldRush has no rate limits
        if key:
            self.s.headers["Authorization"] = f"Bearer {key}"

    def _wait(self):   # leaderboard (different host, not weighted): just be polite
        time.sleep(0.2)

    def post(self, body, retries=5):
        kind = body.get("type", "")
        base = 2 if kind in LIGHT else 20
        delay = 2.0
        for attempt in range(retries):
            if not self.unmetered:
                BUDGET.acquire(base, self.high)
            try:
                r = self.s.post(self.url, json=body, timeout=30)
                if r.status_code in (401, 403) and self.unmetered:
                    raise RuntimeError("GoldRush rejected the API key (check it in config.json or rerun goldrush-setup)")
                if r.status_code == 429:
                    BUDGET.penalize()
                    raise requests.HTTPError("HTTP 429 (rate limited)")
                if r.status_code >= 500:
                    raise requests.HTTPError(f"HTTP {r.status_code}")
                r.raise_for_status()
                data = r.json()
                if isinstance(data, list) and not self.unmetered:
                    if kind in PER_20_ITEMS:
                        BUDGET.charge(len(data) // 20)
                    elif kind in PER_60_ITEMS:
                        BUDGET.charge(len(data) // 60)
                return data
            except (requests.RequestException, ValueError) as e:
                if attempt == retries - 1:
                    raise
                log.warning("info request failed (%s), retrying in %.0fs", e, delay)
                time.sleep(delay)
                delay = min(delay * 2, 60)

    # ---- endpoints -------------------------------------------------------
    def leaderboard(self):
        self._wait()
        r = self.s.get(self.lb_url, timeout=120)
        r.raise_for_status()
        return r.json().get("leaderboardRows", [])

    def meta_and_ctxs(self):
        return self.post({"type": "metaAndAssetCtxs"})

    def user_fills_by_time(self, user, start_ms, end_ms=None, aggregate=True):
        body = {"type": "userFillsByTime", "user": user, "startTime": int(start_ms),
                "aggregateByTime": aggregate}
        if end_ms:
            body["endTime"] = int(end_ms)
        return self.post(body)

    def candles(self, coin, interval, start_ms, end_ms):
        return self.post({"type": "candleSnapshot", "req": {
            "coin": coin, "interval": interval, "startTime": int(start_ms), "endTime": int(end_ms)}})

    def funding_history(self, coin, start_ms, end_ms=None):
        body = {"type": "fundingHistory", "coin": coin, "startTime": int(start_ms)}
        if end_ms:
            body["endTime"] = int(end_ms)
        return self.post(body)

    def clearinghouse_state(self, user):
        return self.post({"type": "clearinghouseState", "user": user})
