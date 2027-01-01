"""What went wrong, in a family's words, and a pop-up on the Mac or Windows that says it."""

import os
import subprocess

import appdir

SCRIPT = 'on run argv\ndisplay notification (item 1 of argv) with title "Family School Hub"\nend run'

# Windows has no command for this, but its own PowerShell can ask for one. No double quotes: they'd be lost on the way.
WINDOWS_ID = "FamilySchoolHub"
WINDOWS_KEY = rf"Software\Classes\AppUserModelId\{WINDOWS_ID}"
WINDOWS_SCRIPT = f"""$ErrorActionPreference = 'Stop'
$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$page = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$text = $page.GetElementsByTagName('text')
$null = $text.Item(0).AppendChild($page.CreateTextNode('Family School Hub'))
$null = $text.Item(1).AppendChild($page.CreateTextNode($env:FAMILY_HUB_MESSAGE))
$toast = New-Object Windows.UI.Notifications.ToastNotification $page
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{WINDOWS_ID}').Show($toast)"""

SOURCE_NAMES = {
    "gmail": "School email",
    "skyward": "Skyward",
    "canvas": "Canvas",
    "summaries": "Email summaries",
    "calendar": "School calendars",
    "family": "Google Calendar",
}
NO_SIGN_IN = (
    "is not in Keychain",
    "Keychain did not answer",
    "is not saved on this computer",
    "open a saved password",
)  # keychain.py's messages


def explain(source: str, error: str) -> str:
    """A bare error name, such as TimeoutError, means nothing to a family, so leave it out."""
    failed = f"{SOURCE_NAMES.get(source, source)} could not update"
    if any(words in error for words in NO_SIGN_IN):
        error = "The saved sign-in could not be opened. If this keeps happening, enter it again in Settings"
    return f"{failed}." if error.isidentifier() else f"{failed}: {error.rstrip('.')}."


def notify(message: str) -> None:
    """Show a notification. The message is passed beside the script, never put inside it."""
    if appdir.TESTING:
        return
    try:
        if appdir.WINDOWS:
            _name_for_windows()
            _windows(message)
        else:
            subprocess.run(["/usr/bin/osascript", "-e", SCRIPT, message], capture_output=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        pass


def _windows(message: str):
    shell = os.path.join(
        os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe"
    )
    return subprocess.run(
        [shell, "-NoProfile", "-NonInteractive", "-Command", WINDOWS_SCRIPT],
        capture_output=True,
        timeout=30,
        env=os.environ | {"FAMILY_HUB_MESSAGE": message},
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def _name_for_windows() -> None:
    """Windows only shows pop-ups from a program it knows by name. This is kept for this person only."""
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, WINDOWS_KEY) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, "Family School Hub")


def forget() -> None:
    """Takes that name away again when the app is removed."""
    if appdir.WINDOWS:
        import winreg

        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, WINDOWS_KEY)
        except OSError:
            pass
