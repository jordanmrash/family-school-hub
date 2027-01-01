import { describe, expect, it } from "vitest";
import {
  attendanceDays,
  alertBack,
  alertDue,
  average,
  calendar,
  comingUp,
  courseName,
  freshness,
  googleLink,
  periods,
  personName,
  setupSteps,
  sortMail,
  sortMissing,
  termColumns,
  termName,
  trend,
  updatesText,
  upcomingFrom,
  updateLabel,
  weekChange,
  kidsReady,
  missing,
  saver,
  workKey,
  clockText,
  fromTimes,
  lastUpdated,
  SUGGESTED,
  timesOf,
  timesProblem,
} from "./logic";
import type { Assignment, CalEvent, ClassItem, Classroom, Course, Message, Snapshot, State, Status } from "./types";

const course = (o: Partial<Course>): Course => ({
  courseId: "c",
  name: "Art",
  teacher: "",
  period: "1",
  term: "Q2",
  grade: "B",
  percent: 80,
  score: null,
  scoreMax: null,
  grades: {},
  categories: [],
  ...o,
});
const work = (o: Partial<Assignment>): Assignment => ({
  id: "1",
  source: "s",
  courseId: "c",
  course: "Art",
  term: "Q2",
  title: "T",
  date: "2026-12-01",
  category: "Homework",
  mark: null,
  points: null,
  possible: 10,
  counts: true,
  absent: null,
  status: "past_due",
  ...o,
});

describe("sortMissing", () => {
  const courses = [
    course({
      categories: [
        { name: "Tests", weight: 80, percent: 50 },
        { name: "Homework", weight: 20, percent: 50 },
      ],
    }),
  ];
  it("separates this term from earlier terms and leaves out other statuses", () => {
    const r = sortMissing(
      [work({ id: "a" }), work({ id: "b", term: "Q1" }), work({ id: "c", status: "graded" })],
      courses,
    );
    expect([r.current.map(x => x.id), r.earlier.map(x => x.id)]).toEqual([["a"], ["b"]]);
  });
  it("puts the heaviest category first, then the most points", () => {
    const r = sortMissing(
      [
        work({ id: "small", possible: 2 }),
        work({ id: "big", possible: 20 }),
        work({ id: "test", possible: 5, category: "Tests" }),
      ],
      courses,
    );
    expect(r.current.map(x => x.id)).toEqual(["test", "big", "small"]);
    expect(r.current[0].weight).toBe(80);
  });
});

describe("attendanceDays", () => {
  it("groups periods that share a note and drops A/B day letters", () => {
    expect(
      attendanceDays([
        {
          date: "2026-12-08",
          entries: [
            { period: "1(A)", note: "ILL" },
            { period: "2(A)", note: "ILL" },
            { period: "6(A)", note: "UTC" },
          ],
        },
      ]),
    ).toEqual([
      {
        date: "2026-12-08",
        notes: [
          { note: "ILL", periods: ["1", "2"] },
          { note: "UTC", periods: ["6"] },
        ],
      },
    ]);
  });
});

describe("weekChange", () => {
  const state = (courses: Course[], weekAgo: State["weekAgo"]) => ({ courses, weekAgo }) as State;
  const before = (grade: string, percent: number | null) => ({
    date: "2026-12-01",
    pastDue: 0,
    courses: { c: { grade, percent, score: null } },
  });
  it("compares percentages when both exist", () =>
    expect(weekChange(state([course({ percent: 82.5 })], before("B", 80)), "c")).toBe("+2.5 points this week"));
  it("falls back to letters", () =>
    expect(weekChange(state([course({ percent: null, grade: "B+" })], before("B", null)), "c")).toBe(
      "was B last week",
    ));
  it("says nothing without history or change", () => {
    expect(weekChange(state([course({})], null), "c")).toBeNull();
    expect(weekChange(state([course({})], before("B", 80)), "c")).toBeNull();
  });
});

