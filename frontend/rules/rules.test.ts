import { assertFails, assertSucceeds, initializeTestEnvironment, type RulesTestEnvironment } from "@firebase/rules-unit-testing";
import { collection, deleteDoc, doc, getDoc, getDocs, setDoc } from "firebase/firestore";
import { readFileSync } from "node:fs";
import { afterAll, beforeAll, describe, it } from "vitest";

let env: RulesTestEnvironment;
const PATHS = ["students/ava/meta/current_state", "students/ben/meta/current_state", "students/ava/assignments/a", "parents/inbox/messages/m", "ingest_log/x"];
const KID = "shared/k3yThatIsLongAndRandom0123456789abcdefgh";
const user = (email: string, email_verified = true) => env.authenticatedContext(email, { email, email_verified }).firestore();

beforeAll(async () => {
  env = await initializeTestEnvironment({ projectId: "demo-rules", firestore: { rules: readFileSync(new URL("../../build/firestore.rules", import.meta.url), "utf8") } });
  await env.withSecurityRulesDisabled(async c => { for (const p of [...PATHS, KID]) await setDoc(doc(c.firestore(), p), { x: 1 }); });
});
afterAll(() => env.cleanup());

describe("parents", () => {
  for (const email of ["pat.doe@example.com", "kim@example.com", "Pat.Doe@Example.com"])
    it(`${email} reads both kids and the parents' inbox`, async () => {
      for (const p of PATHS.slice(0, 4)) await assertSucceeds(getDoc(doc(user(email), p)));
      await assertSucceeds(getDocs(collection(user(email), "students/ava/assignments")));
    });
  it("cannot change or delete anything", async () => {
    for (const p of PATHS) {
      await assertFails(setDoc(doc(user("pat.doe@example.com"), p), { x: 2 }));
      await assertFails(deleteDoc(doc(user("pat.doe@example.com"), p)));
    }
  });
  it("cannot read internal records", () => assertFails(getDoc(doc(user("pat.doe@example.com"), "ingest_log/x"))));
});

describe("everyone else is refused everything", () => {
  const others: [string, () => ReturnType<typeof user>][] = [
    ["signed out", () => env.unauthenticatedContext().firestore() as ReturnType<typeof user>],
    ["a stranger", () => user("stranger@example.com")],
    ["a lookalike address", () => user("pat.doe@example.com.evil.com")],
    ["a parent's address that isn't verified", () => user("pat.doe@example.com", false)],
    ["an account with no email", () => env.authenticatedContext("anon").firestore() as ReturnType<typeof user>],
  ];
  for (const [name, db] of others) it(name, async () => {
    for (const p of PATHS) { await assertFails(getDoc(doc(db(), p))); await assertFails(setDoc(doc(db(), p), { x: 2 })); }
    await assertFails(getDocs(collection(db(), "students/ava/assignments")));
  });
});

describe("kid links", () => {
  const anyone = () => env.unauthenticatedContext().firestore() as ReturnType<typeof user>;
  it("anyone holding the exact key can read that one copy", () => assertSucceeds(getDoc(doc(anyone(), KID))));
  it("nobody can list the copies to find keys", async () => {
    await assertFails(getDocs(collection(anyone(), "shared")));
    await assertFails(getDocs(collection(user("pat.doe@example.com"), "shared")));
  });
  it("nobody can change, add or delete a copy from the web", async () => {
    for (const db of [anyone(), user("pat.doe@example.com")]) {
      await assertFails(setDoc(doc(db, KID), { x: 2 }));
      await assertFails(setDoc(doc(db, "shared/new"), { x: 2 }));
      await assertFails(deleteDoc(doc(db, KID)));
    }
  });
  it("a kid link opens nothing else", async () => {
    for (const p of PATHS) await assertFails(getDoc(doc(anyone(), p)));
  });
});
