import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";

export type DuelWinner = "me" | "opponent" | "tie";

interface DuelCategoryProps {
  label: string;
  mine: string;
  theirs: string;
  winner: DuelWinner;
  opponentName: string;
  index: number;
}

const CELL = "flex-1 rounded-cell border-2 px-2 py-1.5 text-center font-display text-lead leading-none tabular-nums";

export function DuelCategory({ label, mine, theirs, winner, opponentName, index }: DuelCategoryProps) {
  const verdict = winner === "tie" ? "pari" : winner === "me" ? "vinci tu" : `vince ${opponentName}`;
  return (
    <li className={cn("flex animate-slide-up flex-col gap-1", stagger(index + 1))}>
      <span aria-hidden="true" className="text-label font-black tracking-label text-ink-mute">
        {label.toUpperCase()}
      </span>
      <span aria-hidden="true" className="flex items-center gap-2">
        <span className={cn(CELL, winner === "me" ? "border-ink bg-sun" : "border-cream-line bg-transparent")}>{mine}</span>
        <span className="w-10 text-center font-display text-lead">{winner === "tie" ? "=" : winner === "me" ? "◀" : "▶"}</span>
        <span className={cn(CELL, winner === "opponent" ? "border-ink bg-sun" : "border-cream-line bg-transparent")}>{theirs}</span>
      </span>
      <span className="sr-only">
        {label}: tu {mine}, {opponentName} {theirs}, {verdict}
      </span>
    </li>
  );
}
