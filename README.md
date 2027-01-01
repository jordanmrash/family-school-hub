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

Setup takes about 20 minutes. You'll need:

- A Mac with an Apple chip (M1 or newer) and macOS 13 or newer, or a 64-bit Windows 10 or 11 PC
- About 7 GB of free disk space while installing. The app keeps about 3 GB of it
- The Gmail account your school emails go to, with 2-Step Verification turned on
- For kids at OPRFHS: their Skyward sign-in. First check that your school allows a program to sign in for you
- For kids in District 97: a PowerSchool parent account and, if you want upcoming work, Canvas

**[Download the Mac or Windows version](https://huggingface.co/jordo1369/family-school-hub).** You don't need an account there. The newest version is **0.7.0** ([what changed](CHANGELOG.md)). Your computer shows a security warning the first time, because the app isn't signed with a paid certificate. Only continue if you got it from the page above.

**On a Mac**

1. Open the disk image and drag **Family School Hub** into your **Applications** folder.
2. Open it from Applications. When macOS stops it, choose **Done**, not Move to Trash.
3. Open **System Settings**, then **Privacy & Security**, and scroll down to **Security**.
4. Next to the line about Family School Hub, choose **Open Anyway**, then **Open Anyway** again. Enter your Mac password if it asks.

**On Windows**

1. Open the downloaded file. If you see **"Windows protected your PC"**, choose **More info**, then **Run anyway**.
2. Follow the installer. It needs no administrator password.
3. Open **Family School Hub** from the Start menu.

The first start can take a minute or two. Then setup begins by itself and walks you through your family, Gmail, school sites and Google Calendar. Afterward, a checklist shows how to turn on each school's daily emails. No account with a school service yet? See [School services](docs/SCHOOL_SERVICES.md).

![The first setup page, which asks for parents' names and each kid's name, grade and school](docs/images/setup.jpg)

An older version without the built-in AI, **Family-School-Hub.zip**, runs from a folder instead. It's under 0.4.0 on the [Releases page](https://github.com/jordanmrash/family-school-hub/releases), with its own `READ ME FIRST.txt`.

## What you can see

![The dashboard for an invented student: overall average, past-due work, upcoming work, and a grade for each class](docs/images/dashboard.jpg)

- **Missing and upcoming work** for each kid, and **homework** you can mark done or add yourself
- **Grades and trends**, including earlier terms and what changed this week, plus attendance notes
- **One calendar** with school events, due dates and, if you like, your own Google Calendar
- **Short summaries of teacher emails**, with anything you need to do (optional)
- **Alerts** for homework due tomorrow, payments, forms and permission slips, on the page and as pop-ups
- **A student view** with only that kid's homework and grades. A parent PIN is optional
- **Updates when you choose**: on a schedule, or only when you press Refresh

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
- **Passwords** are kept in the Mac Keychain or encrypted by Windows, and each is used only to sign in to its own service.
- **The dashboard opens only on that computer.** There's no phone access.
- **Teacher emails stay on your computer** with the built-in AI. If you choose Google Gemini instead, their text goes to Google, which may use it to improve its products. [Compare the choices](docs/EMAIL_SUMMARIES.md).

## What works where

| School | Grades come from | Tried with real school reports? |
|---|---|---|
| OPRFHS | Skyward, plus Google Classroom for upcoming work | Yes |
| Brooks Middle School | PowerSchool emails | Yes |
| Julian Middle School | PowerSchool emails | Not yet |
| D97 elementary schools | PowerSchool emails, **if your school gives parents an account**. District 97 describes them only for middle schools | Not yet |

[Where the information comes from](docs/DATA_SOURCES.md) lists every source. Canvas **hasn't been tried with a real account yet**. It shows when work is due, not whether it was turned in. Two kids at OPRFHS each need their own Skyward sign-in, and two in District 97 each need their own Canvas link, so their information can't be mixed up.

## Known limits

- **The Windows version hasn't been tried on a family's own PC yet.** Before each release, GitHub installs, opens, reinstalls and removes it on a clean Windows computer.
- **The built-in AI misses some private emails.** In testing it hid every one about a child, but only 5 of 9 about a family's money troubles. It can also hide an ordinary one, such as a note about therapy dogs. Summaries show only on the parents' side.
- **Alerts can miss a payment or form.** They come from the email summaries and look for words such as "pay", "fee" and "sign", so one that's worded unusually, or only on paper or in an attachment, gets no alert. One without a date gets no pop-up.
- **Private emails** get an alert if they ask for something, but it doesn't say what they're about. With Gemini, they get none.
- **Pop-ups** need the computer to be on, and Do Not Disturb can hide them.
- **The first month of email can take a long time** to summarize on a slow computer.

## Get help

[Report a problem](https://github.com/jordanmrash/family-school-hub/issues/new/choose). **Reports are public, so never include names, grades, emails, passwords or screenshots of your dashboard.** For a security problem, follow [the private steps](SECURITY.md) instead.

**Forgot the parent PIN?** Delete `view.json` from `~/Library/Application Support/FamilySchoolHubApp` on a Mac, or `%LOCALAPPDATA%\FamilySchoolHubApp` on Windows, then open the page again.

**To remove the app,** open the dashboard and choose **Settings**, then **Remove this app and its data**.

**For developers:** [how the code is organized, built and tested](docs/DEVELOPING.md).

## License

Copyright © 2026 Jordan Rash. Shared under the [MIT license](LICENSE): copies have to keep the copyright line.
