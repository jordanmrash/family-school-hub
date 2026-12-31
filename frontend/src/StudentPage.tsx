import { CalendarDays, Clock, LayoutDashboard, Mail as MailIcon, SquareCheck, TrendingUp, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { Assignments } from "./tabs/Assignments";
import { Calendar } from "./tabs/Calendar";
import { Communications } from "./tabs/Communications";
import { Grades } from "./tabs/Grades";
import { Schedule } from "./tabs/Schedule";
import { Snapshot } from "./tabs/Snapshot";
import { day, freshness, sortMail, updatesText, type Updates } from "./logic";
import type { Mail, StudentData, StudentId } from "./types";

const TABS = [["snapshot", "Snapshot", LayoutDashboard], ["grades", "Grades & Trends", TrendingUp], ["assignments", "Assignments", SquareCheck],
  ["calendar", "Calendar", CalendarDays], ["schedule", "Classes", Clock], ["comms", "Communications", MailIcon]] as const;
export type Tab = (typeof TABS)[number][0];
export type Go = (tab: Tab, filter?: { status?: string; course?: string }) => void;

export function StudentPage({ id, data, mail, updates = "twice" }: { id: StudentId; data: StudentData; mail: Mail | null; updates?: Updates }) {
  const [tab, setTab] = useState<Tab>("snapshot");
  const [filter, setFilter] = useState({ status: "", course: "" });
  const { profile, gradesAsOf } = data.state;
  const fresh = freshness(data.status, new Date(), updates), asks = mail ? sortMail(mail.messages, id, new Date()).todo.length : 0;
  const go: Go = (to, f) => { setFilter({ status: "", course: "", ...f }); setTab(to); scrollTo(0, 0); };
  return (
    <>
      <header className="head sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex flex-wrap items-center justify-between gap-x-4 xl:h-16">
          <div className="flex items-center gap-3 min-w-0 h-16 flex-1 xl:flex-none">
            <span className="accent w-10 h-10 rounded-xl flex items-center justify-center font-bold shrink-0" aria-hidden>{profile.name[0]}</span>
            <div className="min-w-0"><h1 className="display text-lg sm:text-xl font-bold tracking-tight truncate">{profile.name}’s Hub</h1>
              <p className="muted text-xs truncate">{profile.school}{profile.grade !== null && ` • ${profile.grade === 0 ? "Kindergarten" : `Grade ${profile.grade}`}`}</p></div>
          </div>
          <p className="subtle secondary !rounded-full shrink-0 px-3 py-1.5 flex items-center gap-2 text-xs font-medium xl:order-3">
            <span className="w-2 h-2 rounded-full shrink-0" style={{ background: fresh.ok ? "var(--positive)" : "var(--warning)" }} />Grades: {day(gradesAsOf)}</p>
          <nav aria-label="Sections" className="w-full xl:w-auto flex gap-1 pb-2 xl:pb-0 overflow-x-auto [scrollbar-width:none]">
            {TABS.filter(([t]) => t !== "comms" || mail?.summaries).map(([t, name, Icon]) => (
              <button key={t} onClick={() => go(t)} aria-current={t === tab ? "page" : undefined} className="tab px-3 min-h-10 text-sm whitespace-nowrap flex items-center gap-2">
                <Icon className="w-4 h-4" aria-hidden />{name}{t === "comms" && asks > 0 && <span className="pill danger" aria-label={`${asks} may need a reply`}>{asks}</span>}</button>))}
          </nav>
        </div>
      </header>
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8">
        {updates === "manual" && <p className="muted text-xs mb-3">{fresh.text}</p>}
        {!fresh.ok && <p role="alert" className="warning rounded-xl p-4 mb-6 text-sm flex gap-2.5"><TriangleAlert className="w-4 h-4 mt-0.5 shrink-0" aria-hidden />{fresh.text}</p>}
        <div key={tab} className="panel">
          {tab === "snapshot" && <Snapshot id={id} data={data} mail={mail} go={go} />}
          {tab === "grades" && <Grades data={data} go={go} />}
          {tab === "assignments" && <Assignments id={id} data={data} filter={filter} setFilter={setFilter} />}
          {tab === "calendar" && <Calendar id={id} data={data} mail={mail} />}
          {tab === "schedule" && <Schedule data={data} />}
          {tab === "comms" && mail && <Communications mail={mail} id={id} updates={updates} />}
        </div>
      </main>
      <footer className="max-w-7xl mx-auto px-4 sm:px-6 py-6 text-center text-xs muted">Private family page on this computer • {fresh.ok ? `${fresh.text} • ` : ""}{updatesText(updates)}
        <p className="mt-1">Created by <a href="https://github.com/jordanmrash/family-school-hub" target="_blank" rel="noreferrer" className="underline">Jordan Rash</a></p>
      </footer>
    </>
  );
}
