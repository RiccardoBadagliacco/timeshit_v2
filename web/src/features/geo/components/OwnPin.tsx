import { POOP_PATH } from "@/features/wc/lib/glyphs";
import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import type { PinMarker } from "../lib/markers";

const RADIUS = 21.5;
const GLYPH = 28;

interface OwnPinProps {
  marker: PinMarker;
  index: number;
}

// The caller's own log, at its exact place. Position goes in a transform attribute: no inline style (CSP).
export function OwnPin({ marker, index }: OwnPinProps) {
  const badgeWidth = Math.max(24, 10 + String(marker.count).length * 8);
  return (
    <g transform={`translate(${marker.x} ${marker.y})`} role="img" aria-label={marker.label}>
      <g className={cn("animate-pop-in origin-center [transform-box:fill-box]", stagger(index))}>
        <circle cy="4" r={RADIUS + 1.5} className="fill-ink" />
        <circle r={RADIUS} strokeWidth="3" className="fill-sun stroke-ink" />
        <g transform={`translate(${-GLYPH / 2} ${-GLYPH / 2}) scale(${GLYPH / 48})`}>
          <path d={POOP_PATH} strokeWidth="2.5" strokeLinejoin="round" className="fill-brown stroke-ink" />
        </g>
        {marker.count > 1 && (
          <g transform="translate(16 -16)">
            <rect x={-badgeWidth / 2} y="-12" width={badgeWidth} height="24" rx="12" strokeWidth="2" className="fill-sky stroke-ink" />
            <text textAnchor="middle" dominantBaseline="central" className="fill-ink font-display text-[12px]">
              {marker.count}
            </text>
          </g>
        )}
      </g>
    </g>
  );
}
