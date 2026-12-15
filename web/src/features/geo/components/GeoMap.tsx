import type { ReactNode } from "react";
import { MAP_HEIGHT, MAP_WIDTH } from "../lib/projection";
import type { Markers } from "../lib/markers";
import type { GeoScope } from "../types";
import { GroupBubble } from "./GroupBubble";
import { MapBackdrop } from "./MapBackdrop";
import { OwnPin } from "./OwnPin";
import { ScopeToggle } from "./ScopeToggle";

const LABEL = "m-0 rounded-chip border-2 border-line bg-surface px-2.5 py-1.5 text-label font-black tracking-badge text-mute";

function scopeNote(scope: GeoScope, cellSizeM: number | null): string {
  if (scope === "mine") return "SOLO I TUOI LOG";
  return cellSizeM === null ? "GRUPPO A ZONE" : `GRUPPO A ZONE DA ~${cellSizeM} M`;
}

interface GeoMapProps {
  scope: GeoScope;
  onScope: (scope: GeoScope) => void;
  markers: Markers;
  /** Size of the grid the group is drawn on, when the group is on the map. */
  cellSizeM: number | null;
  /** The season's year when it is closed, to say so on the map. */
  archiveYear: number | null;
  /** Replaces the markers: the loading skeleton, the empty state or the error. */
  overlay?: ReactNode;
}

// The frame never changes size or content-driven height: the map, its toggle and every state share one box, so nothing jumps.
export function GeoMap({ scope, onScope, markers, cellSizeM, archiveYear, overlay }: GeoMapProps) {
  return (
    <section
      aria-label="Mappa dei log"
      className="relative min-h-[480px] flex-1 overflow-hidden rounded-card border-2 border-line bg-map-bg shadow-card"
    >
      <MapBackdrop />
      {!overlay && (
        <svg
          viewBox={`0 0 ${MAP_WIDTH} ${MAP_HEIGHT}`}
          preserveAspectRatio="xMidYMid meet"
          role="group"
          aria-label="Posizioni"
          className="absolute inset-0 size-full"
        >
          {markers.bubbles.map((bubble, index) => (
            <GroupBubble key={bubble.key} marker={bubble} index={index} />
          ))}
          {markers.pins.map((pin, index) => (
            <OwnPin key={pin.key} marker={pin} index={index} />
          ))}
        </svg>
      )}
      <div className="pointer-events-none absolute inset-x-3 top-3 flex items-start justify-between gap-2">
        <p className={LABEL}>{scopeNote(scope, cellSizeM)}</p>
        {archiveYear !== null && <p className={LABEL}>ARCHIVIO {archiveYear}</p>}
      </div>
      {overlay}
      <ScopeToggle value={scope} onChange={onScope} />
    </section>
  );
}
