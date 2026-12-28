"""Tests for the built-in AI engine."""
import json
import os
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from llm import builtin
from llm.runner import ModelUnavailable


@pytest.fixture
def fake_engine():
    """A small Python script that serves /health and /v1/chat/completions."""
    script = '''
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/v1/chat/completions":
            length = int(self.headers.get("Content-Length", 0))
            self.rfile.read(length)
            reply = {"choices": [{"message": {"content": json.dumps({"private": False, "money_help": False, "to_ai": []})}}]}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(reply).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):
        pass

port = int(sys.argv[1])
server = HTTPServer(("127.0.0.1", port), Handler)
server.serve_forever()
'''
    # Write to a temp file
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write(script)
        script_path = f.name

    # Start it on a free port
    port = builtin._free_port()
    proc = subprocess.Popen([sys.executable, script_path, str(port)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Wait for it to be ready
    for _ in range(50):
        try:
            import urllib.request
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.1)

    yield port, proc

    # Cleanup
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    os.unlink(script_path)


def test_folder_returns_vendor_inside_meipass_if_frozen(monkeypatch):
    """folder() returns vendor inside sys._MEIPASS if that exists."""
    monkeypatch.setattr(sys, "_MEIPASS", "/tmp/fake", raising=False)
    assert builtin.folder() == Path("/tmp/fake/vendor")


def test_folder_returns_repo_vendor_if_not_frozen(monkeypatch):
    """folder() returns vendor in the repo root if not frozen."""
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    folder = builtin.folder()
    assert folder.name == "vendor"
    # the repo root is the parent of the sync package directory
    assert folder.parent == Path(builtin.__file__).parent.parent.parent


def test_check_raises_if_engine_missing(monkeypatch, tmp_path):
    """check() raises ModelUnavailable if the engine file is missing."""
    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)
    with pytest.raises(ModelUnavailable, match="missing or damaged"):
        builtin.check()


def test_check_raises_if_model_missing(monkeypatch, tmp_path):
    """check() raises ModelUnavailable if the model is missing."""
    v = tmp_path / "vendor"
    v.mkdir()
    engine_dir = v / f"llama-{builtin.ENGINE_VERSION}"
    engine_dir.mkdir()
    (engine_dir / "llama-server").write_text("#!/bin/sh\nexit 0")
    (engine_dir / "llama-server").chmod(0o755)

    monkeypatch.setattr(builtin, "folder", lambda: v)
    with pytest.raises(ModelUnavailable, match="missing or damaged"):
        builtin.check()


def test_check_raises_if_model_wrong_size(monkeypatch, tmp_path):
    """check() raises ModelUnavailable if the model isn't exactly the right size."""
    v = tmp_path / "vendor"
    v.mkdir()
    engine_dir = v / f"llama-{builtin.ENGINE_VERSION}"
    engine_dir.mkdir()
    (engine_dir / "llama-server").write_text("#!/bin/sh\nexit 0")
    (engine_dir / "llama-server").chmod(0o755)

    model = v / builtin.MODEL_FILE
    model.write_text("x" * 100)  # wrong size

    monkeypatch.setattr(builtin, "folder", lambda: v)
    with pytest.raises(ModelUnavailable, match="missing or damaged"):
        builtin.check()


def test_check_passes_if_engine_and_model_ok(fake_vendor):
    """check() doesn't raise if the engine and model are present and correct."""
    builtin.check()  # should not raise


def test_engine_starts_and_stops_on_fake_engine(monkeypatch, fake_engine, fake_vendor):
    """Engine can start and stop a fake engine process."""
    port, proc = fake_engine

    # Monkeypatch to use the fake engine and its port
    monkeypatch.setattr(builtin, "_free_port", lambda: port)
    monkeypatch.setattr(builtin, "_start_engine", lambda *args, **kwargs: proc)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)

    with builtin.Engine() as engine:
        assert engine.url is not None
        assert engine.key is not None
        assert engine.port == port

    # After exiting, process should be stopped
    assert proc.poll() is not None


def test_engine_stops_after_error_inside_with(monkeypatch, fake_engine, fake_vendor):
    """Engine stops even if an error occurs inside the with block."""
    port, proc = fake_engine

    monkeypatch.setattr(builtin, "_start_engine", lambda *args, **kwargs: proc)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)

    with pytest.raises(ValueError):
        with builtin.Engine() as engine:
            raise ValueError("test error")

    assert proc.poll() is not None


