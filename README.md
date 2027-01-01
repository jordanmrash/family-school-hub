# Family School Hub

**See what each kid is missing, what's due and how grades are changing, all in one place.**

Keeping up with school can mean checking PowerSchool, Skyward, Google Classroom, Canvas, teacher emails and several calendars, for every kid. Family School Hub does the checking for you, as often as you choose, and puts it all on one private page on your own computer.

It's for parents with kids at **Oak Park and River Forest High School (OPRFHS)** or in **Oak Park District 97**. It's free and needs no typed commands.

**[Download](https://huggingface.co/jordo1369/family-school-hub)** · [Install steps](#install-the-app) · [How it was made](#how-it-was-made) · [How the AI was tested](evals/README.md)

![A silent 33-second demo. The page opens with alerts for three kids. A parent looks at grades and missing work, checks off a problem set due tomorrow, and its alert disappears. Then come the teacher email summaries, the calendar, the grades for each class, and the student view, which has no teacher emails.](docs/images/demo.gif)

*Every picture on this page shows an invented family. The email summaries in them are examples, not the AI's own work.*

> [!IMPORTANT]
> **This is an early version.** Nobody has completed setup with a real family's accounts yet, so expect problems. It's a personal project, not made or approved by OPRFHS, District 97, Google, Skyward or PowerSchool. Always check grades and deadlines with the school.

## How it was made

Created by [Jordan Rash](https://github.com/jordanmrash), who directed the project. AI tools wrote the code.

**The hard parts**

- **Keeping teacher emails private.** Most AI services would need those emails sent to another company. The desktop app has a small AI inside, so they can stay on the family's computer. Small AIs make more mistakes, so this one was tested on 141 invented emails, and [the results are published, mistakes included](evals/README.md).
- **Not trusting the AI on its own.** Ordinary code double-checks it. A date the email never mentions is dropped, and certain words hide an email even if the AI says it's fine.
- **Getting grades a school doesn't email.** OPRFHS grades are in Skyward, so the app signs in there for the parent and reads them. It never changes anything.
- **Working on both Mac and Windows.** GitHub tests every change on both. That's how a saving problem that only happened on Windows was found and fixed.

**Who did what**

- **Jordan Rash** had the idea and decided what the app does and who it's for. That includes the built-in AI, the student view, the alerts, and the "turned in, awaiting grade" status for work that schools still list as missing. Jordan also found the first testers and approved each release.
- **Claude**, an AI made by Anthropic, wrote most of the code, the tests and the documentation, including this page.
- **Other AI models, running on Jordan's own Mac,** wrote parts of the desktop app. Claude planned that work and reviewed it.

## Install the app

The app is one download. It includes the page, the AI and everything else, so there's nothing else to fetch after you install it.

**What you need**

- A Mac with an Apple chip (M1 or newer) and macOS 13 or newer, or a 64-bit Windows 10 or 11 PC
- About 7 GB of free disk space while installing. The app keeps about 3 GB of it, and you can delete the download afterward
- A graphics card with 4 GB of its own makes summaries faster, but isn't required

**Download:** get the Mac or Windows version from the [Family School Hub download page](https://huggingface.co/jordo1369/family-school-hub). You don't need an account. The newest version is **0.6.3** ([what changed](CHANGELOG.md)).

### Mac

1. Open the disk image and drag **Family School Hub** into your **Applications** folder.
2. Open it from Applications. macOS stops it the first time, because the app isn't registered with Apple. Choose **Done** — don't choose Move to Trash.
3. Open **System Settings**, then **Privacy & Security**.
4. Scroll down to **Security**. Next to the line about Family School Hub, choose **Open Anyway**.
5. Choose **Open Anyway** again, and enter your Mac password if it asks.

The first time, nothing may seem to happen for a minute or two while your Mac checks the app. After that it opens right away.

Only do this if you got the app from the person or page you expected.

The app needs a Mac with an Apple chip and macOS 13 or newer. It doesn't run on an Intel Mac. To check your Mac, open the Apple menu and choose **About This Mac**.

### Windows

1. Open the downloaded file. If Windows shows **"Windows protected your PC"**, choose **More info**, then **Run anyway**. This appears because the app isn't signed with a paid certificate.
2. Follow the installer. It installs for your user only and needs no administrator password.
3. Open **Family School Hub** from the Start menu.

The first start may take a minute or two.

**The Windows version hasn't been tried on a family's own PC yet.** Before each release, GitHub installs, opens, reinstalls and removes it on a clean Windows computer. If it doesn't work for you, please [report a problem](https://github.com/jordanmrash/family-school-hub/issues/new/choose) — reports are public, so never include names, grades or emails.

After installing, the app opens in its own window and starts setup: your family, Gmail, school sites (if needed), and Google Calendar. Then the dashboard shows a checklist for turning on each school's daily emails.

## The older zip version

If you'd rather run it from a folder than install an app, download **Family-School-Hub.zip** from the [Releases page](https://github.com/jordanmrash/family-school-hub/releases), unzip it, and open `READ ME FIRST.txt`. It opens in your browser and still updates by itself, but it has no built-in AI. For email summaries you'd use Google Gemini or an AI program of your own (see below).

## What you can see

![The dashboard for an invented student: overall average, past-due work, upcoming work, and a grade for each class](docs/images/dashboard.jpg)

- **Missing and upcoming work** for each kid
- **Homework** you track yourself: mark it done or turned in, or add something the school never sent
- **Grades and trends**, including earlier terms and what changed this week
- **Attendance notes** from the last 30 days
- **One calendar** with school events, due dates and, if you like, your own Google Calendar
- **Short summaries of teacher emails**, with anything you need to do (optional)
- **A Refresh button in each kid’s menu**, with a line saying when the page last updated
- **Updates when you choose**: on a schedule, at the times you pick, or only when you press Refresh
- **Alerts you can’t miss** for homework due tomorrow, payments, forms and permission slips, on the page and as a pop-up. Dismiss one, put it off until morning, or turn them off in Settings.
- **A student view**: hand your kid the page and they see only their own homework and grades. A parent PIN keeps them out of the parents’ side.

What appears depends on the school. District 97 grades are letters only. Its upcoming work comes from Canvas, if you connect it.

| Calendar | Teacher email summaries |
|---|---|
| ![Four weeks of school events, due dates and family plans](docs/images/calendar.jpg) | ![Summaries of teacher emails, with one that needs a reply](docs/images/messages.jpg) |

## Where your information goes

```mermaid
flowchart TB
    gmail["School emails<br/>in your Gmail"] --> app
    skyward["Skyward grades"] --> app
    canvas["Canvas<br/>due dates"] --> app
    calendars["School calendars and<br/>your Google Calendar"] --> app
    subgraph computer["Your computer"]
        app["Family School Hub<br/>checks when you choose"] --> data[("Saved here only")]
        data --> page["Your dashboard"]
    end
    app <-. "teacher emails out,<br/>summaries back" .-> ai["Google Gemini or your own AI<br/>only if you choose one"]
```

- **It only reads.** It never sends email, turns in work or changes anything at school.
- **Your school information and settings are saved only on your computer.** The person who gave you the app can't see them.
- **Passwords** are kept in the Mac Keychain or encrypted by Windows. Your Gmail app password is used only to sign in to Gmail, and your Skyward password only to sign in to Skyward. The app uses a private calendar link for Canvas, not your Canvas password.
- **The dashboard opens only on that computer,** at `http://localhost:47800`. There's no phone access.

### Teacher email summaries

The desktop app writes them with its built-in AI, on your computer. In the zip version they're off until you choose who writes them. You can change this or turn them off in Settings:

The built-in AI was tested on 141 invented school emails. It hid all 30 private ones about a child and wasn't fooled by any of the 17 written to trick it, but it hid only 5 of 9 about a family's money troubles. [See every result, including what it got wrong](evals/README.md).

| | Built in (desktop app only) | Google Gemini | Your own AI |
|---|---|---|---|
| Where teacher emails go | Nowhere: they stay on your computer | To Google | Nowhere: they stay on your computer or home network |
| Cost | Free | Free | Free, if your computer can run it |
| Emails about private topics | Usually hidden, but [it misses some](#known-limits) | Held back, as described below | Summarized too |
| What you need | Nothing | A free key from Google | A program such as Ollama or LM Studio |

**Gemini** sends the text of teacher emails to Google's free Gemini service, along with parents' first names and your kids' names, grades and schools. Google may use this to improve its products, and people at Google may read it.

The app holds back emails that mention topics such as health, counseling, special education or discipline. **It looks for certain words, so it can miss some.** If that worries you, use your own AI or leave summaries off. Everything else still works.

**Your own AI** runs on your computer instead of Google's. In Settings, choose **My own AI**. If you don't have one yet, choose **Check this computer**: the app looks for AI programs you already have, and helps you connect one. If there's none, it looks at the memory, graphics card and disk space, then suggests a free setup or tells you the computer isn't a good fit. The results stay on your computer, and the app doesn't install anything itself. The suggestion is Ollama, because it runs on both Mac and Windows and starts by itself. You'd download it and paste one command, which Settings shows you.

| Program | Runs on | Usual address | Good to know |
|---|---|---|---|
| Ollama | Mac, Windows | `http://localhost:11434` | Starts by itself |
| LM Studio | Mac, Windows | `http://localhost:1234` | Turn on its server, and set it to run when you log in |
| oMLX | Mac with an Apple chip | `http://localhost:8000` | May ask for a key |
| Jan | Mac, Windows | `http://localhost:1337` | Turn on its Local API Server |
| Lemonade | Mac, Windows | `http://localhost:13305` | Made with AMD computers in mind |
| llama.cpp | Mac, Windows | `http://localhost:9931`, or `8080` in older versions | For people comfortable with commands |
| Unsloth | Mac, Windows | `http://localhost:8888` | Needs a key, and is mainly for training models |

Hermes Agent and LM Studio Bionic aren't on the list because they're agents: they use an AI model to carry out tasks. The app only needs the model, so connect it to the program that runs the model instead.

If you already run AI, enter its address from the table. The app tries it with a made-up email before saving it.

- The program needs an OpenAI-compatible address (`/v1/chat/completions`).
- The app refuses addresses on the public internet. Some programs also offer cloud models. The app refuses the ones marked that way by Ollama, Jan and Lemonade, but it can't recognize every one, so **pick a model that runs on your own computer**.
- A slow computer may need several updates to get through the first month of email.
- As a rough guide, you need a Mac with an Apple chip and 16 GB of memory, or a Windows PC with 16 GB of memory and an NVIDIA or AMD graphics card with 8 GB of its own.
- Your own AI gets only the first 6,000 characters or so of each email, so the end of a very long one can be missed.
- This is new, and **hasn't been tried with a real AI program yet**. The suggestions are estimates from memory size, not speed tests.

## Get started

You'll need about 20 minutes and:

- A Mac with an Apple chip (M1 or newer) and macOS 13 or newer, or a 64-bit Windows 10 or 11 PC
- About 7 GB of free disk space while installing
- The Gmail account your school emails go to, with 2-Step Verification turned on
- For kids at OPRFHS: their Skyward sign-in. The Mac app has the browser it needs inside, and Windows has Microsoft Edge. The zip version needs Google Chrome or Microsoft Edge
- For kids in District 97: a PowerSchool parent account and, if you want upcoming work, Canvas

1. Install the app (see [Install the app](#install-the-app) above), or download **Family-School-Hub.zip** from the [Releases page](https://github.com/jordanmrash/family-school-hub/releases) for the older version.
2. Open the app. Setup starts by itself.
3. Follow the setup steps: your family, Gmail, school sites (if needed), Google Calendar, and when to update. If you don't have a Skyward password handy, choose **Skip for now** and add it later in Settings.
4. After setup, the dashboard shows a checklist for turning on each school's daily emails. Do those when you have a few minutes.

No account with a school service yet? [School services](docs/SCHOOL_SERVICES.md) explains what each one is, how to sign up and which settings to choose.

Your computer will show a security warning first, because the app doesn't have a paid developer certificate. The install steps above explain how to continue, and the zip version has its own in `READ ME FIRST.txt`.

Before connecting Skyward, check that your school allows a program to sign in for you.

![The first setup page, which asks for parents' names and each kid's name, grade and school](docs/images/setup.jpg)

## What works where

| School | Grades come from | Tried with real school reports? |
|---|---|---|
| OPRFHS | Skyward, plus Google Classroom for upcoming work | Yes |
| Brooks Middle School | PowerSchool emails | Yes |
| Julian Middle School | PowerSchool emails | Not yet |
| D97 elementary schools | PowerSchool emails, **if your school gives parents an account**. District 97 describes them only for middle schools | Not yet |

[Where the information comes from](docs/DATA_SOURCES.md) lists every source and whether it arrives by script or by email.

Canvas is new and **hasn't been tried with a real account yet**. It shows when work is due, not whether it was turned in.

Two kids at OPRFHS each need their own Skyward sign-in, and two kids in District 97 each need the Canvas link from their own account, so their information can't be mixed up.

## Known limits

- The built-in AI is good at hiding emails about a child's health, behavior or feelings, but it often misses an email about a family's money troubles: it hid 5 of 9 invented ones. Such a summary is shown only on the parents' own computer. See [how it was tested](evals/README.md).
- Alerts for payments and forms come from the email summaries, so they need summaries turned on, and they're picked out by words such as "pay", "fee", "sign" and "permission". One that's worded unusually, or only on paper or in an attachment, gets no alert. One without a date gets no pop-up.
- An email hidden as private gets an alert if it asks for something, but the alert doesn't say what it's about. With Gemini, private emails are never read by the AI, so the app can't tell whether they ask for anything and gives no alert.
- Pop-ups need the computer to be on, and the computer's own notification settings or Do Not Disturb can hide them.
- A slow computer can take a long time to get through the first month of email. The app hasn't been timed on one, or on a graphics card with 4 GB.
- A school-wide note that mentions therapy dogs, for example, may be hidden.

## Get help

[Report a problem](https://github.com/jordanmrash/family-school-hub/issues/new/choose). **Reports are public, so never include names, grades, emails, passwords or screenshots of your dashboard.** For a security problem, follow [the private steps](SECURITY.md) instead.

### Forgot the parent PIN?

Delete `view.json` from `~/Library/Application Support/FamilySchoolHubApp` on a Mac, or `%LOCALAPPDATA%\FamilySchoolHubApp` on Windows, then open the page again.

To remove the app, open the dashboard and choose **Settings**, then **Remove this app and its data**.

## For developers

<details>
<summary>How the code is organized, built and tested</summary>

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
- `package/`: the zip's Mac and Windows starters, and the scripts that build the desktop app.

Data and settings live in `~/Library/Application Support/FamilySchoolHubApp` or `%LOCALAPPDATA%\FamilySchoolHubApp`.

You need [uv](https://docs.astral.sh/uv/) and Node.js.

```bash
npm --prefix frontend ci
(cd sync && uv sync && uv run python -m pytest)
npm --prefix frontend test
./package/build.sh                                      # makes the zip, on a Mac
./package/build-app.sh                                  # makes the desktop app, on an Apple-chip Mac
sync/.venv/bin/python sync/scripts/screenshots.py       # retakes the pictures above
sync/.venv/bin/python sync/scripts/demo_video.py        # records the demo again, on a Mac
```

Each push runs the tests on a Mac and on Windows, and installs the package on a clean copy of each. Use invented people in tests, and never commit real names, emails or school data.

### Building the desktop app

`./package/build-app.sh` makes `release/Family School Hub.app` (about 3 GB): the page, Python, the AI model, the llama.cpp engine and a browser, in one folder-style app. It needs an Apple-chip Mac, [uv](https://docs.astral.sh/uv/) and Node.js. The first run downloads the model and engine (checked against their fingerprints) into `vendor/`, which is never committed. The app is unsigned; to sign and notarize it, replace `-` with a Developer ID in `package/build-app.sh` and add `--options runtime --timestamp`, then send it to notarytool and staple the ticket.

`./package/build-dmg.sh` wraps that app in `release/Family School Hub.dmg`, checks that nothing private is inside, and prints its SHA-256. It needs the same tools and the same first-run downloads.

The Windows installer is built by `.github/workflows/windows-app.yml` (manual), which runs `package/build-windows.ps1` on a Windows runner: it fetches the model and engine with fingerprint checks, builds the app with PyInstaller, assembles the engine, and compiles `package/installer.iss` with Inno Setup 6.5.2 or newer. It runs every test first, and makes no installer if one fails.

`./package/check-release.sh` says whether every GitHub check passed for the newest code. Run it before uploading installers.

</details>

## License

Copyright © 2026 Jordan Rash. Shared under the [MIT license](LICENSE): copies have to keep the copyright line.
