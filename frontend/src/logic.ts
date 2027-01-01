import type {
  AlertKind,
  Assignment,
  AttendanceDay,
  CalEvent,
  ClassItem,
  Classroom,
  Course,
  FamilyEvent,
  Message,
  Snapshot,
  State,
  Status,
  StudentId,
} from "./types";

const ZONE = "America/Chicago";
const SOURCE_NAMES: Record<string, string> = {
  skyward: "Skyward",
  canvas: "Canvas",
  gmail: "School email",
  summaries: "Teacher email",
  calendar: "School calendar",
  family: "Family calendar",
};
const STALE_AFTER_MS = 26 * 3600_000;

const ASK_DAYS = 14; // a request with no date stops being a to-do after this

export function sortMail(messages: Message[], student: StudentId, now: Date): { todo: Message[]; rest: Message[] } {
  const today = now.toLocaleDateString("en-CA", { timeZone: ZONE });
  const mine = messages
    .filter(m => m.student === student || m.student === "both")
    .sort((a, b) => Date.parse(b.received) - Date.parse(a.received));
  const open = (m: Message) =>
    !!m.action &&
    !m.replied &&
    (m.due ? m.due >= today : now.getTime() - Date.parse(m.received) < ASK_DAYS * 86400_000);
  return {
    todo: mine.filter(open).sort((a, b) => (a.due ?? "9999").localeCompare(b.due ?? "9999")),
    rest: mine.filter(m => !open(m)),
  };
}

const mean = (values: (number | null)[]) => {
  const known = values.filter(v => v !== null);
  return known.length ? Math.round((known.reduce((a, b) => a + b, 0) / known.length) * 10) / 10 : null;
};

/** Simple average of the classes that have a percentage; not an official GPA. */
export const average = (courses: Pick<Course, "percent">[]) => mean(courses.map(c => c.percent));

/** One point per daily snapshot for the last 30 days, oldest first. */
export function trend(snapshots: Snapshot[], today: string) {
  const start = new Date(Date.parse(`${today}T12:00:00Z`) - 30 * 86400_000).toISOString().slice(0, 10);
  return snapshots
    .filter(s => s.date >= start && s.date <= today)
    .sort((a, b) => a.date.localeCompare(b.date))
    .map(s => ({ ...s, average: mean(Object.values(s.courses).map(c => c.percent)) }));
}

/** Classes in period order. Portals send "3" or "3(A) 3(B)". */
export function periods(courses: Course[]) {
  return courses
    .flatMap(course => {
      const found = [...course.period.matchAll(/(\d+)(?:\(([A-Z])\))?/g)];
      const letters = [...new Set(found.map(m => m[2]).filter(Boolean))];
      return found.length
        ? [{ period: Number(found[0][1]), days: letters.length ? `${letters.join(" and ")} days` : "", course }]
        : [];
    })
    .sort((a, b) => a.period - b.period);
}

export const todayIso = (now: Date) => now.toLocaleDateString("en-CA", { timeZone: ZONE });

/** One upcoming assignment. A teacher can use the same title twice, so the due date is part of it. */
export const workKey = (i: Pick<ClassItem, "course" | "title" | "due">) => `c:${i.course}:${i.title}:${i.due ?? ""}`;

/** The switches in Settings. All on until the family says otherwise. */
export interface AlertChoices {
  on: boolean;
  homework: boolean;
  payments: boolean;
  forms: boolean;
  private: boolean;
  popups: boolean;
}
export const ALERTS_ON: AlertChoices = {
  on: true,
  homework: true,
  payments: true,
  forms: true,
  private: true,
  popups: true,
};
export const ALERT_NAMES: Record<AlertKind, string> = {
  homework: "Homework",
  payments: "Payment",
  forms: "Form",
  private: "Private email",
};

export function alertDue(due: string | null, now: Date): { text: string; tone: "danger" | "warning" | "accent" } {
  const today = todayIso(now);
  if (due === today) return { text: "Due today", tone: "danger" };
  if (due === plusDays(today, 1)) return { text: "Due tomorrow", tone: "warning" };
  return { text: due ? `Due ${day(due, "long")}` : "No date given", tone: "accent" };
}

