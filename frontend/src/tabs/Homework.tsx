import { useRef, useState } from "react";
import { addHomework, markHomework, removeHomework, type HomeworkReply } from "../data";
import { courseName, day, todayIso } from "../logic";
import { STATUS_NAMES, groups, homework, summary } from "../homework";
import type { Alert, Homework as HomeworkData, HomeworkStatus, StudentData, StudentId } from "../types";
import { Card, Empty, Pill } from "../ui";

const NONE: HomeworkData = { marks: {}, added: {} };

export function Homework({
  id,
  data,
  setHomework,
  who,
}: {
  id: StudentId;
  data: StudentData;
  setHomework: (hw: HomeworkData, alerts?: Alert[]) => void;
  who: string;
}) {
  const now = new Date();
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({ title: "", course: "", due: "" });
  const hw = data.homework ?? NONE,
    items = homework(data, now);
  const line = useRef<Promise<unknown>>(Promise.resolve()),
    waiting = useRef(0),
    saved = useRef(hw),
    alerts = useRef<Alert[]>(undefined);
  /** Shows a change at once and sends changes in order. After the last one, shows what was really saved. */
  const change = (next: HomeworkData, send: () => Promise<HomeworkReply>) => {
    if (!waiting.current++) saved.current = hw;
    setError("");
    setHomework(next);
    line.current = line.current
      .then(send)
      .then(
        r => {
          saved.current = r.homework;
          alerts.current = r.alerts;
        },
        e => setError((e as Error).message),
      )
      .then(() => {
        if (!--waiting.current) setHomework(saved.current, alerts.current);
      });
  };
  const setStatus = (key: string, status: HomeworkStatus) => {
    const { [key]: _, ...others } = hw.marks;
    change(
      { ...hw, marks: status === "todo" ? others : { ...others, [key]: { status, by: who, at: todayIso(now) } } },
      () => markHomework(id, key, status),
    );
  };
  const remove = (added: string) => {
    const { [added]: _, ...others } = hw.added;
    change({ ...hw, added: others }, () => removeHomework(id, added));
  };

  const grouped = groups(items, now);
  const classes = [...new Set(data.state.courses.map(c => courseName(c.name)))].filter(n => n !== "Other");
  const submit = () => {
    setError("");
    if (!form.title.trim()) {
      setError("Write what the homework is first");
      return;
    }
    const body = { title: form.title.trim(), course: form.course, due: form.due || null };
    change(hw, () =>
      addHomework(id, body).then(r => {
        setShowForm(false);
        setForm({ title: "", course: "", due: "" });
        return r;
      }),
    );
  };

  return (
    <Card
      title="Homework"
      note={summary(items, now)}
      aside={
        <button
          aria-expanded={showForm}
          onClick={() => setShowForm(!showForm)}
          className="accent text-xs font-semibold px-3 min-h-9 rounded-lg shrink-0"
        >
          Add homework
        </button>
      }
    >
      {error && (
        <p role="alert" className="warning rounded-xl p-3 mb-4 text-sm">
          {error}
        </p>
      )}
      {showForm && (
        <form
          onSubmit={e => {
            e.preventDefault();
            submit();
          }}
          className="space-y-3 mb-5 p-4 rounded-xl subtle"
        >
          <label className="block">
            <span className="block text-xs font-semibold mb-1">What is it?</span>
            <input
              type="text"
              value={form.title}
              onChange={e => setForm({ ...form, title: e.target.value })}
              maxLength={200}
              aria-label="What is it?"
              className="subtle w-full px-3 min-h-11 text-sm"
            />
          </label>
          <label className="block">
            <span className="block text-xs font-semibold mb-1">Class</span>
            <select
              value={form.course}
              onChange={e => setForm({ ...form, course: e.target.value })}
              aria-label="Class"
              className="subtle w-full px-3 min-h-11 text-sm"
            >
              <option value="">Other</option>
              {classes.map(n => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="block text-xs font-semibold mb-1">Due (optional)</span>
            <input
              type="date"
              value={form.due}
              onChange={e => setForm({ ...form, due: e.target.value })}
              aria-label="Due (optional)"
              className="subtle w-full px-3 min-h-11 text-sm"
            />
          </label>
          <div className="flex gap-2">
            <button
              type="submit"
              className="min-h-11 px-4 rounded-xl font-semibold text-sm text-white bg-indigo-600 hover:bg-indigo-700"
            >
              Add
            </button>
            <button
              type="button"
              onClick={() => {
                setShowForm(false);
                setForm({ title: "", course: "", due: "" });
                setError("");
              }}
              className="min-h-11 px-4 rounded-xl font-semibold text-sm subtle"
            >
              Cancel
            </button>
          </div>
        </form>
      )}
      {grouped.length === 0 ? (
        <Empty>No homework is listed right now.</Empty>
      ) : (
        <div className="space-y-6">
          {grouped.map(g => (
            <section key={g.name} aria-label={g.name} className="space-y-3">
              <div className="flex items-center gap-2">
                <h3
                  className="label"
                  style={g.tone ? { color: g.tone === "danger" ? "var(--danger)" : "var(--warning)" } : undefined}
                >
                  {g.name}
                </h3>
                <Pill tone={g.tone ?? "accent"}>{g.items.length}</Pill>
              </div>
              <ul className="space-y-2.5">
                {g.items.map(item => {
                  const struck = item.status === "done" || item.status === "closed";
                  return (
                    <li key={item.key} className="subtle p-3 sm:p-4">
                      <div className="flex flex-wrap items-start gap-x-3 gap-y-2">
                        <label className="flex items-start gap-3 min-w-0 flex-1 basis-full sm:basis-auto">
                          <input
                            type="checkbox"
                            checked={item.status === "done" || item.status === "turned_in"}
                            onChange={() =>
                              setStatus(
                                item.key,
                                item.status === "done" || item.status === "turned_in" ? "todo" : "done",
                              )
                            }
                            aria-label={`Done: ${item.title}`}
                            className="w-4 h-4 mt-0.5 shrink-0"
                          />
                          <span className="min-w-0">
                            <span
                              className={`block text-sm font-semibold break-words ${struck ? "line-through muted" : ""}`}
                            >
                              {item.title}
                            </span>
                            <span className="block text-xs secondary mt-1">
                              {[item.course, item.due ? `Due ${day(item.due, "long")}` : "No due date", item.source]
                                .filter(Boolean)
                                .join(" • ")}
                            </span>
                            {(item.missing || item.by) && (
                              <span className="flex flex-wrap gap-x-3 text-xs secondary mt-0.5">
                                {item.missing && <span>School says missing</span>}
                                {item.missing && item.status === "done" && (
                                  <span className="font-semibold" style={{ color: "var(--danger)" }}>
                                    Still needs to be turned in
                                  </span>
                                )}
                                {item.by && <span>Changed by {item.by}</span>}
                              </span>
                            )}
                          </span>
                        </label>
                        <div className="flex flex-col items-end gap-2 shrink-0 basis-full sm:basis-auto w-full sm:w-auto">
                          <select
                            value={item.status}
                            onChange={e => setStatus(item.key, e.target.value as HomeworkStatus)}
                            aria-label={`Status of ${item.title}`}
                            className="subtle text-xs px-2 min-h-9 w-full sm:w-56"
                          >
                            {Object.entries(STATUS_NAMES).map(([val, label]) => (
                              <option key={val} value={val}>
                                {label}
                              </option>
                            ))}
                          </select>
                          {item.added && (
                            <button
                              onClick={() => remove(item.added!)}
                              aria-label={`Remove ${item.title}`}
                              className="text-xs underline muted"
                            >
                              Remove
                            </button>
                          )}
                        </div>
                      </div>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))}
        </div>
      )}
    </Card>
  );
}
