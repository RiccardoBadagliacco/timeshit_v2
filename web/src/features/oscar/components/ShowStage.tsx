"use client";

import { cn } from "@/lib/cn";
import type { TvView } from "../lib/showView";
import { nomineeInitial } from "../lib/showView";
import type { CamInfo, ConnId, OscarTheme } from "../types";
import { CamVideo } from "./CamVideo";
import css from "./OscarShow.module.css";
import { GridPhase, IntroPhase, SoloPhase, WinnerPhase } from "./ShowPhases";
import { Gem } from "./ShowParts";

interface ShowStageProps {
  view: TvView;
  cams: readonly CamInfo[];
  streams: ReadonlyMap<ConnId, MediaStream>;
  theme: OscarTheme;
  reducedMotion: boolean;
  /** Small notice on a corner, e.g. the connection was lost. */
  notice?: string | null;
}

function LiveScreen({ cam, cams, streams }: { cam: ConnId; cams: readonly CamInfo[]; streams: ReadonlyMap<ConnId, MediaStream> }) {
  const info = cams.find((candidate) => candidate.id === cam);
  const stream = streams.get(cam);
  return (
    <div className={css.live}>
      {stream ? <CamVideo stream={stream} /> : <div aria-hidden="true" className={cn(css.ph, css.liveFace)}>{info ? nomineeInitial({ name: info.name }) : ""}</div>}
      <div className={css.liveBadge}>
        <span aria-hidden="true" className={css.liveDot} />
        In onda
      </div>
      {info && <div className={css.liveName}>{info.name}</div>}
    </div>
  );
}

// Whatever mounts here mounts once per scene: a phase remembers whether it was played live (animate) or joined in its final layout.
function Phase({ view, cams, streams, theme, reducedMotion }: Omit<ShowStageProps, "view" | "notice"> & { view: Extract<TvView, { kind: "show" }> }) {
  const { show, step, instant } = view;
  const animate = !instant;
  switch (step.kind) {
    case "intro":
      return <IntroPhase key="intro" show={show} animate={animate} />;
    case "solo":
      return <SoloPhase key="solo" show={show} cams={cams} streams={streams} animate={animate} index={step.index} />;
    case "grid":
      return <GridPhase key="grid" show={show} cams={cams} streams={streams} animate={animate} step={step} />;
    case "winner":
      return <WinnerPhase key="winner" show={show} cams={cams} streams={streams} animate={animate} theme={theme} reducedMotion={reducedMotion} />;
  }
}

export function ShowStage({ view, cams, streams, theme, reducedMotion, notice }: ShowStageProps) {
  const show = view.kind === "show" ? view : null;
  return (
    <div className={cn(css.tv, theme === "arcade" && css.arcade, show?.curtainsOpen && css.open)}>
      <div className={cn(css.beam, css.beamL)} />
      <div className={cn(css.beam, css.beamR)} />
      {show && <Phase view={show} cams={cams} streams={streams} theme={theme} reducedMotion={reducedMotion} />}
      <div className={cn(css.curtain, css.curtainL)} />
      <div className={cn(css.curtain, css.curtainR)} />
      <div className={css.valance} />
      {view.kind === "idle" && (
        <div className={css.idle}>
          <div className={css.caps}>Timeshit presenta</div>
          <h1 className={cn(css.idleTitle, css.serif, css.goldtext)}>La Notte dei Premi</h1>
          <div className={css.rule}>
            <Gem />
          </div>
          <div className={css.idleSub}>La serata sta per cominciare</div>
        </div>
      )}
      {view.kind === "live" && <LiveScreen cam={view.cam} cams={cams} streams={streams} />}
      {notice && (
        <div role="status" className={css.pill}>
          {notice}
        </div>
      )}
    </div>
  );
}
