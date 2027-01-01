import { Check } from "lucide-react";
import { useState, type FormEvent, type InputHTMLAttributes, type ReactNode } from "react";
import { connect } from "./data";

// The pieces that setup and Settings share.
export const primary =
  "min-h-11 px-5 rounded-xl font-semibold text-sm text-white bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60";
export const plain = "min-h-11 px-4 rounded-xl font-semibold text-sm subtle";
export const box = "w-full min-h-11 px-3 rounded-lg border border-slate-300 bg-white text-slate-900 text-sm";

export const Out = ({ to, children }: { to: string; children: ReactNode }) => (
  <a href={to} target="_blank" rel="noreferrer" className="underline font-semibold">
    {children}
  </a>
);
export function Field({
  label,
  hint,
  ...input
}: { label: string; hint?: string } & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="block space-y-1">
      <span className="text-sm font-semibold">{label}</span>
      <input className={box} autoComplete="off" spellCheck={false} {...input} />
      {hint && <span className="block text-xs muted">{hint}</span>}
    </label>
  );
}
export const Steps = ({ items }: { items: ReactNode[] }) => (
  <ol className="list-decimal pl-5 space-y-1.5 text-sm">
    {items.map((s, i) => (
      <li key={i}>{s}</li>
    ))}
  </ol>
);
export const Done = ({ children }: { children: ReactNode }) => (
  <p role="status" className="positive rounded-xl p-3 text-sm font-semibold flex gap-2 items-center">
    <Check className="w-4 h-4 shrink-0" aria-hidden />
    {children}
  </p>
);

/** A form that tries one connection and shows what happened. Passwords leave the page only for this computer's own app. */
export function Connect({
  body,
  button,
  busy: busyText,
  saved,
  savedText,
  onSaved,
  children,
  disabled,
}: {
  body: () => object;
  button: string;
  busy: string;
  saved: boolean;
  savedText: string;
  onSaved: () => void;
  children: ReactNode;
  disabled?: boolean;
}) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [again, setAgain] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await connect(body());
      setAgain(false);
      onSaved();
    } catch (x) {
      setError((x as Error).message);
    } finally {
      setBusy(false);
    }
  };
  if (saved && !again)
    return (
      <div className="space-y-3">
        <Done>{savedText}</Done>
        <button type="button" className={plain} onClick={() => setAgain(true)}>
          Change it
        </button>
      </div>
    );
  return (
    <form onSubmit={submit} className="space-y-4">
      {children}
      {error && (
        <p role="alert" className="danger rounded-xl p-3 text-sm">
          {error}
        </p>
      )}
      <button className={primary} disabled={busy || disabled}>
        {busy ? busyText : button}
      </button>
    </form>
  );
}

export const Problem = ({ children }: { children: ReactNode }) =>
  children ? (
    <p role="alert" className="danger rounded-xl p-3 text-sm">
      {children}
    </p>
  ) : null;
