"""Kronos as a recorded-only sign on trader-copy alerts.

Offline test (Oct 2026, ~12k moments since Aug 2025): on its own Kronos did not beat fees, but copies where its 4h forecast
agreed with the trader did better (+1.20% vs +0.65% average; day-clustered t about 1.6, so unproven). So it is recorded on
every new copy alert, never scored, and graded in "Does the evidence help?" once copies close.

Same setup as the test: Kronos-small, the last 400 closed 15m candles, 16 bars (4h) ahead, one sample. Runs on its own
thread, one forecast at a time, on CPU unless a GPU is present; any failure just leaves the alert without a forecast.
"""
import json
import logging
import threading

log = logging.getLogger("edgelab.kronos")
BAR, CTX, H = 15 * 60_000, 400, 16
MODEL = "NeoQuasar/Kronos-small"
_LOCK = threading.Lock()
_PRED = None


def _predictor():
    global _PRED
    if _PRED is None:
        import torch
        from .kronos_model import Kronos, KronosPredictor, KronosTokenizer
        torch.set_num_threads(2)   # leave the rest of the CPU to the engine and the dashboard
        tok = KronosTokenizer.from_pretrained("NeoQuasar/Kronos-Tokenizer-base")
        mdl = Kronos.from_pretrained(MODEL)
        _PRED = KronosPredictor(mdl, tok, device="cuda:0" if torch.cuda.is_available() else "cpu", max_context=512)
    return _PRED


def forecast(con, coin, now=None):
    """Kronos's expected 4h return (fraction) for `coin` from its last 400 closed 15m candles, or None."""
    import pandas as pd
    from .db import now_ms
    now = now or now_ms()
    g = pd.read_sql_query("""SELECT t, o AS open, h AS high, l AS low, c AS close, v AS volume FROM candles
                             WHERE coin=? AND interval='15m' AND t+?<=? ORDER BY t DESC LIMIT ?""", con, params=(coin, BAR, now, CTX))
    g = g.iloc[::-1].reset_index(drop=True)
    if len(g) < CTX or (g["t"].diff().dropna() != BAR).any() or now - g["t"].iat[-1] > 2 * BAR:
        return None   # too short, gappy or stale history: no forecast rather than a wrong one
    g["amount"] = g["volume"] * g["close"]
    fut = pd.Series(pd.to_datetime(g["t"].iat[-1] + BAR * (1 + pd.RangeIndex(H)), unit="ms"))
    p = _predictor().predict(g[["open", "high", "low", "close", "volume", "amount"]], pd.Series(pd.to_datetime(g["t"], unit="ms")),
                             fut, pred_len=H, T=1.0, top_p=0.9, sample_count=1, verbose=False)
    return float(p["close"].iat[-1]) / float(g["close"].iat[-1]) - 1


def _record(opp_id, coin, side):
    from .db import connect, now_ms
    con = connect()
    try:
        with _LOCK:
            r = forecast(con, coin)
        if r is None:
            return
        d = json.loads(con.execute("SELECT details FROM opportunities WHERE id=?", (opp_id,)).fetchone()[0] or "{}")
        d["kronos"] = {"pred_4h_pct": round(r * 100, 3), "agree": (r > 0) == (side == "LONG"), "model": MODEL, "at": now_ms()}
        con.execute("UPDATE opportunities SET details=? WHERE id=?", (json.dumps(d, default=str), opp_id))
        con.commit()
    except Exception as e:
        log.warning("kronos forecast for %s failed: %s", coin, e)
    finally:
        con.close()


def record_async(opp_id, coin, side, cfg):
    """Forecast in the background and store it on the opportunity. Only inside the running engine (not in tests or CLI)."""
    from . import daemon
    if daemon.MARKET is None or not cfg.get("kronos", {}).get("enabled", True):
        return
    threading.Thread(target=_record, args=(opp_id, coin, side), daemon=True, name="kronos").start()
