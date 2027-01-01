import { useEffect, useState, type ReactNode } from "react";
import { AlertSwitches } from "./Alerts";
import { CalendarForm } from "./CalendarForm";
import { Colors } from "./Colors";
import { finish, remove, saveChecklist, savePin, type Checklist, type SetupState } from "./data";
import { useFamily } from "./family";
import { Field, plain, primary, Problem } from "./forms";
import { GmailStep } from "./GmailStep";
import { KidsFields } from "./KidsFields";
import { ALERTS_ON, fromTimes, missing, timesOf, timesProblem, type Updates } from "./logic";
import { Sites } from "./Sites";
import { Summaries } from "./Summaries";
import { UpdateTimes } from "./UpdateTimes";

const Section = ({ title, id, children }: { title: string; id?: string; children: ReactNode }) => (
  <section aria-label={title} id={id} className="card p-6 sm:p-8 space-y-5">
    <h2 className="display text-xl font-bold">{title}</h2>
    {children}
  </section>
);

function PinSection({ pin }: { pin: boolean }) {
  const [newPin, setNewPin] = useState(""),
    [error, setError] = useState(""),
    [hasPin, setHasPin] = useState(pin);
  const save = async () => {
    setError("");
    try {
      await savePin(newPin || null);
      setNewPin("");
      setHasPin(!!newPin);
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const remove = async () => {
    setError("");
    try {
      await savePin(null);
      setNewPin("");
      setHasPin(false);
    } catch (e) {
      setError((e as Error).message);
    }
  };
  return (
    <Section title="Parent PIN">
      <p className="secondary text-sm">
        Asks for this PIN before the student view can be left. It keeps kids out of the parent view, but it isn’t strong
        security.
      </p>
      <Field
        label="New PIN"
        type="password"
        inputMode="numeric"
        value={newPin}
        onChange={e => setNewPin(e.target.value)}
      />
      {error && (
        <p role="alert" className="warning rounded-xl p-3 text-sm">
          {error}
        </p>
      )}
      <div className="flex gap-3">
        <button type="button" className={primary} onClick={() => void save()} disabled={!newPin}>
          Set PIN
        </button>
        {hasPin && (
          <button type="button" className={plain} onClick={() => void remove()}>
            Remove PIN
          </button>
        )}
      </div>
    </Section>
  );
}

/** Everything a family can change, on one page. Only new sign-ins and colors are kept before Save. */
export function Settings({
  state,
  checklist,
  pin,
  close,
  toTimes,
}: {
  state: SetupState;
  checklist?: Checklist;
  pin: boolean;
  close: () => void;
  toTimes?: boolean;
}) {
  const { settings, draft, change, editKid, saved, keep, guide, ready, problem } = useFamily(state);
  const [before, setBefore] = useState(() => JSON.stringify({ ...settings, updates: settings.updates ?? "twice" }));
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [leaving, setLeaving] = useState(false);
  const [removing, setRemoving] = useState<"" | "ask" | "gone">("");
  // Changing something and then changing it back leaves nothing to save. Sorted, because an older family file gets its newer settings in another order.
  const normalize = (s: typeof settings) =>
    JSON.stringify(
      Object.entries({
        ...s,
        updates: fromTimes(timesOf(s.updates ?? "twice")),
        alerts: { ...ALERTS_ON, ...s.alerts },
      }).sort(([a], [b]) => (a < b ? -1 : 1)),
    );
  const changed = normalize(settings) !== normalize(JSON.parse(before) as typeof settings);
  const updates = settings.updates ?? "twice";
  const timeProblem = timesProblem(timesOf(updates));
  const left = guide ? missing(settings, guide, saved) : [];
  const blocked = !!guide && missing(settings, { ...guide, skyward: [] }, saved).length > 0; // Skyward may wait

  // Brought here from the top bar: look at the times right away.
  useEffect(() => {
    if (toTimes) document.getElementById("times")?.scrollIntoView({ block: "start" });
  }, [toTimes]);

  const save = async () => {
    setBusy(true);
    setError("");
    try {
      await finish(settings);
      close();
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };
  // The new app password already replaced the old one, so its address can't wait for Save.
  const newGmail = async (gmail: string) => {
    change({ gmail });
    keep("gmail");
    setError("");
    const kept = { ...JSON.parse(before), gmail };
    try {
      await finish(kept);
      setBefore(JSON.stringify(kept));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  if (removing === "gone")
    return (
      <main className="min-h-screen flex items-center justify-center p-4">
        <div className="card p-8 max-w-md space-y-3">
          <h1 className="display text-2xl font-bold">Removed</h1>
          <p className="secondary text-sm">
            Your passwords, settings and school information are deleted from this computer, and the app no longer starts
            by itself. You can also delete the app password in your Google Account, and the app itself.
          </p>
        </div>
      </main>
    );

  return (
    <main className="max-w-2xl mx-auto px-4 py-8 space-y-6">
      <header className="flex items-start justify-between gap-4">
        <h1 className="display text-3xl font-bold">Settings</h1>
        <button type="button" className={plain} onClick={() => (changed ? setLeaving(true) : close())}>
          Close
        </button>
      </header>
      {leaving && changed && (
        <div role="alert" className="warning rounded-xl p-4 space-y-3 text-sm">
          <p className="font-semibold">You have changes that aren’t saved.</p>
          <div className="flex flex-wrap gap-3">
            <button type="button" className={plain} onClick={() => setLeaving(false)}>
              Keep editing
            </button>
            <button type="button" className={plain} onClick={close}>
              Close without saving
            </button>
          </div>
        </div>
      )}

      <Section title="Your family">
        <KidsFields settings={draft} change={change} editKid={editKid} schools={state.schools} />
      </Section>
      <Section title="Gmail">
        <GmailStep address={settings.gmail} saved={saved.has("gmail")} onSaved={newGmail} />
        <Field
          label="Other addresses that forward school email to you (optional)"
          defaultValue={(settings.forwarders ?? []).join(", ")}
          onChange={e =>
            change({
              forwarders: e.target.value
                .split(",")
                .map(f => f.trim())
                .filter(Boolean),
            })
          }
          hint="For example, another parent’s Gmail. Separate two with a comma. Works for Google Classroom summaries and teacher emails."
        />
      </Section>
      {guide && (guide.skyward.length > 0 || guide.canvas.length > 0) && (
        <Section title="School sites">
          <Sites guide={guide} settings={settings} editKid={editKid} saved={saved} keep={keep} />
        </Section>
      )}
      {checklist?.hidden && (
        <Section title="School emails">
          <p className="secondary text-sm">The list of school emails to turn on is put away.</p>
          <button
            type="button"
            className={plain}
            disabled={changed}
            onClick={() => saveChecklist(checklist.done, false).then(close, e => setError(e.message))}
          >
            Show the checklist
          </button>
          {changed && <p className="text-xs muted">Save your changes first.</p>}
        </Section>
      )}
      <Section title="Google Calendar">
        <label className="flex gap-3 items-center font-semibold text-sm">
          <input
            type="checkbox"
            className="w-4 h-4"
            checked={settings.familyCalendar}
            onChange={e => change({ familyCalendar: e.target.checked })}
          />
          Show my Google Calendar
        </label>
        {settings.familyCalendar && <CalendarForm saved={saved.has("calendar")} onSaved={() => keep("calendar")} />}
      </Section>
      <Section title="Teacher email summaries">
        <Summaries settings={settings} change={change} saved={saved} keep={keep} builtin={state.builtin} />
      </Section>
      <Section title="When to update" id="times">
        <UpdateTimes value={updates} onChange={(u: Updates) => change({ updates: u })} />
      </Section>

      <Section title="Alerts">
        <AlertSwitches value={settings.alerts} summaries={settings.summaries} onChange={alerts => change({ alerts })} />
      </Section>

      <Section title="Colors">
        <Colors />
      </Section>

      <PinSection pin={pin} />

      <div className="card p-4 sticky bottom-4 space-y-3" style={{ background: "var(--surface)" }}>
        <Problem>{error || problem}</Problem>
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            className={primary}
            disabled={busy || !changed || !ready || !guide || blocked || timeProblem !== ""}
            onClick={save}
          >
            {busy ? "Saving…" : "Save"}
          </button>
          <p role="status" className="text-sm secondary">
            {!ready
              ? "Fill in every kid’s name, grade and school."
              : left.length
                ? `Still to connect: ${left.join(", ")}.${blocked || !changed ? "" : " You can save now and do it later."}`
                : changed
                  ? "The dashboard updates after you save."
                  : "Nothing to save."}
          </p>
        </div>
      </div>

      <Section title="Remove this app">
        {removing === "ask" ? (
          <>
            <p className="text-sm">
              This deletes your saved passwords, settings and school information from this computer. It can’t be undone.
            </p>
            <div className="flex flex-wrap gap-3">
              <button type="button" className={plain} onClick={() => setRemoving("")}>
                Keep it
              </button>
              <button
                type="button"
                className="min-h-11 px-5 rounded-xl font-semibold text-sm text-white bg-red-700"
                onClick={() =>
                  remove().then(
                    () => setRemoving("gone"),
                    e => setError(e.message),
                  )
                }
              >
                Delete everything
              </button>
            </div>
          </>
        ) : (
          <button type="button" className="underline muted text-sm" onClick={() => setRemoving("ask")}>
            Remove this app and its data
          </button>
        )}
      </Section>
    </main>
  );
}
