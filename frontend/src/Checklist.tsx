import { useState } from "react";
import { saveChecklist, type Checklist as List } from "./data";
import { plain, Problem, Steps } from "./forms";
import { saver } from "./logic";

/** The school emails to turn on, once the dashboard is up. */
export function Checklist({ list, changed }: { list: List; changed: () => void }) {
  const [done, setDone] = useState(new Set(list.done.filter(id => list.guides.some(g => g.id === id)))),
    [open, setOpen] = useState(false),
    [error, setError] = useState("");
  const all = list.guides.every(g => !g.needed || done.has(g.id));
  const [send] = useState(() =>
    saver(
      { done, hidden: false },
      now => saveChecklist([...now.done], now.hidden),
      back => setDone(back.done),
    ),
  );
  const save = (now: Set<string>, hidden = false) =>
    send({ done: now, hidden }).then(
      () => {
        setError("");
        if (hidden) changed();
      },
      e => setError((e as Error).message),
    );
  const tick = (id: string) => {
    const now = new Set(done);
    if (!now.delete(id)) now.add(id);
    setDone(now);
    void save(now);
  };
  if (list.hidden || !list.guides.length) return null;
  const away = (
    <button type="button" className={plain} onClick={() => save(done, true)}>
      Hide this
    </button>
  );
  if (all && !open)
    return (
      <section
        aria-label="School emails"
        className="card px-5 py-3 flex flex-wrap items-center justify-between gap-3 text-sm"
      >
        <p className="font-semibold">School emails are on</p>
        <div className="flex gap-3">
          <button type="button" className={plain} onClick={() => setOpen(true)}>
            Show
          </button>
          {away}
        </div>
        <Problem>{error}</Problem>
      </section>
    );
  return (
    <section aria-label="School emails" className="card p-5 sm:p-6 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="display text-lg font-bold">Turn on school emails</h2>
          <p className="secondary text-sm">
            Schools only send these if you ask. Do them when you have a few minutes; the dashboard fills in as they
            arrive.
          </p>
        </div>
        {away}
      </div>
      <Problem>{error}</Problem>
      <ul className="space-y-2">
        {list.guides.map(g => (
          <li key={g.id} className="subtle rounded-xl p-3 flex gap-3 items-start text-sm">
            <input
              type="checkbox"
              className="mt-0.5 w-4 h-4 shrink-0"
              aria-label={`${g.title} is on`}
              checked={done.has(g.id)}
              onChange={() => tick(g.id)}
            />
            <details className="min-w-0 flex-1">
              <summary className="font-semibold cursor-pointer">
                {g.title}
                {!g.needed && " (optional)"}
              </summary>
              <div className="space-y-2 pt-3">
                <a href={g.link} target="_blank" rel="noreferrer" className={`${plain} inline-flex items-center`}>
                  Open {g.site}
                </a>
                <Steps items={g.steps} />
                <p className="text-xs muted">{g.why}</p>
              </div>
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}
