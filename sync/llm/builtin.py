"""The built-in AI engine: starts llama-server on a free port, stops it when done."""

import json
import os
import secrets
import socket
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import appdir

ENGINE_VERSION = "b13741"
MODEL_FILE = "Qwen3.5-4B-Q4_K_M.gguf"
MODEL_SIZE = 2740937888  # exact bytes


def folder() -> Path:
    """vendor/ inside sys._MEIPASS if frozen (PyInstaller), else in the repo root."""
    if getattr(sys, "_MEIPASS", None):
        return Path(sys._MEIPASS) / "vendor"
    return Path(__file__).parent.parent.parent / "vendor"


def _engine_path() -> Path:
    """Path to the engine executable, accounting for Windows .exe extension."""
    v = folder()
    engine_name = "llama-server.exe" if sys.platform == "win32" else "llama-server"
    return v / f"llama-{ENGINE_VERSION}" / engine_name


def _model_path() -> Path:
    """Path to the model file."""
    return folder() / MODEL_FILE


def check():
    """Raise ModelUnavailable if the engine or model is missing or damaged."""
    from llm.runner import ModelUnavailable

    engine = _engine_path()
    model = _model_path()

    if not engine.exists():
        raise ModelUnavailable("The built-in AI is missing or damaged. Please install the app again.")
    if not model.exists():
        raise ModelUnavailable("The built-in AI is missing or damaged. Please install the app again.")
    if model.stat().st_size != MODEL_SIZE:
        raise ModelUnavailable("The built-in AI is missing or damaged. Please install the app again.")


def _free_port() -> int:
    """Bind to port 0 to get a free one."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _windows_job(process) -> int:
    """Tie the engine to this program: Windows ends it when this program's handle to the job closes, for any reason."""
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class Extended(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", Basic),
            ("IoInfo", ctypes.c_uint64 * 6),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes, kernel.CreateJobObjectW.restype = (
        [ctypes.c_void_p, wintypes.LPCWSTR],
        wintypes.HANDLE,
    )
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    job, limits = kernel.CreateJobObjectW(None, None), Extended()
    limits.BasicLimitInformation.LimitFlags = 0x2000  # end the engine when the job closes
    if not (
        job
        and kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits))
        and kernel.AssignProcessToJobObject(job, int(process._handle))
    ):
        process.kill()
        raise OSError("the engine could not be tied to this program")
    return job


def _start_engine(
    model_path: Path, engine_path: Path, port: int, key: str, processor_only: bool = False
) -> subprocess.Popen:
    """Start llama-server with the given options. Returns the process."""
    options = [
        str(engine_path),
        "--model",
        str(model_path),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--ctx-size",
        "8192",
        "--parallel",
        "1",
        "--log-disable",
    ]
    if processor_only:
        options += ["--device", "none"]

    env = {**os.environ, "LLAMA_API_KEY": key}

    if sys.platform == "win32":
        # Windows: start directly with CREATE_NO_WINDOW, in a job object that kills it on close
        process = subprocess.Popen(
            options,
            creationflags=0x08000000,  # CREATE_NO_WINDOW
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
        )
        job = _windows_job(process)
        process._job = job  # keep job reference on the process
        return process
    else:
        # Mac: use the TIE pattern so the engine dies when our end of the pipe closes
        TIE = 'exec 3<&0; (cat <&3 >/dev/null; kill -9 $$) 2>/dev/null & exec "$@" 3<&-'
        return subprocess.Popen(
            ["/bin/sh", "-c", TIE, "sh", *options],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
        )


def _wait_for_health(port: int, process: subprocess.Popen | None = None, timeout: int = 180) -> bool:
    """Wait for the engine's /health endpoint to respond. Returns True if ready.

    Stops waiting at once if the process has ended.
    """
    import urllib.error
    import urllib.request

    url = f"http://127.0.0.1:{port}/health"
    start = time.time()
    while time.time() - start < timeout:
        if process is not None and process.poll() is not None:
            return False  # the process ended before becoming healthy
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, OSError, TimeoutError):
            pass
        time.sleep(0.5)
    return False