@pytest.mark.skipif(not (builtin.folder() / f"llama-{builtin.ENGINE_VERSION}" / "llama-server").exists(),
                    reason="vendor/ not present")
def test_real_engine_starts_and_responds():
    """The real llama-server starts and responds to /health (requires vendor/)."""
    builtin.check()
    with builtin.Engine() as engine:
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{engine.port}/health", timeout=5) as r:
            assert r.status == 200


def test_key_is_not_in_command_line(monkeypatch, fake_vendor):
    """The API key is passed through the environment, not the command line."""
    real, seen = subprocess.Popen, []

    def popen(args, **kwargs):
        seen.append((args, kwargs["env"]))
        return real([sys.executable, "-c", "import time; time.sleep(60)"], **kwargs)  # the pretend engine file can't run

    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)
    with builtin.Engine() as engine:
        key = engine.key
    assert len(seen) == 1 and key not in str(seen[0][0]) and seen[0][1]["LLAMA_API_KEY"] == key


def test_engine_listens_only_on_127_0_0_1(monkeypatch, fake_engine, fake_vendor):
    """The engine listens on 127.0.0.1 only."""
    port, proc = fake_engine

    monkeypatch.setattr(builtin, "_start_engine", lambda *args, **kwargs: proc)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)

    with builtin.Engine() as engine:
        # Try to connect from another interface (should fail)
        import urllib.request
        try:
            # This should fail because the engine is only on 127.0.0.1
            urllib.request.urlopen(f"http://0.0.0.0:{engine.port}/health", timeout=1)
            pytest.fail("Engine should not be accessible on 0.0.0.0")
        except Exception:
            pass  # expected to fail


# --- Step 2: the engine must never outlive the program that started it ---


def test_parent_killed_with_sigkill_takes_engine_with_it(tmp_path):
    """Start a small parent script that starts the fake engine, kill the parent with SIGKILL, and check the engine is gone.

    Uses the real TIE pattern from _start_engine so the test proves the mechanism, not a mock.
    """
    import signal

    # A parent script that starts a long-running fake engine via the same TIE pattern, then sleeps
    parent_script = '''
import subprocess, sys, time
from llm import builtin
engine = [sys.executable, "-c", "import time\\nwhile True: time.sleep(1)"]
if sys.platform == "win32":
    proc = subprocess.Popen(engine)
    job = builtin._windows_job(proc)
else:
    TIE = 'exec 3<&0; (cat <&3 >/dev/null; kill -9 $$) 2>/dev/null & exec "$@" 3<&-'
    proc = subprocess.Popen(["/bin/sh", "-c", TIE, "sh", *engine], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(proc.pid, flush=True)
time.sleep(60)
'''
    parent = subprocess.Popen([sys.executable, "-c", parent_script], cwd=Path(builtin.__file__).parents[1],
                              stdout=subprocess.PIPE, text=True)
    engine_pid = int(parent.stdout.readline().strip())

    # The engine (the sh process) should be alive
    time.sleep(0.5)
    assert _pid_alive(engine_pid), "engine should be running"

    # Kill the parent with SIGKILL — no chance to clean up
    parent.kill()
    parent.wait(timeout=5)

    # Give the TIE pattern a moment to notice the closed pipe and kill the engine
    for _ in range(50):
        if not _pid_alive(engine_pid):
            break
        time.sleep(0.1)
    else:
        # Cleanup and fail
        try:
            import os
            os.kill(engine_pid, signal.SIGTERM if sys.platform == "win32" else signal.SIGKILL)
        except ProcessLookupError:
            pass
        pytest.fail("engine survived the parent's SIGKILL")

    assert not _pid_alive(engine_pid), "engine should be gone"


def _pid_alive(pid: int) -> bool:
    """Check if a process id is alive."""
    if sys.platform == "win32":  # os.kill(pid, 0) isn't a harmless question there
        import ctypes
        kernel = ctypes.WinDLL("kernel32")
        kernel.OpenProcess.restype, kernel.WaitForSingleObject.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_uint32]
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel.OpenProcess(0x100000, False, pid)  # SYNCHRONIZE
        if not handle:
            return False
        running = kernel.WaitForSingleObject(handle, 0) == 0x102  # WAIT_TIMEOUT
        kernel.CloseHandle(handle)
        return running
    try:
        os.kill(pid, 0)
        return True
    except (ProcessLookupError, PermissionError):
        return False


