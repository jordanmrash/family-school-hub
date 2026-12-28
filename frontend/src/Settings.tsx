import { useState, type ReactNode } from "react";
import { CalendarForm } from "./CalendarForm";
import { finish, remove, saveChecklist, type Checklist, type SetupState } from "./data";
import { useFamily } from "./family";
import { box, Field, plain, primary, Problem } from "./forms";
import { GmailStep } from "./GmailStep";
import { KidsFields } from "./KidsFields";
import { missing, UPDATE_CHOICES, updatesText, type Updates } from "./logic";
import { Sites } from "./Sites";
import { Summaries } from "./Summaries";

const Section = ({ title, children }: { title: string; children: ReactNode }) => <section aria-label={title} className="card p-6 sm:p-8 space-y-5"><h2 className="display text-xl font-bold">{title}</h2>{children}</section>;

/** Everything a family can change, on one page. Nothing but new sign-ins is kept until Save. */
export function Settings({ state, checklist, close }: { state: SetupState; checklist?: Checklist; close: () => void }) {
  const { settings, draft, change, editKid, saved, keep, guide, ready, problem } = useFamily(state);
  const [before, setBefore] = useState(() => JSON.stringify(settings));
  const [error, setError] = useState(""), [busy, setBusy] = useState(false), [leaving, setLeaving] = useState(false);
  const [removing, setRemoving] = useState<"" | "ask" | "gone">("");
  const changed = JSON.stringify(settings) !== before;
  const left = guide ? missing(settings, guide, saved) : [];
  const blocked = !!guide && missing(settings, { ...guide, skyward: [] }, saved).length > 0; // Skyward may wait
  const updates = settings.updates ?? "twice";

  const save = async () => {
    setBusy(true); setError("");
    try { await finish(settings); close(); } catch (e) { setError((e as Error).message); setBusy(false); }
  };
  // The new app password already replaced the old one, so its address can't wait for Save.
  const newGmail = async (gmail: string) => {
    change({ gmail }); keep("gmail"); setError("");
    const kept = { ...JSON.parse(before), gmail };
    try { await finish(kept); setBefore(JSON.stringify(kept)); } catch (e) { setError((e as Error).message); }
  };

  if (removing === "gone") return <main className="min-h-screen flex items-center justify-center p-4"><div className="card p-8 max-w-md space-y-3"><h1 className="display text-2xl font-bold">Removed</h1>
    <p className="secondary text-sm">Your passwords, settings and school information are deleted from this computer, and the app no longer starts by itself. You can also delete the app password in your Google Account, and the app itself.</p></div></main>;

  return (
    <main className="max-w-2xl mx-auto px-4 py-8 space-y-6">
      <header className="flex items-start justify-between gap-4"><h1 className="display text-3xl font-bold">Settings</h1>
        <button type="button" className={plain} onClick={() => changed ? setLeaving(true) : close()}>Close</button></header>
      {leaving && changed && <div role="alert" className="warning rounded-xl p-4 space-y-3 text-sm"><p className="font-semibold">You have changes that aren’t saved.</p>
        <div className="flex flex-wrap gap-3"><button type="button" className={plain} onClick={() => setLeaving(false)}>Keep editing</button><button type="button" className={plain} onClick={close}>Close without saving</button></div></div>}

      <Section title="Your family"><KidsFields settings={draft} change={change} editKid={editKid} schools={state.schools} /></Section>
      <Section title="Gmail">
        <GmailStep address={settings.gmail} saved={saved.has("gmail")} onSaved={newGmail} />
        <Field label="Other addresses that forward school email to you (optional)" defaultValue={(settings.forwarders ?? []).join(", ")} onChange={e => change({ forwarders: e.target.value.split(",").map(f => f.trim()).filter(Boolean) })}
          hint="For example, another parent’s Gmail. Separate two with a comma. Works for Google Classroom summaries and teacher emails." />
      </Section>
      {guide && (guide.skyward.length > 0 || guide.canvas.length > 0) && <Section title="School sites"><Sites guide={guide} settings={settings} editKid={editKid} saved={saved} keep={keep} /></Section>}
      {checklist?.hidden && <Section title="School emails"><p className="secondary text-sm">The list of school emails to turn on is put away.</p>
        <button type="button" className={plain} disabled={changed} onClick={() => saveChecklist(checklist.done, false).then(close, e => setError(e.message))}>Show the checklist</button>
        {changed && <p className="text-xs muted">Save your changes first.</p>}</Section>}
      <Section title="Google Calendar">
        <label className="flex gap-3 items-center font-semibold text-sm"><input type="checkbox" className="w-4 h-4" checked={settings.familyCalendar} onChange={e => change({ familyCalendar: e.target.checked })} />Show my Google Calendar</label>
        {settings.familyCalendar && <CalendarForm saved={saved.has("calendar")} onSaved={() => keep("calendar")} />}</Section>
      <Section title="Teacher email summaries"><Summaries settings={settings} change={change} saved={saved} keep={keep} builtin={state.builtin} /></Section>
      <Section title="How often to update">
        <label className="block space-y-1"><span className="sr-only">How often to update</span><select className={box} value={updates} onChange={e => change({ updates: e.target.value as Updates })}>
          {(Object.keys(UPDATE_CHOICES) as Updates[]).map(u => <option key={u} value={u}>{UPDATE_CHOICES[u]}</option>)}</select></label>
        <p className="secondary text-sm">{updatesText(updates)}{updates !== "manual" && " whenever this computer is on and online. It catches up if the computer was asleep"}.</p></Section>

      <div className="card p-4 sticky bottom-4 space-y-3" style={{ background: "var(--surface)" }}>
        <Problem>{error || problem}</Problem>
        <div className="flex flex-wrap items-center gap-3">
          <button type="button" className={primary} disabled={busy || !changed || !ready || !guide || blocked} onClick={save}>{busy ? "Saving…" : "Save"}</button>
          <p role="status" className="text-sm secondary">{!ready ? "Fill in every kid’s name, grade and school." : left.length ? `Still to connect: ${left.join(", ")}.${blocked || !changed ? "" : " You can save now and do it later."}` : changed ? "The dashboard updates after you save." : "Nothing to save."}</p></div>
      </div>

      <Section title="Remove this app">{removing === "ask"
        ? <><p className="text-sm">This deletes your saved passwords, settings and school information from this computer. It can’t be undone.</p><div className="flex flex-wrap gap-3"><button type="button" className={plain} onClick={() => setRemoving("")}>Keep it</button>
          <button type="button" className="min-h-11 px-5 rounded-xl font-semibold text-sm text-white bg-red-700" onClick={() => remove().then(() => setRemoving("gone"), e => setError(e.message))}>Delete everything</button></div></>
        : <button type="button" className="underline muted text-sm" onClick={() => setRemoving("ask")}>Remove this app and its data</button>}</Section>
    </main>
  );
}
