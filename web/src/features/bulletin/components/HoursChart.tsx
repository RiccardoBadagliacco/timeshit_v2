import { useId } from "react";
import { Bar } from "./Bar";
import { formatInteger } from "../lib/format";
import type { HourRow } from "../lib/when";

interface HoursChartProps {
  rows: readonly HourRow[];
  /** "7–9: il 52% delle sedute", when the API found a peak. */
  peak: string | null;
}

export function HoursChart({ rows, peak }: HoursChartProps) {
  const headingId = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-baseline justify-between gap-2">
        <h3 id={headingId} className="m-0 text-label font-black tracking-label text-accent uppercase">
          Orari
        </h3>
        {peak && <p className="m-0 text-right text-label font-bold text-mute">{peak}</p>}
      </div>
      <ul aria-labelledby={headingId} className="m-0 flex list-none flex-col gap-1.5 p-0">
        {rows.map((row) => (
          <li key={row.key} className="grid min-h-[22px] grid-cols-[96px_minmax(0,1fr)_78px] items-center gap-2">
            <span className="text-body font-black whitespace-nowrap">{row.label}</span>
            <Bar width={row.width} tone={row.tone} />
            <span className="text-right text-small font-black whitespace-nowrap">
              {formatInteger(row.n)} <span className="text-mute">{row.percent}</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
