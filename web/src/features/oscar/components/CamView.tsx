"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { notFound } from "next/navigation";
import { cn } from "@/lib/cn";
import { useReducedMotion } from "@/lib/useReducedMotion";
import { useCamSession } from "../hooks/useCamSession";
import { useWakeLock } from "../hooks/useWakeLock";
import { CAMERA_MESSAGES, CameraError, cameraApiAvailable, openFrontCamera, stopStream, type CameraFailure } from "../lib/camera";
import { Confetti } from "../lib/particles";
import type { OscarTheme } from "../types";
import { DeniedNotice, connectionNotice } from "./ConnectionNotice";
import { CamVideo } from "./CamVideo";
import css from "./CamView.module.css";
import { Ornament } from "./Ornament";

type Step = "intro" | "asking" | "live" | "replaced";

function subscribeNothing(): () => void {
  return () => undefined;
}

function statusText(phase: ReturnType<typeof useCamSession>["phase"], link: "waiting" | "live" | "failed"): string {
  const connection = connectionNotice(phase);
  if (connection) return connection;
  if (link === "live") return "In diretta con la regia";
  if (link === "failed") return "Collegamento video fallito (rete?)";
  return "In attesa della regia…";
}

function ConfettiCanvas({ theme }: { theme: OscarTheme }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const confetti = new Confetti(canvas);
    confetti.start(theme);
    return () => confetti.stop();
  }, [theme]);
  return <canvas ref={ref} aria-hidden="true" className={css.confetti} />;
}

export function CamView() {
  const [step, setStep] = useState<Step>("intro");
  const [stream, setStream] = useState<MediaStream | null>(null);
  const [failure, setFailure] = useState<CameraFailure | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const reducedMotion = useReducedMotion();
  // Server snapshot true: the check only means something in the browser, and the prerendered page is the plain intro.
  const apiAvailable = useSyncExternalStore(subscribeNothing, cameraApiAvailable, () => true);
  const session = useCamSession(stream);
  const { ui, phase } = session;
  useWakeLock(step === "live");

  // Every track stops when the page goes away, or when another device takes the room.
  useEffect(
    () => () => {
      stopStream(streamRef.current);
      streamRef.current = null;
    },
    [],
  );

  useEffect(() => {
    if (phase !== "replaced") return;
    stopStream(streamRef.current);
    streamRef.current = null;
    setStream(null);
    setStep("replaced");
  }, [phase]);

  if (session.denied === 404) notFound();
  if (session.denied === 403) return <DeniedNotice />;

  async function enter() {
    const before = step;
    setFailure(null);
    setStep("asking");
    try {
      const next = await openFrontCamera();
      streamRef.current = next;
      setStream(next);
      setStep("live");
    } catch (error) {
      setFailure(error instanceof CameraError ? error.kind : "unknown");
      setStep(before === "replaced" ? "replaced" : "intro");
    }
  }

  const themeClass = ui.theme === "arcade" && css.arcade;
  if (step === "live" && stream) {
    return (
      <div className={cn(css.root, themeClass)}>
        <div className={css.live}>
          <CamVideo stream={stream} className={css.video} />
          <div className={cn(css.badge, ui.onAir && css.onAir)}>
            <span aria-hidden="true" className={css.dot} />
            {ui.onAir ? "In onda" : "Collegato"}
          </div>
          <div role="status" className={css.status}>
            {statusText(phase, ui.link)}
          </div>
          {ui.nominee && (
            <div className={css.nom}>
              <div className={css.nomK}>
                <Ornament name="sparkle" size={12} />
                Sei in nomination
                <Ornament name="sparkle" size={12} />
              </div>
              <div className={css.nomC}>{ui.nominee}</div>
              <div className={css.nomH}>sorridi, sei in diretta</div>
            </div>
          )}
          {ui.win && (
            <div className={css.win}>
              <div className={css.winK}>Il premio va a te</div>
              <h2 className={css.winH}>Hai vinto</h2>
              <div className={css.winC}>{ui.win}</div>
            </div>
          )}
          {ui.win && !reducedMotion && <ConfettiCanvas theme={ui.theme} />}
        </div>
      </div>
    );
  }

  const message = failure ? CAMERA_MESSAGES[failure] : !apiAvailable ? CAMERA_MESSAGES.unsupported : null;
  const replaced = step === "replaced";
  return (
    <div className={cn(css.root, themeClass)}>
      <main className={css.join}>
        <div className={css.kick}>Timeshit presenta</div>
        <h1 className={css.title}>La Notte dei Premi Timeshit</h1>
        <div className={css.rule}>
          <Ornament name="diamond" size={12} />
        </div>
        {replaced ? (
          <p className={css.text}>Hai aperto la sala da un altro dispositivo o da un&apos;altra scheda, e questa connessione è stata chiusa. Tocca il pulsante per riprendere da qui.</p>
        ) : (
          <p className={css.text}>Il tuo telefono è una telecamera della serata. Appoggialo davanti a te, fotocamera verso il viso, e non bloccare lo schermo.</p>
        )}
        <button type="button" className={css.go} onClick={() => void enter()} disabled={step === "asking" || (!apiAvailable && !failure)}>
          {replaced ? "Riprendi qui" : "Entra in sala"}
        </button>
        {message && (
          <p role="alert" className={css.err}>
            {message}
          </p>
        )}
      </main>
    </div>
  );
}
