import { useEffect, useState } from "react";
import { getGuide, type Kid, type Settings, type SetupGuide, type SetupState } from "./data";
import { ALERTS_ON, kidsReady } from "./logic";

const fresh = (builtin: boolean): Settings => ({
  parents: [],
  students: [{ firstName: "", lastName: "", nickname: "", school: "", grade: "" }],
  gmail: "",
  familyCalendar: false,
  forwarders: [],
  updates: "twice",
  alerts: ALERTS_ON,
  ...(builtin ? { summaries: true, summarizer: "builtin" as const } : { summaries: false }),
});

const trimmed = (s: Settings): Settings => ({
  ...s,
  students: s.students.map(k => ({
    ...k,
    firstName: k.firstName.trim(),
    lastName: k.lastName.trim(),
    nickname: (k.nickname ?? "").trim(),
  })),
});

/** The family's settings while they're being changed. Anything the page doesn't show is kept as it was. */
export function useFamily(state: SetupState) {
  const [draft, setDraft] = useState<Settings>(state.settings ?? fresh(state.builtin));
  const [saved, setSaved] = useState(new Set(state.saved));
  const [guide, setGuide] = useState<SetupGuide | null>(null),
    [problem, setProblem] = useState("");
  const settings = trimmed(draft),
    ready = kidsReady(settings);
  const kids = JSON.stringify([
    settings.parents,
    settings.students.map(k => [k.firstName, k.lastName, k.nickname, k.school, k.grade]),
  ]);

  // Which school sites these kids need. The app decides, so ask again when a kid changes.
  // biome-ignore lint/correctness/useExhaustiveDependencies: `kids` says when these settings really changed
  useEffect(() => {
    if (!ready || !settings.gmail) {
      setGuide(null);
      return;
    }
    let old = false;
    const t = setTimeout(
      () =>
        getGuide(settings).then(
          g => {
            if (!old) {
              setGuide(g);
              setProblem("");
            }
          },
          e => {
            if (!old) {
              setGuide(null);
              setProblem(e.message);
            }
          },
        ),
      200,
    );
    return () => {
      old = true;
      clearTimeout(t);
    };
  }, [kids, ready, settings.gmail]);

  return {
    settings,
    saved,
    guide,
    ready,
    problem,
    draft, // as typed, with its spaces
    change: (part: Partial<Settings>) => setDraft(d => ({ ...d, ...part })),
    editKid: (i: number, part: Partial<Kid>) =>
      setDraft(d => ({ ...d, students: d.students.map((k, n) => (n === i ? { ...k, ...part } : k)) })),
    keep: (name: string) => setSaved(s => new Set(s).add(name)),
  };
}
