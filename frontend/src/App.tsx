import { useCallback, useEffect, useState } from "react";
import { getHub, getSetup, update, type Hub, type SetupState } from "./data";
import { Setup } from "./Setup";
import { StudentPage } from "./StudentPage";
import type { StudentId } from "./types";

const THEMES = { lumina: "Lumina Glass", midnight: "Midnight Studio", editorial: "Warm Editorial" };
type Theme = keyof typeof THEMES;

function savedTheme(): Theme {
  try { const t = localStorage.getItem("theme"); return t && t in THEMES ? t as Theme : "lumina"; } catch { return "lumina"; }
}

export function App() {
  const [setup, setSetup] = useState<SetupState | null>(null);
  const [hub, setHub] = useState<Hub | null>(null);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<StudentId | null>(null);
  const [theme, setTheme] = useState<Theme>(savedTheme);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("theme", theme); } catch { /* private browsing: the choice just isn't kept */ }
  }, [theme]);

  const load = useCallback(async () => {
    try {
      const s = await getSetup();
      setHub(s.settings ? await getHub() : null); setSetup(s); setError("");
    } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  // While an update runs, look again every few seconds; otherwise every 10 minutes.
  const waiting = hub?.updating ?? false;
  useEffect(() => { const t = setInterval(() => { if (!editing) void load(); }, waiting ? 5000 : 600_000); return () => clearInterval(t); }, [load, waiting, editing]);

  const main = "min-h-11 px-5 rounded-xl font-semibold text-sm text-white bg-indigo-600 hover:bg-indigo-700";
  if (setup && (editing || !setup.settings)) return <Setup state={setup} close={setup.settings ? () => { setEditing(false); void load(); } : undefined} done={() => { setEditing(false); void load(); }} />;

  const ids = Object.keys(hub?.students ?? {});
  if (!hub || !ids.length) return (
    <main className="min-h-screen flex items-center justify-center p-4">
      <div className="card p-8 w-full max-w-md space-y-4">
        <h1 className="display text-2xl font-bold">Family School Hub</h1>
        {error ? <><p role="alert" className="secondary">{error}</p><button className={main} onClick={load}>Try again</button></>
          : !hub ? <p role="status" className="secondary">Loading…</p>
          : hub.updating ? <p role="status" className="secondary">Reading your school information for the first time. This can take several minutes. This page updates by itself.</p>
          : <><p className="secondary">Nothing has been read yet.</p><div className="flex gap-3"><button className={main} onClick={() => update().then(load, e => setError(e.message))}>Update now</button>
            <button className="min-h-11 px-4 rounded-xl font-semibold text-sm subtle" onClick={() => setEditing(true)}>Settings</button></div></>}
      </div>
    </main>
  );

  const id = selected && ids.includes(selected) ? selected : ids[0];
  const choice = (on: boolean, strong: string) => `px-2.5 min-h-9 rounded-md font-medium ${on ? strong : "text-white/80 hover:text-white"}`;
  return (
    <>
      <div style={{ background: "var(--bg-bar)" }} className="text-white text-xs">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-2 flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex bg-white/10 p-0.5 rounded-lg" role="group" aria-label="Theme">
            {(Object.keys(THEMES) as Theme[]).map(t => <button key={t} aria-pressed={t === theme} onClick={() => setTheme(t)} className={choice(t === theme, "bg-white text-slate-900")}>{THEMES[t]}</button>)}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {ids.length > 1 && <div className="inline-flex bg-white/10 p-0.5 rounded-lg" role="group" aria-label="Student">
              {ids.map(s => <button key={s} aria-pressed={s === id} onClick={() => setSelected(s)} className={choice(s === id, "bg-indigo-600 text-white")}>{hub.students[s].state.profile.name}</button>)}
            </div>}
            <button disabled={hub.updating} onClick={() => update().then(load, e => setError(e.message))} className="px-2.5 min-h-9 text-white/80 hover:text-white">{hub.updating ? "Updating…" : "Update now"}</button>
            <button onClick={() => setEditing(true)} className="px-2.5 min-h-9 text-white/80 hover:text-white">Settings</button>
          </div>
        </div>
      </div>
      {error && <p role="alert" className="warning p-3 text-sm text-center">{error}</p>}
      <StudentPage key={id} id={id} data={hub.students[id]} mail={hub.mail} />
    </>
  );
}
