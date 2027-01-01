"""What the desktop app does differently on Windows. Windows itself is pretend here."""

import json
import sys
import types

import pytest

import app
import appdir
import desktop


@pytest.fixture
def windows(monkeypatch):
    done = []
    monkeypatch.setattr(appdir, "WINDOWS", True)
    monkeypatch.setattr(desktop, "already_open", lambda: False)
    monkeypatch.setattr(desktop, "has_edge_view", lambda: True)
    monkeypatch.setattr(desktop, "ready", lambda: done.append("ready") or True)
    monkeypatch.setattr("webbrowser.open", lambda address: done.append(address))
    return done


def test_a_second_opening_makes_no_second_window(windows, monkeypatch):
    monkeypatch.setattr(desktop, "already_open", lambda: True)
    monkeypatch.setitem(sys.modules, "webview", None)  # loading it would fail
    desktop.show()
    assert windows == []


def test_without_edges_page_viewer_the_browser_is_used(windows, monkeypatch):
    monkeypatch.setattr(desktop, "has_edge_view", lambda: False)
    monkeypatch.setitem(sys.modules, "webview", None)
    desktop.show()
    assert windows == ["ready", app.ADDRESS]


@pytest.mark.parametrize(
    "works, temporary, shown",
    [(True, False, app.ADDRESS), (False, False, "didn’t start"), (True, True, "Move the app first")],
)
def test_the_window_appears_before_the_background_part_is_ready(windows, monkeypatch, works, temporary, shown):
    pages, order = [], []

    class Window:
        load_url = load_html = lambda self, page: pages.append(page)

    view, menu = types.ModuleType("webview"), types.ModuleType("webview.menu")
    menu.Menu = menu.MenuAction = lambda *a: a
    view.settings, view.create_window = (
        {},
        lambda title, html, **k: pages.append(html) or order.append("window") or Window(),
    )
    view.start = lambda work, **k: work()
    monkeypatch.setitem(sys.modules, "webview", view)
    monkeypatch.setitem(sys.modules, "webview.menu", menu)
    monkeypatch.setattr(desktop, "temporary", lambda: temporary)
    monkeypatch.setattr(desktop, "ready", lambda: order.append("ready") or works)
    desktop.show()
    assert shown in pages[-1] and order == (["window"] if temporary else ["window", "ready"])
    if not temporary:
        assert "Starting…" in pages[0]


def test_the_installer_can_stop_the_background_part(monkeypatch):
    done = []
    monkeypatch.setattr(app, "stop_old", lambda: done.append("stopped"))
    monkeypatch.setattr(app, "serve", lambda: done.append("served"))
    monkeypatch.setattr(desktop, "show", lambda: done.append("shown"))
    monkeypatch.setattr(sys, "argv", ["hub", "--stop"])
    monkeypatch.setattr(desktop, "close_window", lambda: done.append("closed"))
    monkeypatch.setattr(appdir, "WINDOWS", False)
    assert desktop.main() == 0 and done == ["stopped"]
    monkeypatch.setattr(appdir, "WINDOWS", True)
    monkeypatch.setattr(sys, "argv", ["hub", "--stop"])
    assert desktop.main() == 0 and done[1:] == ["closed", "stopped"]


def test_the_check_is_saved_when_there_is_nowhere_to_print(monkeypatch, tmp_path):
    monkeypatch.setattr(appdir, "HOME", tmp_path)
    monkeypatch.setattr(appdir, "ROOT", tmp_path)  # so there is no page
    monkeypatch.setattr("llm.builtin.Engine", lambda: 1 / 0)
    monkeypatch.setattr("playwright.sync_api.sync_playwright", lambda: 1 / 0)
    monkeypatch.setattr(sys, "stdout", None)
    code = desktop.check()
    result = json.loads((tmp_path / "check.json").read_text(encoding="utf-8"))
    assert (
        code == 1
        and result["version"] == appdir.VERSION
        and result["page"] is False
        and "ZeroDivisionError" in result["ai"]
    )


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_the_real_windows_calls_work():
    assert isinstance(desktop.has_edge_view(), bool)
    assert desktop.already_open() is False and desktop.already_open() is True
