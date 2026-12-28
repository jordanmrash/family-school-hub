#!/bin/bash
# Fetches the AI model and the Mac engine into vendor/ and checks each fingerprint.
# These files are large and are never committed; vendor/ is git-ignored.
# The Windows engine is fetched by the Windows build instead (milestone 6).
set -euo pipefail
cd "$(dirname "$0")/.."

MODEL="vendor/Qwen3.5-4B-Q4_K_M.gguf"
MODEL_URL="https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/e87f176479d0855a907a41277aca2f8ee7a09523/Qwen3.5-4B-Q4_K_M.gguf"
MODEL_SHA="00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4"
ENGINE="vendor/llama-b13741-bin-macos-arm64.tar.gz"
ENGINE_URL="https://github.com/ggml-org/llama.cpp/releases/download/b13741/llama-b13741-bin-macos-arm64.tar.gz"
ENGINE_SHA="b8925d2e3b7141f6ae73d07787c4e0cc6ec5634bad25f077845159291c2e32c1"

check() {  # a file, and the fingerprint it must have
  got=$(shasum -a 256 "$1" | cut -d' ' -f1)
  if [ "$got" != "$2" ]; then
    echo "fingerprint of $1 is $got, expected $2" >&2
    exit 1
  fi
  echo "fingerprint ok: $1"
}

fetch() {  # an address, a file to save, and its fingerprint
  if [ -f "$2" ]; then
    check "$2" "$3"
    return
  fi
  mkdir -p vendor
  echo "downloading $2"
  curl --location --fail --retry 3 --output "$2.part" "$1"
  check "$2.part" "$3"
  mv "$2.part" "$2"
}

fetch "$MODEL_URL" "$MODEL" "$MODEL_SHA"
fetch "$ENGINE_URL" "$ENGINE" "$ENGINE_SHA"
# The browser that reads Skyward on a computer without Chrome or Edge. Playwright picks the one that fits it.
if ! ls vendor/browser/chromium_headless_shell-* >/dev/null 2>&1; then
  PLAYWRIGHT_BROWSERS_PATH="$PWD/vendor/browser" uv run --quiet --directory sync playwright install chromium-headless-shell
fi
# The engine, unpacked.
[ -x vendor/llama-b13741/llama-server ] || tar -xzf "$ENGINE" -C vendor
echo "vendor files ready"