def test_stop_ends_the_engine():
    """Normal stop: the Mac's engine ends when its input closes, and Windows's is ended directly."""
    if sys.platform == "win32":
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    else:
        TIE = 'exec 3<&0; (cat <&3 >/dev/null; kill -9 $$) 2>/dev/null & exec "$@" 3<&-'
        proc = subprocess.Popen(["/bin/sh", "-c", TIE, "sh", "sleep", "60"], stdin=subprocess.PIPE)
    engine = builtin.Engine()
    engine.process = proc
    engine._stop()
    assert proc.poll() is not None and engine.process is None


def test_processor_fallback_and_remembered(monkeypatch, tmp_path):
    """If graphics doesn't become ready, try processor; if that works, remember it."""
    import appdir

    # Use a temp HOME so we don't touch the real one
    monkeypatch.setattr(appdir, "HOME", tmp_path)
    monkeypatch.setattr(builtin.appdir, "HOME", tmp_path)

    calls = []

    def fake_start(model_path, engine_path, port, key, processor_only=False):
        calls.append(processor_only)
        # First call (graphics) fails to become healthy; second (processor) succeeds
        if processor_only:
            return subprocess.Popen(["sleep", "60"])
        return subprocess.Popen(["sleep", "60"])

    monkeypatch.setattr(builtin, "_start_engine", fake_start)
    monkeypatch.setattr(builtin, "check", lambda: None)
    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)

    # First _wait_for_health call (graphics) returns False; second (processor) returns True
    call_count = []

    def fake_health(port, process=None, timeout=180):
        call_count.append(1)
        # First call fails (graphics), second succeeds (processor)
        return len(call_count) == 2

    monkeypatch.setattr(builtin, "_wait_for_health", fake_health)

    with builtin.Engine() as engine:
        assert engine.processor_only is True
        assert engine.url is not None

    # It tried graphics first, then processor
    assert calls == [False, True]

    # The fallback is remembered
    builtin_json = tmp_path / "builtin.json"
    assert builtin_json.exists()
    import json
    data = json.loads(builtin_json.read_text())
    assert data["processor"] == builtin.ENGINE_VERSION
    assert "since" in data  # now saves the date it worked on processor


def test_processor_only_is_used_next_time(monkeypatch, tmp_path):
    """When builtin.json says processor works, skip the graphics attempt."""
    import appdir
    import json
    from datetime import date

    monkeypatch.setattr(appdir, "HOME", tmp_path)
    monkeypatch.setattr(builtin.appdir, "HOME", tmp_path)
    # Write a recent note (today)
    (tmp_path / "builtin.json").write_text(json.dumps({"processor": builtin.ENGINE_VERSION, "since": date.today().isoformat()}))

    calls = []

    def fake_start(model_path, engine_path, port, key, processor_only=False):
        calls.append(processor_only)
        return subprocess.Popen(["sleep", "60"])

    monkeypatch.setattr(builtin, "_start_engine", fake_start)
    monkeypatch.setattr(builtin, "check", lambda: None)
    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)

    with builtin.Engine() as engine:
        assert engine.processor_only is True

    # Only one call, and it's the processor
    assert calls == [True]


def test_processor_note_expires_after_14_days(monkeypatch, tmp_path):
    """A builtin.json note older than 14 days is ignored, so graphics is tried again."""
    import appdir
    import json
    from datetime import date, timedelta

    monkeypatch.setattr(appdir, "HOME", tmp_path)
    monkeypatch.setattr(builtin.appdir, "HOME", tmp_path)
    # Write an old note (15 days ago)
    old = (date.today() - timedelta(days=15)).isoformat()
    (tmp_path / "builtin.json").write_text(json.dumps({"processor": builtin.ENGINE_VERSION, "since": old}))

    calls = []

    def fake_start(model_path, engine_path, port, key, processor_only=False):
        calls.append(processor_only)
        return subprocess.Popen(["sleep", "60"])

    monkeypatch.setattr(builtin, "_start_engine", fake_start)
    monkeypatch.setattr(builtin, "check", lambda: None)
    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)

    with builtin.Engine() as engine:
        pass

    # The old note is ignored, so graphics is tried first
    assert calls[0] is False


