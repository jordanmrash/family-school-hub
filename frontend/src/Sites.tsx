import { useState } from "react";
import type { Kid, Settings, SetupGuide } from "./data";
import { Connect, Field, Out, Steps } from "./forms";

/** The school sites this family needs: Skyward sign-ins, then Canvas links. */
export function Sites({
  guide,
  settings,
  editKid,
  saved,
  keep,
}: {
  guide: SetupGuide;
  settings: Settings;
  editKid: (i: number, part: Partial<Kid>) => void;
  saved: Set<string>;
  keep: (name: string) => void;
}) {
  return (
    <>
      {guide.skyward.length > 0 && (
        <>
          <p className="secondary text-sm">
            Skyward’s emails leave out most grades, so at each update the app signs in and reads the gradebook for you.
            It never changes anything there. Your password stays in this computer’s protected storage and is only ever
            entered on Skyward’s own site.
          </p>
          {guide.skyward.length > 1 && (
            <p className="warning rounded-xl p-3 text-sm">
              Use each kid’s own Skyward sign-in here. A parent sign-in that shows several kids can’t be used, because
              their grades could be mixed up.
            </p>
          )}
          {guide.skyward.map(k => (
            <SkywardForm
              key={k.id}
              kid={k}
              settings={settings}
              saved={saved.has(`skyward-${k.id}`)}
              onSaved={() => keep(`skyward-${k.id}`)}
            />
          ))}
        </>
      )}
      {guide.canvas.length > 0 && (
        <>
          <p className="secondary text-sm">
            District 97 teachers post upcoming work in Canvas. Its private calendar link lets the app show what’s due,
            without your Canvas password. This is optional, and you can add it later in Settings.
          </p>
          <div className="subtle rounded-xl p-4 space-y-3">
            <p className="font-bold text-sm">No Canvas parent account yet?</p>
            <Steps
              items={[
                "Ask your kid to sign in to Canvas, choose Account, then Settings, then Pair with Observer. If that button is missing, ask the school office for a pairing code.",
                <>
                  Open <Out to="https://op97.instructure.com">op97.instructure.com</Out>, choose the option for parents
                  to create an account, and enter the code.
                </>,
              ]}
            />
          </div>
          {guide.canvas.length > 1 && (
            <p className="warning rounded-xl p-3 text-sm">
              With more than one kid in District 97, copy each link while signed in to that kid’s own Canvas account. A
              parent’s link can include every kid’s work, so it could be mixed up.
            </p>
          )}
          {guide.canvas.map(k => (
            <CanvasForm
              key={k.id}
              kid={k}
              on={!!settings.students[k.index]?.canvas}
              setOn={on => editKid(k.index, { canvas: on })}
              settings={settings}
              saved={saved.has(`canvas-${k.id}`)}
              onSaved={() => keep(`canvas-${k.id}`)}
            />
          ))}
        </>
      )}
    </>
  );
}

function CanvasForm({
  kid,
  on,
  setOn,
  settings,
  saved,
  onSaved,
}: {
  kid: { id: string; name: string };
  on: boolean;
  setOn: (on: boolean) => void;
  settings: Settings;
  saved: boolean;
  onSaved: () => void;
}) {
  const [address, setAddress] = useState("");
  return (
    <div className="space-y-3">
      <label className="flex gap-3 items-center font-semibold text-sm">
        <input type="checkbox" className="w-4 h-4" checked={on} onChange={e => setOn(e.target.checked)} />
        Show {kid.name}’s upcoming work from Canvas
      </label>
      {on && (
        <Connect
          saved={saved}
          savedText={`${kid.name}’s Canvas is connected`}
          button="Connect Canvas"
          busy="Checking…"
          onSaved={() => {
            setAddress("");
            onSaved();
          }}
          body={() => ({ kind: "canvas", student: kid.id, address, settings })}
        >
          <Steps
            items={[
              <>
                On a computer, sign in to <Out to="https://op97.instructure.com/calendar">Canvas</Out> and choose
                Calendar on the left.
              </>,
              "Choose Calendar Feed, near the bottom right.",
              "Copy the link it shows, and paste it below.",
            ]}
          />
          <Field
            label={`${kid.name}’s Canvas calendar link`}
            type="password"
            value={address}
            onChange={e => setAddress(e.target.value)}
            hint="Read-only. Anyone with this link can see that calendar, so don’t share it. It shows when work is due, not whether it was turned in."
            required
          />
        </Connect>
      )}
    </div>
  );
}

function SkywardForm({
  kid,
  settings,
  saved,
  onSaved,
}: {
  kid: { id: string; name: string };
  settings: Settings;
  saved: boolean;
  onSaved: () => void;
}) {
  const [username, setUsername] = useState(""),
    [password, setPassword] = useState("");
  return (
    <div className="space-y-3">
      <h2 className="font-bold">{kid.name}</h2>
      <Connect
        saved={saved}
        savedText={`${kid.name}’s Skyward is connected`}
        button="Connect Skyward"
        busy="Signing in… this takes up to a minute"
        onSaved={() => {
          setUsername("");
          setPassword("");
          onSaved();
        }}
        body={() => ({ kind: "skyward", student: kid.id, username, password, settings })}
      >
        <Field label="Skyward username" value={username} onChange={e => setUsername(e.target.value)} required />
        <Field
          label="Skyward password"
          type="password"
          value={password}
          onChange={e => setPassword(e.target.value)}
          required
        />
        <p className="text-sm">
          <Out to="https://skyward.iscorp.com/scripts/wsisa.dll/WService=wseduoakparkrfil/skyportforgot.w">
            Forgot the username or password?
          </Out>
        </p>
      </Connect>
    </div>
  );
}
