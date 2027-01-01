import type { Alert, Mail, Homework, StudentData, StudentId } from "./types";
import type { AlertChoices, Updates } from "./logic";

export interface Kid {
  firstName: string;
  lastName: string;
  nickname: string;
  school: string;
  grade: number | "";
  canvas?: boolean;
}
export interface Settings {
  parents: string[];
  students: Kid[];
  gmail: string;
  summaries: boolean;
  summarizer?: "gemini" | "own" | "builtin";
  familyCalendar: boolean;
  forwarders: string[];
  updates?: Updates;
  alerts?: Partial<AlertChoices>;
}
export interface School {
  id: string;
  name: string;
  system: string;
  tested: boolean;
}
export interface SetupState {
  settings: Settings | null;
  saved: string[];
  updating: boolean;
  builtin: boolean;
  schools: School[];
}
export interface Guide {
  id: string;
  title: string;
  needed: boolean;
  steps: string[];
  why: string;
  site: string;
  link: string;
}
/** What this family still has to connect. index is the kid's place in the settings. */
export interface SetupGuide {
  guides: Guide[];
  skyward: { id: string; name: string }[];
  canvas: { id: string; name: string; index: number }[];
}
/** What this computer has, and the one AI setup that should suit it, if any. */
export interface Hardware {
  computer: string;
  fits: boolean;
  model: string | null;
  size: number | null;
  reason: string;
  running: boolean;
  ready: boolean;
  programs: AiProgram[];
}
export interface AiProgram {
  name: string;
  address: string;
  running: boolean;
  locked: boolean;
  models: string[];
}
export interface Hub {
  students: Record<StudentId, StudentData>;
  mail: Mail;
  updating: boolean;
  progress: { done: number; total: number } | null;
  updates: Updates;
  checklist: Checklist;
  problems: { source: string; text: string }[];
  waiting: { id: string; name: string; text: string }[];
  alerts: Alert[];
  view: { student: StudentId | null; pin: boolean };
}
/** The school emails to turn on, which are done, and whether the family has put the list away. */
export interface Checklist {
  guides: Guide[];
  done: string[];
  hidden: boolean;
}

async function call<T>(path: string, body?: object): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(
      path,
      body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) },
    );
  } catch {
    throw new Error("The app isn’t running on this computer. Restart the computer, or start the app again.");
  }
  const data = await reply.json().catch(() => ({}));
  if (!reply.ok) throw new Error(data.error ?? "Something went wrong. Please try again.");
  return data as T;
}
export const getSetup = () => call<SetupState>("/api/setup");
export const getHub = () => call<Hub>("/api/data");
export const getGuide = (settings: Settings) => call<SetupGuide>("/api/guide", { settings });
export const checkHardware = () => call<Hardware>("/api/hardware");
export const connect = (body: object) => call("/api/connect", body);
export const finish = (settings: Settings) => call("/api/finish", { settings });
export const update = () => call("/api/update", {});
export const chooseUpdates = (updates: Updates) => call("/api/updates", { updates });
export const saveChecklist = (done: string[], hidden: boolean) => call("/api/checklist", { done, hidden });
export interface HomeworkReply {
  homework: Homework;
  alerts: Alert[];
}
/** back is when a put-off alert is shown again. */
export const answerAlert = (id: string, action: "dismiss" | "later") =>
  call<{ alerts: Alert[]; back: string | null }>("/api/alerts", { id, action });
export const markHomework = (student: StudentId, key: string, status: string) =>
  call<HomeworkReply>("/api/homework", { student, key, status });
export const addHomework = (student: StudentId, body: { title: string; course: string; due: string | null }) =>
  call<HomeworkReply>("/api/homework/add", { student, ...body });
export const removeHomework = (student: StudentId, id: string) =>
  call<HomeworkReply>("/api/homework/remove", { student, id });
export const showStudent = (student: StudentId) => call("/api/view", { student });
export const leaveStudent = (pin?: string) => call("/api/view", pin ? { pin } : {});
export const savePin = (pin: string | null) => call("/api/pin", { pin });
export const remove = () => call("/api/remove", { confirm: "remove" });
