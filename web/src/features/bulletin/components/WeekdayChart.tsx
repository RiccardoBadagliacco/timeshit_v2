import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import { useId } from "react";
import type { WeekdayChart as Chart } from "../lib/when";

interface WeekdayChartProps {
  chart: Chart;
}

// One SVG per bar: its height is an attribute, so no inline style is needed (style-src 'self').
export function WeekdayChart({ chart }: WeekdayChartProps) {
  const headingId = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-baseline justify-between gap-2">
        <h3 id={headingId} className="m-0 text-label font-black tracking-label text-accent uppercase">
          Giorni
        </h3>
        {chart.caption && <p className="m-0 text-right text-label font-bold text-mute">{chart.caption}</p>}
      </div>
      <div role="img" aria-label={chart.description} className="grid h-[84px] grid-cols-7 items-end gap-1.5">
        {chart.bars.map((bar, index) => (
          <div key={bar.key} className={cn("flex h-full animate-slide-up flex-col items-center justify-end gap-[3px]", stagger(index))}>
            <span className="text-label leading-none font-black">{bar.n}</span>
            <svg width="100%" height={bar.height} aria-hidden="true" className="block overflow-hidden rounded-t-[6px] rounded-b-[2px]">
              <rect width="100%" height="100%" className={bar.top ? "fill-sun" : "fill-sky"} />
            </svg>
            <span className="text-tiny leading-none font-black text-mute">{bar.letter}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
