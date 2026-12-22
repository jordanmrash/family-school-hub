import { useEffect, useState } from "react";
import { kidKey } from "./logic";
import { StudentPage } from "./StudentPage";
import type { Mail, StudentData, StudentId } from "./types";

type Students = Record<StudentId, StudentData>;
type View = { kind: "kid"; id: StudentId; data: StudentData } | { kind: "badLink" } | { kind: "loading" } | { kind: "signedOut" } | { kind: "denied"; email: string } | { kind: "error" } | { kind: "notReady" } | { kind: "ready"; students: Students; mail: Mail | null };
// While developing, show the local data copy; add ?live to test real sign-in.
const PREVIEW = import.meta.env.DEV && !new URLSearchParams(location.search).has("live");
const THEMES = { lumina: "Lumina Glass", midnight: "Midnight Studio", editorial: "Warm Editorial" };
type Theme = keyof typeof THEMES;

function savedTheme(): Theme {
  try { const t = localStorage.getItem("theme"); return t && t in THEMES ? t as Theme : "lumina"; } catch { return "lumina"; }
}

export function App() {
  const [view, setView] = useState<View>({ kind: "loading" });
  const [selected, setSelected] = useState<StudentId | null>(null);
  const [theme, setTheme] = useState<Theme>(savedTheme);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("theme", theme); } catch { /* private browsing: the choice just isn't kept */ }
  }, [theme]);

  useEffect(() => {
    const show = (students: Students, mail: Mail | null) => setView(Object.keys(students).length ? { kind: "ready", students, mail } : { kind: "notReady" });
    const key = kidKey(location.hash);
    if (key) {
      history.replaceState(null, "", location.pathname); // keep the secret out of the address bar
      try { sessionStorage.setItem("kid", key); } catch { /* the page still works until it is closed */ }
    }
    const kid = key ?? (() => { try { return sessionStorage.getItem("kid"); } catch { return null; } })();
    if (kid || (PREVIEW && new URLSearchParams(location.search).has("kid"))) {
      const loader = PREVIEW ? fetch("/__preview.json").then(r => r.json()).then(p => { const id = new URLSearchParams(location.search).get("kid") || Object.keys(p.students)[0]; return { id, data: p.students[id] }; })
        : import("./data").then(d => d.loadShared(kid!));
      loader.then(k => setView(k ? { kind: "kid", ...k } : { kind: "badLink" })).catch(() => setView({ kind: "error" }));
      return;
    }
    if (PREVIEW) {
      fetch("/__preview.json").then(r => r.json()).then(p => show(p.students, p.mail)).catch(() => setView({ kind: "error" }));
      return;
    }
    let stop = () => {}, gone = false;
    import("./data").then(d => {
      if (gone) return;
      stop = d.watchUser(user => {
        if (!user) return setView({ kind: "signedOut" });
        setView({ kind: "loading" });
        d.loadAll().then(all => all ? show(all.students, all.mail) : setView({ kind: "denied", email: user.email ?? "" })).catch(() => setView({ kind: "error" }));
      });
    }).catch(() => setView({ kind: "error" }));
    return () => { gone = true; stop(); };
  }, []);

  const signIn = () => import("./data").then(d => d.logIn()).catch(() => {});
  const signOut = () => import("./data").then(d => d.logOut());
  const main = "min-h-11 px-5 rounded-xl font-semibold text-sm text-white bg-indigo-600 hover:bg-indigo-700";

  if (view.kind === "kid") return <StudentPage id={view.id} data={view.data} mail={null} kid />;
  if (view.kind !== "ready") return (
    <main className="min-h-screen flex items-center justify-center p-4">
      <div className="card p-8 w-full max-w-md space-y-4">
        <h1 className="display text-2xl font-bold">Family School Hub</h1>
        {view.kind === "loading" && <p role="status" className="secondary">Loading…</p>}
        {view.kind === "signedOut" && <><p className="secondary">Grades, missing work and attendance for our family.</p><button className={main} onClick={signIn}>Sign in with Google</button></>}
        {view.kind === "denied" && <><p className="secondary">{view.email} doesn’t have access to this site. Try the account your family uses for it.</p><button className={main} onClick={signOut}>Use another account</button></>}
        {view.kind === "notReady" && <><p className="secondary">The first update hasn’t finished yet. Check back in a few minutes.</p><button className={main} onClick={() => location.reload()}>Check again</button></>}
        {view.kind === "badLink" && <p className="secondary">This link doesn’t work anymore. Ask a parent for a new one.</p>}
        {view.kind === "error" && <><p className="secondary">The school data couldn’t be loaded. Check your connection, then try again.</p><button className={main} onClick={() => location.reload()}>Try again</button></>}
      </div>
    </main>
  );

  const ids = Object.keys(view.students);
  const id = selected && ids.includes(selected) ? selected : ids[0];
  const choice = (on: boolean, strong: string) => `px-2.5 min-h-9 rounded-md font-medium ${on ? strong : "text-white/80 hover:text-white"}`;
  return (
    <>
      <div style={{ background: "var(--bg-bar)" }} className="text-white text-xs">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-2 flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex bg-white/10 p-0.5 rounded-lg" role="group" aria-label="Theme">
            {(Object.keys(THEMES) as Theme[]).map(t => <button key={t} aria-pressed={t === theme} onClick={() => setTheme(t)} className={choice(t === theme, "bg-white text-slate-900")}>{THEMES[t]}</button>)}
          </div>
          <div className="flex items-center gap-2">
            {ids.length > 1 && <div className="inline-flex bg-white/10 p-0.5 rounded-lg" role="group" aria-label="Student">
              {ids.map(s => <button key={s} aria-pressed={s === id} onClick={() => setSelected(s)} className={choice(s === id, "bg-indigo-600 text-white")}>{view.students[s]!.state.profile.name}</button>)}
            </div>}
            {!PREVIEW && <button onClick={signOut} className="px-2.5 min-h-9 text-white/80 hover:text-white">Sign out</button>}
          </div>
        </div>
      </div>
      <StudentPage key={id} id={id} data={view.students[id]!} mail={view.mail} />
    </>
  );
}