def _remember_processor() -> None:
    """Save that the processor works, for next time."""
    builtin_json = appdir.HOME / "builtin.json"
    builtin_json.parent.mkdir(parents=True, exist_ok=True)
    builtin_json.write_text(json.dumps({"processor": ENGINE_VERSION, "since": date.today().isoformat()}))


def _load_processor_note() -> bool:
    """Read builtin.json. Returns True if processor-only mode is saved and still valid.

    A note older than 14 days, or one with damaged/strange data, counts as not there.
    """
    builtin_json = appdir.HOME / "builtin.json"
    try:
        data = json.loads(builtin_json.read_text())
    except (OSError, ValueError, KeyError, TypeError):
        return False  # a damaged or strange builtin.json counts as not there

    if not isinstance(data, dict) or data.get("processor") != ENGINE_VERSION:
        return False

    try:
        saved = datetime.strptime(data.get("since", ""), "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return False

    return date.today() - saved <= timedelta(days=14)


class Engine:
    """Context manager that starts the engine and always stops it on the way out."""

    def __init__(self):
        self.process = None
        self.port = None
        self.key = None
        self.url = None
        self.processor_only = False

    def __enter__(self):
        check()
        engine_path = _engine_path()
        model_path = _model_path()

        # Check if we should use processor only (from builtin.json)
        # Ignore the note after 14 days, so one bad moment doesn't make the app slow forever
        self.processor_only = _load_processor_note()

        self.port = _free_port()
        self.key = secrets.token_hex(24)

        # Try to start on graphics first (unless we already know processor is needed)
        graphics_tried_and_failed = False
        if not self.processor_only:
            try:
                self.process = _start_engine(model_path, engine_path, self.port, self.key, processor_only=False)
                if _wait_for_health(
                    self.port, self.process, timeout=180
                ):  # slow disks need more than 30 seconds to read the model
                    self.url = f"http://127.0.0.1:{self.port}/v1"
                    return self
                else:
                    # Graphics didn't work, stop it
                    graphics_tried_and_failed = True
                    self._stop()
            except Exception:
                graphics_tried_and_failed = True
                self._stop()

        # Try processor only
        self.processor_only = True
        self.process = _start_engine(model_path, engine_path, self.port, self.key, processor_only=True)
        if not _wait_for_health(self.port, self.process, timeout=180):
            self._stop()
            from llm.runner import ModelUnavailable

            raise ModelUnavailable("The built-in AI is missing or damaged. Please install the app again.")

        # Remember that processor works, for next time — only if graphics was tried and failed just now
        if graphics_tried_and_failed:
            _remember_processor()

        self.url = f"http://127.0.0.1:{self.port}/v1"
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._stop()
        return False

    def _stop(self):
        """Stop the engine process."""
        if self.process:
            try:
                if self.process.stdin:
                    self.process.stdin.close()
                    self.process.wait(timeout=10)
                else:
                    self.process.kill()
                    self.process.wait(timeout=10)
            except (subprocess.TimeoutExpired, OSError):
                try:
                    self.process.kill()
                    self.process.wait(timeout=5)
                except Exception:
                    pass
            self.process = None

    def recover(self) -> bool:
        """If the process died while on graphics, try processor and return True if it works."""
        if self.processor_only:
            return False  # already on the processor, nothing to recover from

        if self.process and self.process.poll() is None:
            # Process is still running, no recovery needed
            return False

        # Process died, try to restart on processor
        self._stop()
        self.processor_only = True

        engine_path = _engine_path()
        model_path = _model_path()

        self.port = _free_port()
        self.key = secrets.token_hex(24)
        self.process = _start_engine(model_path, engine_path, self.port, self.key, processor_only=True)

        if not _wait_for_health(self.port, self.process, timeout=180):
            self._stop()
            return False

        # Remember that processor works, for next time
        _remember_processor()

        self.url = f"http://127.0.0.1:{self.port}/v1"
        return True
