import { BellRing } from "lucide-react";
import { useState } from "react";
import { answerAlert } from "./data";
import { ALERT_NAMES, ALERTS_ON, alertBack, alertDue, type AlertChoices } from "./logic";
import type { Alert } from "./types";
import { Pill } from "./ui";

const FIRST = 4; // the rest are behind a button, so a busy week doesn't push the page away
const button = "min-h-8 px-2.5 rounded-lg text-xs font-semibold border whitespace-nowrap";

/** What's due, above every tab: one line each on a wide screen, so the tab itself stays in view. own: the page belongs to one student, so their name isn't repeated. */
export function Alerts({
  alerts,
  own,
  changed,
}: {
  alerts: Alert[];
  own: boolean;
  changed: (alerts: Alert[]) => void;
}) {
  const [all, setAll] = useState(false),
    [note, setNote] = useState(""),
    [error, setError] = useState("");
  const answer = async (a: Alert, action: "dismiss" | "later") => {
    setError("");
    setNote("");
    try {
      const reply = await answerAlert(a.id, action);
      changed(reply.alerts);
      setNote(
        reply.back
          ? alertBack(reply.back, new Date())
          : `Dismissed. It’s still ${a.kinds[0] === "homework" ? "on the Homework tab" : "under Communications"}.`,
      );
    } catch (e) {
      setError((e as Error).message);
    }
  };
  if (!alerts.length && !note) return null;
  const now = new Date(),
    urgent = alerts.some(a => alertDue(a.due, now).tone === "danger");
  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3">
      <section
        aria-label="Alerts"
        className="card px-4 py-2.5 flex flex-col gap-1.5 relative"
        style={alerts.length ? { borderColor: urgent ? "var(--danger)" : "var(--warning)", borderWidth: 2 } : undefined}
      >
        {alerts.length > 0 && (
          <h2 className="display text-sm font-bold flex items-center gap-2">
            <BellRing
              className="w-4 h-4 shrink-0"
              style={{ color: urgent ? "var(--danger)" : "var(--warning)" }}
              aria-hidden
            />
            Don’t miss
          </h2>
        )}
        {error && (
          <p role="alert" className="danger rounded-xl p-3 text-sm">
            {error}
          </p>
        )}
        {alerts.length > 0 && (
          <ul>
            {(all ? alerts : alerts.slice(0, FIRST)).map(a => {
              const due = alertDue(a.due, now);
              return (
                <li key={a.id} className="row-line border-t py-1.5 flex flex-wrap items-center gap-x-4 gap-y-1.5">
                  <div className="min-w-0 flex-1 basis-full md:basis-0 flex flex-wrap items-baseline gap-x-2.5 gap-y-0.5">
                    <Pill tone={due.tone}>{due.text}</Pill>
                    <p className="text-sm font-semibold min-w-0 break-words">{a.title}</p>
                    <p className="text-xs secondary min-w-0 break-words">
                      {[own ? "" : (a.name ?? "All kids"), a.kinds.map(k => ALERT_NAMES[k]).join(" and "), a.note]
                        .filter(Boolean)
                        .join(" • ")}
                    </p>
                  </div>
                  <div className="flex gap-2 shrink-0">
                    <button
                      type="button"
                      className={button}
                      style={{ borderColor: "var(--text-muted)" }}
                      aria-label={`Remind me later: ${a.title}`}
                      onClick={() => void answer(a, "later")}
                    >
                      Remind me later
                    </button>
                    <button
                      type="button"
                      className={button}
                      style={{ borderColor: "var(--text-muted)" }}
                      aria-label={`Dismiss: ${a.title}`}
                      onClick={() => void answer(a, "dismiss")}
                    >
                      Dismiss
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
        {alerts.length > FIRST && !all && (
          <button
            type="button"
            className="text-sm font-semibold underline min-h-9 self-start"
            onClick={() => setAll(true)}
          >
            Show {alerts.length - FIRST} more
          </button>
        )}
        <p role="status" className={note ? "text-sm secondary" : "sr-only"}>
          {note}
        </p>
      </section>
    </div>
  );
}

const Choice = ({
  label,
  hint,
  ...input
}: {
  label: string;
  hint?: string;
  checked: boolean;
  disabled?: boolean;
  onChange: (on: boolean) => void;
}) => (
  <div className={input.disabled ? "opacity-60" : ""}>
    <label className="inline-flex gap-3 items-center font-semibold text-sm min-h-9">
      <input
        type="checkbox"
        className="w-4 h-4 shrink-0"
        checked={input.checked}
        disabled={input.disabled}
        onChange={e => input.onChange(e.target.checked)}
      />
      {label}
    </label>
    {hint && <p className="text-xs muted pl-7">{hint}</p>}
  </div>
);

/** Which alerts to show. Setup and Settings both ask. */
export function AlertSwitches({
  value,
  summaries,
  onChange,
}: {
  value: Partial<AlertChoices> | undefined;
  summaries: boolean;
  onChange: (choices: AlertChoices) => void;
}) {
  const now = { ...ALERTS_ON, ...value },
    set = (part: Partial<AlertChoices>) => onChange({ ...now, ...part });
  return (
    <div className="space-y-3">
      <p className="secondary text-sm">
        Alerts sit at the top of the page until they’re done, dismissed or past. The student view shows that student’s
        homework alerts only.
      </p>
      <Choice label="Show alerts" checked={now.on} onChange={on => set({ on })} />
      <div className="pl-7 space-y-2">
        <Choice
          label="Homework"
          hint="Due today or tomorrow, until it’s marked done or turned in."
          checked={now.homework}
          disabled={!now.on}
          onChange={homework => set({ homework })}
        />
        <Choice
          label="Payments"
          hint="Found in teacher emails, from a week before they’re due."
          checked={now.payments}
          disabled={!now.on}
          onChange={payments => set({ payments })}
        />
        <Choice
          label="Forms and permission slips"
          hint="Found in teacher emails, from a week before they’re due."
          checked={now.forms}
          disabled={!now.on}
          onChange={forms => set({ forms })}
        />
        <Choice
          label="Private emails"
          hint="A hidden email that asks you to do something. The alert doesn’t say what it’s about."
          checked={now.private}
          disabled={!now.on}
          onChange={hidden => set({ private: hidden })}
        />
        <Choice
          label="Pop-ups"
          hint="A notice on this computer around 4 PM the day before and 7 AM on the day, even when this page is closed."
          checked={now.popups}
          disabled={!now.on}
          onChange={popups => set({ popups })}
        />
      </div>
      {now.on && (
        <p className="text-xs secondary pt-1">
          {summaries
            ? "The AI that reads teacher emails can miss a payment or form, so still look through your email."
            : "Teacher email summaries are off, so there are no alerts for payments, forms or permission slips."}
        </p>
      )}
    </div>
  );
}
