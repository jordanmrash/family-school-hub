"""Starts the app when this person signs in to the computer, and keeps it running in the background."""
import os
import subprocess
import sys
from pathlib import Path

from appdir import HOME, LABEL, WINDOWS

SCRIPT = Path(__file__).resolve().with_name("app.py")


def _entry() -> Path:
    if WINDOWS:
        return Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/Family School Hub.vbs"
    return Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"


def contents() -> bytes:
    if WINDOWS:
        python = Path(sys.executable).with_name("pythonw.exe")
        return f'CreateObject("WScript.Shell").Run """{python}"" ""{SCRIPT}"" --serve", 0, False\r\n'.encode("utf-16")
    import plistlib
    return plistlib.dumps({
        "Label": LABEL, "ProgramArguments": [sys.executable, str(SCRIPT), "--serve"], "WorkingDirectory": str(SCRIPT.parent),
        "RunAtLoad": True, "KeepAlive": True, "StandardOutPath": str(HOME / "app.log"), "StandardErrorPath": str(HOME / "app.log")})


def _launchctl(*args) -> int:
    return subprocess.run(["/bin/launchctl", *args], capture_output=True).returncode


def start() -> None:
    entry = _entry()
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_bytes(contents())
    if WINDOWS:
        subprocess.Popen(["wscript.exe", str(entry)])
        return
    domain = f"gui/{os.getuid()}"
    _launchctl("bootout", f"{domain}/{LABEL}")
    for _ in range(20):  # the old copy may take a moment to stop
        if _launchctl("bootstrap", domain, str(entry)) == 0:
            return
        import time
        time.sleep(0.5)
    raise SystemExit("The app could not be started. Restart the computer, then try again.")


def forget() -> None:
    _entry().unlink(missing_ok=True)


def stop() -> None:
    if not WINDOWS:
        _launchctl("bootout", f"gui/{os.getuid()}/{LABEL}")  # ends this process too
    os._exit(0)
