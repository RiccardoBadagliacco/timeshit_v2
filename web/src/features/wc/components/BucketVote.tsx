import { useId } from "react";
import { Chip } from "@/components/ui/Chip";
import type { ArenaBucketOut } from "@/lib/api/types";

const GOAL_OPTIONS = [400, 500, 600] as const;

interface BucketVoteProps {
  /** The running season, whose bucket is about to close. */
  current: number;
  next: number;
  bucket: ArenaBucketOut;
}

// A preview only: there is no endpoint to cast a vote yet, so the options are not controls and nothing is saved.
export function BucketVote({ current, next, bucket }: BucketVoteProps) {
  const headingId = useId();
  return (
    <section
      aria-labelledby={headingId}
      className="flex animate-slide-up flex-col gap-2.5 rounded-link border-2 border-line bg-surface p-3.5 stagger-3"
    >
      <div className="flex flex-col items-start gap-2">
        <Chip>Sondaggio in arrivo</Chip>
        <h2 id={headingId} className="m-0 font-display text-name leading-tight">
          Obiettivo del secchio {next}
        </h2>
      </div>
      <p className="m-0 text-body leading-[1.35] text-mute">
        Il {current} chiude intorno ai {Math.round(bucket.total_kg)} kg sui {Math.round(bucket.target_kg)} previsti.
      </p>
      <ul aria-label="Traguardi in lizza" className="m-0 grid list-none grid-cols-3 gap-2 p-0">
        {GOAL_OPTIONS.map((kg) => (
          <li
            key={kg}
            className="flex min-h-15 flex-col items-center justify-center gap-0.5 rounded-key border-2 border-dashed border-line text-mute"
          >
            <span className="font-display text-stat leading-none">{kg}</span>
            <span className="text-label font-black">kg</span>
          </li>
        ))}
      </ul>
      <p className="m-0 text-small font-black text-mute">Si vota nel gruppo quando apre la stagione.</p>
    </section>
  );
}
