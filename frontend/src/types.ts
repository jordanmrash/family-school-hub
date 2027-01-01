/** A short id chosen at setup, such as "ava". */
export type StudentId = string;
export interface Category {
  name: string;
  weight: number | null;
  percent: number | null;
}
export interface Course {
  courseId: string;
  name: string;
  teacher: string;
  period: string;
  term: string | null;
  grade: string | null;
  percent: number | null;
  score: number | null;
  scoreMax: number | null;
  grades: Record<string, string>;
  categories: Category[];
  absences?: number;
  tardies?: number;
  /** Every term Skyward has a report for (Q1, Q2, SM1 …), when there is more than one. */
  terms?: Record<
    string,
    { grade: string | null; percent: number | null; score: number | null; scoreMax: number | null }
  >;
}
export interface Assignment {
  id: string;
  source: string;
  courseId: string | null;
  course: string;
  term: string;
  title: string;
  date: string;
  category: string | null;
  mark: string | null;
  points: number | null;
  possible: number;
  counts: boolean;
  absent: string | null;
  status: "past_due" | "graded" | "ungraded" | "absent" | "exempt" | "not_listed";
}
export interface AttendanceDay {
  date: string;
  entries: { period: string; note: string }[];
}
export interface Snapshot {
  date: string;
  pastDue: number;
  courses: Record<string, { grade: string | null; percent: number | null; score: number | null }>;
}
export interface State {
  lastUpdated: string;
  gradesAsOf: string;
  profile: { name: string; school: string; grade: number | null; source?: string; upcoming?: "classroom" | "canvas" };
  courses: Course[];
  kpis: { pastDue: number; ungraded: number };
  weekAgo: Snapshot | null;
  attendance: AttendanceDay[];
}
export interface Status {
  sources: Record<string, { lastAttempt: string; lastSuccess: string | null; error: string | null; stale: boolean }>;
}
export interface ClassItem {
  course: string;
  title: string;
  due: string | null;
  firstSeen: string;
  missing: boolean;
}
export interface ClassPost {
  course: string;
  kind: string;
  text: string;
  posted: string | null;
}
/** Google Classroom summaries; asOf is the date of the newest one. */
export interface Classroom {
  asOf: string;
  items: ClassItem[];
  posts: ClassPost[];
}
export type EventKind = "closed" | "schedule" | "event" | "activity";
/** A date from a public school calendar. end is the last day of a multi-day event. */
export interface CalEvent {
  date: string;
  end: string | null;
  time: string | null;
  title: string;
  kind: EventKind;
  source: string;
}
export interface Calendar {
  asOf: string;
  events: CalEvent[];
}
/** A plan on the family's own Google calendar. Parents only. */
export interface FamilyEvent {
  date: string;
  end: string | null;
  time: string | null;
  title: string;
}
export interface StudentData {
  state: State;
  status: Status;
  assignments: Assignment[];
  classroom: Classroom | null;
  snapshots: Snapshot[];
  calendar?: Calendar | null;
  homework?: Homework;
}
export type HomeworkStatus = "todo" | "done" | "turned_in" | "closed";
export interface HomeworkMark {
  status: Exclude<HomeworkStatus, "todo">;
  by: string;
  at: string;
}
/** What the family marked or typed in. Kept on this computer; the school never sees it. */
export interface Homework {
  marks: Record<string, HomeworkMark>;
  added: Record<string, { title: string; course: string; due: string | null; by: string }>;
}
/** Summary of a personally written school email. Parents only. */
export interface Message {
  id: string;
  student: StudentId | "both";
  summary: string;
  action: string | null;
  due: string | null;
  from: string;
  subject: string;
  received: string;
  threadId: string;
  mailbox: string;
  replied: boolean;
  events?: { date: string; time: string | null; title: string }[];
}
export type AlertKind = "homework" | "payments" | "forms" | "private";
/** Something due soon. student is null when it's for every kid. */
export interface Alert {
  id: string;
  kinds: AlertKind[];
  student: StudentId | null;
  name: string | null;
  title: string;
  note: string;
  due: string | null;
}
/** summaries is false when the family runs without an AI model. */
export interface Mail {
  summaries: boolean;
  status: Status;
  messages: Message[];
  family?: FamilyEvent[];
}
