#!/bin/bash
# Installs or updates Family School Hub for this Mac user, then opens it.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
APP="${FAMILY_HUB_HOME:-$HOME/Library/Application Support/FamilySchoolHubApp}"
UV_VERSION="@UV@"
trap 'echo; echo "Setup did not finish. Check your internet connection, then open this file again."' ERR
echo "Setting up Family School Hub. The first time takes a few minutes..."
mkdir -p "$APP/bin"; chmod 700 "$APP"
export UV_CACHE_DIR="$APP/cache" UV_PYTHON_INSTALL_DIR="$APP/python" UV_NO_CONFIG=1
if [ "$("$APP/bin/uv" --version 2>/dev/null | cut -d' ' -f2)" != "$UV_VERSION" ]; then
  curl -fsSL "https://astral.sh/uv/$UV_VERSION/install.sh" | env UV_UNMANAGED_INSTALL="$APP/bin" sh
fi
launchctl bootout "gui/$(id -u)/com.familyschoolhub.app" 2>/dev/null || true
mkdir -p "$APP/app"
rsync -a --delete --exclude .venv "$HERE/app/" "$APP/app/"
"$APP/bin/uv" sync --quiet --frozen --no-dev --managed-python --python 3.14 --project "$APP/app/sync"
[ -n "${FAMILY_HUB_NO_START:-}" ] || "$APP/app/sync/.venv/bin/python" "$APP/app/sync/app.py"