/** When an alert that was put off is shown again. */
export function alertBack(back: string, now: Date): string {
  const at = new Date(back),
    clock = at.toLocaleTimeString("en-GB", { timeZone: ZONE, hour: "2-digit", minute: "2-digit" });
  return `You’ll see it again ${todayIso(at) === todayIso(now) ? "today" : "tomorrow"} at ${clockText(clock)}.`;
}

export type Updates = "manual" | "daily" | "twice" | "often" | string[];
export type Preset = Exclude<Updates, string[]>;
export type SetupStep = "kids" | "gmail" | "sites" | "calendar" | "updates" | "alerts";
/** The label for each choice, in the order they're shown. */
export const UPDATE_CHOICES: Record<Preset, string> = {
  manual: "Only when I press Refresh",
  daily: "Once a day, at 6 PM",
  twice: "Twice a day, at 8 AM and 6 PM",
  often: "Every 4 hours, 6 AM to 10 PM",
};
/** The times behind each preset, the same as UPDATES in household.py. */
const TIMES: Record<Preset, string[]> = {
  manual: [],
  daily: ["18:00"],
  twice: ["08:00", "18:00"],
  often: ["06:00", "10:00", "14:00", "18:00", "22:00"],
};
/** Sensible times to suggest for each number of updates. */
export const SUGGESTED: Record<number, string[]> = {
  1: ["18:00"],
  2: ["08:00", "18:00"],
  3: ["07:00", "15:30", "20:00"],
  4: ["06:00", "11:00", "16:00", "21:00"],
  5: TIMES.often,
};

/** "15:30" → "3:30 PM", "07:00" → "7 AM", "00:00" → "12 AM" */
export function clockText(time: string): string {
  const [h, m] = time.split(":").map(Number);
  const period = h >= 12 ? "PM" : "AM";
  const hour12 = h % 12 === 0 ? 12 : h % 12;
  return m === 0 ? `${hour12} ${period}` : `${hour12}:${String(m).padStart(2, "0")} ${period}`;
}

/** The times of day to update, sorted. */
export function timesOf(updates: Updates): string[] {
  if (typeof updates === "string") return [...TIMES[updates]];
  return [...updates].sort();
}

/** The preset with exactly those times, otherwise the sorted list. [] is "manual". */
export function fromTimes(times: string[]): Updates {
  if (times.length === 0) return "manual";
  const sorted = [...times].sort();
  for (const [preset, presetTimes] of Object.entries(TIMES) as [Preset, string[]][]) {
    if (sorted.length === presetTimes.length && sorted.every((t, i) => t === presetTimes[i])) return preset;
  }
  return sorted;
}

/** "Leave at least 2 hours between updates." when two are closer than 2 hours, also across midnight, otherwise "". */
export function timesProblem(times: string[]): string {
  if (times.length < 2) return "";
  const minutes = times.map(t => Number(t.split(":")[0]) * 60 + Number(t.split(":")[1])).sort((a, b) => a - b);
  for (let i = 0; i < minutes.length; i++) {
    const current = minutes[i];
    const next = minutes[(i + 1) % minutes.length];
    const gap = i === minutes.length - 1 ? next + 1440 - current : next - current;
    if (gap < 120) return "Leave at least 2 hours between updates.";
  }
  return "";
}

/** A plain sentence about how often updates happen, for footers and setup. */
export function updatesText(updates: Updates): string {
  if (typeof updates === "string") {
    return {
      manual: "Updates only when you press Refresh",
      daily: "Updates daily around 6 PM",
      twice: "Updates daily around 8 AM and 6 PM",
      often: "Updates every 4 hours from 6 AM to 10 PM",
    }[updates];
  }
  const times = timesOf(updates).map(t => clockText(t));
  if (times.length === 1) return `Updates daily around ${times[0]}`;
  if (times.length === 2) return `Updates daily around ${times[0]} and ${times[1]}`;
  return `Updates daily around ${times.slice(0, -1).join(", ")} and ${times[times.length - 1]}`;
}

/** A preset's UPDATE_CHOICES label, or "Every day at 7 AM and 3:30 PM". */
export function updatesName(updates: Updates): string {
  if (typeof updates === "string") return UPDATE_CHOICES[updates];
  const times = timesOf(updates).map(t => clockText(t));
  if (times.length === 1) return `Every day at ${times[0]}`;
  if (times.length === 2) return `Every day at ${times[0]} and ${times[1]}`;
  return `Every day at ${times.slice(0, -1).join(", ")} and ${times[times.length - 1]}`;
}

