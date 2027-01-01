import { useState } from "react";
import { AlertSwitches } from "./Alerts";
import { CalendarForm } from "./CalendarForm";
import { finish, type SetupState } from "./data";
import { useFamily } from "./family";
import { plain, primary, Problem } from "./forms";
import { GmailStep } from "./GmailStep";
import { KidsFields } from "./KidsFields";
import { missing, setupSteps, timesOf, timesProblem, type SetupStep, type Updates } from "./logic";
import { Sites } from "./Sites";
import { UpdateTimes } from "./UpdateTimes";

const TITLES: Record<SetupStep, string> = {
  kids: "Your family",
  gmail: "Connect Gmail",
  sites: "Connect school sites",
  calendar: "Google Calendar",
  updates: "When to update",
  alerts: "Alerts",
};

/** The first time only. After that, everything is on the Settings page. */
export function Setup({ state, done }: { state: SetupState; done: () => void }) {
  const family = useFamily(state),
    { settings, draft, change, editKid, saved, keep, guide } = family;
  const [step, setStep] = useState<SetupStep>("kids");
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const steps = setupSteps(settings.students, state.schools),
    at = steps.indexOf(step);
  const go = (by: number) => {
    setError("");
    setStep(steps[at + by]);
    scrollTo(0, 0);
  };
  const back = (
    <button type="button" className={plain} onClick={() => go(-1)}>
      Back
    </button>
  );
  const save = async () => {
    setBusy(true);
    setError("");
    try {
      await finish(settings);
      done();
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };

  return (
    <main className="max-w-2xl mx-auto px-4 py-8 space-y-6">
      <header>
        <p className="text-sm muted">
          Family School Hub setup • Step {at + 1} of {steps.length}
        </p>
        <h1 className="display text-3xl font-bold">{TITLES[step]}</h1>
      </header>
      <section className="card p-6 sm:p-8 space-y-5">
        {step === "kids" && (
          <form
            className="space-y-6"
            onSubmit={e => {
              e.preventDefault();
              go(1);
            }}
          >
            <p className="secondary text-sm">
              What you enter here is saved only on this computer. The app works with Oak Park and River Forest High
              School and Oak Park District 97 schools.
            </p>
            <KidsFields settings={draft} change={change} editKid={editKid} schools={state.schools} />
            <button className={primary}>Continue</button>
          </form>
        )}

        {step === "gmail" && (
          <GmailStep
            address={settings.gmail}
            saved={saved.has("gmail")}
            onSaved={gmail => {
              change({ gmail });
              keep("gmail");
            }}
            back={() => go(-1)}
            next={() => go(1)}
          />
        )}

        {step === "sites" && (
          <>
            {guide ? (
              <Sites guide={guide} settings={settings} editKid={editKid} saved={saved} keep={keep} />
            ) : (
              !family.problem && (
                <p role="status" className="secondary text-sm">
                  One moment…
                </p>
              )
            )}
            <Problem>{family.problem}</Problem>
            <div className="flex gap-3 pt-2">
              {back}
              <button
                type="button"
                className={primary}
                disabled={!guide || missing(settings, guide, saved).length > 0}
                onClick={() => go(1)}
              >
                Continue
              </button>
            </div>
            {guide &&
              missing(settings, guide, saved).length > 0 &&
              missing(settings, { ...guide, skyward: [] }, saved).length === 0 && (
                <div className="space-y-2">
                  <button type="button" className={plain} onClick={() => go(1)}>
                    Skip for now
                  </button>
                  <p className="text-sm secondary">
                    You can add it later in Settings. Until then, grades from Skyward won’t show.
                  </p>
                </div>
              )}
          </>
        )}

        {step === "calendar" && (
          <>
            <p className="secondary text-sm">
              School calendars are included automatically. You can also show your own Google Calendar next to them, or
              skip this and add it later in Settings.
            </p>
            <CalendarForm saved={saved.has("calendar")} onSaved={() => keep("calendar")} />
            <Problem>{error}</Problem>
            <div className="flex gap-3 pt-2">
              {back}
              {saved.has("calendar") ? (
                <button
                  type="button"
                  className={primary}
                  onClick={() => {
                    change({ familyCalendar: true });
                    go(1);
                  }}
                >
                  Continue
                </button>
              ) : (
                <button
                  type="button"
                  className={plain}
                  onClick={() => {
                    change({ familyCalendar: false });
                    go(1);
                  }}
                >
                  Skip
                </button>
              )}
            </div>
          </>
        )}

        {step === "updates" && (
          <>
            <p className="secondary text-sm">
              Each update reads the school sites and your school email. You can change this any time.
            </p>
            <UpdateTimes value={settings.updates ?? "twice"} onChange={(u: Updates) => change({ updates: u })} />
            <div className="flex gap-3 pt-2">
              {back}
              <button
                type="button"
                className={primary}
                disabled={timesProblem(timesOf(settings.updates ?? "twice")) !== ""}
                onClick={() => go(1)}
              >
                Continue
              </button>
            </div>
          </>
        )}

        {step === "alerts" && (
          <>
            <AlertSwitches
              value={settings.alerts}
              summaries={settings.summaries}
              onChange={alerts => change({ alerts })}
            />
            <p className="secondary text-sm">You can change this any time in Settings.</p>
            <Problem>{error}</Problem>
            <div className="flex gap-3 pt-2">
              {back}
              <button type="button" className={primary} disabled={busy} onClick={save}>
                Finish
              </button>
            </div>
          </>
        )}
      </section>
    </main>
  );
}
