import { describe, expect, it } from "vitest";
import { groups, homework, stillMissing, summary } from "./homework";
import type { Assignment, ClassItem, Course, Homework, StudentData } from "./types";

const now = new Date("2027-01-04T15:00:00-06:00"); // a Monday
const course = { courseId: "c", name: "ART", term: "Q2", categories: [] } as unknown as Course;
const work = (o: Partial<Assignment>): Assignment => ({
  id: "a1",
  source: "s",
  courseId: "c",
  course: "ART",
  term: "Q2",
  title: "Poster",
  date: "2026-12-22",
  category: null,
  mark: null,
  points: null,
  possible: 10,
  counts: true,
  absent: null,
  status: "past_due",
  ...o,
});
const item = (o: Partial<ClassItem>): ClassItem => ({
  course: "Geometry",
  title: "Circles",
  due: "2027-01-05",
  firstSeen: "2027-01-01",
  missing: false,
  ...o,
});
const mark = (status: "done" | "turned_in" | "closed", at = "2027-01-04") => ({ status, by: "Ava", at });
const data = (assignments: Assignment[], items: ClassItem[], hw: Partial<Homework> = {}) =>
  ({
    state: { profile: { source: "Skyward", upcoming: "classroom" }, courses: [course] },
    assignments,
    classroom: { asOf: "2027-01-04", items, posts: [] },
    homework: { marks: {}, added: {}, ...hw },
  }) as unknown as StudentData;
const names = (d: StudentData) => homework(d, now).map(i => i.title);
const sorted = (d: StudentData) => groups(homework(d, now), now).map(g => [g.name, g.items.map(i => i.title)]);

describe("homework", () => {
  it("lists missing school work, upcoming work and what was typed in", () => {
    const list = homework(
      data([work({})], [item({})], {
        added: { x: { title: "Study", course: "Spanish 2", due: "2027-01-06", by: "Ava" } },
      }),
      now,
    );
    expect(list).toEqual([
      {
        key: "a1",
        title: "Poster",
        course: "Art",
        due: "2026-12-22",
        source: "Skyward",
        missing: true,
        status: "todo",
        by: null,
        added: null,
      },
      {
        key: "c:Geometry:Circles:2027-01-05",
        title: "Circles",
        course: "Geometry",
        due: "2027-01-05",
        source: "Classroom",
        missing: false,
        status: "todo",
        by: null,
        added: null,
      },
      {
        key: "h:x",
        title: "Study",
        course: "Spanish 2",
        due: "2027-01-06",
        source: "Added by Ava",
        missing: false,
        status: "todo",
        by: null,
        added: "x",
      },
    ]);
  });
  it("works before anything was ever marked, and without Classroom", () =>
    expect(names({ ...data([work({})], []), homework: undefined, classroom: null } as unknown as StudentData)).toEqual([
      "Poster",
    ]));
  it("leaves out graded work and earlier terms, even when marked", () =>
    expect(
      names(
        data(
          [work({ id: "g", status: "graded" }), work({ id: "n", status: "not_listed" }), work({ id: "o", term: "Q1" })],
          [],
          { marks: { g: mark("turned_in"), n: mark("turned_in") } },
        ),
      ),
    ).toEqual([]));
  it("keeps marked work that the school now shows as not graded yet", () => {
    const u = work({ id: "u", status: "ungraded" });
    expect([names(data([u], [])), names(data([u], [], { marks: { u: mark("turned_in") } }))]).toEqual([[], ["Poster"]]);
  });
  it("shows a Classroom item marked missing once, not again when the school lists it too", () => {
    const late = item({ title: "poster ", due: "2026-12-22", missing: true });
    expect([names(data([], [late])), names(data([work({})], [late]))]).toEqual([["poster "], ["Poster"]]);
  });
  it("keeps handled work for two weeks after it was due, then lets it go", () => {
    const old = item({ due: "2026-12-30" }),
      key = "c:Geometry:Circles:2026-12-30",
      older = item({ due: "2026-12-20" });
    expect(names(data([], [old]))).toEqual([]);
    expect(names(data([], [old], { marks: { [key]: mark("done") } }))).toEqual(["Circles"]);
    expect(names(data([], [older], { marks: { "c:Geometry:Circles:2026-12-20": mark("done") } }))).toEqual([]);
  });
  it("keeps typed-in work that is past due until someone handles it", () => {
    const added = { x: { title: "Study", course: "", due: "2026-12-01", by: "a parent" } };
    expect([names(data([], [], { added })), names(data([], [], { added, marks: { "h:x": mark("done") } }))]).toEqual([
      ["Study"],
      [],
    ]);
  });
  it("lets typed-in work without a date go two weeks after it was handled", () => {
    const added = { x: { title: "Study", course: "", due: null, by: "a parent" } };
    expect([
      names(data([], [], { added, marks: { "h:x": mark("done") } })),
      names(data([], [], { added, marks: { "h:x": mark("done", "2026-12-20") } })),
    ]).toEqual([["Study"], []]);
  });
});

