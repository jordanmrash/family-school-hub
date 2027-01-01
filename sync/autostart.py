"""Starts the app when this person signs in to the computer, and keeps it running in the background."""

import os
import subprocess
from pathlib import Path

from appdir import HOME, LABEL, PACKAGED, TESTING, WINDOWS, program


def _entry() -> Path:
    if WINDOWS:
        return Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/Family School Hub.vbs"
    return Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"


def current() -> bool:
    """Whether this copy, in this place, is the one that starts at sign-in."""
    return TESTING or (_entry().exists() and _entry().read_bytes() == contents())


def contents() -> bytes:
    command = program("--serve")
    if WINDOWS:
        if not PACKAGED:
            command[0] = str(Path(command[0]).with_name("pythonw.exe"))
        line = " ".join(f'""{part}""' for part in command)
        return f'CreateObject("WScript.Shell").Run "{line}", 0, False\r\n'.encode("utf-16")
    import plistlib

    return plistlib.dumps(
        {
            "Label": LABEL,
            "ProgramArguments": command,
            "WorkingDirectory": str(Path(command[-2]).parent),
            "RunAtLoad": True,
            "KeepAlive": True,
            "StandardOutPath": str(HOME / "app.log"),
            "StandardErrorPath": str(HOME / "app.log"),
        }
    )


def _launchctl(*args) -> int:
    return subprocess.run(["/bin/launchctl", *args], capture_output=True).returncode


def start() -> None:
    if TESTING:
        subprocess.Popen(program("--serve"), start_new_session=True)
        return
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
    if TESTING:
        return
    _entry().unlink(missing_ok=True)


def stop() -> None:
    if not WINDOWS and not TESTING:
        _launchctl("bootout", f"gui/{os.getuid()}/{LABEL}")  # ends this process too
    os._exit(0)
