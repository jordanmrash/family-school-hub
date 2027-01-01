import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { day } from "./logic";

export interface Series {
  name: string;
  color: string;
  values: (number | null)[];
}
const HEIGHT = 224,
  TOP = 12,
  BOTTOM = 26,
  LEFT = 42,
  RIGHT = 14;

/** Lines over dates, with a crosshair readout, keyboard arrows and a table of the same numbers. */
export function LineChart({
  dates,
  series,
  unit = "",
  fromZero = false,
  label,
}: {
  dates: string[];
  series: Series[];
  unit?: string;
  fromZero?: boolean;
  label: string;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600),
    [at, setAt] = useState<number | null>(null),
    [only, setOnly] = useState<string | null>(null);
  useEffect(() => {
    const watch = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    watch.observe(box.current!);
    return () => watch.disconnect();
  }, []);

  const shown = series.filter(s => !only || s.name === only),
    all = shown.flatMap(s => s.values).filter(v => v !== null);
  const low = fromZero ? 0 : Math.min(...all),
    high = Math.max(...all);
  const step = [1, 2, 5, 10, 20, 25, 50].find(s => (high - low) / s <= 4) ?? 100;
  const min = fromZero ? 0 : Math.max(0, Math.floor((low - step / 2) / step) * step);
  const top = Math.max(min + step, Math.ceil((high + step / 4) / step) * step),
    max = unit === "%" && high <= 100 ? Math.min(100, top) : top;
  const times = dates.map(d => Date.parse(d)),
    span = times[times.length - 1] - times[0] || 1;
  const x = (i: number) => LEFT + ((times[i] - times[0]) / span) * (width - LEFT - RIGHT);
  const y = (v: number) => TOP + ((max - v) / (max - min)) * (HEIGHT - TOP - BOTTOM);
  const path = (values: (number | null)[]) =>
    values.map((v, i) => (v === null ? "" : `${i && values[i - 1] !== null ? "L" : "M"}${x(i)},${y(v)}`)).join("");
  const ticks = Array.from({ length: Math.floor((max - min) / step) + 1 }, (_, i) => min + i * step);
  const every = Math.max(1, Math.ceil(dates.length / Math.max(2, Math.floor((width - LEFT) / 80))));
  const move = (e: PointerEvent) => {
    const px = e.clientX - box.current!.getBoundingClientRect().left;
    setAt(dates.reduce((best, _, i) => (Math.abs(x(i) - px) < Math.abs(x(best) - px) ? i : best), 0));
  };
  const key = (e: KeyboardEvent) => {
    const by = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (by) {
      e.preventDefault();
      setAt(Math.min(dates.length - 1, Math.max(0, (at ?? dates.length) + by)));
    }
  };
  return (
    <div>
      <div
        ref={box}
        className="relative"
        tabIndex={0}
        role="group"
        aria-label={`${label}. Use the left and right arrow keys to read each day.`}
        onPointerMove={move}
        onPointerDown={move}
        onPointerLeave={() => setAt(null)}
        onKeyDown={key}
        onBlur={() => setAt(null)}
      >
        <svg width={width} height={HEIGHT} aria-hidden className="block">
          {ticks.map(t => (
            <g key={t}>
              <line x1={LEFT} x2={width - RIGHT} y1={y(t)} y2={y(t)} stroke="var(--border-subtle)" />
              <text x={LEFT - 8} y={y(t) + 4} textAnchor="end" fontSize="11" fill="var(--text-muted)">
                {t}
                {unit}
              </text>
            </g>
          ))}
          {dates.map(
            (d, i) =>
              (dates.length - 1 - i) % every === 0 && (
                <text
                  key={d}
                  x={x(i)}
                  y={HEIGHT - 6}
                  fontSize="11"
                  fill="var(--text-muted)"
                  textAnchor={i === 0 ? "start" : i === dates.length - 1 ? "end" : "middle"}
                >
                  {day(d)}
                </text>
              ),
          )}
          {at !== null && <line x1={x(at)} x2={x(at)} y1={TOP} y2={HEIGHT - BOTTOM} stroke="var(--text-muted)" />}
          {shown.length === 1 && shown[0].values.every(v => v !== null) && (
            <path
              d={`${path(shown[0].values)}L${x(dates.length - 1)},${y(min)}L${x(0)},${y(min)}Z`}
              fill={shown[0].color}
              opacity=".1"
            />
          )}
          {shown.map(s => (
            <g key={s.name}>
              <path
                d={path(s.values)}
                fill="none"
                stroke={s.color}
                strokeWidth="2"
                strokeLinejoin="round"
                strokeLinecap="round"
              />
              {s.values.map(
                (v, i) =>
                  v !== null &&
                  (i === s.values.length - 1 || i === at || dates.length < 8) && (
                    <circle
                      key={i}
                      cx={x(i)}
                      cy={y(v)}
                      r="4.5"
                      fill={s.color}
                      stroke="var(--surface)"
                      strokeWidth="2"
                    />
                  ),
              )}
            </g>
          ))}
        </svg>
        {at !== null && (
          <div
            role="status"
            className="absolute top-0 z-10 pointer-events-none rounded-lg px-3 py-2 text-xs shadow-lg"
            style={{
              background: "var(--surface)",
              border: "1px solid var(--border-subtle)",
              ...(x(at) > width / 2 ? { right: width - x(at) + 10 } : { left: x(at) + 10 }),
            }}
          >
            <p className="muted mb-1">{day(dates[at], "long")}</p>
            {shown.map(s => (
              <p key={s.name} className="flex items-center gap-2">
                <span className="w-3 h-0.5" style={{ background: s.color }} />
                <strong>{s.values[at] === null ? "–" : `${s.values[at]}${unit}`}</strong>
                <span className="secondary">{s.name}</span>
              </p>
            ))}
          </div>
        )}
      </div>
      {series.length > 1 && (
        <div className="flex flex-wrap gap-x-4 mt-2">
          {series.map(s => (
            <button
              key={s.name}
              aria-pressed={only === s.name}
              onClick={() => setOnly(only === s.name ? null : s.name)}
              className={`flex items-center gap-1.5 text-xs min-h-8 secondary ${only && only !== s.name ? "opacity-50" : ""}`}
            >
              <span className="w-3.5 h-0.5" style={{ background: s.color }} />
              {s.name}
            </button>
          ))}
        </div>
      )}
      <details className="mt-2 text-xs">
        <summary className="muted min-h-8 flex items-center">Show the numbers</summary>
        <div className="overflow-x-auto">
          <table className="w-full text-left tabular-nums">
            <thead>
              <tr className="muted">
                <th className="py-1 pr-3 font-medium">Date</th>
                {series.map(s => (
                  <th key={s.name} className="py-1 pr-3 font-medium">
                    {s.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {dates.map((d, i) => (
                <tr key={d} className="border-t row-line">
                  <th className="py-1 pr-3 font-normal whitespace-nowrap">{day(d)}</th>
                  {series.map(s => (
                    <td key={s.name} className="py-1 pr-3">
                      {s.values[i] === null ? "–" : `${s.values[i]}${unit}`}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
