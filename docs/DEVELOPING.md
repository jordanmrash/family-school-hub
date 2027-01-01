# Working on the code

## How it's organized

- `sync/app.py`, `sync/server.py`: the background program and local web page.
- `sync/main.py`: one update, at the times you choose in Settings (or only when you press Refresh). It waits for internet and catches up after sleep.
- `sync/sources/`: Gmail (IMAP), Skyward (hidden Chrome or Edge), Canvas (calendar link), Google Calendar and school calendars.
- `sync/llm/runner.py`: summaries from Gemini or the family's own AI, and the private-topic filter for Gemini.
- `sync/hardware.py`: finds AI programs already on the computer, and suggests a model that fits it.
- `sync/schools.py`, `sync/guides.py`: supported schools and the daily-email instructions.
- `frontend/`: the dashboard and setup page.
- `sync/desktop.py`: the desktop app's window, and its background part.
- `sync/llm/builtin.py`: runs the built-in AI.
- `evals/`: the 141 test emails, the scoring and the results.
- `ruff.toml`, `frontend/biome.jsonc`: the style rules, with a reason for each one that's off.
- `package/`: the zip's Mac and Windows starters, and the scripts that build the desktop app.

Data and settings live in `~/Library/Application Support/FamilySchoolHubApp` or `%LOCALAPPDATA%\FamilySchoolHubApp`.

## Build and test

You need [uv](https://docs.astral.sh/uv/) and Node.js.

```bash
npm --prefix frontend ci
(cd sync && uv sync && uv run python -m pytest)
npm --prefix frontend test
./package/check-style.sh                                # checks the style; add --fix to tidy the code
./package/build.sh                                      # makes the zip, on a Mac
./package/build-app.sh                                  # makes the desktop app, on an Apple-chip Mac
sync/.venv/bin/python sync/scripts/screenshots.py       # retakes the README's pictures
sync/.venv/bin/python sync/scripts/demo_video.py        # records the demo again, on a Mac
```

Each push checks the style, runs the tests on a Mac and on Windows, and installs the package on a clean copy of each. Use invented people in tests, and never commit real names, emails or school data.

## Building the desktop app

`./package/build-app.sh` makes `release/Family School Hub.app` (about 3 GB): the page, Python, the AI model, the llama.cpp engine and a browser, in one folder-style app. It needs an Apple-chip Mac, [uv](https://docs.astral.sh/uv/) and Node.js. The first run downloads the model and engine (checked against their fingerprints) into `vendor/`, which is never committed. The app is unsigned; to sign and notarize it, replace `-` with a Developer ID in `package/build-app.sh` and add `--options runtime --timestamp`, then send it to notarytool and staple the ticket.

`./package/build-dmg.sh` wraps that app in `release/Family School Hub.dmg`, checks that nothing private is inside, and prints its SHA-256. It needs the same tools and the same first-run downloads.

The Windows installer is built by `.github/workflows/windows-app.yml` (manual), which runs `package/build-windows.ps1` on a Windows runner: it fetches the model and engine with fingerprint checks, builds the app with PyInstaller, assembles the engine, and compiles `package/installer.iss` with Inno Setup 6.5.2 or newer. It runs every test first, and makes no installer if one fails.

`./package/check-release.sh` says whether every GitHub check passed for the newest code. Run it before uploading installers.
