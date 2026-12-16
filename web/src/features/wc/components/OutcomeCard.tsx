"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { Confetti } from "@/components/ui/Confetti";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { stagger } from "@/components/ui/stagger";
import { useArena } from "@/features/arena/hooks/useArena";
import { withSeason } from "@/features/season/lib/seasonResolution";
import { trophyHref } from "@/features/trofei/lib/links";
import type { EntryCreated } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { RivalBox } from "./RivalBox";
import { RivalBoxSkeleton } from "./RivalBoxSkeleton";

interface OutcomeCardProps {
  created: EntryCreated;
  season: number;
  onAgain: () => void;
}

export function OutcomeCard({ created, season, onAgain }: OutcomeCardProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  const target = created.targets[0];
  const streak = created.progress.streak_cur;
  const arena = useArena(created.entry.season);
  const [loggedAt] = useState(() => Date.now());
  const rival = arena.data?.rival ?? null;
  // The log has just moved the standings: until the refetch lands the cached rival is the one from before it.
  const rivalIsStale = arena.isFetching && arena.dataUpdatedAt <= loggedAt;

  useEffect(() => {
    heading.current?.focus();
  }, []);

  return (
    <section
      aria-labelledby="wc-outcome-title"
      data-surface="cream"
      className="relative flex animate-pop-in flex-col gap-3 rounded-card border-3 border-ink bg-sun px-4 py-4 text-ink shadow-sun"
    >
      <div className="flex items-center justify-between gap-2">
        <h2
          id="wc-outcome-title"
          ref={heading}
          tabIndex={-1}
          className="m-0 -rotate-2 font-display text-heading leading-none"
        >
          Flushata epica!
        </h2>
        <p className="m-0 flex-none rounded-chip bg-ink px-3 py-2 font-display text-lead leading-none text-sun">
          +<AnimatedNumber value={created.xp} /> XP
        </p>
      </div>
      <p className="m-0 text-lead leading-snug font-bold">
        Verbale archiviato al quartier generale. Streak: {streak} {streak === 1 ? "giorno" : "giorni"} di fila.
      </p>

      {created.level_up && (
        <div className="relative flex animate-pop-in flex-col gap-1 rounded-key border-2 border-ink bg-sky px-3 py-3 stagger-2">
          <p className="m-0 font-display text-title leading-none">
            Livello {created.previous_level} → {created.progress.level}
          </p>
          <p className="m-0 text-body font-black">Ora sei {created.rank_title}</p>
          <Confetti />
        </div>
      )}

      {created.new_unlocks.length > 0 && (
        <div className="flex flex-col gap-2 rounded-key border-2 border-ink bg-cream px-3 py-3">
          <h3 className="m-0 text-label font-black tracking-label text-ink-mute">TROFEI SBLOCCATI</h3>
          <ul className="mx-0 -my-2 flex list-none flex-col p-0">
            {created.new_unlocks.map((unlock, index) => (
              <li key={unlock.code} className={cn("animate-pop-in text-body font-black", stagger(index + 3))}>
                <Link href={trophyHref(unlock.code, season)} className="flex min-h-11 items-center gap-1 text-ink underline decoration-2 underline-offset-2">
                  <span aria-hidden="true">{unlock.emoji}</span> {unlock.title}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}

      {target && (
        <div className="flex flex-col gap-2 rounded-key border-2 border-ink bg-cream px-3 py-3">
          <div className="flex justify-between gap-2 text-body font-black">
            <span className="min-w-0 truncate">
              {rival ? target.title : `Nel mirino: ${target.title}`}
            </span>
            <span className="tabular-nums">
              {target.progress.current}/{target.progress.target}
            </span>
          </div>
          <ProgressBar
            value={target.progress.current}
            max={target.progress.target}
            tone="sky"
            label={`${target.title}: ${target.progress.current} su ${target.progress.target}`}
          />
        </div>
      )}

      {rival && (rivalIsStale ? <RivalBoxSkeleton /> : <RivalBox rival={rival} />)}

      <div className="grid grid-cols-2 gap-2">
        <button
          type="button"
          onClick={onAgain}
          className="press flex min-h-12 cursor-pointer items-center justify-center rounded-key border-0 bg-ink text-body font-black text-cream"
        >
          Un&apos;altra
        </button>
        <Link
          href={withSeason("/arena/", season)}
          className="press flex min-h-12 items-center justify-center rounded-key border-2 border-ink bg-cream text-body font-black text-ink no-underline"
        >
          Vai in classifica
        </Link>
      </div>
    </section>
  );
}
