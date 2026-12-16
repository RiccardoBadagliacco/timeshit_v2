import { medalLabel } from "../lib/podium";
import type { WallPlaceOut } from "../types";

type Rank = WallPlaceOut["rank"];

const DISC: Record<Rank, string> = {
  1: "fill-medal-gold",
  2: "fill-medal-silver",
  3: "fill-medal-bronze",
};

interface MedalProps {
  rank: Rank;
  size?: number;
}

/** A drawn medal (ribbon and disc) with the rank inside; it is the one thing on a podium row that reads "1° posto". */
export function Medal({ rank, size = 32 }: MedalProps) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} role="img" aria-label={medalLabel(rank)} data-medal={rank} className="shrink-0">
      <g className="stroke-ink" strokeWidth={1.8} strokeLinejoin="round">
        <path d="M5.5 1.5h5l2.5 7.5h-5z" className="fill-live" />
        <path d="M18.5 1.5h-5l-2.5 7.5h5z" className="fill-live" />
        <circle cx={12} cy={15} r={7.6} className={DISC[rank]} />
      </g>
      <text x={12} y={15.5} textAnchor="middle" dominantBaseline="central" className="fill-ink font-display text-caption">
        {rank}
      </text>
    </svg>
  );
}
