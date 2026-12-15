import { useId } from "react";
import { STEP_TITLES } from "@/features/wc/lib/choices";
import type { BarRow, BreakdownStep } from "../lib/breakdown";
import { BreakdownRow } from "./BreakdownRow";

interface BreakdownGroupProps {
  step: BreakdownStep;
  rows: readonly BarRow[];
  note: string | null;
}

export function BreakdownGroup({ step, rows, note }: BreakdownGroupProps) {
  const headingId = useId();
  if (rows.length === 0) return null;
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-baseline justify-between gap-2">
        <h3 id={headingId} className="m-0 text-label font-black tracking-label text-accent uppercase">
          {STEP_TITLES[step]}
        </h3>
        {note && <p className="m-0 text-right text-label font-bold text-mute">{note}</p>}
      </div>
      <ul aria-labelledby={headingId} className="m-0 flex list-none flex-col gap-1.5 p-0">
        {rows.map((row, index) => (
          <BreakdownRow key={row.key} step={step} row={row} index={index} />
        ))}
      </ul>
    </div>
  );
}