describe("freshness", () => {
  const status = (stale: boolean, last = "2026-12-13T18:31:00-06:00"): Status => ({
    sources: { skyward: { lastAttempt: last, lastSuccess: last, error: stale ? "x" : null, stale } },
  });
  it("is fine shortly after a good update", () =>
    expect(freshness(status(false), new Date("2026-12-14T08:00:00-06:00")).ok).toBe(true));
  it("warns and names the source when it failed", () => {
    const r = freshness(status(true), new Date("2026-12-13T19:00:00-06:00"));
    expect(r.ok).toBe(false);
    expect(r.text).toContain("Skyward");
  });
  it("warns when nothing has run for over 26 hours", () =>
    expect(freshness(status(false), new Date("2026-12-15T08:00:00-06:00")).ok).toBe(false));
  it("warns when a source has never worked", () => expect(freshness({ sources: {} }, new Date()).ok).toBe(false));
});

describe("names", () => {
  it("softens all-caps course names but keeps numerals and WIN", () =>
    expect(["FRESHMAN HEALTH", "MATH II A", "WIN 6", "Math 6", "PHYSICS-CHEMISTRY A"].map(courseName)).toEqual([
      "Freshman Health",
      "Math II A",
      "WIN 6",
      "Math 6",
      "Physics-Chemistry A",
    ]));
  it("keeps well-known short forms in capitals", () =>
    expect(
      [
        "AP BIOLOGY",
        "AP US HISTORY",
        "AP CALCULUS BC",
        "ESL SUPPORT",
        "STEM LAB",
        "LATIN V",
        "ART AND DESIGN",
        "MAP SKILLS",
      ].map(courseName),
    ).toEqual([
      "AP Biology",
      "AP US History",
      "AP Calculus BC",
      "ESL Support",
      "STEM Lab",
      "Latin V",
      "Art And Design",
      "Map Skills",
    ]));
  it("puts first names first", () =>
    expect(["DOE-ROE, PAT", "Doe, Jane W", "JANE DOE"].map(personName)).toEqual([
      "Pat Doe-Roe",
      "Jane W Doe",
      "Jane Doe",
    ]));
});

describe("sortMail", () => {
  const now = new Date("2026-12-13T20:00:00-06:00");
  const mail = (o: Partial<Message>): Message => ({
    id: "m",
    student: "ava",
    summary: "S",
    action: "Reply",
    due: null,
    from: "Jane Doe",
    subject: "Club",
    received: "2026-12-10T09:00:00-06:00",
    threadId: "t",
    mailbox: "a@example.com",
    replied: false,
    ...o,
  });
  const ids = (list: Message[]) => list.map(m => m.id);
  it("shows one student's mail plus mail about both", () => {
    const r = sortMail(
      [mail({ id: "j" }), mail({ id: "s", student: "ben" }), mail({ id: "b", student: "both" })],
      "ava",
      now,
    );
    expect(ids(r.todo).sort()).toEqual(["b", "j"]);
  });
  it("lists dated requests first by date, then the newest", () => {
    const r = sortMail(
      [
        mail({ id: "old", received: "2026-12-08T09:00:00-06:00" }),
        mail({ id: "new" }),
        mail({ id: "late", due: "2026-12-20" }),
        mail({ id: "soon", due: "2026-12-13" }),
      ],
      "ava",
      now,
    );
    expect(ids(r.todo)).toEqual(["soon", "late", "new", "old"]);
  });
  it("moves answered, past and informational mail out of the to-do list", () => {
    const r = sortMail(
      [
        mail({ id: "answered", replied: true }),
        mail({ id: "past", due: "2026-12-12" }),
        mail({ id: "info", action: null }),
        mail({ id: "stale", received: "2026-11-20T09:00:00-06:00" }),
      ],
      "ava",
      now,
    );
    expect(ids(r.todo)).toEqual([]);
    expect(r.rest).toHaveLength(4);
  });
});

