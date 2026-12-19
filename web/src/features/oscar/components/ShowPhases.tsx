"use client";

import { Fragment, useEffect, useLayoutEffect, useRef, useState } from "react";
import { WallIcon } from "@/features/wall/components/WallIcon";
import { cn } from "@/lib/cn";
import { Glitter } from "../lib/particles";
import { gridVariables, hasQuickSolos, rankingOf, winnersLabel, winnersOf, type TvStep } from "../lib/showView";
import type { CamInfo, ConnId, OscarTheme, ShowInfo } from "../types";
import css from "./OscarShow.module.css";
import { Gem, NomineeMedia, streamFor } from "./ShowParts";

interface PhaseProps {
  show: ShowInfo;
  cams: readonly CamInfo[];
  streams: ReadonlyMap<ConnId, MediaStream>;
  /** Played live: false when the TV joined mid-scene and lands on the final layout. Read once, when the phase mounts. */
  animate: boolean;
}

function phaseClass(animate: boolean, ...classes: (string | false | undefined)[]): string {
  return cn(css.phase, animate && css.animated, ...classes);
}

export function IntroPhase({ show, animate: live }: Pick<PhaseProps, "show" | "animate">) {
  const [animate] = useState(live);
  return (
    <div className={phaseClass(animate, css.intro)}>
      <div className={css.introFrame}>
        <span className={cn(css.frameGem, css.frameTop)}>
          <Gem />
        </span>
        <span className={cn(css.frameGem, css.frameBottom)}>
          <Gem />
        </span>
      </div>
      <div className={css.center}>
        <div className={css.introIcon}>
          <WallIcon icon={show.icon} size={64} />
        </div>
        <div className={cn(css.caps, css.in)}>I candidati per il premio</div>
        <div className={cn(css.title, css.serif, css.goldtext, css.in, css.in2)}>{show.title}</div>
        <div className={cn(css.rule, css.in, css.in3)}>
          <Gem />
        </div>
        <div className={cn(css.sub, css.in, css.in4)}>{`Edizione ${show.season} · ${show.subtitle}`}</div>
      </div>
    </div>
  );
}

/** The name, one span per letter so each can arrive in turn; words never break in the middle. */
function NameLetters({ name }: { name: string }) {
  const ref = useRef<HTMLDivElement>(null);
  // The delay of each letter is a CSS variable set through the CSSOM (no style attribute).
  useLayoutEffect(() => {
    ref.current?.querySelectorAll<HTMLElement>("[data-letter]").forEach((letter, index) => letter.style.setProperty("--i", String(Math.min(index, 18))));
  }, [name]);
  const length = Array.from(name).length;
  return (
    <div ref={ref} className={cn(css.soloName, css.serif, length > 14 ? css.soloNameLong : length > 8 && css.soloNameMid)}>
      <span className="sr-only">{name}</span>
      <span aria-hidden="true">
        {name.split(/\s+/).map((word, wordIndex) => (
          <Fragment key={wordIndex}>
            {wordIndex > 0 && " "}
            <span className={css.word}>
              {Array.from(word).map((letter, index) => (
                <span key={index} data-letter="" className={cn(css.letter, css.goldtext)}>
                  {letter}
                </span>
              ))}
            </span>
          </Fragment>
        ))}
      </span>
    </div>
  );
}

function Shutters({ className }: { className?: string }) {
  return (
    <div aria-hidden="true" className={cn(css.shutters, className)}>
      <span />
      <span />
      <span />
    </div>
  );
}

export function SoloPhase({ show, cams, streams, animate: live, index }: PhaseProps & { index: number }) {
  const [animate] = useState(live);
  const nominee = show.nominees[index];
  if (!nominee) return null;
  const last = index === show.nominees.length - 1;
  return (
    // Keyed by position: every nominee gets its own entrance, from alternating sides.
    <div key={index} className={cn(css.phase, animate && css.animated, hasQuickSolos(show) && css.quick)}>
      <div className={cn(css.phase, css.solo, index % 2 === 1 && css.soloFlip)}>
        <div aria-hidden="true" className={css.rays} />
        <div className={css.portrait}>
          <div className={css.portraitFrame}>
            <NomineeMedia nominee={nominee} stream={streamFor(nominee, cams, streams)} />
          </div>
        </div>
        <div className={css.soloText}>
          <div className={css.caps}>In nomination</div>
          <NameLetters name={nominee.name} />
          <div className={css.soloBar} />
          <div className={css.soloAward}>{show.title}</div>
          {/* Dots and not a number: "1" next to a name would read as a placing. */}
          <div aria-hidden="true" className={css.dots}>
            {show.nominees.map((other, position) => (
              <span key={other.user_id} className={cn(css.gem, position === index && css.gemOn)} />
            ))}
          </div>
        </div>
      </div>
      <Shutters className={css.shutOpen} />
      {!last && <Shutters className={css.shutClose} />}
    </div>
  );
}

interface GridPhaseProps extends PhaseProps {
  step: Extract<TvStep, { kind: "grid" }>;
}

