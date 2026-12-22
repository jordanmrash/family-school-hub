import { Check, TriangleAlert } from "lucide-react";
import { useEffect, useState, type FormEvent, type InputHTMLAttributes, type ReactNode } from "react";
import { checkHardware, connect, finish, getGuide, remove, type AiProgram, type Hardware, type Kid, type Settings, type SetupGuide, type SetupState } from "./data";

const NEW_KID: Kid = { firstName: "", lastName: "", nickname: "", school: "", grade: "" };
const MAX_KIDS = 8;
const primary = "min-h-11 px-5 rounded-xl font-semibold text-sm text-white bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60";
const plain = "min-h-11 px-4 rounded-xl font-semibold text-sm subtle";
const box = "w-full min-h-11 px-3 rounded-lg border border-slate-300 bg-white text-slate-900 text-sm";

const Out = ({ to, children }: { to: string; children: ReactNode }) => <a href={to} target="_blank" rel="noreferrer" className="underline font-semibold">{children}</a>;
function Field({ label, hint, ...input }: { label: string; hint?: string } & InputHTMLAttributes<HTMLInputElement>) {
  return <label className="block space-y-1"><span className="text-sm font-semibold">{label}</span><input className={box} autoComplete="off" spellCheck={false} {...input} />{hint && <span className="block text-xs muted">{hint}</span>}</label>;
}
const Steps = ({ items }: { items: ReactNode[] }) => <ol className="list-decimal pl-5 space-y-1.5 text-sm">{items.map((s, i) => <li key={i}>{s}</li>)}</ol>;
const Done = ({ children }: { children: ReactNode }) => <p role="status" className="positive rounded-xl p-3 text-sm font-semibold flex gap-2 items-center"><Check className="w-4 h-4 shrink-0" aria-hidden />{children}</p>;

/** A form that tries one connection and shows what happened. Passwords leave the page only for this computer's own app. */
function Connect({ body, button, busy: busyText, saved, savedText, onSaved, children, disabled }: { body: () => object; button: string; busy: string; saved: boolean; savedText: string; onSaved: () => void; children: ReactNode; disabled?: boolean }) {
  const [busy, setBusy] = useState(false), [error, setError] = useState(""), [again, setAgain] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setError("");
    try { await connect(body()); setAgain(false); onSaved(); } catch (x) { setError((x as Error).message); } finally { setBusy(false); }
  };
  if (saved && !again) return <div className="space-y-3"><Done>{savedText}</Done><button type="button" className={plain} onClick={() => setAgain(true)}>Change it</button></div>;
  return <form onSubmit={submit} className="space-y-4">{children}{error && <p role="alert" className="danger rounded-xl p-3 text-sm">{error}</p>}<button className={primary} disabled={busy || disabled}>{busy ? busyText : button}</button></form>;
}

type Step = "kids" | "gmail" | "emails" | "skyward" | "canvas" | "calendar" | "summaries" | "finish";
const TITLES: Record<Step, string> = { kids: "Your family", gmail: "Connect Gmail", emails: "Turn on school emails", skyward: "Connect Skyward", canvas: "Connect Canvas", calendar: "Connect Google Calendar", summaries: "Teacher email summaries", finish: "Ready" };