describe("comingUp", () => {
  const now = new Date("2026-12-13T20:00:00-06:00");
  const item = (o: Partial<ClassItem>): ClassItem => ({
    course: "Art",
    title: "T",
    due: "2026-12-15",
    firstSeen: "2026-12-12",
    missing: false,
    ...o,
  });
  const doc = (o: Partial<Classroom>): Classroom => ({ asOf: "2026-12-12", items: [], posts: [], ...o });
  it("lists work due today or later, soonest first, then undated work", () => {
    const r = comingUp(
      doc({
        items: [
          item({ title: "undated", due: null }),
          item({ title: "later" }),
          item({ title: "today", due: "2026-12-13" }),
          item({ title: "over", due: "2026-12-12" }),
        ],
      }),
      now,
    );
    expect([r.due.map(i => i.title), r.undated.map(i => i.title)]).toEqual([["today", "later"], ["undated"]]);
  });
  it("lists work Classroom calls missing separately", () => {
    const r = comingUp(doc({ items: [item({ due: "2026-12-11", missing: true }), item({ missing: true })] }), now);
    expect([r.due.length, r.notTurnedIn.length]).toEqual([0, 2]);
  });
  it("keeps a week of posts, newest first", () => {
    const post = (posted: string) => ({ course: "Art", kind: "announcement", text: "x", posted });
    expect(
      comingUp(doc({ posts: [post("2026-12-01"), post("2026-12-08"), post("2026-12-12")] }), now).posts.map(
        p => p.posted,
      ),
    ).toEqual(["2026-12-12", "2026-12-08"]);
  });
  it("is out of date after four quiet days or when nothing has arrived", () => {
    expect([
      comingUp(doc({}), now).late,
      comingUp(doc({ asOf: "2026-12-08" }), now).late,
      comingUp(null, now).late,
    ]).toEqual([false, true, true]);
  });
});

describe("average and trend", () => {
  const snap = (date: string, percents: (number | null)[], pastDue = 1): Snapshot => ({
    date,
    pastDue,
    courses: Object.fromEntries(percents.map((percent, i) => [`c${i}`, { grade: "B", percent, score: null }])),
  });
  it("averages only classes that have a percentage", () => {
    expect(average([course({ percent: 80 }), course({ percent: 91 }), course({ percent: null })])).toBe(85.5);
    expect(average([course({ percent: null })])).toBeNull();
  });
  it("gives the last 30 days, oldest first", () => {
    const r = trend(
      [snap("2026-12-13", [90, 80], 4), snap("2026-12-12", [null, 70]), snap("2026-11-01", [10])],
      "2026-12-13",
    );
    expect(r.map(p => [p.date, p.average, p.pastDue])).toEqual([
      ["2026-12-12", 70, 1],
      ["2026-12-13", 85, 4],
    ]);
  });
});

describe("periods", () => {
  it("orders classes by period and leaves out ones without a number", () => {
    const r = periods([
      course({ name: "Art", period: "7(A)" }),
      course({ name: "Math", period: "2(A) 2(B)" }),
      course({ name: "Other", period: "CM(A)" }),
    ]);
    expect(r.map(p => [p.period, p.days, p.course.name])).toEqual([
      [2, "A and B days", "Math"],
      [7, "A days", "Art"],
    ]);
  });
  it("shows no day letters when the school sends none", () =>
    expect(periods([course({ period: "3" })])[0].days).toBe(""));
});

describe("termColumns", () => {
  it("lists every term in school-year order, semester after its quarters", () => {
    expect(termColumns([course({ grades: { SM1: "B", Q2: "C", Q1: "A" } }), course({ grades: { Q1: "B" } })])).toEqual([
      "Q1",
      "Q2",
      "SM1",
    ]);
    expect(termColumns([course({ grades: { T2: "A", T1: "B" } })])).toEqual(["T1", "T2"]);
  });
  it("names terms in plain words", () => {
    expect(["Q1", "SM1", "T2", "X9"].map(termName)).toEqual(["Quarter 1", "Semester 1", "Trimester 2", "X9"]);
  });
});

