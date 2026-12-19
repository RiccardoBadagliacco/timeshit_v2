"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";
import { Medal } from "@/features/wall/components/Medal";
import { cn } from "@/lib/cn";
import { OSCAR_ICON_PATHS } from "../lib/ornaments";
import { winnersLabel, winnersOf } from "../lib/showView";
import type { CamInfo, Nominee, ShowState } from "../types";

// The reveal button sits where the "Presenta" button was: without this pause a double tap on "Presenta" would reveal the winner.
const REVEAL_ARMING_MS = 1500;

function useArmed(active: boolean, delayMs: number): boolean {
  const [armed, setArmed] = useState(false);
  useEffect(() => {
    if (!active) {
      setArmed(false);
      return;
    }
    const timer = window.setTimeout(() => setArmed(true), delayMs);
    return () => window.clearTimeout(timer);
  }, [active, delayMs]);
  return active && armed;
}

interface NomineeRowProps {
  nominee: Nominee;
  hasCam: boolean;
}

function NomineeRow({ nominee, hasCam }: NomineeRowProps) {
  return (
    <li className={cn("flex items-center gap-2 rounded-key border-2 px-3 py-2", nominee.winner ? "border-ink bg-sun text-ink" : "border-line bg-bg")}>
      {nominee.rank ? <Medal rank={nominee.rank} size={26} /> : <span className="size-[26px] shrink-0" aria-hidden="true" />}
      <span className="min-w-0 flex-1 text-lead font-black break-words">{nominee.name}</span>
      {nominee.display && <span className="shrink-0 font-display text-body leading-none">{nominee.display}</span>}
      <span
        className={cn(
          "inline-flex shrink-0 items-center gap-1 rounded-pill border-2 px-2 py-1 text-caption leading-none font-black",
          hasCam ? "border-ink bg-sky text-ink" : "border-line text-mute",
        )}
      >
        <Icon path={OSCAR_ICON_PATHS.camera} size={14} strokeWidth={2.4} />
        {hasCam ? "In sala" : "Senza camera"}
      </span>
    </li>
  );
}

interface RegiaControlProps {
  state: ShowState | null;
  cams: readonly CamInfo[];
  /** The award picked in the list, ready to be presented. */
  selectedTitle: string | null;
  online: boolean;
  onPresent: () => void;
  onReveal: () => void;
  onClear: () => void;
}

export function RegiaControl({ state, cams, selectedTitle, online, onPresent, onReveal, onClear }: RegiaControlProps) {
  const scene = state?.scene ?? "idle";
  const show = state?.show ?? null;
  const armed = useArmed(scene === "nominees", REVEAL_ARMING_MS);
  const camUsers = new Set(cams.map((cam) => cam.user_id));
  const liveCam = scene === "live" ? cams.find((cam) => cam.id === state?.cam) : undefined;
  const winners = show ? winnersOf(show) : [];

  return (
    <Card aria-label="In scena" role="region" className="flex flex-col gap-3 p-4">
      <h2 className="m-0 text-label leading-none font-black tracking-label text-accent uppercase">In scena</h2>

      {scene === "idle" && (
        <>
          <p className="m-0 text-lead font-black">{selectedTitle ?? "Nessun premio scelto"}</p>
          <p className="m-0 text-caption text-mute">
            {selectedTitle ? "Sul TV compaiono le tende e i candidati, uno alla volta." : "Scegli un premio dalla lista qui sotto."}
          </p>
          <Button onClick={onPresent} disabled={!online || selectedTitle === null} className="min-h-14 text-title">
            <Icon path={OSCAR_ICON_PATHS.play} size={22} />
            Presenta i candidati
          </Button>
        </>
      )}

      {(scene === "nominees" || scene === "winner") && show && (
        <>
          <div className="flex flex-col gap-1">
            <p className="m-0 font-display text-title leading-tight">{show.title}</p>
            <p className="m-0 text-label text-mute">{show.subtitle}</p>
          </div>
          {scene === "winner" && winners.length > 0 && (
            <p className="m-0 text-lead font-black text-accent">{`${winners.length > 1 ? "Vincitori" : "Vincitore"}: ${winnersLabel(winners)}`}</p>
          )}
          <ul aria-label="Candidati" className="m-0 flex list-none flex-col gap-2 p-0">
            {show.nominees.map((nominee) => (
              <NomineeRow key={nominee.user_id} nominee={nominee} hasCam={camUsers.has(nominee.user_id)} />
            ))}
          </ul>
          {scene === "nominees" && (
            <div className="mt-4 flex flex-col gap-3 border-t-2 border-dashed border-line pt-4">
              <button
                type="button"
                onClick={onReveal}
                disabled={!online || !armed}
                className="press press-drop-3 inline-flex min-h-16 w-full cursor-pointer items-center justify-center gap-2 rounded-tile border-3 border-ink bg-danger px-4 font-display text-title text-ink shadow-danger disabled:cursor-not-allowed disabled:opacity-60"
              >
                <Icon path={OSCAR_ICON_PATHS.envelope} size={24} />
                Rivela il vincitore
              </button>
              <Button variant="outline" onClick={onClear} disabled={!online}>
                Chiudi
              </Button>
            </div>
          )}
          {scene === "winner" && (
            <Button onClick={onClear} disabled={!online} className="min-h-14 text-title">
              <Icon path={OSCAR_ICON_PATHS.stop} size={20} />
              Chiudi
            </Button>
          )}
        </>
      )}

      {scene === "live" && (
        <>
          <p className="m-0 flex items-center gap-2 text-lead font-black">
            <Icon path={OSCAR_ICON_PATHS.onair} size={22} className="text-live" />
            {liveCam ? `In onda: ${liveCam.name}` : "Una telecamera è in onda"}
          </p>
          <Button onClick={onClear} disabled={!online} className="min-h-14 text-title">
            <Icon path={OSCAR_ICON_PATHS.stop} size={20} />
            Chiudi
          </Button>
        </>
      )}
    </Card>
  );
}