describe("groups", () => {
  it("sorts by what needs doing first and leaves out empty groups", () => {
    const items = [
      item({ title: "today", due: "2027-01-04" }),
      item({ title: "friday", due: "2027-01-08" }),
      item({ title: "none", due: null }),
      item({ title: "tomorrow" }),
      item({ title: "wednesday", due: "2027-01-06" }),
    ];
    expect(sorted(data([work({})], items))).toEqual([
      ["Past due", ["Poster"]],
      ["Due today", ["today"]],
      ["Due tomorrow", ["tomorrow"]],
      ["Coming up", ["wednesday", "friday", "none"]],
    ]);
  });
  it("moves handled work to its own groups", () => {
    const marks = { a: mark("done"), b: mark("turned_in"), c: mark("closed") };
    expect(
      sorted(
        data([work({ id: "a", title: "A" }), work({ id: "b", title: "B" }), work({ id: "c", title: "C" })], [], {
          marks,
        }),
      ),
    ).toEqual([
      ["Done", ["A"]],
      ["Turned in, awaiting grade", ["B"]],
      ["Can’t be turned in anymore", ["C"]],
    ]);
  });
  it("lists a missing item due today or tomorrow once, as past due", () => {
    const d = data([work({ title: "A", date: "2027-01-04" })], [item({ title: "B", missing: true })]);
    expect(sorted(d)).toEqual([["Past due", ["A", "B"]]]);
  });
  it("counts a missing item without a date as past due", () =>
    expect(sorted(data([], [item({ due: null, missing: true })]))[0][0]).toBe("Past due"));
});

describe("summary", () => {
  const say = (d: StudentData) => summary(homework(d, now), now);
  it("counts what is left", () => expect(say(data([work({})], [item({})]))).toBe("2 to do, 1 past due"));
  it("leaves out past due when there is none", () => expect(say(data([], [item({})]))).toBe("1 to do"));
  it("says when everything is handled", () =>
    expect(say(data([work({})], [], { marks: { a1: mark("turned_in") } }))).toBe("Nothing left to do"));
});

describe("stillMissing", () => {
  it("leaves out work that was turned in or can't be, but not work that is only done", () => {
    const all = ["a", "b", "c", "d"].map(id => work({ id }));
    expect(
      stillMissing(all, { marks: { a: mark("turned_in"), b: mark("closed"), c: mark("done") }, added: {} }).map(
        a => a.id,
      ),
    ).toEqual(["c", "d"]);
    expect(stillMissing(all, undefined)).toHaveLength(4);
  });
  it("never hides graded work", () =>
    expect(
      stillMissing([work({ id: "a", status: "graded" })], { marks: { a: mark("closed") }, added: {} }),
    ).toHaveLength(1));
});
