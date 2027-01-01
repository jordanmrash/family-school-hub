import { Award, CircleAlert, Clock, UserCheck, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { AverageTrend } from "../charts";
import { ahead } from "../homework";
import {
  average,
  comingUp,
  courseName,
  day,
  personName,
  periods,
  sortMail,
  sortMissing,
  todayIso,
  upcomingFrom,
  weekChange,
} from "../logic";
import type { Go } from "../StudentPage";
import type { Mail, StudentData, StudentId } from "../types";
import { Card, CardButton, color, Empty, IconBox, Pill, Source, type Tone } from "../ui";

const SHOWN = 4;
function Stat({
  label,
  value,
  aside,
  note,
  icon,
  tone,
  onClick,
}: {
  label: string;
  value: ReactNode;
  aside?: ReactNode;
  note: string;
  icon: LucideIcon;
  tone: Tone;
  onClick: () => void;
}) {
  return (
    <button onClick={onClick} className="card p-5 text-left">
      <span className="flex items-center justify-between mb-2">
        <span className="label muted">{label}</span>
        <IconBox icon={icon} tone={tone} />
      </span>
      <span className="flex items-baseline gap-2.5">
        <span className="display text-3xl font-bold tracking-tight">{value}</span>
        {aside}
      </span>
      <span className="block text-xs muted mt-1.5">{note}</span>
    </button>
  );
}

export function Snapshot({ id, data, mail, go }: { id: StudentId; data: StudentData; mail: Mail | null; go: Go }) {
  const { state, assignments, classroom } = data,
    now = new Date(),
    today = todayIso(now);
  const graded = state.courses.filter(c => c.grade),
    avg = average(graded),
    withPercent = graded.filter(c => c.percent !== null).length;
  const before = state.weekAgo && average(Object.values(state.weekAgo.courses)),
    change = avg !== null && before !== null ? Math.round((avg - before) * 10) / 10 : null;
  const missing = sortMissing(assignments, state.courses).current;
  const coming = ahead(data, now),
    week = new Date(Date.parse(`${today}T12:00:00Z`) + 7 * 86400_000).toISOString().slice(0, 10),
    soon = coming.filter(i => i.due! <= week);
  const from = upcomingFrom(state.profile.upcoming, classroom),
    unknown = comingUp(classroom, now).late; // homework typed in by hand still counts
  const messages = mail ? sortMail(mail.messages, id, now) : null,
    latest = messages ? [...messages.todo, ...messages.rest].slice(0, 2) : [];
  const source = state.profile.source ?? "School";
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {avg !== null ? (
          <Stat
            label="Overall average"
            value={`${avg}%`}
            icon={Award}
            tone="accent"
            onClick={() => go("grades")}
            note={`Simple average of ${withPercent} ${withPercent === 1 ? "class" : "classes"}, not a GPA`}
            aside={
              change !== null && (
                <Pill tone={change < 0 ? "danger" : "positive"}>
                  {change > 0 ? "+" : ""}
                  {change} this week
                </Pill>
              )
            }
          />
        ) : (
          <Stat
            label="Classes graded"
            value={graded.length}
            icon={Award}
            tone="accent"
            onClick={() => go("grades")}
            note="This school sends letters, not percentages"
          />
        )}
        <Stat
          label="Past due"
          icon={CircleAlert}
          tone={missing.length ? "danger" : "positive"}
          onClick={() => go("assignments", { status: "past_due" })}
          value={<span style={missing.length ? { color: "var(--danger)" } : undefined}>{missing.length}</span>}
          aside={
            <Pill tone={missing.length ? "danger" : "positive"}>{missing.length ? "Needs action" : "All clear"}</Pill>
          }
          note="Marked missing this term"
        />
        <Stat
          label="Upcoming (7 days)"
          icon={Clock}
          tone="warning"
          onClick={() => go("assignments", { status: "upcoming" })}
          value={unknown && !soon.length ? "–" : soon.length}
          aside={(!unknown || soon.length > 0) && <span className="text-xs secondary font-medium">due this week</span>}
          note={unknown ? from.waiting : `From ${from.name} and added here`}
        />
        <Stat
          label="Attendance (30 days)"
          icon={UserCheck}
          tone="positive"
          onClick={() => go("grades")}
          value={state.attendance.length}
          aside={
            <span className="text-xs secondary font-medium">
              {state.attendance.length === 1 ? "day" : "days"} with a note
            </span>
          }
          note="Notes aren’t always absences"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        <div className="lg:col-span-2 space-y-6 min-w-0">
          <Card
            title="Course Snapshot"
            note="Current term grades"
            aside={<CardButton onClick={() => go("grades")}>Full breakdown</CardButton>}
          >
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              {graded.map((c, i) => {
                const n = missing.filter(m => m.courseId === c.courseId).length,
                  moved = weekChange(state, c.courseId);
                const fill = c.percent ?? (c.score !== null && c.scoreMax ? (c.score / c.scoreMax) * 100 : null);
                return (
                  <button
                    key={c.courseId}
                    onClick={() => go("assignments", { course: c.courseId })}
                    className="subtle p-4 text-left flex flex-col justify-between gap-3"
                  >
                    <span className="flex items-start justify-between gap-2 w-full">
                      <span className="min-w-0">
                        <span className="block font-semibold text-sm">{courseName(c.name)}</span>
                        <span className="block text-xs muted">{personName(c.teacher)}</span>
                      </span>
                      <span className="text-right shrink-0">
                        <span className="display block text-lg font-bold leading-tight">{c.grade}</span>
                        <span className="block text-xs secondary">
                          {c.percent !== null
                            ? `${c.percent.toFixed(1)}%`
                            : c.score !== null
                              ? `${c.score} of ${c.scoreMax}`
                              : ""}
                        </span>
                      </span>
                    </span>
                    <span className="block w-full">
                      {fill !== null && (
                        <span
                          className="block h-1.5 rounded-full overflow-hidden mb-2"
                          style={{ background: "var(--track)" }}
                        >
                          <span
                            className="block h-full rounded-full"
                            style={{ width: `${Math.min(100, fill)}%`, background: color(i) }}
                          />
                        </span>
                      )}
                      <span className="flex items-center justify-between text-xs min-h-5">
                        <span className="secondary">{moved ?? ""}</span>
                        {n > 0 ? <Pill tone="danger">{n} missing</Pill> : <span className="muted">0 missing</span>}
                      </span>
                    </span>
                  </button>
                );
              })}
            </div>
          </Card>
          <AverageTrend data={data} />
        </div>

        <div className="space-y-6 min-w-0">
          <Card
            title="Action Queue"
            aside={<CardButton onClick={() => go("assignments", { status: "past_due" })}>View all</CardButton>}
          >
            {missing.length > 0 ? (
              <>
                <h3 className="label mb-2" style={{ color: "var(--danger)" }}>
                  Past due ({missing.length})
                </h3>
                <ul className="space-y-2">
                  {missing.slice(0, SHOWN).map(a => (
                    <li
                      key={a.id}
                      className="p-3 rounded-xl border"
                      style={{
                        background: "var(--danger-soft)",
                        borderColor: "color-mix(in srgb, var(--danger) 22%, transparent)",
                      }}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-sm font-semibold leading-snug min-w-0 break-words">{a.title}</p>
                        <Source name={source} />
                      </div>
                      <p className="text-xs secondary mt-1">
                        {courseName(a.course)} • {day(a.date)}
                        {a.weight !== null && ` • ${a.weight}% of grade`}
                      </p>
                    </li>
                  ))}
                </ul>
                {missing.length > SHOWN && <p className="text-xs muted mt-2">Showing the {SHOWN} that count most.</p>}
              </>
            ) : (
              <Empty>Nothing is marked missing this term.</Empty>
            )}
            <h3 className="label muted mt-5 mb-2">Coming up</h3>
            {coming.length > 0 ? (
              <ul className="space-y-2">
                {coming.slice(0, 3).map(i => (
                  <li key={i.key} className="subtle p-3">
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-sm font-semibold leading-snug min-w-0 break-words">{i.title}</p>
                      <Source name={i.source} />
                    </div>
                    <p className="text-xs muted mt-1">
                      {[i.course, `Due ${day(i.due!, "long")}`].filter(Boolean).join(" • ")}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs secondary">{unknown ? `${from.waiting}.` : "Nothing due is listed."}</p>
            )}
          </Card>
          <Card title="Class Schedule" aside={<CardButton onClick={() => go("schedule")}>View all</CardButton>}>
            <ul className="space-y-2">
              {periods(state.courses)
                .slice(0, 4)
                .map(p => (
                  <li key={p.course.courseId} className="subtle flex items-center gap-3 p-2.5">
                    <span className="text-xs font-bold w-7 shrink-0">P{p.period}</span>
                    <span className="text-sm font-medium min-w-0">{courseName(p.course.name)}</span>
                  </li>
                ))}
            </ul>
          </Card>
          {mail?.summaries && (
            <Card title="Latest Messages" aside={<CardButton onClick={() => go("comms")}>View all</CardButton>}>
              {latest.length ? (
                <ul className="space-y-2.5">
                  {latest.map(m => (
                    <li key={m.id} className="subtle p-3">
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="text-sm font-semibold truncate">{m.from}</span>
                        <span className="text-xs muted shrink-0">{day(m.received.slice(0, 10))}</span>
                      </div>
                      <p className="text-xs secondary">{m.action ?? m.subject}</p>
                    </li>
                  ))}
                </ul>
              ) : (
                <Empty>No teacher email yet.</Empty>
              )}
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
