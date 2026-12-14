import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";
import type { SeasonKind } from "@/features/season/types";

interface ReadOnlyNoticeProps {
  season: number;
  kind: SeasonKind;
  currentSeason: number | null;
  onGoCurrent: (year: number) => void;
}

export function ReadOnlyNotice({ season, kind, currentSeason, onGoCurrent }: ReadOnlyNoticeProps) {
  const title = kind === "upcoming" ? `La stagione ${season} non è ancora iniziata` : `Stagione ${season} in sola lettura`;
  return (
    <Card role="note" aria-labelledby="wc-readonly-title" className="flex items-start gap-3 p-3.5">
      <span
        aria-hidden="true"
        className="flex size-11 shrink-0 -rotate-4 items-center justify-center rounded-tile border-3 border-ink bg-sun text-ink"
      >
        <Icon name="lock" size={22} />
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <p id="wc-readonly-title" className="m-0 font-display text-lead leading-tight">
          {title}
        </p>
        <p className="m-0 text-small text-mute">Qui non si registrano sedute: il verbale è chiuso a chiave.</p>
        {currentSeason !== null && currentSeason !== season && (
          <Button variant="outline" className="self-start" onClick={() => onGoCurrent(currentSeason)}>
            Vai alla stagione {currentSeason}
          </Button>
        )}
      </div>
    </Card>
  );
}
