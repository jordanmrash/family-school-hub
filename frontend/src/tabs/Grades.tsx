import { Clock } from "lucide-react";
import { CourseTrend, MissingTrend } from "../charts";
import { attendanceDays, courseName, day, personName, sortMissing, termColumns, termName, weekChange } from "../logic";
import type { Go } from "../StudentPage";
import type { Course, StudentData } from "../types";
import { Card, color, Empty, IconBox, Pill } from "../ui";

export function Grades({ data, go }: { data: StudentData; go: Go }) {
  const { state, assignments } = data,
    missing = sortMissing(assignments, state.courses).current,
    days = attendanceDays(state.attendance);
  const graded = state.courses.filter(c => c.grade),
    other = state.courses.filter(c => !c.grade),
    totals = state.courses.filter(c => c.absences || c.tardies);
  const th = "pb-3 pr-4 label muted whitespace-nowrap",
    numbers = graded.some(c => c.percent !== null || c.score !== null);
  const terms = termColumns(graded),
    byTerm = terms.length > 1,
    current = graded.find(c => c.term)?.term;
  const mark = (c: Course, t: string) => {
    const r = c.terms?.[t] ?? (t === c.term ? c : null),
      letter = c.grades[t] ?? r?.grade;
    if (!letter) return <span className="muted">–</span>;
    const n = r?.percent != null ? `${r.percent.toFixed(1)}%` : r?.score != null ? `${r.score} of ${r.scoreMax}` : null;
    return (
      <>
        <span className="display font-bold text-base">{letter}</span>
        {n && <span className="block text-xs secondary tabular-nums">{n}</span>}
      </>
    );
  };
  return (
    <div className="space-y-6">
      <Card
        title="Course Gradebook Breakdown"
        note={`From ${state.profile.source ?? "the school portal"}, as of ${day(state.gradesAsOf, "long")}${byTerm ? ". Semester is the combined grade so far." : state.profile.source === "PowerSchool" ? ". PowerSchool’s emails show only the current trimester." : ""}`}
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <th className={th}>Course and teacher</th>
                {byTerm ? (
                  terms.map(t => (
                    <th key={t} className={th}>
                      {termName(t)}
                      {t === current && <span className="block normal-case font-medium">now</span>}
                    </th>
                  ))
                ) : (
                  <>
                    <th className={th}>{current ? termName(current) : "Grade"}</th>
                    {numbers && <th className={th}>Score</th>}
                  </>
                )}
                <th className={`${th} max-sm:hidden`}>This week</th>
                <th className={th}>Missing</th>
              </tr>
            </thead>
            <tbody>
              {graded.map((c, i) => {
                const n = missing.filter(m => m.courseId === c.courseId).length;
                return (
                  <tr key={c.courseId} className="border-t row-line align-top">
                    <td className="py-3.5 pr-4">
                      <button
                        onClick={() => go("assignments", { course: c.courseId })}
                        className="flex items-start gap-2.5 text-left"
                      >
                        <span className="w-2.5 h-2.5 rounded-full shrink-0 mt-1.5" style={{ background: color(i) }} />
                        <span>
                          <span className="block font-semibold">{courseName(c.name)}</span>
                          <span className="block text-xs muted">{personName(c.teacher)}</span>
                          {c.categories
                            .filter(k => k.percent !== null && k.weight !== null)
                            .map(k => (
                              <span key={k.name} className="block text-xs secondary">
                                {k.name}: {Math.round(k.percent!)}%, counts {k.weight}%
                              </span>
                            ))}
                        </span>
                      </button>
                    </td>
                    {byTerm ? (
                      terms.map(t => (
                        <td key={t} className={`py-3.5 pr-4 whitespace-nowrap ${t === current ? "" : "opacity-90"}`}>
                          {mark(c, t)}
                        </td>
                      ))
                    ) : (
                      <>
                        <td className="py-3.5 pr-4 display font-bold text-base">{c.grade}</td>
                        {numbers && (
                          <td className="py-3.5 pr-4 font-medium tabular-nums whitespace-nowrap">
                            {c.percent !== null
                              ? `${c.percent.toFixed(1)}%`
                              : c.score !== null
                                ? `${c.score} of ${c.scoreMax}`
                                : "–"}
                          </td>
                        )}
                      </>
                    )}
                    <td className="py-3.5 pr-4 text-xs secondary max-sm:hidden">
                      {weekChange(state, c.courseId) ?? "–"}
                    </td>
                    <td className="py-3.5 pr-4">
                      {n ? <Pill tone="danger">{n}</Pill> : <span className="text-xs muted">None</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {other.length > 0 && (
          <p className="text-xs muted mt-3">No grade posted: {other.map(c => courseName(c.name)).join(", ")}.</p>
        )}
      </Card>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        <CourseTrend data={data} />
        <MissingTrend data={data} />
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        <Card
          title="Attendance Log (Last 30 Days)"
          note="Exactly what the school sent. A note isn’t always an absence; field trips are listed too."
        >
          {days.length ? (
            <ul className="space-y-2.5">
              {days.map(d => (
                <li key={d.date} className="subtle p-3.5 flex items-center gap-3">
                  <IconBox icon={Clock} tone="warning" />
                  <div>
                    <p className="text-sm font-semibold">{day(d.date, "long")}</p>
                    {d.notes.map(n => (
                      <p key={n.note} className="text-xs secondary">
                        {n.note}: {n.periods.length > 1 ? "periods" : "period"} {n.periods.join(", ")}
                      </p>
                    ))}
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <Empty>No attendance notes in the last 30 days.</Empty>
          )}
        </Card>
        {totals.length > 0 && (
          <Card title="Attendance by Class" note="One day out adds one to every class that day.">
            <table className="w-full text-sm text-left">
              <thead>
                <tr>
                  <th className={th}>Class</th>
                  <th className={th}>Absences</th>
                  <th className={th}>Tardies</th>
                </tr>
              </thead>
              <tbody>
                {totals.map(c => (
                  <tr key={c.courseId} className="border-t row-line tabular-nums">
                    <th className="py-2.5 pr-4 font-medium">{courseName(c.name)}</th>
                    <td>{c.absences}</td>
                    <td>{c.tardies}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}
      </div>
    </div>
  );
}
