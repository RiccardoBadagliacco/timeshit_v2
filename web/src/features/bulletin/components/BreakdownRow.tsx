import { POOP_PATH, glyphFor } from "@/features/wc/lib/glyphs";
import { cn } from "@/lib/cn";
import type { BarRow, BreakdownStep } from "../lib/breakdown";
import { formatInteger } from "../lib/format";
import { Bar } from "./Bar";

// Pixels of the poop per size, as drawn in the design: the bigger the portion, the bigger the poop.
const SIZE_PX: Record<string, number> = { piccola: 16, media: 22, grande: 27, boss: 30 };
const SIZE_FALLBACK_PX = [16, 22, 27, 30] as const;
const DEFAULT_PX = 28;

function glyphPx(step: BreakdownStep, code: string | null, index: number): number {
  if (step !== "size" || code === null) return DEFAULT_PX;
  return SIZE_PX[code] ?? SIZE_FALLBACK_PX[Math.min(index, SIZE_FALLBACK_PX.length - 1)] ?? DEFAULT_PX;
}

interface BreakdownRowProps {
  step: BreakdownStep;
  row: BarRow;
  index: number;
}

export function BreakdownRow({ step, row, index }: BreakdownRowProps) {
  const glyph = row.code === null ? null : glyphFor(step, row.code, index);
  const px = glyphPx(step, row.code, index);
  return (
    <li className="grid min-h-[30px] grid-cols-[30px_96px_minmax(0,1fr)_76px] items-center gap-2">
      <span aria-hidden="true" className="flex size-[30px] items-end justify-center">
        <svg viewBox="0 0 48 48" width={px} height={px}>
          <path
            d={glyph?.path ?? POOP_PATH}
            className={cn("stroke-ink", glyph?.fill ?? "fill-ink-mute")}
            strokeWidth="2.5"
            strokeLinejoin="round"
            strokeLinecap="round"
          />
        </svg>
      </span>
      <span className="text-body leading-tight font-black break-words">{row.label}</span>
      <Bar width={row.width} tone={row.tone} />
      <span className="text-right text-caption font-black whitespace-nowrap">
        {formatInteger(row.n)} <span className="text-mute">{row.percent}</span>
      </span>
    </li>
  );
}
