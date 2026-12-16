import { useId } from "react";
import { Bar } from "@/features/bulletin/components/Bar";
import { STEP_TITLES, type StepKey } from "@/features/wc/lib/choices";
import type { ConfigOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { distributionRows, type DistributionRow } from "../lib/distribution";
import { formatInteger } from "../lib/format";
import type { DistributionOut, StatsOut } from "../types";
import { StatsSection } from "./StatsSection";

const STEPS = ["consistency", "size", "shape", "location"] as const satisfies readonly StepKey[];
const SHAPE_NOTE = "solo i log con la forma";

function Glyph({ row }: { row: DistributionRow }) {
  const { glyph } = row;
  const stroked = glyph.viewBox === 24;
  const px = stroked ? 22 : Math.round(glyph.size * 0.62);
  return (
    <span aria-hidden="true" className="flex size-[30px] items-end justify-center">
      <svg viewBox={`0 0 ${glyph.viewBox} ${glyph.viewBox}`} width={px} height={px}>
        <path
          d={glyph.path}
          strokeWidth={stroked ? 2 : 2.5}
          strokeLinejoin="round"
          strokeLinecap="round"
          className={cn(stroked ? "stroke-cream" : "stroke-ink", glyph.fill)}
        />
      </svg>
    </span>
  );
}

interface GroupProps {
  step: StepKey;
  items: readonly DistributionOut[];
  config: ConfigOut | undefined;
}

function Group({ step, items, config }: GroupProps) {
  const headingId = useId();
  const rows = distributionRows(step, items, config);
  if (rows.length === 0) return null;
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-2">
        <h3 id={headingId} className="m-0 text-label font-black tracking-label text-accent uppercase">
          {STEP_TITLES[step]}
        </h3>
        {step === "shape" && <p className="m-0 text-right text-label font-bold text-mute">{SHAPE_NOTE}</p>}
      </div>
      <ul aria-labelledby={headingId} className="m-0 flex list-none flex-col gap-2 p-0">
        {rows.map((row) => (
          <li key={row.code} className="grid min-h-[30px] grid-cols-[30px_100px_minmax(0,1fr)_80px] items-center gap-2">
            <Glyph row={row} />
            <span className="text-body leading-tight font-black break-words">{row.label}</span>
            <Bar width={row.width} tone={row.tone} />
            <span className="text-right text-caption font-black whitespace-nowrap">
              {formatInteger(row.count)} <span className="text-mute">{row.percent}</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

interface DistributionSectionProps {
  data: Pick<StatsOut, "consistency" | "size" | "shape" | "location">;
  config: ConfigOut | undefined;
  index: number;
}

export function DistributionSection({ data, config, index }: DistributionSectionProps) {
  return (
    <StatsSection title="Cosa esce" index={index}>
      {STEPS.map((step) => (
        <Group key={step} step={step} items={data[step]} config={config} />
      ))}
    </StatsSection>
  );
}
