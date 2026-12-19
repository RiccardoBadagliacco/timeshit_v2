"use client";

import { useEffect, useState } from "react";
import { notFound } from "next/navigation";
import { useWakeLock } from "../hooks/useWakeLock";
import { useTvSession } from "../hooks/useTvSession";
import { ShowAudio } from "../lib/showAudio";
import { useReducedMotion } from "@/lib/useReducedMotion";
import { ReplacedNotice, connectionNotice, DeniedNotice } from "./ConnectionNotice";
import css from "./OscarShow.module.css";
import { ShowStage } from "./ShowStage";
import { Screen } from "@/components/ui/Screen";
import { Button } from "@/components/ui/Button";

function goFullscreen(): void {
  try {
    void document.documentElement.requestFullscreen?.().catch(() => undefined);
  } catch {
    // iPhone browsers have no fullscreen for pages: the TV is a laptop or a cast tab anyway.
  }
}

export function TvView() {
  const [started, setStarted] = useState(false);
  const [audio] = useState(() => new ShowAudio());
  const reducedMotion = useReducedMotion();
  const { view, cams, theme, streams, connection } = useTvSession(started, audio);
  useWakeLock(started);
  useEffect(() => () => audio.dispose(), [audio]);

  if (connection.denied === 404) notFound();
  if (connection.denied === 403) {
    return (
      <Screen>
        <DeniedNotice />
      </Screen>
    );
  }
  if (connection.phase === "replaced") {
    return (
      <Screen>
        <ReplacedNotice what="lo schermo della serata" onResume={connection.resume} />
      </Screen>
    );
  }

  function start() {
    // Audio and fullscreen both need this tap.
    audio.unlock();
    goFullscreen();
    setStarted(true);
  }

  if (!started) {
    return (
      <div className={css.startScreen}>
        <h1 className="m-0 font-display text-heading leading-tight text-accent">La Notte dei Premi</h1>
        <p className="m-0 max-w-[40ch] text-lead text-mute">Collega questo schermo alla TV. Tocca il pulsante per attivare audio e schermo intero.</p>
        <Button onClick={start} className="min-h-14 px-8 text-title">
          Avvia lo schermo
        </Button>
      </div>
    );
  }

  // The stage mounts straight in the scene the server describes, so a TV that joins mid-show does not watch the curtains open.
  if (view === null) {
    return (
      <div role="status" className={css.startScreen}>
        <p className="m-0 text-lead text-mute">{connectionNotice(connection.phase) ?? "In attesa della regia…"}</p>
      </div>
    );
  }
  return <ShowStage view={view} cams={cams} streams={streams} theme={theme} reducedMotion={reducedMotion} notice={connectionNotice(connection.phase)} />;
}
