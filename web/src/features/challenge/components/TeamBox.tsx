import type { ChallengeTeamOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { pointsText } from "../lib/challenge";

interface TeamBoxProps {
  team: ChallengeTeamOut;
  /** Sun-coloured: the caller's team while the week runs, the winner once it is over. */
  highlighted: boolean;
  winner: boolean;
}

export function TeamBox({ team, highlighted, winner }: TeamBoxProps) {
  const name = `${team.name}${team.mine ? " (tu)" : ""}`;
  return (
    <div
      role="group"
      aria-label={`${name}, ${pointsText(team.score)}${winner ? ", vincitrice" : ""}`}
      data-winner={winner ? "true" : undefined}
      className={cn(
        "flex min-w-0 flex-1 flex-col gap-1 rounded-key border-2 border-ink p-3",
        highlighted ? "bg-sun" : "bg-cream",
      )}
    >
      <p aria-hidden="true" className="m-0 text-caption font-black break-words">
        {name}
      </p>
      <div aria-hidden="true" className="flex items-center justify-between gap-1">
        <p className="m-0 font-display text-heading leading-none">{team.score}</p>
        {winner && <p className="m-0 rounded-md bg-ink px-2 py-1 text-caption leading-none font-black tracking-label text-sun">VINCE</p>}
      </div>
    </div>
  );
}
