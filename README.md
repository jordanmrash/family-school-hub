# Family School Hub

A private dashboard that one family runs on its own Mac or Windows PC: grades, missing work, attendance, school calendars, their Google Calendar and, optionally, Gemini summaries of teacher email. Nothing is shared between families, and whoever sends the app can't see anyone's information.

Works with OPRFHS (Skyward, Google Classroom) and District 97 (PowerSchool). Only OPRFHS and Brooks reports have been tried with real data.

> **Early version.** This is a personal project. It is not made or approved by OPRFHS, District 97, Google, Skyward or PowerSchool. It installs on Mac and Windows, but setup has not yet been completed with a real family's accounts, so expect problems. Always check grades and deadlines with the school, and check that your school allows a program to sign in to Skyward for you.

## Download

Get **Family-School-Hub.zip** from the [Releases page](https://github.com/jordanmrash/family-school-hub/releases), unzip it, and open `READ ME FIRST.txt`. Your computer will warn you before opening it, because the app has no paid developer certificate.

If you turn on email summaries, teacher emails go to Google's free Gemini service, and Google may use them to improve its products. This is off unless you choose it.

## Build it yourself

```bash
./package/build.sh
```

This makes `release/Family School Hub.zip`. A setup page then asks for:

1. Parents, number of kids, and each kid's name, grade and school
2. Gmail address and an app password (read-only use)
3. Each school service to be switched to daily emails, with instructions
4. Skyward sign-in, for kids at OPRFHS
5. Google Calendar's private iCal address (optional)
6. A free Gemini API key (optional, after a privacy notice)

## How it works

- `sync/app.py`, `server.py`: background program and the page at http://localhost:47800, open to this computer only.
- `sync/main.py`: one update, due at 8 AM and 6 PM Chicago time. It waits for internet and catches up after sleep.
- `sync/sources/`: Gmail (IMAP), Skyward (hidden Chrome or Edge), Google Calendar, school calendars.
- `sync/llm/runner.py`: Gemini free tier. Emails that mention private topics are never sent.
- `sync/schools.py`, `guides.py`: supported schools and the daily-email instructions.
- `frontend/`: the dashboard and setup page.

Data, settings and logs live in `~/Library/Application Support/FamilySchoolHubApp` or `%LOCALAPPDATA%\FamilySchoolHubApp`. Passwords are in the Mac Keychain, or encrypted by Windows for that user.

## Checks

```bash
cd sync && uv run python -m pytest
npm --prefix frontend test
```

`FAMILY_HUB_HOME=<empty folder> sync/.venv/bin/python sync/scripts/demo_data.py` creates an invented family to look at. Each push also installs the package on a clean Mac and Windows PC (`.github/workflows/install.yml`).

Never commit real names, emails or school data.

## License

[MIT](LICENSE)
