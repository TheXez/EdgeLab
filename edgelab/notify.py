"""Alerts that reach you outside the browser: Windows desktop notifications and, optionally,
Telegram (so alerts reach your phone). Both are best-effort; failures are logged, never fatal."""
import logging
import os
import subprocess
import sys

import requests

from . import config

log = logging.getLogger("edgelab.notify")

# Toasts need a registered app id; PowerShell's is present on every Windows 10/11 machine.
_PS_APPID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
_PS = r"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
if ($env:EL_URL) { $t.DocumentElement.SetAttribute('activationType', 'protocol'); $t.DocumentElement.SetAttribute('launch', $env:EL_URL) }
$x = $t.GetElementsByTagName('text')
$x.Item(0).AppendChild($t.CreateTextNode($env:EL_TITLE)) > $null
$x.Item(1).AppendChild($t.CreateTextNode($env:EL_BODY)) > $null
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:EL_APPID).Show([Windows.UI.Notifications.ToastNotification]::new($t))
"""


def dashboard_url():
    return f"http://127.0.0.1:{config.load().get('dashboard_port', 8765)}"


def desktop(title, body, url=None):
    """Windows toast. Clicking it opens `url` (the source post, or the dashboard by default)."""
    if sys.platform != "win32":
        return False
    try:
        env = dict(os.environ, EL_TITLE=title[:120], EL_BODY=body[:400], EL_APPID=_PS_APPID,
                   EL_URL=url or dashboard_url())  # no string injection
        subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", _PS],
                         env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=0x08000000)  # no console window
        return True
    except Exception as e:
        log.warning("desktop notification failed: %s", e)
        return False


def telegram(text, token=None, chat_id=None):
    n = config.load()["notify"]
    token, chat_id = token or n.get("telegram_token"), chat_id or n.get("telegram_chat_id")
    if not token or not chat_id:
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True}, timeout=15)
        return r.ok
    except Exception as e:
        log.warning("telegram failed: %s", type(e).__name__)   # the message would contain the bot token
        return False


_wa_sent = []


def whatsapp(text, force=False):
    """Send a WhatsApp message via CallMeBot or the local WhatsApp MCP bridge. Returns (ok, detail)."""
    import time as _t
    w = config.load().get("whatsapp", {})
    mode = w.get("mode")
    if not mode:
        return False, "WhatsApp alerts are off"
    if not force:
        now = _t.time()
        while _wa_sent and now - _wa_sent[0] > 3600:
            _wa_sent.pop(0)
        if len(_wa_sent) >= w.get("max_per_hour", 4):
            return False, "hourly WhatsApp limit reached"
    try:
        if mode == "callmebot":
            r = requests.get("https://api.callmebot.com/whatsapp.php", timeout=30,
                             params={"phone": w["phone"], "apikey": w["callmebot_apikey"], "text": text[:1500]})
            ok = r.ok and "error" not in r.text.lower()[:300]
            detail = r.text[:200]
        elif mode == "bridge":
            headers = {"Content-Type": "application/json"}
            if w.get("bridge_token"):   # forks differ: send both header styles
                headers["Authorization"] = f"Bearer {w['bridge_token']}"
                headers["X-Bridge-Token"] = w["bridge_token"]
            r = requests.post(w["bridge_url"], json={"recipient": w["bridge_recipient"], "message": text[:3000]},
                              headers=headers, timeout=20)
            ok = r.ok
            try:
                j = r.json()
                ok = ok and j.get("success", True) is not False
            except ValueError:
                pass
            detail = f"HTTP {r.status_code} {r.text[:150]}"
        else:
            return False, f"unknown WhatsApp mode {mode!r}"
    except Exception as e:
        log.warning("whatsapp failed: %s", type(e).__name__)   # the message would contain the API key
        return False, type(e).__name__
    if ok:
        _wa_sent.append(_t.time())
    else:
        log.warning("whatsapp send failed: %s", detail)
    return ok, detail


def whatsapp_setup():
    """Interactive setup with a test message before saving."""
    print("WhatsApp alerts go out only for opportunities scoring 85+ (and their exits).\n")
    print("  1. CallMeBot: free, 2-minute setup. Alert text passes through CallMeBot's service.")
    print("  2. My WhatsApp MCP bridge: messages stay on this PC. Uses WhatsApp Web's unofficial protocol,")
    print("     which WhatsApp doesn't officially allow (small risk of account restriction).")
    print("  0. Turn WhatsApp alerts off")
    c = input("\nChoose 1, 2 or 0: ").strip()
    if c == "0":
        config.set_value("whatsapp.mode", "")
        return print("WhatsApp alerts are off.")
    if c == "1":
        print("\nOn https://www.callmebot.com/blog/free-api-whatsapp-messages/ find CallMeBot's current number,")
        print("add it to your contacts, and send it: I allow callmebot to send me messages")
        print("It replies with your API key within a couple of minutes.")
        phone = input("\nYour WhatsApp number with country code (e.g. +905551234567): ").strip().replace(" ", "")
        key = input("API key from CallMeBot: ").strip()
        config.set_value("whatsapp.phone", phone)
        config.set_value("whatsapp.callmebot_apikey", key)
        config.set_value("whatsapp.mode", "callmebot")
    elif c == "2":
        print("\nStart your WhatsApp MCP bridge first (it must be linked to your WhatsApp).")
        url = input("Bridge send URL [http://127.0.0.1:8080/api/send]: ").strip() or "http://127.0.0.1:8080/api/send"
        num = input("Your own WhatsApp number, digits only with country code (e.g. 905551234567): ").strip().lstrip("+").replace(" ", "")
        tok = input("Bridge token, if your fork uses one (see its store folder; Enter if none): ").strip()
        config.set_value("whatsapp.bridge_url", url)
        config.set_value("whatsapp.bridge_recipient", num)
        config.set_value("whatsapp.bridge_token", tok)
        config.set_value("whatsapp.mode", "bridge")
    else:
        return print("Nothing changed.")
    ok, detail = whatsapp("EdgeLab is connected. You'll get WhatsApp alerts for opportunities scoring 85 or more.", force=True)
    if ok:
        print("Test message sent. Check WhatsApp. Restart EdgeLab (tray > Restart) to apply.")
    else:
        config.set_value("whatsapp.mode", "")
        print(f"The test message failed ({detail}). WhatsApp alerts stay off; check the details and try again.")


def send(title, body, url=None):
    n = config.load()["notify"]
    sent = []
    try:
        from .db import connect, kv_get
        c = connect(readonly=True)
        paused = kv_get(c, "alerts_paused", False)
        c.close()
        if paused:          # paused from the tray: opportunities still recorded, just no pop-ups
            return sent
    except Exception:
        pass
    if n.get("desktop", True) and desktop(title, body, url):
        sent.append("desktop")
    if telegram(f"{title}\n{body}" + (f"\n{url}" if url else "")):
        sent.append("telegram")
    return sent


def telegram_setup():
    """Interactive: paste a bot token, message the bot once, and EdgeLab finds your chat id."""
    import time
    print("1. In Telegram, message @BotFather, send /newbot, and follow the steps.")
    print("2. Paste the token it gives you (looks like 123456:ABC-...).")
    token = input("\nBot token: ").strip()
    if not token:
        return print("No token entered; nothing changed.")
    try:
        me = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=15).json()
    except Exception as e:
        return print(f"Couldn't reach Telegram: {e}")
    if not me.get("ok"):
        return print("Telegram rejected that token. Copy it again from @BotFather.")
    name = me["result"]["username"]
    print(f"\n3. Now open Telegram, find @{name}, and send it any message (e.g. 'hi').")
    print("Waiting up to 2 minutes...")
    for _ in range(40):
        ups = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=15).json().get("result", [])
        chats = [u["message"]["chat"]["id"] for u in ups if "message" in u]
        if chats:
            chat_id = str(chats[-1])
            config.set_value("notify.telegram_token", token)
            config.set_value("notify.telegram_chat_id", chat_id)
            telegram("EdgeLab is connected. Opportunity alerts will arrive here.", token, chat_id)
            return print("Connected. A test message is on its way to your Telegram.")
        time.sleep(3)
    print("No message arrived. Run this again and send the bot a message while it waits.")


def goldrush_setup():
    """Paste a GoldRush API key; EdgeLab tests it and switches its data source."""
    print("GoldRush is a paid drop-in replacement for Hyperliquid's API with no rate limits.")
    print("Get a key at https://goldrush.dev, then paste it here (leave empty to switch back to the free API).")
    key = input("\nGoldRush API key: ").strip()
    if not key:
        config.set_value("data_provider.goldrush_api_key", "")
        return print("Using Hyperliquid's free public API. Restart EdgeLab to apply.")
    try:
        r = requests.post(config.GOLDRUSH_INFO, json={"type": "metaAndAssetCtxs"},
                          headers={"Authorization": f"Bearer {key}"}, timeout=20)
    except Exception as e:
        return print(f"Couldn't reach GoldRush: {e}")
    if r.status_code in (401, 403):
        return print("GoldRush rejected that key. Copy it again from your GoldRush dashboard.")
    if not r.ok:
        return print(f"GoldRush answered with HTTP {r.status_code}; key not saved.")
    config.set_value("data_provider.goldrush_api_key", key)
    print("Key works and is saved. Restart EdgeLab (open EdgeLab.exe, press S, then open it again) to switch over.")
