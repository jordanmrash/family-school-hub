import { comingUp, courseName, sortMissing, todayIso, upcomingFrom, workKey } from "./logic";
import type { Assignment, ClassItem, Homework, HomeworkMark, HomeworkStatus, StudentData } from "./types";

export interface HomeworkItem {
  key: string;
  title: string;
  course: string;
  due: string | null;
  source: string;
  missing: boolean;
  status: HomeworkStatus;
  by: string | null;
  added: string | null;
}

export const STATUS_NAMES: Record<HomeworkStatus, string> = {
  todo: "To do",
  done: "Done",
  turned_in: "Turned in, awaiting grade",
  closed: "Can’t be turned in anymore",
};

const KEEP_DAYS = 14; // handled work stays on the list this long after it was due or handled

const daysBetween = (from: string, to: string) =>
  (Date.parse(`${to}T12:00:00Z`) - Date.parse(`${from}T12:00:00Z`)) / 86400_000;

const markOf = (hw: Homework | undefined, key: string): HomeworkMark | undefined => hw?.marks[key];

/** Marked work the family handled more than two weeks ago is let go; school work is never let go. */
const kept = (due: string | null, mark: HomeworkMark | undefined, today: string) =>
  !mark || daysBetween(due ?? mark.at, today) <= KEEP_DAYS;

const sameTitle = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

/** An item is past due when it's missing or was due before today. */
const late = (item: HomeworkItem, today: string) => item.missing || (item.due !== null && item.due < today);

export function homework(data: StudentData, now: Date): HomeworkItem[] {
  const today = todayIso(now);
  const hw = data.homework;
  const items: HomeworkItem[] = [];

  for (const w of [
    ...sortMissing(data.assignments, data.state.courses).current,
    ...data.assignments.filter(a => markOf(hw, a.id) && (a.status === "ungraded" || a.status === "absent")),
  ]) {
    const mark = markOf(hw, w.id);
    items.push({
      key: w.id,
      title: w.title,
      course: courseName(w.course),
      due: w.date,
      source: data.state.profile.source ?? "School",
      missing: w.status === "past_due",
      status: mark?.status ?? "todo",
      by: mark?.by ?? null,
      added: null,
    });
  }

  const up = comingUp(data.classroom, now);
  const short = upcomingFrom(data.state.profile.upcoming, data.classroom).short;
  const classItem = (i: ClassItem, missing: boolean) => {
    const key = workKey(i),
      mark = markOf(hw, key);
    if (!kept(i.due, mark, today)) return;
    items.push({
      key,
      title: i.title,
      course: i.course,
      due: i.due,
      source: short,
      missing,
      status: mark?.status ?? "todo",
      by: mark?.by ?? null,
      added: null,
    });
  };
  for (const i of [...up.due, ...up.undated]) classItem(i, false);
  for (const i of up.notTurnedIn) if (!data.assignments.some(a => sameTitle(a.title, i.title))) classItem(i, true);
  for (const i of data.classroom?.items ?? [])
    if (!i.missing && i.due && i.due < today && markOf(hw, workKey(i))) classItem(i, false);

  for (const [id, entry] of Object.entries(hw?.added ?? {})) {
    const key = `h:${id}`,
      mark = markOf(hw, key);
    if (!kept(entry.due, mark, today)) continue;
    items.push({
      key,
      title: entry.title,
      course: entry.course,
      due: entry.due,
      source: `Added by ${entry.by}`,
      missing: false,
      status: mark?.status ?? "todo",
      by: mark?.by ?? null,
      added: id,
    });
  }
  return items;
}

export function groups(
  items: HomeworkItem[],
  now: Date,
): { name: string; tone?: "danger" | "warning"; items: HomeworkItem[] }[] {
  const today = todayIso(now);
  const tomorrow = new Date(Date.parse(`${today}T12:00:00Z`) + 86400_000).toISOString().slice(0, 10);
  const byDate = (a: HomeworkItem, b: HomeworkItem) => (a.due ?? "9999-99-99").localeCompare(b.due ?? "9999-99-99");
  const todo = items.filter(i => i.status === "todo");
  const out = [
    { name: "Past due", tone: "danger" as const, items: todo.filter(i => late(i, today)) },
    { name: "Due today", tone: "warning" as const, items: todo.filter(i => i.due === today && !late(i, today)) },
    { name: "Due tomorrow", tone: "warning" as const, items: todo.filter(i => i.due === tomorrow && !late(i, today)) },
    { name: "Coming up", items: todo.filter(i => !late(i, today) && (i.due === null || i.due > tomorrow)) },
    { name: "Done", items: items.filter(i => i.status === "done") },
    { name: "Turned in, awaiting grade", items: items.filter(i => i.status === "turned_in") },
    { name: "Can’t be turned in anymore", items: items.filter(i => i.status === "closed") },
  ];
  return out.filter(g => g.items.length).map(g => ({ ...g, items: [...g.items].sort(byDate) }));
}

export function summary(items: HomeworkItem[], now: Date): string {
  const today = todayIso(now);
  const todo = items.filter(i => i.status === "todo");
  if (!todo.length) return "Nothing left to do";
  const past = todo.filter(i => late(i, today)).length;
  return past ? `${todo.length} to do, ${past} past due` : `${todo.length} to do`;
}

/** What is still to do, not late, with a due date, earliest first. */
export function ahead(data: StudentData, now: Date): HomeworkItem[] {
  const today = todayIso(now);
  return homework(data, now)
    .filter(i => i.status === "todo" && !late(i, today) && i.due !== null)
    .sort((a, b) => a.due!.localeCompare(b.due!));
}

/** Leaves out what the family has turned in or can’t turn in anymore. */
export function stillMissing(work: Assignment[], homework: Homework | undefined): Assignment[] {
  return work.filter(
    a => !(a.status === "past_due" && ["turned_in", "closed"].includes(markOf(homework, a.id)?.status ?? "")),
  );
}
