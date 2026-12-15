import { LinkCard } from "@/components/ui/LinkCard";
import { withSeason } from "@/features/season/lib/seasonResolution";
import type { ArenaOut } from "@/lib/api/types";
import { frameSummary } from "../lib/seasonReset";

interface SeasonFrameCardProps {
  arena: ArenaOut;
  /** The running season, whose podium becomes the frame. */
  current: number;
  next: number;
}

export function SeasonFrameCard({ arena, current, next }: SeasonFrameCardProps) {
  const { badge, description } = frameSummary(arena, current, next);
  return (
    <LinkCard
      href={withSeason("/arena/", current)}
      tone="sky"
      title="Cornice di stagione"
      description={description}
      leading={
        <span
          aria-hidden="true"
          className="flex size-12 shrink-0 -rotate-4 items-center justify-center rounded-key border-3 border-dashed border-ink bg-cream font-display text-handle"
        >
          {badge}
        </span>
      }
    />
  );
}
