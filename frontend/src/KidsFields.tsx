import { useState } from "react";
import type { Kid, School, Settings } from "./data";
import { box, Field } from "./forms";

const NEW_KID: Kid = { firstName: "", lastName: "", nickname: "", school: "", grade: "" };
const MAX_KIDS = 8;

/** Parents, and each kid's name, grade and school. */
export function KidsFields({
  settings,
  change,
  editKid,
  schools,
}: {
  settings: Settings;
  change: (part: Partial<Settings>) => void;
  editKid: (i: number, part: Partial<Kid>) => void;
  schools: School[];
}) {
  const [parents, setParents] = useState(settings.parents.join(", ")); // as typed, so a comma can be typed
  const kids = settings.students;
  return (
    <>
      <Field
        label="Parents’ first names"
        hint="Separate two names with a comma."
        value={parents}
        required
        onChange={e => {
          setParents(e.target.value);
          change({
            parents: e.target.value
              .split(",")
              .map(p => p.trim())
              .filter(Boolean),
          });
        }}
      />
      <label className="block space-y-1">
        <span className="text-sm font-semibold">How many kids?</span>
        <select
          className={box}
          value={kids.length}
          onChange={e =>
            change({
              students: Array.from(
                { length: Number(e.target.value) },
                (_, i) => kids[i] ?? { ...NEW_KID, lastName: kids[0]?.lastName ?? "" },
              ),
            })
          }
        >
          {Array.from({ length: MAX_KIDS }, (_, i) => (
            <option key={i} value={i + 1}>
              {i + 1}
            </option>
          ))}
        </select>
      </label>
      {kids.map((k, i) => {
        const school = schools.find(s => s.id === k.school);
        return (
          <fieldset key={i} className="border-t border-slate-400/30 pt-5 space-y-4">
            <legend className="sr-only">Kid {i + 1}</legend>
            <p className="font-bold">Kid {i + 1}</p>
            <div className="grid sm:grid-cols-2 gap-4">
              <Field
                label="First name at school"
                hint="Exactly as on school reports."
                value={k.firstName}
                onChange={e => editKid(i, { firstName: e.target.value })}
                required
              />
              <Field
                label="Last name"
                value={k.lastName}
                onChange={e => editKid(i, { lastName: e.target.value })}
                required
              />
              <Field
                label="Nickname (optional)"
                value={k.nickname}
                onChange={e => editKid(i, { nickname: e.target.value })}
              />
              <label className="block space-y-1">
                <span className="text-sm font-semibold">Grade</span>
                <select
                  className={box}
                  required
                  value={k.grade}
                  onChange={e => editKid(i, { grade: e.target.value === "" ? "" : Number(e.target.value) })}
                >
                  <option value="">Choose</option>
                  <option value={0}>Kindergarten</option>
                  {Array.from({ length: 12 }, (_, g) => (
                    <option key={g} value={g + 1}>
                      {g + 1}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <label className="block space-y-1">
              <span className="text-sm font-semibold">School</span>
              <select className={box} required value={k.school} onChange={e => editKid(i, { school: e.target.value })}>
                <option value="">Choose</option>
                {schools.map(s => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
              {school && !school.tested && (
                <span className="block text-xs muted">
                  This school uses the same system as others that work, but its reports haven’t been tried yet.
                </span>
              )}
            </label>
          </fieldset>
        );
      })}
    </>
  );
}