export function Setup({ state, done, close }: { state: SetupState; done: () => void; close?: () => void }) {
  const [step, setStep] = useState<Step>("kids");
  const [kids, setKids] = useState<Kid[]>(state.settings?.students.map(k => ({ ...NEW_KID, ...k })) ?? [NEW_KID]);
  const [parents, setParents] = useState(state.settings?.parents.join(", ") ?? "");
  const [gmail, setGmail] = useState(state.settings?.gmail ?? "");
  const [connected, setConnected] = useState(state.settings?.gmail ?? ""); // the address the saved app password belongs to
  const [saved, setSaved] = useState(new Set(state.saved));
  const [calendar, setCalendar] = useState(state.settings?.familyCalendar ?? false);
  const [summaries, setSummaries] = useState(state.settings?.summaries ?? false);
  const [summarizer, setSummarizer] = useState(state.settings?.summarizer ?? "gemini");
  const [guide, setGuide] = useState<SetupGuide | null>(null);
  const [ticked, setTicked] = useState(new Set<string>());
  const [secret, setSecret] = useState(""), [agreed, setAgreed] = useState(false);
  const [error, setError] = useState(""), [removing, setRemoving] = useState<"" | "ask" | "gone">("");

  const settings: Settings = { parents: parents.split(",").map(p => p.trim()).filter(Boolean), gmail: gmail.trim().toLowerCase(), summaries, summarizer, familyCalendar: calendar, forwarders: state.settings?.forwarders ?? [],
    students: kids.map(k => ({ ...k, firstName: k.firstName.trim(), lastName: k.lastName.trim(), nickname: k.nickname.trim() })) };
  const uses = (system: string) => kids.some(k => state.schools.find(s => s.id === k.school)?.system === system);
  const steps: Step[] = ["kids", "gmail", "emails", ...(uses("oprfhs") ? ["skyward" as const] : []), ...(uses("d97") ? ["canvas" as const] : []), "calendar", "summaries", "finish"];
  const at = steps.indexOf(step), gmailReady = saved.has("gmail") && !!gmail && gmail === connected;
  const go = (to: Step) => { setSecret(""); setError(""); setStep(to); scrollTo(0, 0); };
  const keep = (name: string) => { setSaved(new Set(saved).add(name)); setSecret(""); };
  const edit = (i: number, change: Partial<Kid>) => setKids(kids.map((k, n) => n === i ? { ...k, ...change } : k));
  const count = (n: number) => setKids(Array.from({ length: n }, (_, i) => kids[i] ?? { ...NEW_KID, lastName: kids[0]?.lastName ?? "" }));

  useEffect(() => { if (step === "emails" || step === "skyward" || step === "canvas") getGuide(settings).then(setGuide, e => setError(e.message)); }, [step]); // eslint-disable-line react-hooks/exhaustive-deps

  const next = <div className="flex gap-3 pt-2">
    {at > 0 && <button type="button" className={plain} onClick={() => go(steps[at - 1])}>Back</button>}
    <button type="button" className={primary} disabled={(step === "gmail" && !gmailReady) || (step === "skyward" && !(guide?.skyward.length && guide.skyward.every(k => saved.has(`skyward-${k.id}`))))
      || (step === "canvas" && !guide?.canvas.every(k => !kids[k.index].canvas || saved.has(`canvas-${k.id}`)))
      || (step === "calendar" && calendar && !saved.has("calendar")) || (step === "summaries" && summaries && !saved.has(summarizer === "own" ? "own-ai" : "gemini"))} onClick={() => go(steps[at + 1])}>Continue</button></div>;

  if (removing === "gone") return <main className="min-h-screen flex items-center justify-center p-4"><div className="card p-8 max-w-md space-y-3"><h1 className="display text-2xl font-bold">Removed</h1>
    <p className="secondary text-sm">Your passwords, settings and school information are deleted from this computer, and the app no longer starts by itself. You can also delete the app password in your Google Account, and the folder you downloaded.</p></div></main>;

  return (
    <main className="max-w-2xl mx-auto px-4 py-8 space-y-6">
      <header className="flex items-start justify-between gap-4">
        <div><p className="text-sm muted">Family School Hub setup • Step {at + 1} of {steps.length}</p><h1 className="display text-3xl font-bold">{TITLES[step]}</h1></div>
        {close && <button className={plain} onClick={close}>Close</button>}
      </header>
      <section className="card p-6 sm:p-8 space-y-5">
        {step === "kids" && <form className="space-y-6" onSubmit={e => { e.preventDefault(); go("gmail"); }}>
          <p className="secondary text-sm">What you enter here is saved only on this computer. The app works with Oak Park and River Forest High School and Oak Park District 97 schools.</p>
          <Field label="Parents’ first names" hint="Separate two names with a comma." value={parents} onChange={e => setParents(e.target.value)} required />
          <label className="block space-y-1"><span className="text-sm font-semibold">How many kids?</span>
            <select className={box} value={kids.length} onChange={e => count(Number(e.target.value))}>{Array.from({ length: MAX_KIDS }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}</select></label>
          {kids.map((k, i) => {
            const school = state.schools.find(s => s.id === k.school);
            return <fieldset key={i} className="border-t border-slate-400/30 pt-5 space-y-4"><legend className="sr-only">Kid {i + 1}</legend><p className="font-bold">Kid {i + 1}</p>
              <div className="grid sm:grid-cols-2 gap-4">
                <Field label="First name at school" hint="Exactly as on school reports." value={k.firstName} onChange={e => edit(i, { firstName: e.target.value })} required />
                <Field label="Last name" value={k.lastName} onChange={e => edit(i, { lastName: e.target.value })} required />
                <Field label="Nickname (optional)" value={k.nickname} onChange={e => edit(i, { nickname: e.target.value })} />
                <label className="block space-y-1"><span className="text-sm font-semibold">Grade</span><select className={box} required value={k.grade} onChange={e => edit(i, { grade: e.target.value === "" ? "" : Number(e.target.value) })}>
                  <option value="">Choose</option><option value={0}>Kindergarten</option>{Array.from({ length: 12 }, (_, g) => <option key={g} value={g + 1}>{g + 1}</option>)}</select></label>
              </div>
              <label className="block space-y-1"><span className="text-sm font-semibold">School</span><select className={box} required value={k.school} onChange={e => edit(i, { school: e.target.value })}>
                <option value="">Choose</option>{state.schools.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
                {school && !school.tested && <span className="block text-xs muted">This school uses the same system as others that work, but its reports haven’t been tried yet.</span>}</label>
            </fieldset>;
          })}
          <button className={primary}>Continue</button>
        </form>}

        {step === "gmail" && <>
          <p className="secondary text-sm">The app looks for school emails in one Gmail account. It opens your mailbox read-only: it never sends, deletes or changes anything.</p>
          <Connect saved={gmailReady} savedText={`Connected to ${gmail}`} button="Connect Gmail" busy="Checking…" onSaved={() => { setConnected(gmail); keep("gmail"); }} body={() => ({ kind: "gmail", address: gmail.trim(), password: secret })}>
            <Steps items={[<>Turn on 2-Step Verification for your Google Account, if it isn’t on: <Out to="https://myaccount.google.com/signinoptions/twosv">open that page</Out>.</>,
              <>Open <Out to="https://myaccount.google.com/apppasswords">Google’s app passwords page</Out>, type “School Hub” as the name, and choose Create.</>, "Copy the 16-letter password Google shows, and paste it below."]} />
            <p className="warning rounded-xl p-3 text-xs">An app password lets a program open your whole mailbox, so treat it like your real password. This app only searches for school email, and keeps the password in your computer’s protected storage. You can delete it on that same Google page at any time.</p>
            <Field label="Gmail address" type="email" value={gmail} onChange={e => setGmail(e.target.value)} required />
            <Field label="App password" type="password" value={secret} onChange={e => setSecret(e.target.value)} hint="Not your normal Google password." required />
          </Connect>{next}</>}

        {step === "emails" && <>
          <p className="secondary text-sm">Schools only send these emails if you ask for them. Turn on each one, then tick it off. Menus can look a little different from what’s described.</p>
          {guide?.guides.map(g => <div key={g.id} className="subtle rounded-xl p-4 space-y-3">
            <label className="flex gap-3 items-start font-bold"><input type="checkbox" className="mt-1 w-4 h-4" checked={ticked.has(g.id)} onChange={() => { const t = new Set(ticked); if (!t.delete(g.id)) t.add(g.id); setTicked(t); }} />{g.title}{!g.needed && " (optional)"}</label>
            <Steps items={g.steps} /><p className="text-xs muted">{g.why}</p></div>)}
          <p className="text-sm secondary">You can continue now and finish these later. The dashboard fills in as the emails start arriving, usually within a day.</p>{next}</>}

        {step === "skyward" && <>
          <p className="secondary text-sm">Skyward’s emails leave out most grades, so the app signs in twice a day and reads the gradebook for you. It never changes anything there. Your password stays in this computer’s protected storage and is only ever entered on Skyward’s own site.</p>
          {guide && guide.skyward.length > 1 && <p className="warning rounded-xl p-3 text-sm">Use each kid’s own Skyward sign-in here. A parent sign-in that shows several kids can’t be used, because their grades could be mixed up.</p>}
          {guide?.skyward.map(k => <SkywardForm key={k.id} kid={k} settings={settings} saved={saved.has(`skyward-${k.id}`)} onSaved={() => keep(`skyward-${k.id}`)} />)}{next}</>}

        {step === "canvas" && <>
          <p className="secondary text-sm">District 97 teachers post upcoming work in Canvas. Its private calendar link lets the app show what’s due, without your Canvas password. This is optional, and you can add it later in Settings.</p>
          <div className="subtle rounded-xl p-4 space-y-3"><p className="font-bold text-sm">No Canvas parent account yet?</p>
            <Steps items={["Ask your kid to sign in to Canvas, choose Account, then Settings, then Pair with Observer. If that button is missing, ask the school office for a pairing code.",
              <>Open <Out to="https://op97.instructure.com">op97.instructure.com</Out>, choose the option for parents to create an account, and enter the code.</>]} /></div>
          {guide && guide.canvas.length > 1 && <p className="warning rounded-xl p-3 text-sm">With more than one kid in District 97, copy each link while signed in to that kid’s own Canvas account. A parent’s link can include every kid’s work, so it could be mixed up.</p>}
          {guide?.canvas.map(k => <CanvasForm key={k.id} kid={k} on={!!kids[k.index].canvas} setOn={on => edit(k.index, { canvas: on })} settings={settings} saved={saved.has(`canvas-${k.id}`)} onSaved={() => keep(`canvas-${k.id}`)} />)}{next}</>}

        {step === "calendar" && <>
          <p className="secondary text-sm">School calendars are included automatically. You can also show your own Google Calendar next to them.</p>
          <label className="flex gap-3 items-center font-semibold text-sm"><input type="checkbox" className="w-4 h-4" checked={calendar} onChange={e => setCalendar(e.target.checked)} />Show my Google Calendar</label>
          {calendar && <Connect saved={saved.has("calendar")} savedText="Google Calendar is connected" button="Connect calendar" busy="Checking…" onSaved={() => keep("calendar")} body={() => ({ kind: "calendar", address: secret })}>
            <Steps items={[<>On a computer, open <Out to="https://calendar.google.com/calendar/r/settings">Google Calendar settings</Out>.</>, "On the left, under “Settings for my calendars”, choose the calendar you want.",
              "Choose “Integrate calendar”.", "Copy the “Secret address in iCal format” and paste it below."]} />
            <Field label="Secret address in iCal format" type="password" value={secret} onChange={e => setSecret(e.target.value)} hint="Read-only. Anyone with this address can see that calendar, so don’t share it. Google’s Reset button there turns it off." required />
          </Connect>}{next}</>}

        {step === "summaries" && <>
          <p className="secondary text-sm">AI can turn teacher emails into short summaries, with dates and anything you need to do. It’s optional. Everything else works without it.</p>
          <fieldset className="space-y-3"><legend className="sr-only">Who writes the summaries?</legend>
            {([["", "No summaries", "You read teacher emails in Gmail as usual."], ["gemini", "Google Gemini", "Free and quick to set up. Teacher emails are sent to Google."],
              ["own", "My own AI", "AI that runs at home, such as Ollama or LM Studio. Emails stay on your own computer or network."]] as const).map(([id, name, about]) =>
              <label key={id} className="flex gap-3 items-start text-sm"><input type="radio" name="summarizer" className="mt-0.5 w-4 h-4 shrink-0" checked={id ? summaries && summarizer === id : !summaries}
                onChange={() => { setSecret(""); setSummaries(!!id); if (id) setSummarizer(id); }} /><span><span className="font-semibold">{name}</span><span className="block muted">{about}</span></span></label>)}
          </fieldset>
          {summaries && summarizer === "own" && <OwnAiForm saved={saved.has("own-ai")} onSaved={() => keep("own-ai")} />}
          {summaries && summarizer === "gemini" && <Connect saved={saved.has("gemini")} savedText="Gemini is connected" button="Connect Gemini" busy="Checking…" disabled={!agreed} onSaved={() => keep("gemini")} body={() => ({ kind: "gemini", key: secret, agreed })}>
            <div className="warning rounded-xl p-4 text-sm space-y-2"><p className="font-bold flex gap-2 items-center"><TriangleAlert className="w-4 h-4 shrink-0" aria-hidden />Before you turn this on</p>
              <ul className="list-disc pl-5 space-y-1"><li>The text of teacher emails is sent to Google, along with parents’ first names and your kids’ names, grades and schools.</li><li>On the free tier, Google may use it to improve its products, and people at Google may read it. Google asks people not to send sensitive or personal information this way.</li>
                <li>The app holds back emails that mention topics such as health, counseling, special education or discipline. It looks for certain words, so it can miss some.</li></ul>
              <label className="flex gap-3 items-start font-semibold"><input type="checkbox" className="mt-0.5 w-4 h-4" checked={agreed} onChange={e => setAgreed(e.target.checked)} />I understand, and I want to send teacher emails to Gemini.</label></div>
            <Steps items={[<>Open <Out to="https://aistudio.google.com/apikey">Google AI Studio</Out> and sign in.</>, "Choose Create API key, then copy the key and paste it below."]} />
            <Field label="Gemini API key" type="password" value={secret} onChange={e => setSecret(e.target.value)} required />
          </Connect>}{next}</>}

        {step === "finish" && <>
          <ul className="space-y-2 text-sm">{[`${kids.map(k => k.nickname || k.firstName).join(", ")}`, `School emails from ${gmail}`, ...(kids.some(k => k.canvas) && uses("d97") ? ["Upcoming work from Canvas"] : []), calendar ? "Your Google Calendar is shown" : "School calendars only", summaries ? `Teacher emails summarized by ${summarizer === "own" ? "your own AI" : "Gemini"}` : "No email summaries"].map(t => <li key={t} className="flex gap-2 items-center"><Check className="w-4 h-4 shrink-0" aria-hidden />{t}</li>)}</ul>
          <p className="secondary text-sm">The app updates around 8 AM and 6 PM whenever this computer is on and online, and catches up if it was asleep. The first update can take several minutes.</p>
          {error && <p role="alert" className="danger rounded-xl p-3 text-sm">{error}</p>}
          <div className="flex gap-3"><button className={plain} onClick={() => go(steps[at - 1])}>Back</button><button className={primary} onClick={() => finish(settings).then(done, e => setError(e.message))}>Save and update</button></div></>}
        {step !== "finish" && error && <p role="alert" className="danger rounded-xl p-3 text-sm">{error}</p>}
      </section>
      {close && <section className="text-sm">{removing === "ask"
        ? <div className="card p-5 space-y-3"><p>This deletes your saved passwords, settings and school information from this computer. It can’t be undone.</p><div className="flex gap-3"><button className={plain} onClick={() => setRemoving("")}>Keep it</button>
          <button className="min-h-11 px-5 rounded-xl font-semibold text-sm text-white bg-red-700" onClick={() => remove().then(() => setRemoving("gone"), e => setError(e.message))}>Delete everything</button></div></div>
        : <button className="underline muted" onClick={() => setRemoving("ask")}>Remove this app and its data</button>}</section>}
    </main>
  );
}

const TURN_ON: Record<string, string> = {
  "Ollama": "Open it, then choose Check again.",
  "LM Studio": "Open its Developer tab and turn on Start server. In its settings, also choose to run the server when you log in, so it’s ready for each update. Then choose Check again.",
  "Jan": "In its settings, open Local API Server, choose a model and select Start Server. Then choose Check again.",
};

/** Points to AI that's already here, or suggests one setup. It only looks: it never downloads or installs anything. */
function HardwareCheck({ use }: { use: (address: string, model: string) => void }) {
  const [found, setFound] = useState<Hardware | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState(""), [chosen, setChosen] = useState({ address: "", model: "" });
  const pick = (p: AiProgram, model: string) => { setChosen({ address: p.address, model }); use(p.address, model); };
  const look = async () => {
    setBusy(true); setError(""); setChosen({ address: "", model: "" });
    try {
      const h = await checkHardware(), up = h.programs.filter(p => p.running); setFound(h);
      if (h.ready && h.model) pick(up.find(p => p.name === "Ollama")!, h.model);
      else if (up.length === 1 && (up[0].locked || up[0].models.length === 1)) pick(up[0], up[0].models[0] ?? "");
    } catch (x) { setError((x as Error).message); } finally { setBusy(false); }
  };
  const ollama = found?.programs.find(p => p.name === "Ollama");
  // Someone with another program doesn't need Ollama too.
  const suggest = found?.fits && !found.ready && !found.programs.some(p => p.name !== "Ollama" || p.models.length > 0);
  return <div className="subtle rounded-xl p-4 space-y-3 text-sm"><p className="font-bold">Not sure what to use?</p>
    {!found && <p>The app can look for AI programs on this computer, check its memory, graphics and disk space, and suggest a free setup. The results stay on this computer.</p>}
    {found && <div role="status" className="space-y-3"><p className="muted">This computer: {found.computer}</p>
      {found.programs.map(p => <div key={p.address} className="space-y-1"><p className="font-semibold">You already have {p.name}{p.running ? ", and it’s running." : ", but its server isn’t on."}</p>
        {!p.running && <p>{TURN_ON[p.name] ?? "Open it and start its server, then choose Check again."}</p>}
        {p.running && p.locked && <p>It asks for a key. Enter {p.name}’s API key below. If you leave the model name blank, the app shows you which models it has.</p>}
        {p.running && !p.locked && !p.models.length && !(suggest && p === ollama) && <p>It has no models that run on this computer yet. Download one in {p.name}{found.size ? `, about ${found.size} GB or smaller` : ""}, then choose Check again.</p>}
        {p.models.length > 0 && <label className="block space-y-1"><span>Choose one of its models{found.size ? `. For this computer, one of about ${found.size} GB or smaller is a good size` : ""}.</span>
          <select className={box} value={chosen.address === p.address ? chosen.model : ""} onChange={e => e.target.value && pick(p, e.target.value)}><option value="">Choose</option>{p.models.map(m => <option key={m}>{m}</option>)}</select></label>}
        {p.running && p.locked && chosen.address !== p.address && <button type="button" className={plain} onClick={() => pick(p, "")}>Use {p.name}</button>}
        {chosen.address === p.address && <p className="font-semibold">{p.name}’s details are filled in below.{!p.locked && " Choose Connect my AI."}</p>}</div>)}
      {!found.fits && (found.programs.some(p => p.running)
        ? <p>AI may be slow on this computer. {found.reason}</p>
        : <><p className="font-semibold">This computer isn’t a good fit for running AI.</p><p>{found.reason} You can choose Google Gemini or No summaries above. If another computer at home runs AI, connect to it below.</p></>)}
      {suggest && <><p><span className="font-semibold">Suggested: Ollama with the model </span><code className="font-semibold break-all">{found.model}</code>. {found.reason}</p>
        <Steps items={[...(ollama ? [] : [<>Download and open <Out to="https://ollama.com/download">Ollama</Out>. It’s free, and you don’t need an Ollama account.</>]),
          <>Open Terminal on a Mac, or PowerShell on Windows. Paste this and press Return to download the model ({found.size} GB): <code className="block mt-1 font-semibold break-all select-all">ollama pull {found.model}</code></>, "When it finishes, choose Check again."]} /></>}</div>}
    {error && <p role="alert" className="danger rounded-xl p-3">{error}</p>}
    <button type="button" className={plain} disabled={busy} onClick={look}>{busy ? "Checking…" : found ? "Check again" : "Check this computer"}</button></div>;
}

function OwnAiForm({ saved, onSaved }: { saved: boolean; onSaved: () => void }) {
  const [address, setAddress] = useState("http://localhost:11434"), [model, setModel] = useState(""), [key, setKey] = useState("");
  return <Connect saved={saved} savedText="Your own AI is connected" button="Connect my AI" busy="Trying it out… this can take a few minutes" onSaved={() => { setKey(""); onSaved(); }} body={() => ({ kind: "own-ai", address, model, key })}>
    <HardwareCheck use={(a, m) => { setAddress(a); setModel(m); }} />
    <p className="font-bold text-sm">Connect your AI</p>
    <Steps items={["Start your AI program and its local server. It needs to offer an OpenAI-compatible address, as Ollama, LM Studio, oMLX, Jan, Lemonade, llama.cpp and Unsloth do.",
      "Pick a model that runs on your own computer. Some programs also offer cloud models, which would send your emails to another company. The app refuses the ones it can recognize.", "Enter the details below. The app tries it with a made-up email."]} />
    <Field label="Address" value={address} onChange={e => setAddress(e.target.value)} hint="Usually http://localhost:11434 for Ollama, http://localhost:1234 for LM Studio and http://localhost:8000 for oMLX. It has to be on this computer or your own network." required />
    <Field label="Model name" value={model} onChange={e => setModel(e.target.value)} hint="Exactly as your AI program shows it. If you leave this blank, the app looks up what’s there." />
    <Field label="API key (optional)" type="password" value={key} onChange={e => setKey(e.target.value)} hint="Only if your AI program asks for one." />
    <p className="text-xs muted">The AI has to be running at 8 AM and 6 PM. Emails about private topics are summarized too, because they stay on your own computer or network.</p>
  </Connect>;
}

function CanvasForm({ kid, on, setOn, settings, saved, onSaved }: { kid: { id: string; name: string }; on: boolean; setOn: (on: boolean) => void; settings: Settings; saved: boolean; onSaved: () => void }) {
  const [address, setAddress] = useState("");
  return <div className="space-y-3">
    <label className="flex gap-3 items-center font-semibold text-sm"><input type="checkbox" className="w-4 h-4" checked={on} onChange={e => setOn(e.target.checked)} />Show {kid.name}’s upcoming work from Canvas</label>
    {on && <Connect saved={saved} savedText={`${kid.name}’s Canvas is connected`} button="Connect Canvas" busy="Checking…" onSaved={() => { setAddress(""); onSaved(); }} body={() => ({ kind: "canvas", student: kid.id, address, settings })}>
      <Steps items={[<>On a computer, sign in to <Out to="https://op97.instructure.com/calendar">Canvas</Out> and choose Calendar on the left.</>, "Choose Calendar Feed, near the bottom right.", "Copy the link it shows, and paste it below."]} />
      <Field label={`${kid.name}’s Canvas calendar link`} type="password" value={address} onChange={e => setAddress(e.target.value)} hint="Read-only. Anyone with this link can see that calendar, so don’t share it. It shows when work is due, not whether it was turned in." required />
    </Connect>}</div>;
}

function SkywardForm({ kid, settings, saved, onSaved }: { kid: { id: string; name: string }; settings: Settings; saved: boolean; onSaved: () => void }) {
  const [username, setUsername] = useState(""), [password, setPassword] = useState("");
  return <div className="space-y-3"><h2 className="font-bold">{kid.name}</h2>
    <Connect saved={saved} savedText={`${kid.name}’s Skyward is connected`} button="Connect Skyward" busy="Signing in… this takes up to a minute" onSaved={() => { setUsername(""); setPassword(""); onSaved(); }}
      body={() => ({ kind: "skyward", student: kid.id, username, password, settings })}>
      <Field label="Skyward username" value={username} onChange={e => setUsername(e.target.value)} required />
      <Field label="Skyward password" type="password" value={password} onChange={e => setPassword(e.target.value)} required />
    </Connect></div>;
}
