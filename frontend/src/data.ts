import { initializeApp } from "firebase/app";
import { getAuth, GoogleAuthProvider, onAuthStateChanged, signInWithPopup, signOut, type User } from "firebase/auth";
import { collection, doc, getDoc, getDocs, getFirestore, limit, orderBy, query } from "firebase/firestore";
import type { Assignment, Calendar, Classroom, FamilyEvent, Mail, Message, Snapshot, State, Status, StudentData, StudentId } from "./types";

// Firebase Hosting serves each family's own project settings here, so one build works for every family.
// They are public identifiers, not secrets: access is controlled by the database rules.
const settings = await fetch("/__/firebase/init.json").then(r => { if (!r.ok) throw new Error("no site settings"); return r.json(); });
const app = initializeApp(settings);
const auth = getAuth(app), db = getFirestore(app);

export const watchUser = (fn: (user: User | null) => void) => onAuthStateChanged(auth, fn);
export const logIn = () => signInWithPopup(auth, new GoogleAuthProvider());
export const logOut = () => signOut(auth);

async function load(id: StudentId): Promise<StudentData | null> {
    const [state, status, classroom, calendar, snapshots, work] = await Promise.all([
      getDoc(doc(db, "students", id, "meta", "current_state")), getDoc(doc(db, "students", id, "meta", "sync_status")),
      getDoc(doc(db, "students", id, "meta", "classroom")), getDoc(doc(db, "students", id, "meta", "calendar")),
      getDocs(query(collection(db, "students", id, "daily_snapshots"), orderBy("date", "desc"), limit(31))), getDocs(collection(db, "students", id, "assignments"))]);
    if (!state.exists()) return null;
    return { state: state.data() as State, status: (status.data() ?? { sources: {} }) as Status,
      classroom: (classroom.data() ?? null) as Classroom | null, calendar: (calendar.data() ?? null) as Calendar | null, snapshots: snapshots.docs.map(d => d.data() as Snapshot), assignments: work.docs.map(d => ({ id: d.id, ...d.data() }) as Assignment) };
}

/** Parents only: summaries of teacher email, and the family calendar. */
async function loadMail(summaries: boolean): Promise<Mail> {
  const [status, messages, family] = await Promise.all([getDoc(doc(db, "parents", "inbox", "meta", "sync_status")), getDocs(collection(db, "parents", "inbox", "messages")),
    getDoc(doc(db, "parents", "inbox", "meta", "family_calendar"))]);
  return { summaries, status: (status.data() ?? { sources: {} }) as Status, messages: messages.docs.map(d => ({ id: d.id, ...d.data() }) as Message),
    ...(family.exists() && { family: (family.data().events ?? []) as FamilyEvent[] }) };
}

/** Everything this person may read; null if they may not. No students means the first update hasn't finished. */
export async function loadAll(): Promise<{ students: Record<StudentId, StudentData>; mail: Mail } | null> {
  let household;
  try { household = (await getDoc(doc(db, "parents", "inbox", "meta", "household"))).data(); } catch (error) {
    if ((error as { code?: string }).code === "permission-denied") return null;
    throw error;
  }
  const ids = (household?.students ?? []) as StudentId[];
  const [mail, ...loaded] = await Promise.all([loadMail(household?.summaries === true), ...ids.map(load)]);
  return { mail, students: Object.fromEntries(ids.flatMap((id, i) => loaded[i] ? [[id, loaded[i]!]] : [])) };
}

/** A kid link's copy of one student's own data (see sync/share.py), without signing in. */
export async function loadShared(key: string): Promise<{ id: StudentId; data: StudentData } | null> {
  const copy = await getDoc(doc(db, "shared", key)).catch(() => null);
  if (!copy?.exists()) return null;
  const c = copy.data();
  return { id: c.student as StudentId, data: { state: c.state, status: c.status ?? { sources: {} }, classroom: c.classroom ?? null, calendar: c.calendar ?? null, snapshots: c.snapshots ?? [], assignments: c.assignments ?? [] } };
}
