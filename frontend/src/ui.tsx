import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

export type Tone = "accent" | "positive" | "danger" | "warning";
export const Pill = ({ tone, children }: { tone: Tone; children: ReactNode }) => (
  <span className={`pill ${tone}`}>{children}</span>
);
export const IconBox = ({ icon: Icon, tone }: { icon: LucideIcon; tone: Tone }) => (
  <span className={`${tone} w-8 h-8 rounded-lg flex items-center justify-center shrink-0`}>
    <Icon className="w-4 h-4" aria-hidden />
  </span>
);
export const Source = ({ name }: { name: string }) => (
  <span className="muted text-xs font-medium shrink-0">{name}</span>
);

export function Card({
  title,
  note,
  aside,
  children,
  className = "",
}: {
  title: string;
  note?: string;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`card p-5 sm:p-6 ${className}`}>
      <div className="flex items-start justify-between gap-3 mb-4">
        <div className="min-w-0">
          <h2 className="display text-lg font-bold leading-snug">{title}</h2>
          {note && <p className="muted text-xs mt-0.5">{note}</p>}
        </div>
        {aside}
      </div>
      {children}
    </section>
  );
}
export const CardButton = ({ onClick, children }: { onClick: () => void; children: ReactNode }) => (
  <button onClick={onClick} className="accent text-xs font-semibold px-3 min-h-9 rounded-lg shrink-0">
    {children}
  </button>
);
export const Empty = ({ children }: { children: ReactNode }) => (
  <p className="subtle secondary p-4 text-sm">{children}</p>
);
export const color = (i: number) => `var(--s${(i % 6) + 1})`;
