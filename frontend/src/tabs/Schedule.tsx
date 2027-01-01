import { comingUp, courseName, day, periods, personName } from "../logic";
import type { StudentData } from "../types";
import { Card, Empty } from "../ui";

export function Schedule({ data: { state, classroom } }: { data: StudentData }) {
  const { due, posts } = comingUp(classroom, new Date());
  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
      <Card title="Class Schedule" note="Classes in period order, from the gradebook" className="lg:col-span-2">
        <ul className="space-y-2.5">
          {periods(state.courses).map(p => (
            <li key={p.course.courseId} className="subtle p-3.5 flex items-center gap-3.5">
              <span className="accent font-bold text-xs w-10 text-center py-1 rounded-lg shrink-0">P{p.period}</span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold">{courseName(p.course.name)}</p>
                <p className="text-xs muted">{personName(p.course.teacher)}</p>
              </div>
              {p.days && <span className="text-xs secondary shrink-0">{p.days}</span>}
            </li>
          ))}
        </ul>
        <p className="text-xs muted mt-4">Bell times and room numbers aren’t collected yet.</p>
      </Card>
      <div className="space-y-6">
        <Card title="Due Dates">
          {due.length ? (
            <ul className="space-y-2.5">
              {due.map(i => (
                <li key={i.course + i.title} className="subtle p-3">
                  <p className="text-xs font-bold">{day(i.due!, "long")}</p>
                  <p className="text-sm font-semibold mt-0.5">{i.title}</p>
                  <p className="text-xs muted">{i.course}</p>
                </li>
              ))}
            </ul>
          ) : (
            <Empty>No upcoming due dates have been collected.</Empty>
          )}
        </Card>
        {posts.length > 0 && (
          <Card title="Class Posts" note="From Google Classroom, last 7 days">
            <ul className="space-y-2.5">
              {posts.map((p, i) => (
                <li key={i} className="subtle p-3">
                  <p className="text-xs muted">
                    {p.course}
                    {p.posted && ` • ${day(p.posted)}`}
                  </p>
                  <p className="text-sm whitespace-pre-line mt-1 break-words">{p.text}</p>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </div>
    </div>
  );
}