describe("calendar", () => {
  const ev = (o: Partial<CalEvent>): CalEvent => ({
    date: "2026-12-16",
    end: null,
    time: null,
    title: "E",
    kind: "event",
    source: "D97",
    ...o,
  });
  const msg = (o: Partial<Message>): Message => ({
    id: "m",
    student: "ava",
    summary: "",
    action: null,
    due: null,
    from: "Ms. Doe",
    subject: "",
    received: "2026-12-14T09:00:00-06:00",
    threadId: "t",
    mailbox: "",
    replied: false,
    events: [],
    ...o,
  });
  const classroom: Classroom = {
    asOf: "2026-12-14",
    posts: [],
    items: [
      { course: "Bio", title: "Lab report", due: "2026-12-17", firstSeen: "2026-12-10", missing: false },
      { course: "Bio", title: "Late one", due: "2026-12-17", firstSeen: "2026-12-10", missing: true },
    ],
  };
  const today = "2026-12-15";

  it("puts four weeks of school dates, due dates, email dates and family plans on their days, in time order", () => {
    const days = calendar(
      {
        events: [
          ev({ title: "Concert", time: "7:00 PM" }),
          ev({ title: "Late arrival", kind: "schedule" }),
          ev({ date: "2027-01-20", title: "Too far" }),
        ],
        classroom,
        messages: [
          msg({ events: [{ date: "2026-12-16", time: "3:30 PM", title: "Conference" }] }),
          msg({ student: "ben", events: [{ date: "2026-12-16", time: null, title: "Ben only" }] }),
        ],
        family: [{ date: "2026-12-17", end: null, time: "6:00 PM", title: "Dinner" }],
      },
      "ava",
      today,
    );
    expect(days.map(d => [d.date, d.items.map(i => `${i.kind}:${i.title}`)])).toEqual([
      ["2026-12-16", ["schedule:Late arrival", "email:Conference", "event:Concert"]],
      ["2026-12-17", ["due:Lab report", "family:Dinner"]],
    ]);
    expect(days[0].items[1].source).toBe("Ms. Doe");
  });

  it("keeps a closure that started earlier on today, with its end date", () => {
    const days = calendar(
      {
        events: [ev({ date: "2026-12-10", end: "2026-12-18", title: "Break", kind: "closed" })],
        classroom: null,
        messages: [],
        family: [],
      },
      "ava",
      today,
    );
    expect(days).toEqual([{ date: today, items: [expect.objectContaining({ title: "Break", end: "2026-12-18" })] }]);
  });

  it("can leave out clubs and activities", () => {
    const input = {
      events: [ev({ kind: "activity", title: "Chess" }), ev({ title: "Concert" })],
      classroom: null,
      messages: [],
      family: [],
    };
    expect(calendar(input, "ava", today, { activities: false })[0].items.map(i => i.title)).toEqual(["Concert"]);
  });
});

describe("googleLink", () => {
  const dates = (item: Parameters<typeof googleLink>[0]) =>
    new URL(googleLink(item, "2026-12-31")).searchParams.get("dates");
  it("covers whole days, times and late evenings", () => {
    expect(dates({ title: "Break", time: null, end: "2027-01-02" })).toBe("20261231/20270103");
    expect(dates({ title: "Concert", time: "7:30 PM", end: null })).toBe("20261231T193000/20261231T203000");
    expect(dates({ title: "Late", time: "11:30 PM", end: null })).toBe("20261231T233000/20261231T235900");
  });
  it("runs to the last day when an event with a time lasts several days", () => {
    expect(dates({ title: "Camp", time: "8:00 AM", end: "2027-01-02" })).toBe("20261231T080000/20270102T090000");
    expect(dates({ title: "Concert", time: "7:30 PM", end: "2026-12-31" })).toBe("20261231T193000/20261231T203000");
  });
  it("keeps odd titles inside the title", () =>
    expect(
      new URL(googleLink({ title: "A&dates=1 #x", time: null, end: null }, "2026-12-31")).searchParams.get("text"),
    ).toBe("A&dates=1 #x"));
});

describe("upcomingFrom", () => {
  const doc: Classroom = { asOf: "2026-12-14", items: [], posts: [] };
  it("names the place upcoming work comes from and why it may be missing", () => {
    expect(upcomingFrom("canvas", null)).toEqual({
      name: "Canvas",
      short: "Canvas",
      waiting: "Canvas isn’t connected yet",
    });
    expect(upcomingFrom("canvas", doc).waiting).toBe("Canvas last read Dec 14");
    expect(upcomingFrom("classroom", null)).toEqual({
      name: "Google Classroom",
      short: "Classroom",
      waiting: "Waiting for Classroom emails",
    });
    expect(upcomingFrom(undefined, doc).waiting).toBe("Last Classroom email: Dec 14");
  });
});

