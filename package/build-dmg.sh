#!/bin/bash
# Makes "release/Family School Hub.dmg", the one file to give a family with an Apple-chip Mac.
set -euo pipefail
cd "$(dirname "$0")/.."
./package/build-app.sh
APP="release/Family School Hub.app" DMG="release/Family School Hub.dmg"
# Nothing from this computer may be inside: no home folder, notes, tests or family settings.
if grep -rlaF -e "$HOME" "$APP" || find "$APP" \( -name handoff -o -name family.json -o -name "test_*.py" -o -name "*.log" \) | grep .; then
  echo "The files above don't belong in the app." >&2
  exit 1
fi
[ -s "$APP/Contents/Resources/LICENSE" ] || { echo "missing: LICENSE" >&2; exit 1; }
for needed in Qwen3.5-4B-Q4_K_M.gguf Qwen3.5-4B-LICENSE.txt llama-b13741/LICENSE llama-b13741/llama-server; do
  [ -s "$APP/Contents/Resources/vendor/$needed" ] || { echo "missing: $needed" >&2; exit 1; }
done
rm -f "$DMG"
# The version is in the window's name: with an older image still open, Finder would show that one's picture.
VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' sync/appdir.py)
uv run --quiet --directory sync --group desktop dmgbuild -s ../package/dmg.py -D here="$PWD" "Family School Hub $VERSION" "../$DMG" >/dev/null
# SIGNING: with a Developer ID, sign the image here, send it to notarytool and staple the ticket.
hdiutil verify -quiet "$DMG"
shasum -a 256 "$DMG"
ls -lh "$DMG" | awk '{print $5}'
