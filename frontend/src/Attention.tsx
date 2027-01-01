import { plain } from "./forms";
import type { Hub } from "./data";

/** What went wrong and where to fix it. Nothing at all when all is well. */
export function Attention({
  hub,
  openSettings,
  className = "",
}: {
  hub: Hub;
  openSettings: () => void;
  className?: string;
}) {
  if (hub.updating || !hub.problems.length) return null;
  return (
    <div className={className}>
      <section aria-label="Needs attention" className="card p-5 sm:p-6 space-y-3">
        <h2 className="display text-lg font-bold">Needs attention</h2>
        <ul className="space-y-2">
          {hub.problems.map(p => (
            <li key={p.text} className="warning rounded-xl p-3 text-sm">
              {p.text}
            </li>
          ))}
        </ul>
        <button type="button" className={plain} onClick={openSettings}>
          Open Settings
        </button>
      </section>
    </div>
  );
}
