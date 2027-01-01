import { comingUp, courseName, day, upcomingFrom, workKey } from "../logic";
import { STATUS_NAMES } from "../homework";
import type { Assignment, StudentData } from "../types";
import { Card, Empty, Pill, Source, type Tone } from "../ui";

const STATUS: Record<Assignment["status"], [string, Tone]> = {
  past_due: ["Missing", "danger"],
  graded: ["Graded", "positive"],
  ungraded: ["Not graded yet", "warning"],
  absent: ["Absent", "warning"],
  exempt: ["Doesn’t count", "accent"],
  not_listed: ["No longer listed", "accent"],
};
const FILTERS = [
  ["", "All"],
  ["past_due", "Past due"],
  ["upcoming", "Upcoming"],
  ["ungraded", "Not graded"],
  ["graded", "Graded"],
];
const points = (a: Assignment) => (a.points === null ? `${a.possible} points` : `${a.points} of ${a.possible}`);
interface Filter {
  status: string;
  course: string;
}

export function Assignments({
  data: { state, assignments, classroom, homework },
  filter,
  setFilter,
}: {
  data: StudentData;
  filter: Filter;
  setFilter: (f: Filter) => void;
}) {
  const { status, course } = filter,
    used = new Set(assignments.map(a => a.courseId)),
    next = comingUp(classroom, new Date()),
    from = upcomingFrom(state.profile.upcoming, classroom);
  const rows = [
    ...(course ? [] : [...next.due, ...next.undated]).map(i => ({
      key: workKey(i),
      title: i.title,
      course: i.course,
      detail: "",
      date: i.due ? `Due ${day(i.due, "long")}` : "No due date",
      sort: i.due ?? "9999",
      status: "upcoming",
      badge: "Upcoming",
      tone: "warning" as Tone,
      source: from.short,
    })),
    ...assignments
      .filter(a => !course || a.courseId === course)
      .sort((a, b) => b.date.localeCompare(a.date) || a.title.localeCompare(b.title))
      .map(a => {
        const mark = homework?.marks[a.id];
        const handled = a.status === "past_due" && mark && ["turned_in", "closed"].includes(mark.status);
        return {
          key: a.id,
          title: a.title,
          course: courseName(a.course),
          detail: [a.category, a.counts || a.status === "exempt" ? "" : "doesn’t count toward grade"]
            .filter(Boolean)
            .join(", "),
          date: day(a.date),
          sort: a.date,
          status: handled ? "" : (a.status as string),
          badge:
            a.status === "graded"
              ? `${a.mark ?? ""} ${points(a)}`.trim()
              : handled
                ? STATUS_NAMES[mark!.status]
                : a.status === "past_due"
                  ? `Missing, ${points(a)}`
                  : STATUS[a.status][0],
          tone: handled ? ("accent" as Tone) : STATUS[a.status][1],
          source: state.profile.source ?? "School",
        };
      }),
  ].filter(r => !status || r.status === status);
  const empty =
    status === "upcoming"
      ? course
        ? "Upcoming work is listed under All courses."
        : next.late
          ? `Upcoming work can’t be shown. ${from.waiting}.`
          : "Nothing due is listed."
      : course && !used.has(course)
        ? "This class’s assignments aren’t collected yet. Check the school portal."
        : "No assignments match these filters.";
  return (
    <Card
      title="Assignments & Action List"
      note="Every assignment the school lists. Check off work in the Homework tab."
    >
      <div className="flex flex-wrap items-center gap-2.5 mb-5">
        <div className="subtle flex flex-wrap p-1 gap-1" role="group" aria-label="Status">
          {FILTERS.map(([f, label]) => (
            <button
              key={f}
              aria-pressed={status === f}
              onClick={() => setFilter({ ...filter, status: f })}
              className={`px-3 min-h-9 rounded-lg text-xs font-semibold ${status === f ? "accent" : "secondary"}`}
            >
              {label}
            </button>
          ))}
        </div>
        <select
          aria-label="Class"
          value={course}
          onChange={e => setFilter({ ...filter, course: e.target.value })}
          className="subtle text-base sm:text-sm px-3 min-h-11 max-w-full"
        >
          <option value="">All courses</option>
          {state.courses
            .filter(c => c.grade || used.has(c.courseId))
            .map(c => (
              <option key={c.courseId} value={c.courseId}>
                {courseName(c.name)}
              </option>
            ))}
        </select>
        <span className="muted text-xs">{rows.length} shown</span>
      </div>
      {rows.length === 0 ? (
        <Empty>{empty}</Empty>
      ) : (
        <ul className="space-y-2.5">
          {rows.map(r => (
            <li key={r.key} className="subtle p-3 sm:p-4 flex items-start gap-2">
              <div className="min-w-0 flex-1 flex flex-wrap sm:flex-nowrap items-start justify-between gap-x-4 gap-y-2">
                <div className="min-w-0">
                  <p className="text-sm font-semibold break-words">{r.title}</p>
                  <p className="text-xs secondary mt-1">
                    {r.course}
                    {r.detail && `, ${r.detail}`} • {r.date} • <Source name={r.source} />
                  </p>
                </div>
                <Pill tone={r.tone}>{r.badge}</Pill>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
