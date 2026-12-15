import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import type { BubbleMarker } from "../lib/markers";

const MAX_SHOWN = 999;

interface GroupBubbleProps {
  marker: BubbleMarker;
  index: number;
}

// Others are an area with a head count, never a person: the dashed ring says "somewhere around here".
export function GroupBubble({ marker, index }: GroupBubbleProps) {
  const { radius, count } = marker;
  return (
    <svg viewBox="-40 -40 80 80" role="img" aria-label={marker.label} className="pointer-events-none block size-20 overflow-visible">
      <g className={cn("animate-pop-in origin-center [transform-box:fill-box]", stagger(index))}>
        <circle r={radius + 7} fill="none" strokeWidth="2" strokeDasharray="4 5" className="stroke-sky" />
        <circle cy="4" r={radius} className="fill-ink" />
        <circle r={radius - 1.5} strokeWidth="3" className="fill-cream stroke-ink" />
        <text textAnchor="middle" dominantBaseline="central" className="fill-ink font-display text-[14px]">
          {count > MAX_SHOWN ? `${MAX_SHOWN}+` : count}
        </text>
      </g>
    </svg>
  );
}
