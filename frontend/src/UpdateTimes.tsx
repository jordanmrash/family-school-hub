import { useState } from "react";
import { box, Problem } from "./forms";
import { clockText, fromTimes, SUGGESTED, timesOf, timesProblem, updatesText, type Updates } from "./logic";

const HALF_HOURS: string[] = [];
for (let m = 0; m < 24 * 60; m += 30)
  HALF_HOURS.push(`${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`);

export function UpdateTimes({ value, onChange }: { value: Updates; onChange: (u: Updates) => void }) {
  // While someone is choosing, the order must not jump: keep the times here and tell the page after each change.
  const [times, setTimes] = useState(() => timesOf(value));
  const change = (next: string[]) => {
    setTimes(next);
    onChange(fromTimes(next));
  };
  const chosen = (n: string) => change(n === "0" ? [] : (SUGGESTED[Number(n)] ?? []));
  const set = (i: number, t: string) => change(times.map((old, n) => (n === i ? t : old)));

  return (
    <div className="space-y-4">
      <label className="block space-y-1">
        <span className="text-sm font-semibold">How often to update</span>
        <select className={box} value={String(times.length)} onChange={e => chosen(e.target.value)}>
          <option value="0">Only when I press Refresh</option>
          <option value="1">Once a day</option>
          <option value="2">Twice a day</option>
          <option value="3">3 times a day</option>
          <option value="4">4 times a day</option>
          <option value="5">5 times a day</option>
        </select>
      </label>
      {times.length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
          {times.map((t, i) => (
            <label key={i} className="block space-y-1">
              <span className="text-sm font-semibold">Update {i + 1}</span>
              <select className={box} value={t} onChange={e => set(i, e.target.value)}>
                {(HALF_HOURS.includes(t) ? HALF_HOURS : [...HALF_HOURS, t]).map(o => (
                  <option key={o} value={o}>
                    {clockText(o)}
                  </option>
                ))}
              </select>
            </label>
          ))}
        </div>
      )}
      <Problem>{timesProblem(times)}</Problem>
      {!timesProblem(times) && (
        <p className="secondary text-sm">
          {updatesText(value)}
          {value === "manual"
            ? "."
            : " whenever this computer is on and online. It catches up if the computer was asleep. Times are Chicago time."}
        </p>
      )}
    </div>
  );
}
