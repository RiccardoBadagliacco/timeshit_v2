import { useId } from "react";
import type { ChallengeOut } from "@/lib/api/types";
import { endsBadge, isOver, outcomeOf, sizesNote } from "../lib/challenge";
import { TeamBox } from "./TeamBox";

interface ChallengeCardProps {
  challenge: ChallengeOut;
  /** Today in Rome, YYYY-MM-DD. */
  today: string;
  /** The season on screen is closed: its last week is shown as finished. */
  archived: boolean;
}

export function ChallengeCard({ challenge, today, archived }: ChallengeCardProps) {
  const headingId = useId();
  const over = isOver(challenge, archived);
  const outcome = outcomeOf(challenge, over);
  const note = sizesNote(challenge.teams);
  const [first, second] = challenge.teams;

  return (
    <section
      aria-labelledby={headingId}
      className="flex animate-slide-up flex-col gap-2.5 rounded-link border-3 border-ink bg-sky p-3.5 text-ink shadow-sky"
    >
      <div className="flex items-center justify-between gap-2.5">
        <h2 id={headingId} className="m-0 font-display text-sub leading-none">
          {challenge.title}
        </h2>
        <p className="m-0 flex-none rounded-lg bg-ink px-2 py-[5px] text-label font-black tracking-label text-sun">
          {over ? "FINITA" : endsBadge(challenge.week_end, today)}
        </p>
      </div>
      <p className="m-0 text-lead leading-[1.3] font-black">{challenge.rule}</p>
      {first && second && (
        <div className="flex items-center gap-2.5">
          <TeamBox team={first} highlighted={outcome ? outcome === first.key : first.mine} winner={outcome === first.key} />
          <p aria-hidden="true" className="m-0 font-display text-body">
            VS
          </p>
          <TeamBox team={second} highlighted={outcome ? outcome === second.key : second.mine} winner={outcome === second.key} />
        </div>
      )}
      {outcome === "draw" && <p className="m-0 text-center font-display text-lead leading-none">Pareggio</p>}
      {note && <p className="m-0 text-center text-small font-black">{note}</p>}
    </section>
  );
}
