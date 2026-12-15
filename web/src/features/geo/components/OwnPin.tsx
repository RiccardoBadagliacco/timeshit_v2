import { POOP_PATH } from "@/features/wc/lib/glyphs";
import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import type { PointMarker } from "../lib/markers";

const RADIUS = 21.5;
const GLYPH = 28;

interface OwnPinProps {
  marker: PointMarker;
  index: number;
  onOpen: (marker: PointMarker) => void;
}

// The caller's own session at its exact place, drawn around the origin so the map can centre it on the point.
export function OwnPin({ marker, index, onOpen }: OwnPinProps) {
  return (
    <button
      type="button"
      aria-label={marker.label}
      aria-haspopup="dialog"
      onClick={() => onOpen(marker)}
      className="block size-16 cursor-pointer rounded-full"
    >
      <svg viewBox="-32 -32 64 64" aria-hidden="true" className="pointer-events-none block size-16 overflow-visible">
        <g className={cn("animate-pop-in origin-center [transform-box:fill-box]", stagger(index))}>
          <circle cy="4" r={RADIUS + 1.5} className="fill-ink" />
          <circle r={RADIUS} strokeWidth="3" className="fill-sun stroke-ink" />
          <g transform={`translate(${-GLYPH / 2} ${-GLYPH / 2}) scale(${GLYPH / 48})`}>
            <path d={POOP_PATH} strokeWidth="2.5" strokeLinejoin="round" className="fill-brown stroke-ink" />
          </g>
        </g>
      </svg>
    </button>
  );
}
