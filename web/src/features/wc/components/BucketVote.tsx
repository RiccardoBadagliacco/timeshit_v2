"use client";

import { useId, useState } from "react";
import type { ArenaBucketOut } from "@/lib/api/types";

const GOAL_OPTIONS = [400, 500, 600] as const;

interface BucketVoteProps {
  /** The running season, whose bucket is about to close. */
  current: number;
  next: number;
  bucket: ArenaBucketOut;
  closingDay: string;
}

// The poll is local to this screen for now: there is no endpoint to send a vote to yet.
export function BucketVote({ current, next, bucket, closingDay }: BucketVoteProps) {
  const headingId = useId();
  const [vote, setVote] = useState<number | null>(null);
  return (
    <section
      aria-labelledby={headingId}
      className="flex animate-slide-up flex-col gap-2.5 rounded-link border-2 border-line bg-surface p-3.5 stagger-3"
    >
      <h2 id={headingId} className="m-0 font-display text-name leading-tight">
        Obiettivo del secchio {next}
      </h2>
      <p className="m-0 text-body leading-[1.35] text-mute">
        Il {current} chiude intorno ai {Math.round(bucket.total_kg)} kg sui {Math.round(bucket.target_kg)} previsti. Votate un
        traguardo vero.
      </p>
      <div role="group" aria-label="Vota l'obiettivo" className="grid grid-cols-3 gap-2">
        {GOAL_OPTIONS.map((kg) => (
          <button
            key={kg}
            type="button"
            aria-pressed={vote === kg}
            onClick={() => setVote(kg)}
            className="press flex min-h-15 cursor-pointer flex-col items-center justify-center gap-0.5 rounded-key border-3 border-ink bg-cream text-ink shadow-trigger-idle aria-pressed:translate-y-px aria-pressed:bg-sun aria-pressed:shadow-active"
          >
            <span className="font-display text-stat leading-none">{kg}</span>
            <span className="text-label font-black">kg</span>
          </button>
        ))}
      </div>
      <p aria-live="polite" className="m-0 text-small font-black text-mute">
        {vote === null ? "" : `Hai votato ${vote} kg. `}Il sondaggio chiude il {closingDay}.
      </p>
    </section>
  );
}
