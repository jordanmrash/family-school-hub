import { ExternalLink, Sparkles } from "lucide-react";
import { day, freshness, sortMail, type Updates } from "../logic";
import type { Mail, Message, StudentId } from "../types";
import { Empty, Pill } from "../ui";

export function Communications({ mail, id, updates = "twice" }: { mail: Mail; id: StudentId; updates?: Updates }) {
  const { todo, rest } = sortMail(mail.messages, id, new Date()),
    fresh = freshness(mail.status, new Date(), updates);
  return (
    <div className="space-y-5">
      <p className="text-sm secondary">AI wrote these summaries, so check the original email before you act.</p>
      {!fresh.ok && (
        <p role="alert" className="warning rounded-xl p-4 text-sm">
          {fresh.text}
        </p>
      )}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        <section className="lg:col-span-2 space-y-4">
          <h2 className="display text-xl font-bold">May need something from you ({todo.length})</h2>
          {todo.length ? (
            todo.map(m => <Item key={m.id} m={m} />)
          ) : (
            <Empty>No open requests from teachers or staff.</Empty>
          )}
        </section>
        <section className="space-y-4">
          <h2 className="display text-xl font-bold">Other Email ({rest.length})</h2>
          {rest.length ? rest.map(m => <Item key={m.id} m={m} />) : <Empty>No other email.</Empty>}
        </section>
      </div>
    </div>
  );
}

const Item = ({ m }: { m: Message }) => (
  <article className="card p-5">
    <div className="flex flex-wrap items-center justify-between gap-2 text-xs muted mb-1.5">
      <span className="text-sm font-semibold" style={{ color: "var(--text-primary)" }}>
        {m.from}
      </span>
      <span className="flex items-center gap-2">
        {m.replied && <Pill tone="positive">Answered</Pill>}
        {day(m.received.slice(0, 10))}
      </span>
    </div>
    <h3 className="display text-base font-bold mb-2 break-words">{m.subject}</h3>
    <p className="text-sm secondary leading-relaxed">{m.summary}</p>
    {m.action && (
      <div className="accent p-3 rounded-xl flex items-start gap-2.5 text-sm mt-3">
        <Sparkles className="w-4 h-4 shrink-0 mt-0.5" aria-hidden />
        <p>
          <span className="font-bold text-xs block mb-0.5">
            What they’re asking{m.due && `, by ${day(m.due, "long")}`}
          </span>
          {m.action}
        </p>
      </div>
    )}
    <a
      className="secondary text-xs inline-flex items-center gap-1.5 min-h-10 mt-1 underline underline-offset-2"
      target="_blank"
      rel="noreferrer"
      href={`https://mail.google.com/mail/?authuser=${encodeURIComponent(m.mailbox)}#all/${encodeURIComponent(m.threadId)}`}
    >
      Open in {m.mailbox.split("@")[0]}’s Gmail
      <ExternalLink className="w-3 h-3" aria-hidden />
    </a>
  </article>
);
