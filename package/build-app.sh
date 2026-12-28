#!/bin/bash
# Makes "release/Family School Hub.app" for Apple-chip Macs: the page, Python, the AI and a browser in one app.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ "$(uname -s)-$(uname -m)" != "Darwin-arm64" ]; then
  echo "This makes the app for Apple-chip Macs, and has to run on one." >&2
  exit 1
fi
APP="release/Family School Hub.app"
./package/fetch-vendor.sh
npm --prefix frontend run build >/dev/null
rm -rf "$APP" build
uv run --quiet --directory sync --group desktop pyinstaller --noconfirm --log-level ERROR \
  --distpath ../build/dist --workpath ../build/work ../package/desktop.spec
mkdir -p release
mv "build/dist/Family School Hub.app" "$APP"
# Added after PyInstaller, which would otherwise take the engine's libraries apart.
INSIDE="$APP/Contents/Resources/vendor"
mkdir -p "$INSIDE/llama-b13741"
cp -c vendor/Qwen3.5-4B-Q4_K_M.gguf "$INSIDE/"
cp vendor/llama-b13741/LICENSE vendor/llama-b13741/llama-server "$INSIDE/llama-b13741/"
cp -R vendor/llama-b13741/*.dylib "$INSIDE/llama-b13741/"
cp -Rc vendor/browser "$INSIDE/browser"
cp package/licenses/* "$INSIDE/"
ln -s ../Resources/vendor "$APP/Contents/Frameworks/vendor"
# SIGNING: replace "-" with a Developer ID and add --options runtime --timestamp, then notarize. "-" means unsigned.
codesign --force --deep --sign - "$APP" 2>/dev/null
codesign --verify --deep --strict "$APP"
rm -rf build
du -sh "$APP" | cut -f1
