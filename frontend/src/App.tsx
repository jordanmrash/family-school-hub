import { useCallback, useEffect, useState } from "react";
import { chooseUpdates, getHub, getSetup, showStudent, update, type Hub, type SetupState } from "./data";
import { UPDATE_CHOICES, updatesName, type Preset, type Updates } from "./logic";
import { Alerts } from "./Alerts";
import { Attention } from "./Attention";
import { Checklist } from "./Checklist";
import { showTheme } from "./Colors";
import { ParentView } from "./ParentView";
import { Setup } from "./Setup";
import { Settings } from "./Settings";
import { StudentPage } from "./StudentPage";
import type { Alert, StudentId } from "./types";

export function App() {
  const [setup, setSetup] = useState<SetupState | null>(null);
  const [hub, setHub] = useState<Hub | null>(null);
  const [showSettings, setShowSettings] = useState(false);
  const [toTimes, setToTimes] = useState(false);
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);
  const [selected, setSelected] = useState<StudentId | null>(null);

  useEffect(() => showTheme(), []);

  const load = useCallback(async () => {
    try {
      const s = await getSetup();
      setHub(s.settings ? await getHub() : null);
      setSetup(s);
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  // While an update runs, look again every few seconds; otherwise every 10 minutes.
  const waiting = hub?.updating ?? false;
  useEffect(() => {
    const t = setInterval(
      () => {
        if (!showSettings) void load();
      },
      waiting ? 5000 : 600_000,
    );
    return () => clearInterval(t);
  }, [load, waiting, showSettings]);

  const main = "min-h-11 px-5 rounded-xl font-semibold text-sm text-white bg-indigo-600 hover:bg-indigo-700";
  const back = () => {
    setShowSettings(false);
    setToTimes(false);
    void load();
  };
  // The menu's Refresh: show Updating… at once, even before the page says so.
  const refresh = async () => {
    setStarting(true);
    setError("");
    try {
      await update();
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setStarting(false);
    }
  };
  if (setup && !setup.settings) return <Setup state={setup} done={back} />;
  if (setup && showSettings)
    return (
      <Settings state={setup} checklist={hub?.checklist} pin={hub?.view.pin ?? false} close={back} toTimes={toTimes} />
    );

  const setAlerts = (alerts: Alert[]) => setHub(h => h && { ...h, alerts });
  const alerts = hub && (
    <Alerts
      key={`alerts for ${hub.view.student ?? "parents"}`}
      alerts={hub.alerts}
      own={hub.view.student !== null || Object.keys(hub.students).length === 1}
      changed={setAlerts}
    />
  );
  const ids = Object.keys(hub?.students ?? {});
  const studentShownEmpty = hub?.view.student !== null && hub !== null;
  if (!hub || !ids.length)
    return (
      <main className="min-h-screen flex flex-col items-center justify-center gap-6 p-4">
        <div className="card p-8 w-full max-w-md space-y-4">
          <h1 className="display text-2xl font-bold">Family School Hub</h1>
          {error ? (
            <>
              <p role="alert" className="secondary">
                {error}
              </p>
              <button className={main} onClick={load}>
                Try again
              </button>
            </>
          ) : !hub ? (
            <p role="status" className="secondary">
              Loading…
            </p>
          ) : hub.updating ? (
            <p role="status" className="secondary">
              Reading your school information for the first time. This can take several minutes. This page updates by
              itself.
            </p>
          ) : (
            <>
              <p className="secondary">Nothing has been read yet.</p>
              {!studentShownEmpty && hub.waiting.length > 0 && (
                <div className="space-y-1">
                  {hub.waiting.map(w => (
                    <p key={w.id} className="text-sm muted">
                      {w.text}
                    </p>
                  ))}
                </div>
              )}
              <div className="flex gap-3">
                <button className={main} onClick={() => update().then(load, e => setError(e.message))}>
                  Refresh
                </button>
                {studentShownEmpty ? (
                  <ParentView pin={hub.view.pin} done={load} light />
                ) : (
                  <button
                    className="min-h-11 px-4 rounded-xl font-semibold text-sm subtle"
                    onClick={() => setShowSettings(true)}
                  >
                    Settings
                  </button>
                )}
              </div>
            </>
          )}
        </div>
        {hub && !studentShownEmpty && (
          <Attention className="w-full max-w-2xl" hub={hub} openSettings={() => setShowSettings(true)} />
        )}
        {hub && !studentShownEmpty && (
          <div className="w-full max-w-2xl">
            <Checklist list={hub.checklist} changed={load} />
          </div>
        )}
      </main>
    );

  const id = selected && ids.includes(selected) ? selected : ids[0];
  const studentShown = hub.view.student !== null;
  const choice = (on: boolean) =>
    `px-2.5 min-h-9 rounded-md font-medium ${on ? "bg-indigo-600 text-white" : "text-white/80 hover:text-white"}`;
  return (
    <>
      <div style={{ background: "var(--bg-bar)" }} className="text-white text-xs">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-2 flex flex-wrap items-center justify-between gap-2">
          {!studentShown && ids.length > 1 && (
            <div className="inline-flex bg-white/10 p-0.5 rounded-lg flex-wrap" role="group" aria-label="Student">
              {ids.map(s => (
                <button key={s} aria-pressed={s === id} onClick={() => setSelected(s)} className={choice(s === id)}>
                  {hub.students[s].state.profile.name}
                </button>
              ))}
            </div>
          )}
          <div className="flex flex-wrap items-center justify-end gap-2 min-w-0 ml-auto">
            {!studentShown && (
              <label className="flex items-center gap-1.5 min-w-0 basis-full sm:basis-auto">
                <span className="sr-only">How often to update</span>
                <select
                  value={Array.isArray(hub.updates) ? "own" : hub.updates}
                  onChange={e => {
                    if (e.target.value === "own times") {
                      setToTimes(true);
                      setShowSettings(true);
                    } else if (e.target.value !== "own")
                      void chooseUpdates(e.target.value as Updates).then(load, x => setError(x.message));
                  }}
                  className="w-full sm:w-auto min-h-9 px-1.5 rounded-md bg-white text-slate-900 text-xs font-medium"
                >
                  {Array.isArray(hub.updates) && <option value="own">{updatesName(hub.updates)}</option>}
                  {(Object.keys(UPDATE_CHOICES) as Preset[]).map(u => (
                    <option key={u} value={u}>
                      {UPDATE_CHOICES[u]}
                    </option>
                  ))}
                  <option value="own times">Choose other times…</option>
                </select>
              </label>
            )}
            {studentShown ? (
              <ParentView pin={hub.view.pin} done={load} />
            ) : (
              <button
                onClick={() => showStudent(id).then(load, e => setError(e.message))}
                className="px-2.5 min-h-9 text-white/80 hover:text-white"
              >
                Student view
              </button>
            )}
            {!studentShown && (
              <button
                onClick={() => {
                  setToTimes(false);
                  setShowSettings(true);
                }}
                className="px-2.5 min-h-9 text-white/80 hover:text-white"
              >
                Settings
              </button>
            )}
          </div>
        </div>
      </div>
      {error && (
        <p role="alert" className="warning p-3 text-sm text-center">
          {error}
        </p>
      )}
      {alerts}
      {!studentShown && (
        <Attention
          className="max-w-7xl mx-auto px-4 sm:px-6 py-4"
          hub={hub}
          openSettings={() => setShowSettings(true)}
        />
      )}
      {!studentShown && !hub.checklist.hidden && (
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-4">
          <Checklist list={hub.checklist} changed={load} />
        </div>
      )}
      {!studentShown && hub.waiting.length > 0 && (
        <div className="max-w-7xl mx-auto px-4 sm:px-6 pt-4">
          {hub.waiting.map(w => (
            <p key={w.id} className="text-sm muted">
              {w.text}
            </p>
          ))}
        </div>
      )}
      <StudentPage
        key={id}
        id={id}
        data={hub.students[id]}
        mail={hub.mail}
        updates={hub.updates}
        who={hub.view.student ? hub.students[hub.view.student].state.profile.name : "a parent"}
        refresh={refresh}
        updating={starting || hub.updating}
        progress={hub.progress}
        setAlerts={setAlerts}
      />
    </>
  );
}
