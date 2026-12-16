"use client";

import dynamic from "next/dynamic";
import type { ReactNode } from "react";
import type { ConfigOut } from "@/lib/api/types";
import { describeSessions, type Session } from "../lib/markers";
import type { GeoScope } from "../types";
import { ScopeToggle } from "./ScopeToggle";

// MapLibre is large and only this screen needs it: it is fetched when the map is first shown, not with the app.
const GeoCanvas = dynamic(() => import("./GeoCanvas"), { ssr: false });

const LABEL = "m-0 rounded-chip border-2 border-line bg-surface px-3 py-2 text-label font-black tracking-badge text-mute";
const LINK = "underline decoration-line underline-offset-2";

// Your own homes are on your map; other players' never are.
function scopeNote(scope: GeoScope): string {
  return scope === "mine" ? "SOLO I TUOI LOG" : "CASE ALTRUI ESCLUSE";
}

interface GeoMapProps {
  scope: GeoScope;
  onScope: (scope: GeoScope) => void;
  sessions: readonly Session[];
  /** Season config for the popups' labels and emoji. */
  config: ConfigOut | undefined;
  /** Changes when the camera should frame the data again; null until the data for the chosen season and scope is in. */
  fitKey: string | null;
  /** The season's year when it is closed, to say so on the map. */
  archiveYear: number | null;
  /** Replaces the markers: the loading skeleton, the empty state or the error. */
  overlay?: ReactNode;
}

// The frame never changes size or content-driven height: the map, its toggle and every state share one box, so nothing jumps.
export function GeoMap({ scope, onScope, sessions, config, fitKey, archiveYear, overlay }: GeoMapProps) {
  return (
    <section
      aria-label="Mappa dei log"
      className="relative min-h-[480px] flex-1 overflow-hidden rounded-card border-2 border-line bg-map-bg shadow-card"
    >
      <GeoCanvas sessions={sessions} config={config} fitKey={fitKey} canRecenter={!overlay && sessions.length > 0} />
      {!overlay && <p className="sr-only">{describeSessions(sessions, scope)}</p>}
      <div className="pointer-events-none absolute inset-x-3 top-3 flex items-start justify-between gap-2">
        <p className={LABEL}>{scopeNote(scope)}</p>
        {archiveYear !== null && <p className={LABEL}>ARCHIVIO {archiveYear}</p>}
      </div>
      {overlay}
      <p data-attribution className="absolute right-3 bottom-[76px] z-10 m-0 max-w-[calc(100%-1.5rem)] rounded-chip bg-surface/85 px-2 py-1 text-right text-caption leading-snug font-bold text-mute">
        ©{" "}
        <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer" className={LINK}>
          OpenStreetMap contributors
        </a>{" "}
        ·{" "}
        <a href="https://openfreemap.org" target="_blank" rel="noopener noreferrer" className={LINK}>
          OpenFreeMap
        </a>{" "}
        ·{" "}
        <a href="https://www.openmaptiles.org/" target="_blank" rel="noopener noreferrer" className={LINK}>
          © OpenMapTiles
        </a>
      </p>
      <ScopeToggle value={scope} onChange={onScope} />
    </section>
  );
}
