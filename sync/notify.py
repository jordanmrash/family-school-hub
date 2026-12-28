"""What went wrong, in a family's words, and a Mac notification that says it."""
import subprocess

import appdir

SCRIPT = "on run argv\ndisplay notification (item 1 of argv) with title \"Family School Hub\"\nend run"

SOURCE_NAMES = {"gmail": "School email", "skyward": "Skyward", "canvas": "Canvas", "summaries": "Email summaries", "calendar": "School calendars", "family": "Google Calendar"}
NO_SIGN_IN = ("is not in Keychain", "Keychain did not answer", "is not saved on this computer", "open a saved password")  # keychain.py's messages


def explain(source: str, error: str) -> str:
    """A bare error name, such as TimeoutError, means nothing to a family, so leave it out."""
    failed = f"{SOURCE_NAMES.get(source, source)} could not update"
    if any(words in error for words in NO_SIGN_IN):
        error = "The saved sign-in could not be opened. If this keeps happening, enter it again in Settings"
    return f"{failed}." if error.isidentifier() else f"{failed}: {error.rstrip('.')}."


def notify(message: str) -> None:
    """Show a notification on the Mac. The message is passed beside the script, never put inside it."""
    if appdir.WINDOWS or appdir.TESTING:
        return
    try:
        subprocess.run(["/usr/bin/osascript", "-e", SCRIPT, message], capture_output=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        pass
