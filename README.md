# Family School Hub

**See what each kid is missing, what's due and how grades are changing, all in one place.**

Schools spread this across PowerSchool, Skyward, Google Classroom, email and several calendars. Family School Hub gathers it twice a day and shows it on one private page on your own computer.

It's for parents with kids at **Oak Park and River Forest High School (OPRFHS)** or in **Oak Park District 97**. It's free and needs no typed commands.

![The dashboard for an invented student: overall average, past-due work, upcoming work, and a grade for each class](docs/images/dashboard.jpg)

*Every picture here shows an invented family.*

> [!IMPORTANT]
> **This is an early version.** It installs on Mac and Windows, but nobody has completed setup with a real family's accounts yet, so expect problems. It's a personal project, not made or approved by OPRFHS, District 97, Google, Skyward or PowerSchool. Always check grades and deadlines with the school.

## What you can see

- **Missing and upcoming work** for each kid
- **Grades and trends**, including earlier terms and what changed this week
- **Attendance notes** from the last 30 days
- **One calendar** with school events, due dates and, if you like, your own Google Calendar
- **Short summaries of teacher emails**, with anything you need to do (optional)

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
        app["Family School Hub<br/>checks twice a day"] --> data[("Saved here only")]
        data --> page["Your dashboard"]
    end
    app <-. "teacher emails out,<br/>summaries back" .-> ai["Google Gemini or your own AI<br/>only if you turn it on"]
```

- **It only reads.** It never sends email, turns in work or changes anything at school.
- **Your school information and settings are saved only on your computer.** The person who gave you the app can't see them.
- **Passwords** are kept in the Mac Keychain or encrypted by Windows. Your Gmail app password is used only to sign in to Gmail, and your Skyward password only to sign in to Skyward. The app uses a private calendar link for Canvas, not your Canvas password.
- **The dashboard opens only on that computer,** at `http://localhost:47800`. There's no phone access.

### If you turn on email summaries

They're off unless you choose them. You can pick who writes them:

| | Google Gemini | Your own AI |
|---|---|---|
| Where teacher emails go | To Google | Nowhere: they stay on your computer or home network |
| Cost | Free | Free, if your computer can run it |
| Emails about private topics | Held back, as described below | Summarized too |
| What you need | A free key from Google | A program such as Ollama or LM Studio, running at 8 AM and 6 PM |

**Gemini** sends the text of teacher emails to Google's free Gemini service, along with parents' first names and your kids' names, grades and schools. Google may use this to improve its products, and people at Google may read it.

The app holds back emails that mention topics such as health, counseling, special education or discipline. **It looks for certain words, so it can miss some.** If that worries you, use your own AI or leave summaries off. Everything else still works.

**Your own AI** runs on your computer instead of Google's. In setup, choose **My own AI**. If you don't have one yet, choose **Check this computer**: the app looks for AI programs you already have, and helps you connect one. If there's none, it looks at the memory, graphics card and disk space, then suggests a free setup or tells you the computer isn't a good fit. The results stay on your computer, and the app doesn't install anything itself. The suggestion is Ollama, because it runs on both Mac and Windows and starts by itself. You'd download it and paste one command, which setup shows you.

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
- Your own AI needs version 0.3.0 or newer, and **Check this computer** needs 0.4.0 or newer.
- This is new, and **hasn't been tried with a real AI program yet**. The suggestions are estimates from memory size, not speed tests.

## Get started

You'll need about 20 minutes and:

- A Mac or Windows PC that's usually on around 8 AM or 6 PM
- The Gmail account your school emails go to, with 2-Step Verification turned on
- For kids at OPRFHS: their Skyward sign-in, and Google Chrome or Microsoft Edge
- For kids in District 97: a PowerSchool parent account and, if you want upcoming work, Canvas

1. Download **Family-School-Hub.zip** from the [Releases page](https://github.com/jordanmrash/family-school-hub/releases).
2. Unzip it and open `READ ME FIRST.txt`.
3. Follow the setup page that opens in your browser. It also shows you how to turn on each school's daily emails.

No account with a school service yet? [School services](docs/SCHOOL_SERVICES.md) explains what each one is, how to sign up and which settings to choose.

Your computer will show a security warning first, because the app doesn't have a paid developer certificate. `READ ME FIRST.txt` explains how to continue.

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

## Get help

[Report a problem](https://github.com/jordanmrash/family-school-hub/issues/new/choose). **Reports are public, so never include names, grades, emails, passwords or screenshots of your dashboard.** For a security problem, follow [the private steps](SECURITY.md) instead.

To remove the app, open the dashboard and choose **Settings**, then **Remove this app and its data**.

## For developers

<details>
<summary>How the code is organized, built and tested</summary>

- `sync/app.py`, `sync/server.py`: the background program and local web page.
- `sync/main.py`: one update, due at 8 AM and 6 PM Chicago time. It waits for internet and catches up after sleep.
- `sync/sources/`: Gmail (IMAP), Skyward (hidden Chrome or Edge), Canvas (calendar link), Google Calendar and school calendars.
- `sync/llm/runner.py`: summaries from Gemini or the family's own AI, and the private-topic filter for Gemini.
- `sync/hardware.py`: finds AI programs already on the computer, and suggests a model that fits it.
- `sync/schools.py`, `sync/guides.py`: supported schools and the daily-email instructions.
- `frontend/`: the dashboard and setup page.
- `package/`: the Mac and Windows starters.

Data and settings live in `~/Library/Application Support/FamilySchoolHubApp` or `%LOCALAPPDATA%\FamilySchoolHubApp`.

You need [uv](https://docs.astral.sh/uv/) and Node.js.

```bash
npm --prefix frontend ci
(cd sync && uv sync && uv run python -m pytest)
npm --prefix frontend test
./package/build.sh                                      # makes the zip, on a Mac
sync/.venv/bin/python sync/scripts/screenshots.py       # retakes the pictures above
```

Each push also installs the package on a clean Mac and a clean Windows PC. Use invented people in tests, and never commit real names, emails or school data.

</details>

## License

[MIT](LICENSE)