/** From the oldest lastSuccess there is (skip those that are null), in Chicago time. */
export function lastUpdated(status: Status, now: Date): string {
  const times = Object.values(status.sources)
    .map(s => s.lastSuccess)
    .filter((t): t is string => t !== null);
  if (!times.length) return "Not updated yet";
  const oldest = times.sort((a, b) => Date.parse(a) - Date.parse(b))[0];
  const clock = new Date(oldest).toLocaleTimeString("en-US", { timeZone: ZONE, hour: "numeric", minute: "2-digit" });
  const when = new Date(oldest).toLocaleDateString("en-CA", { timeZone: ZONE });
  if (when === todayIso(now)) return `Updated today, ${clock}`;
  if (when === plusDays(todayIso(now), -1)) return `Updated yesterday, ${clock}`;
  return `Updated ${day(when, "long")}`;
}

const CLASSROOM_QUIET_DAYS = 4; // long enough to cover a weekend

export function comingUp(classroom: Classroom | null, now: Date) {
  const today = now.toLocaleDateString("en-CA", { timeZone: ZONE });
  const ago = (days: number) =>
    new Date(Date.parse(`${today}T12:00:00Z`) - days * 86400_000).toISOString().slice(0, 10);
  const items = classroom?.items ?? [],
    open = items.filter(i => !i.missing);
  return {
    late: !classroom || classroom.asOf < ago(CLASSROOM_QUIET_DAYS),
    due: open.filter(i => i.due && i.due >= today).sort((a, b) => a.due!.localeCompare(b.due!)),
    undated: open.filter(i => !i.due),
    notTurnedIn: items.filter(i => i.missing),
    posts: (classroom?.posts ?? [])
      .filter(p => (p.posted ?? classroom!.asOf) >= ago(7))
      .sort((a, b) => (b.posted ?? "").localeCompare(a.posted ?? "")),
  };
}

export const day = (iso: string, style: "short" | "long" = "short") =>
  new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-US", {
    timeZone: "UTC",
    month: "short",
    day: "numeric",
    ...(style === "long" && { weekday: "short" }),
  });

/** Where a school's upcoming work comes from, and what to say when there is none to show. */
export function upcomingFrom(kind: "classroom" | "canvas" | undefined, doc: Classroom | null) {
  return kind === "canvas"
    ? {
        name: "Canvas",
        short: "Canvas",
        waiting: doc ? `Canvas last read ${day(doc.asOf)}` : "Canvas isn’t connected yet",
      }
    : {
        name: "Google Classroom",
        short: "Classroom",
        waiting: doc ? `Last Classroom email: ${day(doc.asOf)}` : "Waiting for Classroom emails",
      };
}

/** "FRESHMAN HEALTH" → "Freshman Health", keeping Roman numerals and section letters. */
export const courseName = (name: string) =>
  name !== name.toUpperCase()
    ? name
    : name
        .toLowerCase()
        .replace(/[a-z]+/g, w =>
          /^(i|ii|iii|iv|v|vi|ab|bc|ap|us|esl|ell|stem|a|b|pe|win)$/.test(w)
            ? w.toUpperCase()
            : w[0].toUpperCase() + w.slice(1),
        );

/** "Doe, Jane" or "JANE DOE" → "Jane Doe" */
export const personName = (name: string) => {
  const [last, first] = name.split(", ");
  const full = first ? `${first} ${last}` : name;
  return full !== full.toUpperCase()
    ? full
    : full.toLowerCase().replace(/[a-z]+/g, w => w[0].toUpperCase() + w.slice(1));
};

export type Weighted = Assignment & { weight: number | null };

export function sortMissing(work: Assignment[], courses: Course[]): { current: Weighted[]; earlier: Weighted[] } {
  const byId = new Map(courses.map(c => [c.courseId, c]));
  const terms = new Set(courses.map(c => c.term).filter(Boolean));
  const all = work
    .filter(w => w.status === "past_due")
    .map(w => ({
      ...w,
      weight: byId.get(w.courseId ?? "")?.categories.find(c => c.name === w.category)?.weight ?? null,
    }))
    .sort((a, b) => (b.weight ?? 0) - (a.weight ?? 0) || b.possible - a.possible || b.date.localeCompare(a.date));
  return { current: all.filter(w => terms.has(w.term)), earlier: all.filter(w => !terms.has(w.term)) };
}