describe("updateLabel", () => {
  it("offers an update when nothing is running", () => expect(updateLabel(false, null)).toBe("Refresh"));
  it("says updating while it runs", () => expect(updateLabel(true, null)).toBe("Updating…"));
  it("counts the teacher emails as they are summarized", () =>
    expect(updateLabel(true, { done: 12, total: 40 })).toBe("Summarizing teacher emails: 12 of 40"));
});

describe("updatesText", () => {
  it("describes each choice", () => {
    expect(updatesText("manual")).toBe("Updates only when you press Refresh");
    expect(updatesText("daily")).toBe("Updates daily around 6 PM");
    expect(updatesText("twice")).toBe("Updates daily around 8 AM and 6 PM");
    expect(updatesText("often")).toBe("Updates every 4 hours from 6 AM to 10 PM");
  });
});

describe("freshness with manual updates", () => {
  const status = (stale: boolean, last = "2026-12-13T18:31:00-06:00"): Status => ({
    sources: { skyward: { lastAttempt: last, lastSuccess: last, error: stale ? "x" : null, stale } },
  });
  it("is fine with old data when updates are manual", () =>
    expect(freshness(status(false), new Date("2026-12-20T08:00:00-06:00"), "manual").ok).toBe(true));
  it("warns about a failed source even when manual", () =>
    expect(freshness(status(true), new Date("2026-12-20T08:00:00-06:00"), "manual").ok).toBe(false));
  it("warns about a source never read even when manual", () =>
    expect(
      freshness(
        {
          sources: {
            skyward: { lastAttempt: "2026-12-13T18:31:00-06:00", lastSuccess: null, error: null, stale: false },
          },
        },
        new Date("2026-12-20T08:00:00-06:00"),
        "manual",
      ).ok,
    ).toBe(false));
});

describe("setupSteps", () => {
  const schools = [
    { id: "oprfhs", system: "oprfhs" },
    { id: "d97", system: "d97" },
  ];

  it("lists kids, gmail, sites, calendar when one kid uses Skyward", () => {
    const kids = [{ school: "oprfhs" }];
    expect(setupSteps(kids, schools)).toEqual(["kids", "gmail", "sites", "calendar", "updates", "alerts"]);
  });

  it("lists kids, gmail, sites, calendar when one kid uses Canvas", () => {
    const kids = [{ school: "d97" }];
    expect(setupSteps(kids, schools)).toEqual(["kids", "gmail", "sites", "calendar", "updates", "alerts"]);
  });

  it("lists kids, gmail, sites, calendar when kids use both systems", () => {
    const kids = [{ school: "oprfhs" }, { school: "d97" }];
    expect(setupSteps(kids, schools)).toEqual(["kids", "gmail", "sites", "calendar", "updates", "alerts"]);
  });

  it("lists kids, gmail, calendar when no school is chosen", () => {
    const kids = [{ school: "" }];
    expect(setupSteps(kids, schools)).toEqual(["kids", "gmail", "calendar", "updates", "alerts"]);
  });

  it("lists kids, gmail, calendar when kids choose schools not in the list", () => {
    const kids = [{ school: "other" }];
    expect(setupSteps(kids, schools)).toEqual(["kids", "gmail", "calendar", "updates", "alerts"]);
  });
});

