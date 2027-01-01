"""Family School Hub.

app.py            install or restart the app, then open it in the browser
app.py --serve    run in the background (started when you sign in to the computer)
"""

import json
import logging
import sys
import threading
import time
import urllib.request
import webbrowser
from logging.handlers import RotatingFileHandler

import alerts
import appdir
import autostart
import household
import server
import view
from notify import notify
from store.local import Local

log = logging.getLogger("sync")

ADDRESS = f"http://localhost:{server.PORT}"
CHECK_EVERY = 10 * 60


def running(version: str | None = None) -> bool:
    """Whether the app answers, and if a version is given, whether it's that one."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{server.PORT}/api/ping", timeout=3) as reply:
            answer = json.load(reply)
        return answer.get("app") == server.NAME and version in (None, answer.get("version"))
    except (OSError, ValueError):
        return False


def stop_old() -> None:
    if running():
        request = urllib.request.Request(
            f"http://127.0.0.1:{server.PORT}/api/quit",
            b"{}",
            {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{server.PORT}"},
        )
        try:
            urllib.request.urlopen(request, timeout=5).close()
        except OSError:
            pass
        time.sleep(1.5)


def show_alerts() -> None:
    """Pops up what is due, for whoever's view is open. alerts.py decides what and when."""
    if server.settings():
        for message in alerts.popups(Local(), *household.load(), view.student(), alerts.clock()):
            notify(message)


def keep_updated() -> None:
    """main.py decides what is due, so a computer that was asleep or offline simply catches up."""
    while True:
        try:
            if server.settings():
                server.updater.start("--if-stale")
        except Exception as error:  # a failed start must not end automatic updates
            log.error("Automatic update check failed: %s", type(error).__name__)
        try:
            show_alerts()
        except Exception as error:
            log.error("Alerts failed: %s", type(error).__name__)
        time.sleep(CHECK_EVERY)


def serve() -> None:
    appdir.prepare()
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[RotatingFileHandler(appdir.HOME / "server.log", maxBytes=200_000, backupCount=1, encoding="utf-8")],
    )
    web = server.make()
    threading.Thread(target=keep_updated, daemon=True).start()
    web.serve_forever()


def install() -> None:
    appdir.prepare()
    if appdir.WINDOWS:
        stop_old()
    autostart.start()
    for _ in range(60):
        if running():
            webbrowser.open(ADDRESS)
            print(f"\nFamily School Hub is running. Open it any time at {ADDRESS}\nYou can close this window.")
            return
        time.sleep(0.5)
    raise SystemExit("The app did not start. Restart the computer, then try again.")


if __name__ == "__main__":
    serve() if "--serve" in sys.argv else install()