def test_damaged_builtin_json_counts_as_not_there(monkeypatch, tmp_path):
    """A damaged or strange builtin.json counts as not there, so graphics is tried."""
    import appdir

    monkeypatch.setattr(appdir, "HOME", tmp_path)
    monkeypatch.setattr(builtin.appdir, "HOME", tmp_path)
    (tmp_path / "builtin.json").write_text("not json at all {{{")

    calls = []

    def fake_start(model_path, engine_path, port, key, processor_only=False):
        calls.append(processor_only)
        return subprocess.Popen(["sleep", "60"])

    monkeypatch.setattr(builtin, "_start_engine", fake_start)
    monkeypatch.setattr(builtin, "check", lambda: None)
    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)

    with builtin.Engine() as engine:
        pass

    # The damaged note is ignored, so graphics is tried first
    assert calls[0] is False


def test_both_fail_raises_model_unavailable(monkeypatch, tmp_path):
    """If graphics and processor both fail, raise the step-1 message."""
    import appdir

    monkeypatch.setattr(appdir, "HOME", tmp_path)
    monkeypatch.setattr(builtin.appdir, "HOME", tmp_path)
    monkeypatch.setattr(builtin, "check", lambda: None)
    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)

    def fake_start(model_path, engine_path, port, key, processor_only=False):
        return subprocess.Popen(["sleep", "60"])

    monkeypatch.setattr(builtin, "_start_engine", fake_start)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: False)

    with pytest.raises(ModelUnavailable, match="missing or damaged"):
        with builtin.Engine():
            pass


def test_engine_recover_returns_true_after_processor_restart(monkeypatch, tmp_path):
    """recover() returns True if the process died and the processor restart works."""
    engine = builtin.Engine()
    engine.process = subprocess.Popen(["false"])  # exits immediately
    engine.processor_only = False
    # Wait for the process to actually exit
    time.sleep(0.2)
    assert engine.process.poll() is not None, "test setup: process should have exited"

    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)
    monkeypatch.setattr(builtin, "_start_engine", lambda *a, **k: subprocess.Popen(["sleep", "60"]))
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)

    assert engine.recover() is True
    assert engine.processor_only is True
    engine._stop()


def test_engine_recover_returns_false_if_process_alive(monkeypatch):
    """recover() returns False if the process is still running."""
    engine = builtin.Engine()
    engine.process = subprocess.Popen(["sleep", "60"])

    assert engine.recover() is False
    engine._stop()


def test_engine_recover_returns_false_if_processor_fails(monkeypatch, tmp_path):
    """recover() returns False if the processor restart doesn't become healthy."""
    engine = builtin.Engine()
    engine.process = subprocess.Popen(["false"])

    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)
    monkeypatch.setattr(builtin, "_start_engine", lambda *a, **k: subprocess.Popen(["sleep", "60"]))
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: False)

    assert engine.recover() is False
    engine._stop()


def test_windows_engine_file_name(monkeypatch, tmp_path):
    """On Windows, the engine file is llama-server.exe, not llama-server."""
    import sys as sys_module

    # Save original platform
    original_platform = sys_module.platform

    try:
        # Mock Windows platform
        monkeypatch.setattr(sys_module, "platform", "win32")

        # Create fake vendor directory with llama-server.exe
        v = tmp_path / "vendor"
        v.mkdir()
        engine_dir = v / f"llama-{builtin.ENGINE_VERSION}"
        engine_dir.mkdir()
        (engine_dir / "llama-server.exe").write_text("#!/bin/sh\nexit 0")
        (engine_dir / "llama-server.exe").chmod(0o755)

        monkeypatch.setattr(builtin, "folder", lambda: v)
        monkeypatch.setattr(builtin, "check", lambda: None)
        monkeypatch.setattr(builtin, "_wait_for_health", lambda *args, **kwargs: True)

        # Track what path _start_engine receives
        seen_paths = []
        def fake_start(model_path, engine_path, port, key, processor_only=False):
            seen_paths.append(engine_path)
            return subprocess.Popen(["sleep", "60"])

        monkeypatch.setattr(builtin, "_start_engine", fake_start)
        monkeypatch.setattr(builtin.appdir, "HOME", tmp_path)

        # This would fail on Windows if we didn't fix the file name
        with builtin.Engine() as engine:
            pass

        # Verify it tried to use llama-server.exe
        assert len(seen_paths) > 0
        assert seen_paths[0].name == "llama-server.exe"

    finally:
        # Restore platform
        monkeypatch.setattr(sys_module, "platform", original_platform)


