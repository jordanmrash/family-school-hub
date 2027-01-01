import { BookOpen, CalendarClock, Clock, House, Mail, Sparkles, Star, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { CAL_DAYS, calendar, day, googleLink, todayIso, upcomingFrom, type CalKind } from "../logic";
import type { Mail as MailData, StudentData, StudentId } from "../types";
import { Card, Empty } from "../ui";

const KINDS: Record<CalKind, { label: string; icon: LucideIcon; tone: string }> = {
  closed: { label: "No school", icon: House, tone: "warning" },
  schedule: { label: "Schedule change", icon: Clock, tone: "accent" },
  event: { label: "School event", icon: Star, tone: "subtle" },
  activity: { label: "Club or activity", icon: Sparkles, tone: "subtle" },
  due: { label: "Due", icon: BookOpen, tone: "danger" },
  email: { label: "From email", icon: Mail, tone: "accent" },
  family: { label: "Family", icon: CalendarClock, tone: "positive" },
};
const monday = (iso: string) => {
  const d = new Date(`${iso}T12:00:00Z`);
  return new Date(d.getTime() - ((d.getUTCDay() + 6) % 7) * 86400_000).toISOString().slice(0, 10);
};

export function Calendar({ id, data, mail }: { id: StudentId; data: StudentData; mail: MailData | null }) {
  const [activities, setActivities] = useState(false);
  const today = todayIso(new Date()),
    events = data.calendar?.events ?? [];
  const days = calendar(
    { events, classroom: data.classroom, messages: mail?.messages ?? [], family: mail?.family ?? [] },
    id,
    today,
    { activities },
  );
  const clubs = events.filter(e => e.kind === "activity").length;
  const weeks = [0, 7, 14, 21, 28]
    .map(n => monday(new Date(Date.parse(`${today}T12:00:00Z`) + n * 86400_000).toISOString().slice(0, 10)))
    .filter(
      (w, i, all) =>
        all.indexOf(w) === i &&
        w <= new Date(Date.parse(`${today}T12:00:00Z`) + (CAL_DAYS - 1) * 86400_000).toISOString().slice(0, 10),
    );
  const sources = [
    data.calendar && `${[...new Set(events.map(e => e.source))].join(" and ")} calendar`,
    data.classroom && upcomingFrom(data.state.profile.upcoming, data.classroom).name,
    mail?.summaries && "teacher email",
    mail?.family && "your family calendar",
  ]
    .filter(Boolean)
    .join(", ");
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm secondary">
          Next 4 weeks{sources && `, from ${sources}`}.{!data.calendar && " The school calendar hasn’t been read yet."}
        </p>
        {clubs > 0 && (
          <button
            aria-pressed={activities}
            onClick={() => setActivities(!activities)}
            className={`px-3 min-h-9 rounded-lg text-xs font-semibold ${activities ? "accent" : "secondary subtle"}`}
          >
            {activities ? "Hide" : "Show"} clubs and activities ({clubs})
          </button>
        )}
      </div>
      {weeks.map((w, i) => {
        const mine = days.filter(d => monday(d.date) === w);
        return (
          <Card key={w} title={i === 0 ? "This week" : i === 1 ? "Next week" : `Week of ${day(w)}`}>
            {mine.length ? (
              <ul className="space-y-3">
                {mine.map(d => (
                  <li key={d.date} className="flex gap-3.5">
                    <div className="w-14 shrink-0 text-center subtle py-2">
                      <p className="label muted">
                        {new Date(`${d.date}T12:00:00Z`).toLocaleDateString("en-US", {
                          timeZone: "UTC",
                          weekday: "short",
                        })}
                      </p>
                      <p className="display text-xl font-bold leading-tight">{Number(d.date.slice(8))}</p>
                      {d.date === today && <p className="text-[10px] font-semibold accent rounded mx-1.5">Today</p>}
                    </div>
                    <ul className="flex-1 min-w-0 space-y-2">
                      {d.items.map((item, n) => {
                        const k = KINDS[item.kind];
                        return (
                          <li key={n} className="flex items-start gap-2.5">
                            <span
                              className={`${k.tone} w-7 h-7 rounded-lg flex items-center justify-center shrink-0`}
                              title={k.label}
                            >
                              <k.icon className="w-3.5 h-3.5" aria-hidden />
                            </span>
                            <div className="min-w-0 flex-1">
                              <p className="text-sm font-semibold break-words">
                                {item.kind === "due" && "Due: "}
                                {item.title}
                              </p>
                              <p className="text-xs muted">
                                {[k.label, item.time, item.end && `through ${day(item.end, "long")}`, item.source]
                                  .filter(Boolean)
                                  .join(" • ")}
                              </p>
                            </div>
                            {item.kind !== "family" && (
                              <a
                                href={googleLink(item, d.date)}
                                target="_blank"
                                rel="noreferrer"
                                className="text-xs underline muted shrink-0 py-1"
                                aria-label={`Add ${item.title} to Google Calendar`}
                              >
                                Add to Google
                              </a>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  </li>
                ))}
              </ul>
            ) : (
              <Empty>Nothing on the calendar{!activities && clubs ? " besides clubs and activities" : ""}.</Empty>
            )}
          </Card>
        );
      })}
    </div>
  );
}
