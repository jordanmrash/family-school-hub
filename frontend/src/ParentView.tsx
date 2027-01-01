import { useState } from "react";
import { leaveStudent } from "./data";

/** The button and the PIN form for leaving a student's view. The PIN box is emptied each time, so it’s never filled in for the next person. */
export function ParentView({ pin, done, light }: { pin: boolean; done: () => void; light?: boolean }) {
  const [value, setValue] = useState(""),
    [error, setError] = useState(""),
    [showForm, setShowForm] = useState(false);
  const button = light ? "text-sm underline" : "px-2.5 min-h-9 text-white/80 hover:text-white";
  const open = () => {
    setValue("");
    setError("");
    setShowForm(true);
  };
  const close = () => {
    setValue("");
    setError("");
    setShowForm(false);
  };
  const tryLeave = async (typed?: string) => {
    setError("");
    try {
      await leaveStudent(pin ? typed || undefined : undefined);
      close();
      done();
    } catch (e) {
      setError((e as Error).message);
    }
  };
  return (
    <>
      <button onClick={() => (pin ? (showForm ? close() : open()) : void tryLeave())} className={button}>
        Parent view
      </button>
      {pin && showForm && (
        <form
          onSubmit={e => {
            e.preventDefault();
            void tryLeave(value);
          }}
          className="order-last basis-full rounded-xl p-3 my-1 flex flex-wrap items-center gap-2 border"
          style={{ background: "var(--surface)", color: "var(--text-primary)", borderColor: "var(--text-muted)" }}
        >
          <label className="flex items-center gap-2 text-sm font-semibold">
            Parent PIN
            <input
              type="password"
              inputMode="numeric"
              autoComplete="off"
              autoFocus
              value={value}
              onChange={e => setValue(e.target.value)}
              className="px-2 min-h-9 rounded-md text-sm w-28 border"
              style={{ background: "var(--surface)", color: "var(--text-primary)", borderColor: "var(--text-muted)" }}
            />
          </label>
          <button
            type="submit"
            className="min-h-9 px-3 rounded-lg text-sm font-semibold text-white bg-indigo-600 hover:bg-indigo-700"
          >
            Open parent view
          </button>
          <button type="button" onClick={close} className="min-h-9 px-3 rounded-lg text-sm font-semibold underline">
            Cancel
          </button>
          {error && (
            <p role="alert" className="basis-full text-sm font-semibold" style={{ color: "var(--danger)" }}>
              {error}
            </p>
          )}
          <p className="basis-full text-xs secondary">Forgot it? The help page on GitHub explains how to reset it.</p>
        </form>
      )}
    </>
  );
}
