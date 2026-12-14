import type { Ref } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import type { SeasonOut } from "@/lib/api/types";
import { seasonKind } from "../lib/seasonResolution";
import { SeasonOption } from "./SeasonOption";

interface SeasonPopoverProps {
  ref?: Ref<HTMLDivElement>;
  seasons: readonly SeasonOut[];
  selected: number;
  now: number;
  onSelect: (year: number) => void;
  onClose: () => void;
}

// Positioned against the HUD wrapper (see Hud): right under the card, as wide as the app column.
export function SeasonPopover({ ref, seasons, selected, now, onSelect, onClose }: SeasonPopoverProps) {
  const focusYear = seasons.some((candidate) => candidate.year === selected) ? selected : seasons[0]?.year;
  return (
    <div
      ref={ref}
      role="dialog"
      aria-label="Scegli la stagione"
      data-surface="cream"
      className="absolute inset-x-0 top-[86px] flex max-h-[calc(100dvh-7rem)] origin-top-right animate-popover-in flex-col gap-2 overflow-y-auto rounded-link border-3 border-ink bg-cream p-3 text-ink shadow-sheet"
    >
      <div className="flex items-center justify-between gap-2.5 px-0.5">
        <h2 className="m-0 font-display text-name leading-none">Cambia stagione</h2>
        <Button variant="light" size="icon" onClick={onClose} aria-label="Chiudi">
          <Icon name="close" size={18} strokeWidth={3} />
        </Button>
      </div>
      {seasons.map((candidate, index) => (
        <SeasonOption
          key={candidate.year}
          season={candidate}
          kind={seasonKind(candidate, now)}
          selected={candidate.year === selected}
          now={now}
          index={index}
          autoFocus={candidate.year === focusYear}
          onSelect={onSelect}
        />
      ))}
    </div>
  );
}
