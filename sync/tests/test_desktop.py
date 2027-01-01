"""The desktop app is one program with several jobs. The zip version must keep working as before."""

import ast
import plistlib
import re
import sys
import threading
from pathlib import Path

import pytest

import app
import appdir
import autostart
import desktop
import server

SYNC = Path(server.__file__).resolve().parent
SITE = SYNC.parent / "frontend" / "src"
PROGRAM = "/Applications/Family School Hub.app/Contents/MacOS/Family School Hub"


@pytest.fixture
def packaged(monkeypatch):
    for module in (appdir, autostart):
        monkeypatch.setattr(module, "PACKAGED", True)
    monkeypatch.setattr(sys, "executable", PROGRAM)


@pytest.fixture
def real(monkeypatch, tmp_path):
    """As if this weren't a test, but with every system call only written down."""
    calls = []
    monkeypatch.setattr(autostart, "TESTING", False)
    monkeypatch.setattr(autostart, "_entry", lambda: tmp_path / "start" / "entry")
    monkeypatch.setattr(autostart, "_launchctl", lambda *a: calls.append(a) or 0)
    monkeypatch.setattr(autostart.subprocess, "Popen", lambda *a, **k: calls.append(a[0]))
    monkeypatch.setattr(autostart.os, "_exit", lambda code: calls.append("exit"))
    return calls


def test_each_job_has_a_command_from_source():
    assert appdir.program("--serve") == [sys.executable, str(SYNC / "app.py"), "--serve"]
    assert appdir.program("--update") == [sys.executable, str(SYNC / "main.py")]
    assert not appdir.PACKAGED and appdir.ROOT == SYNC.parent


def test_the_packaged_app_runs_itself(packaged):
    assert appdir.program("--serve") == [PROGRAM, "--serve"] and appdir.program("--update") == [PROGRAM, "--update"]


def test_an_update_uses_that_command(packaged, monkeypatch):
    started = []
    monkeypatch.setattr(server.subprocess, "Popen", lambda command, **k: started.append(command))
    server.Updater().start("--if-stale")
    assert started[0][-3:] == [PROGRAM, "--update", "--if-stale"]


@pytest.mark.skipif(appdir.WINDOWS, reason="Mac only")
def test_mac_sign_in_entry(packaged):
    entry = plistlib.loads(autostart.contents())
    assert entry["ProgramArguments"] == [PROGRAM, "--serve"] and entry["WorkingDirectory"] == str(Path(PROGRAM).parent)
    assert entry["Label"] == "com.familyschoolhub.app" and entry["RunAtLoad"] and entry["KeepAlive"]


@pytest.mark.skipif(appdir.WINDOWS, reason="Mac only")
def test_mac_sign_in_entry_from_source():
    entry = plistlib.loads(autostart.contents())
    assert entry["ProgramArguments"] == [sys.executable, str(SYNC / "app.py"), "--serve"] and entry[
        "WorkingDirectory"
    ] == str(SYNC)


def test_windows_sign_in_entry(monkeypatch):
    monkeypatch.setattr(autostart, "WINDOWS", True)
    monkeypatch.setattr(autostart, "program", lambda option: ["C/py/python.exe", "C/a b/app.py", option])
    assert (
        autostart.contents().decode("utf-16").replace("\\", "/")
        == 'CreateObject("WScript.Shell").Run """C/py/pythonw.exe"" ""C/a b/app.py"" ""--serve""", 0, False\r\n'
    )
    monkeypatch.setattr(autostart, "PACKAGED", True)
    monkeypatch.setattr(autostart, "program", lambda option: ["C/a b/Hub.exe", option])
    assert (
        autostart.contents().decode("utf-16").replace("\\", "/")
        == 'CreateObject("WScript.Shell").Run """C/a b/Hub.exe"" ""--serve""", 0, False\r\n'
    )


def test_a_try_out_copy_never_touches_sign_in(monkeypatch, real, tmp_path):
    monkeypatch.setattr(autostart, "TESTING", True)
    (tmp_path / "start").mkdir()
    (tmp_path / "start" / "entry").write_text("the family's real one")
    autostart.start()
    autostart.forget()
    autostart.stop()
    assert (
        real == [appdir.program("--serve"), "exit"]
        and (tmp_path / "start" / "entry").read_text() == "the family's real one"
    )


@pytest.mark.skipif(appdir.WINDOWS, reason="Mac only")
def test_a_real_copy_starts_at_sign_in_and_can_be_forgotten(real, tmp_path):
    assert not autostart.current()
    autostart.start()
    assert (tmp_path / "start" / "entry").read_bytes() == autostart.contents() and [c[0] for c in real] == [
        "bootout",
        "bootstrap",
    ]
    assert autostart.current()
    (tmp_path / "start" / "entry").write_bytes(b"the zip version's")
    assert not autostart.current()
    autostart.forget()
    assert not (tmp_path / "start" / "entry").exists()