def test_processor_note_keeps_old_date_when_processor_still_works(monkeypatch, tmp_path):
    """A note from 10 days ago keeps its date after a start (only write when graphics fails just now)."""
    from datetime import datetime, timedelta

    monkeypatch.setattr(builtin.appdir, "HOME", tmp_path)
    old_date = (datetime.now() - timedelta(days=10)).date()
    (tmp_path / "builtin.json").write_text(json.dumps({"processor": builtin.ENGINE_VERSION, "since": old_date.isoformat()}))

    def fake_start(model_path, engine_path, port, key, processor_only=False):
        return subprocess.Popen(["sleep", "60"])

    monkeypatch.setattr(builtin, "_start_engine", fake_start)
    monkeypatch.setattr(builtin, "check", lambda: None)
    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)

    with builtin.Engine() as engine:
        pass

    # The note should still have the old date, not today's date
    data = json.loads((tmp_path / "builtin.json").read_text())
    assert data["since"] == old_date.isoformat()


def test_processor_note_older_than_14_days_tries_graphics_again(monkeypatch, tmp_path):
    """A note from 15 days ago leads to a new try on graphics."""
    from datetime import datetime, timedelta

    monkeypatch.setattr(builtin.appdir, "HOME", tmp_path)
    old_date = (datetime.now() - timedelta(days=15)).date()
    (tmp_path / "builtin.json").write_text(json.dumps({"processor": builtin.ENGINE_VERSION, "since": old_date.isoformat()}))

    calls = []
    def fake_start(model_path, engine_path, port, key, processor_only=False):
        calls.append(processor_only)
        return subprocess.Popen(["sleep", "60"])

    monkeypatch.setattr(builtin, "_start_engine", fake_start)
    monkeypatch.setattr(builtin, "check", lambda: None)
    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)

    with builtin.Engine() as engine:
        pass

    # The old note is ignored, so graphics is tried first
    assert calls[0] is False


def test_builtin_json_empty_list_counts_as_not_there(monkeypatch, tmp_path):
    """builtin.json containing [] must count as not there."""
    monkeypatch.setattr(builtin.appdir, "HOME", tmp_path)
    (tmp_path / "builtin.json").write_text("[]")

    calls = []
    def fake_start(model_path, engine_path, port, key, processor_only=False):
        calls.append(processor_only)
        return subprocess.Popen(["sleep", "60"])

    monkeypatch.setattr(builtin, "_start_engine", fake_start)
    monkeypatch.setattr(builtin, "check", lambda: None)
    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)

    with builtin.Engine() as engine:
        pass

    # The empty list is ignored, so graphics is tried first
    assert calls[0] is False


def test_builtin_json_null_counts_as_not_there(monkeypatch, tmp_path):
    """builtin.json containing null must count as not there."""
    monkeypatch.setattr(builtin.appdir, "HOME", tmp_path)
    (tmp_path / "builtin.json").write_text("null")

    calls = []
    def fake_start(model_path, engine_path, port, key, processor_only=False):
        calls.append(processor_only)
        return subprocess.Popen(["sleep", "60"])

    monkeypatch.setattr(builtin, "_start_engine", fake_start)
    monkeypatch.setattr(builtin, "check", lambda: None)
    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)

    with builtin.Engine() as engine:
        pass

    # The null is ignored, so graphics is tried first
    assert calls[0] is False


def test_builtin_json_number_since_counts_as_not_there(monkeypatch, tmp_path):
    """builtin.json with a number for 'since' must count as not there."""
    monkeypatch.setattr(builtin.appdir, "HOME", tmp_path)
    (tmp_path / "builtin.json").write_text(json.dumps({"processor": builtin.ENGINE_VERSION, "since": 12345}))

    calls = []
    def fake_start(model_path, engine_path, port, key, processor_only=False):
        calls.append(processor_only)
        return subprocess.Popen(["sleep", "60"])

    monkeypatch.setattr(builtin, "_start_engine", fake_start)
    monkeypatch.setattr(builtin, "check", lambda: None)
    monkeypatch.setattr(builtin, "folder", lambda: tmp_path)
    monkeypatch.setattr(builtin, "_wait_for_health", lambda port, process=None, timeout=180: True)

    with builtin.Engine() as engine:
        pass

    # The number since is ignored, so graphics is tried first
    assert calls[0] is False
