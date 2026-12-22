#!/bin/bash
# Install or update the schedule: a quick check every 30 minutes and at login.
# main.py decides whether the daily run is due, so a sleeping Mac simply catches up.
set -euo pipefail
SYNC="$(cd "$(dirname "$0")/.." && pwd)"
LABEL=com.family.schoolsync
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOGS="$HOME/Library/Logs/family-school-hub"
mkdir -p "$LOGS" "$HOME/Library/LaunchAgents"
/usr/bin/python3 - "$SYNC" "$PLIST" "$LOGS" "$LABEL" <<'PY'
import plistlib, sys
from pathlib import Path
sync, plist, logs, label = sys.argv[1:]
plistlib.dump({
    "Label": label,
    "ProgramArguments": ["/usr/bin/caffeinate", "-i", f"{sync}/.venv/bin/python", f"{sync}/main.py", "--if-stale"],
    "WorkingDirectory": sync,
    "EnvironmentVariables": {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "GRPC_VERBOSITY": "NONE"},
    "StartCalendarInterval": [{"Minute": 0}, {"Minute": 30}],
    "RunAtLoad": True,
    "StandardOutPath": f"{logs}/launchd.log",
    "StandardErrorPath": f"{logs}/launchd.log",
}, open(plist, "wb"))
PY
/usr/bin/plutil -lint "$PLIST"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
sleep 1
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "installed"