export function GridPhase({ show, cams, streams, animate: live, step }: GridPhaseProps) {
  const [animate] = useState(live);
  const rowRef = useRef<HTMLDivElement>(null);
  const count = show.nominees.length;
  const winners = winnersOf(show);
  const winnerIds = new Set(winners.map((winner) => winner.user_id));
  const cardName = winnersLabel(winners);

  // The grid's sizes depend on the screen and on how many nominees there are: CSS variables through the CSSOM (no style attribute).
  useLayoutEffect(() => {
    const row = rowRef.current;
    if (!row) return;
    const apply = () => {
      for (const [name, value] of Object.entries(gridVariables(count, window.innerWidth, window.innerHeight))) row.style.setProperty(name, value);
    };
    apply();
    window.addEventListener("resize", apply);
    return () => window.removeEventListener("resize", apply);
  }, [count]);

  const flipped = step.envelope === "flipped";
  const out = step.envelope === "out" || flipped;
  const open = step.envelope === "open" || out;
  return (
    <div className={phaseClass(animate, css.gridPhase, step.reveal && css.revealed)}>
      <div className={css.head}>
        <div className={css.caps}>I candidati</div>
        <div className={cn(css.t, css.serif, css.goldtext)}>{show.title}</div>
      </div>
      <div className={css.envWrap}>
        <div className={css.q}>E il premio va a…</div>
        <div className={cn(css.env, step.envelope === "shake" && css.shake, open && css.envOpen, out && css.envOut, flipped && css.envFlipped)}>
          <div className={css.envBack} />
          <div className={css.envCard}>
            <div className={cn(css.cardFace, css.cardBack)}>
              <div className={css.cardAward}>{show.title}</div>
              <Gem />
            </div>
            <div className={cn(css.cardFace, css.cardFront)}>
              <div className={css.ck}>{show.title}</div>
              <div className={cn(css.cn, cardName.length > 18 && css.cnLong)}>{cardName}</div>
            </div>
          </div>
          <div className={css.envFront} />
          <div className={css.flap} />
          <div className={css.seal}>T</div>
        </div>
      </div>
      <div ref={rowRef} className={css.row}>
        {show.nominees.map((nominee) => (
          <div key={nominee.user_id} className={cn(css.box, step.decided && (winnerIds.has(nominee.user_id) ? css.won : css.lost))}>
            <div className={css.boxFrame}>
              <NomineeMedia nominee={nominee} stream={streamFor(nominee, cams, streams)} />
            </div>
            <div className={css.nm}>{nominee.name}</div>
          </div>
        ))}
      </div>
    </div>
  );
}

function GlitterCanvas({ theme }: { theme: OscarTheme }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const glitter = new Glitter(canvas);
    glitter.start(theme);
    const resize = () => glitter.resize();
    window.addEventListener("resize", resize);
    return () => {
      window.removeEventListener("resize", resize);
      glitter.stop();
    };
  }, [theme]);
  return <canvas ref={ref} aria-hidden="true" className={css.glitter} />;
}

interface WinnerPhaseProps extends PhaseProps {
  theme: OscarTheme;
  reducedMotion: boolean;
}

export function WinnerPhase({ show, cams, streams, animate: live, theme, reducedMotion }: WinnerPhaseProps) {
  const [animate] = useState(live);
  const winners = winnersOf(show);
  const ranking = rankingOf(show);
  const tie = winners.length > 1;
  const first = winners[0];
  // The flash and the glitter are the arrival of the winner: they never replay for a TV that joins afterwards, nor under reduced motion.
  const celebrate = animate && !reducedMotion;
  return (
    <div className={phaseClass(animate, css.letterbox, css.winner)}>
      <div className={cn(css.media, css.winMedia)}>
        {winners.map((winner) => (
          <div key={winner.user_id} className={css.winPane}>
            <NomineeMedia nominee={winner} stream={streamFor(winner, cams, streams)} />
          </div>
        ))}
      </div>
      <div className={css.vig} />
      <div className={css.corner}>{`La Notte dei Premi Timeshit · ${show.season}`}</div>
      <div className={css.lowerthird}>
        <div className={css.bar} />
        <div className={cn(css.caps, css.k)}>{tie ? "Pari merito" : "Vincitore"}</div>
        <div className={cn(css.n, css.serif, css.goldtext, tie && css.nTies)}>{winnersLabel(winners)}</div>
        <div className={css.f}>{first?.display ? `${show.title} · ${first.display}` : show.title}</div>
      </div>
      <div className={cn(css.ranking, ranking.length > 6 && css.dense)}>
        <div className={cn(css.caps, css.rt)}>Classifica</div>
        <div className={cn(css.rc, css.serif, css.goldtext)}>{show.title}</div>
        <div className={css.rule}>
          <Gem />
        </div>
        <ol className={css.rows}>
          {ranking.map((nominee) => (
            <li key={nominee.user_id} className={cn(css.rrow, nominee.rank === 1 && css.first)}>
              <div className={css.pos}>{nominee.rank ?? "–"}</div>
              <div className={css.th}>
                <NomineeMedia nominee={nominee} stream={streamFor(nominee, cams, streams)} />
              </div>
              <div className={css.rname}>{nominee.name}</div>
              <div className={css.st}>{nominee.display ?? ""}</div>
            </li>
          ))}
        </ol>
      </div>
      {celebrate && <GlitterCanvas theme={theme} />}
      {celebrate && <div className={css.flash} />}
    </div>
  );
}
