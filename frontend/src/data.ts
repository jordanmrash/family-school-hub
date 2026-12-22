import type { Mail, StudentData, StudentId } from "./types";

export interface Kid { firstName: string; lastName: string; nickname: string; school: string; grade: number | ""; canvas?: boolean }
export interface Settings { parents: string[]; students: Kid[]; gmail: string; summaries: boolean; summarizer?: "gemini" | "own"; familyCalendar: boolean; forwarders: string[] }
export interface School { id: string; name: string; system: string; tested: boolean }
export interface SetupState { settings: Settings | null; saved: string[]; updating: boolean; schools: School[] }
export interface Guide { id: string; title: string; needed: boolean; steps: string[]; why: string }
/** What this family still has to connect. index is the kid's place in the settings. */
export interface SetupGuide { guides: Guide[]; skyward: { id: string; name: string }[]; canvas: { id: string; name: string; index: number }[] }
export interface Hub { students: Record<StudentId, StudentData>; mail: Mail; updating: boolean }

async function call<T>(path: string, body?: object): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("The app isn’t running on this computer. Restart the computer, or start the app again."); }
  const data = await reply.json().catch(() => ({}));
  if (!reply.ok) throw new Error(data.error ?? "Something went wrong. Please try again.");
  return data as T;
}
export const getSetup = () => call<SetupState>("/api/setup");
export const getHub = () => call<Hub>("/api/data");
export const getGuide = (settings: Settings) => call<SetupGuide>("/api/guide", { settings });
export const connect = (body: object) => call("/api/connect", body);
export const finish = (settings: Settings) => call("/api/finish", { settings });
export const update = () => call("/api/update", {});
export const remove = () => call("/api/remove", { confirm: "remove" });
