import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import type { ClusterMarker } from "../lib/markers";

const MAX_SHOWN = 999;

interface ClusterBubbleProps {
  marker: ClusterMarker;
  index: number;
  onOpen: (marker: ClusterMarker) => void;
}

// Sessions that overlap at this zoom: a count that opens up when tapped. Sun-coloured when one of them is the caller's.
export function ClusterBubble({ marker, index, onOpen }: ClusterBubbleProps) {
  const count = marker.sessions.length;
  return (
    <button
      type="button"
      aria-label={marker.label}
      onClick={() => onOpen(marker)}
      className="flex size-14 cursor-pointer items-center justify-center rounded-full"
    >
      <span
        className={cn(
          "animate-pop-in flex size-11 items-center justify-center rounded-full border-3 border-ink font-display text-body leading-none text-ink shadow-press",
          marker.hasMine ? "bg-sun" : "bg-cream",
          stagger(index),
        )}
      >
        {count > MAX_SHOWN ? `${MAX_SHOWN}+` : count}
      </span>
    </button>
  );
}
