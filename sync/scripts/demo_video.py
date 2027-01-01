"""Record the README's silent demo from an invented family: demo_video.py (needs a Mac, Google Chrome and a built website)."""

import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

os.environ["FAMILY_HUB_HOME"] = tempfile.mkdtemp(prefix="hub-video-")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright

import server

SIZE = {"width": 1120, "height": 760}
# The pointer and the captions are drawn only for the recording.
OVERLAY = """() => {
  if (document.getElementById('demo-pointer')) return;
  const add = (id, style, html = '') => { const e = document.createElement('div'); e.id = id; e.style.cssText = 'position:fixed;z-index:99999;pointer-events:none;' + style; e.innerHTML = html; document.body.append(e); };
  add('demo-caption', 'left:50%;bottom:22px;transform:translateX(-50%);background:#111827;color:#fff;font:600 23px system-ui;padding:13px 26px;border-radius:14px;white-space:nowrap');
  add('demo-ring', 'width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:4px solid #4f46e5;display:none');
  add('demo-pointer', 'left:900px;top:560px', '<svg width="28" height="34" viewBox="0 0 28 34"><path d="M2 2v25l7-6 5 11 5-2-5-11h9z" fill="#111827" stroke="#fff" stroke-width="2"/></svg>');
}"""
frames, at, out = [], [900, 560], server.ROOT / "docs" / "images" / "demo.gif"
folder = Path(tempfile.mkdtemp(prefix="hub-frames-"))
subprocess.run([sys.executable, str(Path(__file__).with_name("demo_data.py"))], check=True)
server.keychain.has = lambda name: True  # the invented family has connected everything
site = server.make(0)
threading.Thread(target=site.serve_forever, daemon=True).start()
with sync_playwright() as p:
    page = p.chromium.launch(channel="chrome").new_page(viewport=SIZE, reduced_motion="reduce")

    def frame(seconds):
        path = folder / f"{len(frames):03}.png"
        page.screenshot(path=path)
        frames.append({"path": str(path), "seconds": seconds})

    def say(text, seconds=3.0):
        page.evaluate("t => { document.getElementById('demo-caption').textContent = t; }", text)
        page.wait_for_timeout(700)
        frame(seconds)

    def scroll(target):
        start = page.evaluate("scrollY")
        for step in (0.3, 0.7, 1):
            page.evaluate("y => scrollTo({top: y, behavior: 'instant'})", start + (target - start) * step)
            frame(0.06)

    def click(where):
        box = where.bounding_box()
        goal, start = [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2], list(at)
        for step in (0.35, 0.75, 1):
            at[:] = [a + (b - a) * step for a, b in zip(start, goal)]
            page.evaluate(
                "([x, y]) => { const s = document.getElementById('demo-pointer').style; s.left = x + 'px'; s.top = y + 'px'; }",
                at,
            )
            frame(0.06 if step < 1 else 0.4)
        page.evaluate(
            "([x, y]) => { const s = document.getElementById('demo-ring').style; s.left = x + 'px'; s.top = y + 'px'; s.display = 'block'; }",
            at,
        )
        frame(0.2)
        page.evaluate("document.getElementById('demo-ring').style.display = 'none'")
        where.click()
        page.wait_for_timeout(700)

    def show(tab):
        """Open a tab, then move past the alerts to what's in it."""
        click(page.get_by_role("navigation").get_by_role("button", name=tab))
        content()

    content = lambda: scroll(
        page.evaluate(
            "[...document.querySelectorAll('h1')].find(h => h.textContent.includes('Hub')).getBoundingClientRect().top + scrollY - 20"
        )
    )
    page.goto(f"http://127.0.0.1:{site.server_port}/")
    page.get_by_text("Course Snapshot").wait_for()
    page.get_by_role("button", name="Hide this").click()
    page.evaluate(OVERLAY)
    say("Three kids, two school districts, one page", 3.5)
    content()
    say("Grades, missing work and what’s due this week", 3.2)
    show("Homework")
    say("Homework from school, plus anything you add", 2.6)
    click(page.get_by_label("Done: Circles problem set"))
    say("Check off what’s due tomorrow…", 1.8)
    scroll(0)
    say("…and its alert goes away", 2.8)
    show("Communications")
    say("Teacher emails become short summaries", 3.8)
    show("Calendar")
    say("School and family plans on one calendar", 3.2)
    show("Grades & Trends")
    say("See how each grade is changing", 3.2)
    scroll(0)
    click(page.get_by_role("button", name="Student view"))
    say("Kids get their own view, without the teacher emails", 3.8)

plan = folder / "frames.json"
plan.write_text(json.dumps(frames))
subprocess.run(["swift", str(Path(__file__).with_name("gif.swift")), str(plan), str(out)], check=True)
print(
    f"{len(frames)} frames, {sum(f['seconds'] for f in frames):.0f} seconds, {out.stat().st_size / 1e6:.1f} MB; stills in {folder}"
)