describe("missing", () => {
  const guide = { skyward: [{ id: "ava", name: "Ava" }], canvas: [{ id: "ben", name: "Ben", index: 1 }] };
  const settings = {
    gmail: "a@example.com",
    familyCalendar: true,
    summaries: true,
    summarizer: "own",
    students: [{}, { canvas: true }],
  };
  it("names everything that was chosen but isn’t connected", () => {
    expect(missing(settings, guide, new Set())).toEqual([
      "Gmail",
      "Ava’s Skyward",
      "Ben’s Canvas",
      "Google Calendar",
      "Your own AI",
    ]);
    expect(missing(settings, guide, new Set(["gmail", "skyward-ava", "canvas-ben", "calendar", "own-ai"]))).toEqual([]);
  });
  it("asks only for what was chosen", () => {
    const less = { ...settings, familyCalendar: false, students: [{}, {}] };
    expect(missing({ ...less, summarizer: "builtin" }, guide, new Set(["gmail", "skyward-ava"]))).toEqual([]);
    expect(missing({ ...less, summaries: false }, guide, new Set(["gmail", "skyward-ava"]))).toEqual([]);
    expect(missing({ ...less, summarizer: undefined }, guide, new Set(["gmail", "skyward-ava"]))).toEqual(["Gemini"]);
    expect(missing({ ...less, gmail: "", summaries: false }, guide, new Set(["gmail", "skyward-ava"]))).toEqual([
      "Gmail",
    ]);
  });
});

describe("kidsReady", () => {
  const kid = { firstName: "Ava", lastName: "Doe", school: "oprfhs", grade: 0 as number | "" };
  it("accepts kindergarten, and needs every box", () => {
    expect(kidsReady({ parents: ["Pat"], students: [kid] })).toBe(true);
    expect(kidsReady({ parents: [], students: [kid] })).toBe(false);
    for (const gap of [{ firstName: "" }, { lastName: "" }, { school: "" }, { grade: "" as const }])
      expect(kidsReady({ parents: ["Pat"], students: [kid, { ...kid, ...gap }] })).toBe(false);
  });
});

describe("workKey", () => {
  const item = (o: Partial<ClassItem>): ClassItem => ({
    course: "Art",
    title: "Quiz",
    due: "2026-12-15",
    firstSeen: "2026-12-10",
    missing: false,
    ...o,
  });
  it("tells apart work with the same class and title", () => {
    expect(workKey(item({}))).not.toBe(workKey(item({ due: "2026-12-18" })));
    expect(workKey(item({}))).not.toBe(workKey(item({ due: null })));
    expect(workKey(item({}))).toBe(workKey(item({ firstSeen: "2026-12-12" })));
  });
});

describe("saver", () => {
  const after = () => new Promise(r => setTimeout(r, 0));
  const setup = () => {
    const shown: string[] = [],
      calls: { now: string; ok: () => void; fail: () => void }[] = [];
    const save = saver<string>(
      "start",
      (now: string) => new Promise<void>((ok, no) => calls.push({ now, ok, fail: () => no(new Error("no")) })),
      back => shown.push(back),
    );
    return { shown, calls, save };
  };
  it("sends one change at a time, in order", async () => {
    const { calls, save, shown } = setup();
    void save("a");
    void save("ab");
    await after();
    expect(calls.map(c => c.now)).toEqual(["a"]);
    calls[0].ok();
    await after();
    expect(calls.map(c => c.now)).toEqual(["a", "ab"]);
    calls[1].ok();
    await after();
    expect(shown).toEqual([]);
  });
  it("goes back to what was really saved when the last change fails", async () => {
    const { calls, save, shown } = setup();
    save("a").catch(() => {});
    const last = save("ab");
    last.catch(() => {});
    await after();
    calls[0].ok();
    await after();
    calls[1].fail();
    await after();
    expect(shown).toEqual(["a"]);
    await expect(last).rejects.toThrow("no");
  });
  it("ignores an earlier failure when a later change is saved", async () => {
    const { calls, save, shown } = setup();
    save("a").catch(() => {});
    void save("ab");
    await after();
    calls[0].fail();
    await after();
    calls[1].ok();
    await after();
    expect(shown).toEqual([]);
  });
});

