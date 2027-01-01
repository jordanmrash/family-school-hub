import { useState, type FormEvent, type ReactNode } from "react";
import { connect } from "./data";
import { Done, Field, plain, primary, Problem, Steps } from "./forms";

type Screen = "address" | "two-step" | "password" | "connected";
const ToGoogle = ({ to }: { to: string }) => (
  <a href={to} target="_blank" rel="noreferrer" className={`${primary} inline-flex items-center`}>
    Open Google
  </a>
);

/** Connects Gmail one thing at a time: the address, 2-Step Verification, then an app password. Nothing changes until Google accepts. */
export function GmailStep({
  address: connected,
  saved,
  onSaved,
  back,
  next,
}: {
  address: string;
  saved: boolean;
  onSaved: (address: string) => void;
  back?: () => void;
  next?: () => void;
}) {
  const ready = saved && !!connected;
  const [screen, setScreen] = useState<Screen>(ready ? "connected" : "address");
  const [address, setAddress] = useState(connected),
    [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const go = (to: Screen) => {
    setPassword("");
    setError("");
    setScreen(to);
  };
  const Back = ({ to }: { to?: () => void }) =>
    to ? (
      <button type="button" className={plain} onClick={to}>
        Back
      </button>
    ) : null;
  const row = (children: ReactNode) => <div className="flex flex-wrap gap-3 pt-2">{children}</div>;

  if (screen === "connected")
    return (
      <div className="space-y-3">
        <Done>Connected to {connected}</Done>
        <button type="button" className={plain} onClick={() => go("address")}>
          Change it
        </button>
        {(back || next) &&
          row(
            <>
              <Back to={back} />
              {next && (
                <button type="button" className={primary} onClick={next}>
                  Continue
                </button>
              )}
            </>,
          )}
      </div>
    );

  if (screen === "address")
    return (
      <form
        className="space-y-4"
        onSubmit={e => {
          e.preventDefault();
          go("two-step");
        }}
      >
        <p className="secondary text-sm">
          The app looks for school emails in one Gmail account. It opens your mailbox read-only: it never sends, deletes
          or changes anything.
        </p>
        <p className="font-bold">Which Gmail gets your school emails?</p>
        <Field
          label="Gmail address"
          type="email"
          value={address}
          onChange={e => setAddress(e.target.value)}
          placeholder="you@gmail.com"
          required
        />
        {row(
          <>
            <Back
              to={
                ready
                  ? () => {
                      setAddress(connected);
                      go("connected");
                    }
                  : back
              }
            />
            <button className={primary}>Continue</button>
          </>,
        )}
      </form>
    );

  if (screen === "two-step")
    return (
      <div className="space-y-4">
        <p className="font-bold">Turn on 2-Step Verification</p>
        <p className="text-sm">
          Google needs this before it lets you make an app password. If it’s already on, just continue.
        </p>
        <ToGoogle to="https://myaccount.google.com/signinoptions/twosv" />
        {row(
          <>
            <Back to={() => go("address")} />
            <button type="button" className={primary} onClick={() => go("password")}>
              It’s on
            </button>
          </>,
        )}
      </div>
    );

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    const to = address.trim().toLowerCase();
    try {
      await connect({ kind: "gmail", address: to, password });
      onSaved(to);
      go("connected");
    } catch (x) {
      setError((x as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="space-y-4" onSubmit={submit}>
      <p className="font-bold">Make an app password</p>
      <ToGoogle to="https://myaccount.google.com/apppasswords" />
      <Steps
        items={[
          "Type School Hub as the name, and choose Create.",
          "Copy the 16 letters Google shows.",
          "Paste them here.",
        ]}
      />
      <Field
        label="App password"
        type="password"
        value={password}
        onChange={e => setPassword(e.target.value)}
        placeholder="abcd efgh ijkl mnop"
        required
      />
      <Problem>{error}</Problem>
      <p className="warning rounded-xl p-3 text-xs">
        An app password lets a program open your whole mailbox, so treat it like your real password. This app only
        searches for school email, and keeps the password in your computer’s protected storage. You can delete it on
        that same Google page at any time.
      </p>
      <details className="text-sm">
        <summary className="font-semibold cursor-pointer">Google says the setting isn’t available</summary>
        <p className="mt-2 muted">
          This happens when 2-Step Verification isn’t on yet, when the address belongs to a work or school, or when
          Advanced Protection is on. Use a personal Gmail address, and check that 2-Step Verification is on.
        </p>
      </details>
      {row(
        <>
          <Back to={() => go("two-step")} />
          <button className={primary} disabled={busy}>
            {busy ? "Connecting…" : "Connect Gmail"}
          </button>
        </>,
      )}
    </form>
  );
}
