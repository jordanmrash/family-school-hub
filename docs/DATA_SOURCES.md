# Where the information comes from

Every source the dashboard uses, and how each one gets there.

- **Script:** a program fetches it directly, with no email involved.
- **Daily email:** the school service is set to email a parent, and the program reads that email in Gmail.
- **Regular email:** mail that arrives anyway. The program reads it in Gmail.
- **Log in:** nothing is automatic. A parent signs in to the website to look.

The program runs by itself at the times you choose in Settings (twice a day by default, or only when you press Refresh). After setup, nobody has to start it or sign in each day.

## Sources

This is how the original dashboard, which this app is based on, gets its information.

| Source | What it provides | School | How |
|---|---|---|---|
| Skyward Family Access | Grades, assignments, missing work and earlier terms | OPRFHS | **Script** that signs in to Skyward |
| Skyward attendance notices | Absences and tardies | OPRFHS | **Daily email**, turned on in Skyward |
| Google Classroom summaries | Upcoming and missing work, and class posts | OPRFHS | **Daily email**, sent on weekdays when there's something to report |
| PowerSchool reports | Letter grades, assignments, missing work and attendance | District 97 | **Daily email**, turned on in PowerSchool |
| Canvas | Upcoming work | District 97 | **Log in**. The original dashboard doesn't read Canvas yet; this app can (see below) |
| ParentSquare | School and teacher messages | Any school that uses it | **Regular email**, turned on in ParentSquare |
| Teacher and staff email | Messages, and anything a parent needs to do | Both | **Regular email**, no setup at the school |
| OPRFHS key dates | Days off, schedule changes and events | OPRFHS | **Script** that reads a public calendar |
| District 97 and school calendars | Days off, schedule changes and events | District 97 | **Script** that reads public calendars |
| Family Google Calendar | Family plans: date, time and title only | Not a school source | **Script** with read-only access |

## What's different in this app

| Source | Original dashboard | This app |
|---|---|---|
| Canvas | Log in | Script that reads each kid's private Canvas calendar link (optional, and not yet tried with a real account). Canvas announcements and messages can also come by email |
| Gmail | Read-only Google permission | Read-only, with a Gmail app password |
| Google Calendar | Read-only Google permission | The calendar's private iCal address (optional) |
| Email summaries | Written by an AI model on the parent's own computer | Written by Google Gemini or by your own AI at home, only if you turn it on |

[School services](SCHOOL_SERVICES.md) explains how to sign up for each one and turn on its emails. The [README](../README.md) explains where your information goes and which schools have been tried.