describe("update times", () => {
  it("writes a time the way people say it", () =>
    expect(["00:00", "06:30", "12:00", "15:30", "22:00"].map(clockText)).toEqual([
      "12 AM",
      "6:30 AM",
      "12 PM",
      "3:30 PM",
      "10 PM",
    ]));
  it("describes a family's own times", () => {
    expect(updatesText(["07:00"])).toBe("Updates daily around 7 AM");
    expect(updatesText(["15:30", "06:30"])).toBe("Updates daily around 6:30 AM and 3:30 PM");
    expect(updatesText(["06:00", "11:00", "21:00"])).toBe("Updates daily around 6 AM, 11 AM and 9 PM");
  });
  it("knows the times behind every choice, in order", () =>
    expect([timesOf("manual"), timesOf("twice"), timesOf(["15:30", "06:30"])]).toEqual([
      [],
      ["08:00", "18:00"],
      ["06:30", "15:30"],
    ]));
  it("keeps the short name when the times are one of the usual choices", () =>
    expect([fromTimes([]), fromTimes(["18:00"]), fromTimes(["18:00", "08:00"]), fromTimes(["07:00"])]).toEqual([
      "manual",
      "daily",
      "twice",
      ["07:00"],
    ]));
  it("suggests sensible times for every number of updates", () => {
    for (const n of [1, 2, 3, 4, 5]) {
      expect(SUGGESTED[n]).toHaveLength(n);
      expect(timesProblem(SUGGESTED[n])).toBe("");
    }
    expect([SUGGESTED[1], SUGGESTED[2]]).toEqual([["18:00"], ["08:00", "18:00"]]);
  });
  it("wants 2 hours between updates, also across midnight", () => {
    for (const bad of [
      ["07:00", "07:00"],
      ["07:00", "08:30"],
      ["23:30", "01:00"],
    ])
      expect(timesProblem(bad)).toContain("2 hours");
    for (const good of [[], ["07:00"], ["07:00", "09:00"], ["22:30", "00:30"]]) expect(timesProblem(good)).toBe("");
  });
});

describe("lastUpdated", () => {
  const now = new Date("2027-01-04T15:00:00-06:00");
  const at = (...times: (string | null)[]) => ({
    sources: Object.fromEntries(
      times.map((t, i) => [`s${i}`, { lastAttempt: "x", lastSuccess: t, error: null, stale: false }]),
    ),
  });
  it("says the day in words when it's recent", () => {
    expect(lastUpdated(at("2027-01-04T08:02:00-06:00"), now)).toBe("Updated today, 8:02 AM");
    expect(lastUpdated(at("2027-01-03T18:05:00-06:00"), now)).toBe("Updated yesterday, 6:05 PM");
    expect(lastUpdated(at("2026-12-28T18:05:00-06:00"), now)).toBe("Updated Mon, Dec 28");
  });
  it("goes by whatever is oldest, and by what was read at all", () => {
    expect(lastUpdated(at("2027-01-04T08:02:00-06:00", "2027-01-03T18:05:00-06:00"), now)).toBe(
      "Updated yesterday, 6:05 PM",
    );
    expect(lastUpdated(at("2027-01-04T08:02:00-06:00", null), now)).toBe("Updated today, 8:02 AM");
  });
  it("says so when nothing was ever read", () =>
    expect([lastUpdated(at(), now), lastUpdated(at(null), now)]).toEqual(["Not updated yet", "Not updated yet"]));
});

describe("alerts", () => {
  const now = new Date("2027-01-11T12:00:00-06:00");
  it("says when something is due", () => {
    expect(alertDue("2027-01-11", now)).toEqual({ text: "Due today", tone: "danger" });
    expect(alertDue("2027-01-12", now)).toEqual({ text: "Due tomorrow", tone: "warning" });
    expect(alertDue("2027-01-15", now)).toEqual({ text: "Due Fri, Jan 15", tone: "accent" });
    expect(alertDue(null, now)).toEqual({ text: "No date given", tone: "accent" });
  });
  it("goes by the date in Chicago", () =>
    expect(alertDue("2027-01-12", new Date("2027-01-12T04:00:00Z")).text).toBe("Due tomorrow"));
  it("says when a reminder is back", () => {
    expect(alertBack("2027-01-12T07:00:00-06:00", now)).toBe("You’ll see it again tomorrow at 7 AM.");
    expect(alertBack("2027-01-11T17:30:00-06:00", now)).toBe("You’ll see it again today at 5:30 PM.");
  });
});
