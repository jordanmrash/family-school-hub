"""macOS notifications. Messages never contain grades or email contents."""
import subprocess


def notify(message: str) -> None:
    script = 'on run argv\ndisplay notification (item 1 of argv) with title "Family School Hub"\nend run'
    subprocess.run(["/usr/bin/osascript", "-e", script, message], capture_output=True, timeout=15)