export function attendanceDays(days: AttendanceDay[]) {
  return days.map(d => {
    const notes = new Map<string, string[]>();
    for (const e of d.entries) notes.set(e.note, [...(notes.get(e.note) ?? []), e.period.replace(/\(.*\)/, "")]);
    return { date: d.date, notes: [...notes].map(([note, periods]) => ({ note, periods })) };
  });
}

export function weekChange(state: State, courseId: string): string | null {
  const now = state.courses.find(c => c.courseId === courseId),
    then = state.weekAgo?.courses[courseId];
  if (!now || !then) return null;
  if (now.percent !== null && then.percent !== null) {
    const diff = Math.round((now.percent - then.percent) * 10) / 10;
    return diff ? `${diff > 0 ? "+" : "−"}${Math.abs(diff)} points this week` : null;
  }
  return then.grade && now.grade && then.grade !== now.grade ? `was ${then.grade} last week` : null;
}

export function freshness(status: Status, now: Date, updates: Updates = "twice"): { ok: boolean; text: string } {
  const sources = Object.entries(status.sources);
  const when = (iso: string) =>
    new Date(iso).toLocaleString("en-US", {
      timeZone: ZONE,
      weekday: "short",
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  const late = sources.filter(
    ([, s]) =>
      s.stale || !s.lastSuccess || (updates !== "manual" && now.getTime() - Date.parse(s.lastSuccess) > STALE_AFTER_MS),
  );
  if (!sources.length) return { ok: false, text: "No update has finished yet." };
  if (late.length)
    return {
      ok: false,
      text: late
        .map(
          ([n, s]) =>
            `${SOURCE_NAMES[n] ?? n} is out of date: ${s.lastSuccess ? `last read ${when(s.lastSuccess)}` : "never read"}.`,
        )
        .join(" "),
    };
  return {
    ok: true,
    text: `Updated ${when(sources.map(([, s]) => s.lastSuccess!).sort((a, b) => Date.parse(a) - Date.parse(b))[0])}`,
  };
}

const TERM_ORDER = ["Q1", "Q2", "SM1", "Q3", "Q4", "SM2", "T1", "T2", "T3"];
const TERM_WORDS: Record<string, string> = { Q: "Quarter", SM: "Semester", T: "Trimester", S: "Semester" };

/** Every term any class has a grade for, in school-year order. */
export function termColumns(courses: Course[]) {
  const found = new Set(courses.flatMap(c => Object.keys(c.grades ?? {})));
  const rank = (t: string) => TERM_ORDER.indexOf(t) + 1 || 99;
  return [...found].sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
}

export const termName = (term: string) => {
  const m = term.match(/^([A-Z]+?)(\d)$/);
  return m && TERM_WORDS[m[1]] ? `${TERM_WORDS[m[1]]} ${m[2]}` : term;
};

export type CalKind = CalEvent["kind"] | "due" | "email" | "family";
export interface CalItem {
  title: string;
  time: string | null;
  end: string | null;
  kind: CalKind;
  source: string;
  note?: string;
}
interface CalInput {
  events: CalEvent[];
  classroom: Classroom | null;
  messages: Message[];
  family: FamilyEvent[];
}
export const CAL_DAYS = 28;

const minutes = (time: string | null) => {
  const m = time?.match(/(\d{1,2})(?::(\d{2}))?\s*([AP])M/i);
  return m ? ((Number(m[1]) % 12) + (m[3].toUpperCase() === "P" ? 12 : 0)) * 60 + Number(m[2] ?? 0) : -1;
};
const plusDays = (iso: string, n: number) =>
  new Date(Date.parse(`${iso}T12:00:00Z`) + n * 86400_000).toISOString().slice(0, 10);

/** The next four weeks, one entry per day that has something on it. */
export function calendar(input: CalInput, student: StudentId, today: string, { activities = true } = {}) {
  const last = plusDays(today, CAL_DAYS - 1),
    days = new Map<string, CalItem[]>();
  const add = (date: string, end: string | null, item: CalItem) => {
    if ((end ?? date) < today || date > last) return;
    const on = date < today ? today : date;
    days.set(on, [...(days.get(on) ?? []), item]);
  };
  for (const e of input.events)
    if (activities || e.kind !== "activity")
      add(e.date, e.end, { title: e.title, time: e.time, end: e.end, kind: e.kind, source: e.source });
  for (const i of input.classroom?.items ?? [])
    if (i.due && !i.missing) add(i.due, null, { title: i.title, time: null, end: null, kind: "due", source: i.course });
  for (const m of input.messages)
    if (m.student === student || m.student === "both")
      for (const e of m.events ?? [])
        add(e.date, null, { title: e.title, time: e.time, end: null, kind: "email", source: m.from });
  for (const f of input.family)
    add(f.date, f.end, { title: f.title, time: f.time, end: f.end, kind: "family", source: "Family calendar" });
  return [...days]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([date, items]) => ({ date, items: items.sort((a, b) => minutes(a.time) - minutes(b.time)) }));
}

/** Opens Google Calendar with this event filled in. The person decides whether to save it. */
export function googleLink(item: Pick<CalItem, "title" | "time" | "end">, date: string) {
  const compact = (iso: string) => iso.replaceAll("-", ""),
    start = minutes(item.time);
  const clock = (m: number) => `T${String(Math.floor(m / 60)).padStart(2, "0")}${String(m % 60).padStart(2, "0")}00`;
  const end = start >= 23 * 60 ? 23 * 60 + 59 : start + 60;
  const endDate = start < 0 ? plusDays(item.end ?? date, 1) : (item.end ?? date);
  const dates =
    start < 0
      ? `${compact(date)}/${compact(endDate)}`
      : `${compact(date)}${clock(start)}/${compact(endDate)}${clock(end)}`;
  return `https://calendar.google.com/calendar/render?${new URLSearchParams({ action: "TEMPLATE", text: item.title, dates, ctz: "America/Chicago" })}`;
}

export function updateLabel(updating: boolean, progress: { done: number; total: number } | null) {
  if (updating && progress) return `Summarizing teacher emails: ${progress.done} of ${progress.total}`;
  return updating ? "Updating…" : "Refresh";
}

export function setupSteps(kids: { school: string }[], schools: { id: string; system: string }[]): SetupStep[] {
  const systems = new Set(kids.map(k => schools.find(s => s.id === k.school)?.system));
  const steps: SetupStep[] = ["kids", "gmail"];
  if (systems.has("oprfhs") || systems.has("d97")) steps.push("sites");
  steps.push("calendar", "updates", "alerts");
  return steps;
}

/** Whether every kid has what the school sites need. */
export const kidsReady = (s: {
  parents: string[];
  students: { firstName: string; lastName: string; school: string; grade: number | "" }[];
}) => s.parents.length > 0 && s.students.every(k => k.firstName && k.lastName && k.school && k.grade !== "");

/** What was chosen but isn't connected yet, in words for the page. */
export function missing(
  settings: {
    gmail: string;
    familyCalendar: boolean;
    summaries: boolean;
    summarizer?: string;
    students: { canvas?: boolean }[];
  },
  guide: { skyward: { id: string; name: string }[]; canvas: { id: string; name: string; index: number }[] },
  saved: Set<string>,
): string[] {
  const ai = settings.summaries ? (settings.summarizer ?? "gemini") : "";
  return [
    ...(settings.gmail && saved.has("gmail") ? [] : ["Gmail"]),
    ...guide.skyward.filter(k => !saved.has(`skyward-${k.id}`)).map(k => `${k.name}’s Skyward`),
    ...guide.canvas
      .filter(k => settings.students[k.index]?.canvas && !saved.has(`canvas-${k.id}`))
      .map(k => `${k.name}’s Canvas`),
    ...(settings.familyCalendar && !saved.has("calendar") ? ["Google Calendar"] : []),
    ...(ai === "gemini" && !saved.has("gemini")
      ? ["Gemini"]
      : ai === "own" && !saved.has("own-ai")
        ? ["Your own AI"]
        : []),
  ];
}

/** Sends changes one at a time, in order. If the last one fails, shows what was really saved. */
export function saver<T>(saved: T, send: (now: T) => Promise<unknown>, show: (saved: T) => void) {
  let last = 0,
    line: Promise<unknown> = Promise.resolve();
  return (now: T) => {
    const mine = ++last,
      sent = line.then(() => send(now));
    line = sent.then(
      () => {
        saved = now;
      },
      () => {
        if (mine === last) show(saved);
      },
    );
    return sent;
  };
}