def test_the_other_port_is_only_for_try_out_copies():
    text = (SYNC / "appdir.py").read_text(encoding="utf-8")
    assert appdir.TESTING and re.search(r"PORT = .*FAMILY_HUB_PORT.* if TESTING else 47800", text)


def test_the_app_knows_its_version(monkeypatch):
    web = server.make(0)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    monkeypatch.setattr(server, "PORT", web.server_address[1])
    try:
        assert re.fullmatch(r"\d+\.\d+\.\d+", appdir.VERSION)
        assert app.running() and app.running(appdir.VERSION) and not app.running("0.0.1")
    finally:
        web.shutdown()


@pytest.fixture
def background(monkeypatch):
    """A pretend background part: what is running, and what was done about it."""
    state = {"version": None, "current": True, "started": 0}

    def start():
        state.update(version=appdir.VERSION, started=state["started"] + 1)

    monkeypatch.setattr(app, "running", lambda v=None: state["version"] is not None and v in (None, state["version"]))
    monkeypatch.setattr(app, "stop_old", lambda: state.update(version=None))
    monkeypatch.setattr(autostart, "current", lambda: state["current"])
    monkeypatch.setattr(autostart, "start", start)
    monkeypatch.setattr(desktop.time, "sleep", lambda s: None)
    return state


@pytest.mark.parametrize(
    "version, current, starts",
    [(None, False, 1), (appdir.VERSION, True, 0), ("0.4.0", True, 1), (appdir.VERSION, False, 1)],
)
def test_opening_the_app_starts_or_replaces_the_background_part(background, version, current, starts):
    background.update(version=version, current=current)
    assert desktop.ready() is True and background["started"] == starts


def test_a_background_part_that_never_starts(background, monkeypatch):
    monkeypatch.setattr(autostart, "start", lambda: None)
    assert desktop.ready() is False

    def refuse():
        raise SystemExit("no")

    monkeypatch.setattr(autostart, "start", refuse)
    assert desktop.ready() is False


@pytest.mark.parametrize(
    "place, wrong",
    [
        (PROGRAM, False),
        ("/Volumes/Family School Hub/Family School Hub.app/Contents/MacOS/Family School Hub", True),
        (
            "/private/var/folders/x/T/AppTranslocation/ABC/d/Family School Hub.app/Contents/MacOS/Family School Hub",
            True,
        ),
    ],
)
def test_a_copy_that_will_disappear_is_noticed(monkeypatch, place, wrong):
    monkeypatch.setattr(sys, "executable", place)
    assert desktop.temporary() is wrong


@pytest.mark.parametrize("option", ["--update", "--serve", "--check", None])
def test_options_choose_the_job(monkeypatch, option):
    import main as update

    done = []
    monkeypatch.setattr(update, "main", lambda: done.append(("--update", sys.argv[1:])) or 3)
    monkeypatch.setattr(app, "serve", lambda: done.append(("--serve", sys.argv[1:])))
    monkeypatch.setattr(desktop, "check", lambda: done.append(("--check", sys.argv[1:])) or 0)
    monkeypatch.setattr(desktop, "show", lambda: done.append((None, sys.argv[1:])))
    monkeypatch.setattr(
        sys, "argv", ["hub"] + ([option, "--if-stale"] if option == "--update" else [option] if option else [])
    )
    assert desktop.main() == (3 if option == "--update" else 0)
    assert len(done) == 1 and done[0][0] == option
    if option == "--update":
        assert done[0][1] == ["--if-stale"]


def test_quitting_stops_updates_too(monkeypatch):
    done = []
    monkeypatch.setattr(app, "stop_old", lambda: done.append("stopped"))
    desktop.quit_all(type("Window", (), {"destroy": lambda self: done.append("closed")})())
    assert done == ["stopped", "closed"]


def test_the_zip_version_never_needs_the_window_library():
    for name in ("app.py", "server.py", "main.py", "autostart.py", "appdir.py", "desktop.py"):
        for node in ast.parse((SYNC / name).read_text(encoding="utf-8")).body:  # only what loads right away
            names = (
                [a.name for a in node.names]
                if isinstance(node, ast.Import)
                else [node.module]
                if isinstance(node, ast.ImportFrom)
                else []
            )
            assert not any(n.split(".")[0] == "webview" for n in names), name


def test_every_link_to_another_site_opens_in_the_browser():
    found = 0
    for path in [*SITE.rglob("*.tsx")]:
        for tag in re.findall(r"<a\b.*?>", path.read_text(encoding="utf-8").replace("=>", "= "), re.S):
            found += 1
            assert 'target="_blank"' in tag or 'href="#' in tag or 'href="/' in tag, f"{path.name}: {tag[:120]}"
    assert found >= 3
