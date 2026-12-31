#!/bin/bash
# Makes release/Family School Hub.zip, the one file to send to a family.
set -euo pipefail
cd "$(dirname "$0")/.."
UV_VERSION="0.13.15"
npm --prefix frontend run build >/dev/null
OUT="release/Family School Hub"
rm -rf release; mkdir -p "$OUT/app/sync"
# Only files Git knows about, so no settings, data or passwords can slip in.
git ls-files -co --exclude-standard sync | grep -vE '^sync/(tests|scripts)/' | rsync -a --files-from=- ./ "$OUT/app/"
cp -R web "$OUT/app/web"
cp LICENSE "$OUT/LICENSE.txt"
sed "s/@UV@/$UV_VERSION/" "package/Start on Mac.command" > "$OUT/Start on Mac.command"; chmod +x "$OUT/Start on Mac.command"
sed "s/@UV@/$UV_VERSION/" package/install.ps1 > "$OUT/app/install.ps1"
perl -pe 's/\r?\n/\r\n/' "package/Start on Windows.bat" > "$OUT/Start on Windows.bat"
perl -pe 's/\r?\n/\r\n/' "package/READ ME FIRST.txt" > "$OUT/READ ME FIRST.txt"
(cd release && zip -qrX "Family School Hub.zip" "Family School Hub")
ls -lh "release/Family School Hub.zip" | awk '{print $5}'
