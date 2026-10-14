"""System-tray icon (Windows notification area): left-click opens the dashboard, right-click
for status, pause/resume alerts, restart and quit. Optional: if the tray isn't available
(no desktop, missing library), EdgeLab simply runs without it."""
import logging
import threading
import time
import webbrowser

from . import config

log = logging.getLogger("edgelab.tray")


def available():
    try:
        import pystray  # noqa: F401
        from PIL import Image  # noqa: F401
        return True
    except Exception as e:
        log.info("tray not available: %s", e)
        return False


def _image(color=(147, 180, 255)):
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(27, 36, 51, 255))
    d.rectangle((18, 16, 24, 48), fill=color)                     # an "E": spine
    for y in (16, 29, 42):
        d.rectangle((18, y, 46 if y != 29 else 40, y + 6), fill=color)
    return img


def _status_text():
    try:
        from .db import connect, kv_get
        con = connect(readonly=True)
        now, live, hist = kv_get(con, "now"), kv_get(con, "live"), kv_get(con, "history")
        v = con.execute("SELECT COUNT(*) FROM trader_scores WHERE tier='verified'").fetchone()[0]
        paused = kv_get(con, "alerts_paused", False)
        con.close()
        parts = [now["label"] + "…" if now else ("Scanning %d coins live" % live["coins"] if live and live.get("coins") else "Running")]
        if hist and hist.get("total") and hist["done"] < hist["total"]:
            parts.append(f"history {hist['done']}/{hist['total']}")
        parts.append(f"{v} verified")
        if paused:
            parts.append("alerts paused")
        return ", ".join(parts)
    except Exception:
        return "Running"


def run(request_stop, request_restart, engine_alive=None):
    """Blocks in the calling (main) thread until Quit or until the engine stops by itself (e.g. stop_background).
    request_* are callbacks into the engine; engine_alive() tells us when it has finished."""
    import pystray
    from .db import connect, kv_get, kv_set
    url = f"http://127.0.0.1:{config.load().get('dashboard_port', 8765)}"
    state = {"text": "Starting…"}

    def paused():
        try:
            c = connect(readonly=True)
            p = kv_get(c, "alerts_paused", False)
            c.close()
            return bool(p)
        except Exception:
            return False

    def toggle_alerts(icon, item):
        c = connect()
        kv_set(c, "alerts_paused", not paused())
        c.close()
        icon.update_menu()

    def quit_(icon, item):
        icon.title = "EdgeLab: stopping…"
        request_stop()
        icon.stop()

    def restart(icon, item):
        request_restart()

    menu = pystray.Menu(
        pystray.MenuItem("Open dashboard", lambda i, it: webbrowser.open(url), default=True),
        pystray.MenuItem(lambda item: state["text"], None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(lambda item: "Resume alerts" if paused() else "Pause alerts", toggle_alerts),
        pystray.MenuItem("Restart EdgeLab", restart),
        pystray.MenuItem("Quit EdgeLab", quit_))
    icon = pystray.Icon("EdgeLab", _image(), "EdgeLab", menu)

    def refresher():
        while icon.visible is not False:
            state["text"] = _status_text()
            try:
                icon.title = ("EdgeLab: " + state["text"])[:120]   # hover tooltip
                icon.update_menu()
            except Exception:
                pass
            time.sleep(10)
    threading.Thread(target=refresher, daemon=True).start()
    if engine_alive is not None:
        def close_when_engine_ends():
            # an engine stop from outside (stop-request file, crash give-up) must also end this loop
            while engine_alive():
                time.sleep(1)
            icon.stop()
        threading.Thread(target=close_when_engine_ends, daemon=True).start()
    icon.run()
