"""Take the README's pictures from an invented family: screenshots.py (needs Google Chrome and a built website)."""

import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

os.environ["FAMILY_HUB_HOME"] = tempfile.mkdtemp(prefix="hub-pictures-")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright

import server

out = server.ROOT / "docs" / "images"
out.mkdir(parents=True, exist_ok=True)
site = server.make(0)
threading.Thread(target=site.serve_forever, daemon=True).start()
with sync_playwright() as p:
    page = p.chromium.launch(channel="chrome").new_page(
        viewport={"width": 1280, "height": 860}, device_scale_factor=1.5, reduced_motion="reduce"
    )

    def shoot(name):
        page.wait_for_timeout(900)
        page.screenshot(path=out / f"{name}.jpg", type="jpeg", quality=82)

    page.goto(f"http://127.0.0.1:{site.server_port}/")
    page.get_by_text("How many kids?").wait_for()
    shoot("setup")
    subprocess.run([sys.executable, str(Path(__file__).with_name("demo_data.py"))], check=True)
    server.keychain.has = lambda name: True  # the invented family has connected everything
    page.reload()
    page.get_by_text("Course Snapshot").wait_for()
    page.get_by_role("button", name="Hide this").click()
    shoot("dashboard")
    while (
        alerts := page.get_by_role("button", name="Dismiss: ")
    ).count():  # the other pictures are about their own tab
        left = alerts.count()
        alerts.first.click()
        page.wait_for_function("n => document.querySelectorAll('[aria-label^=\"Dismiss: \"]').length < n", arg=left)
    page.reload()
    page.get_by_text("Course Snapshot").wait_for()
    for tab, name in (("Calendar", "calendar"), ("Communications", "messages")):
        page.get_by_role("navigation").get_by_role("button", name=tab).click()
        shoot(name)
