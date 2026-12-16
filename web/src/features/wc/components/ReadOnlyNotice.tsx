import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";

interface ReadOnlyNoticeProps {
  season: number;
  currentSeason: number | null;
}

export function ReadOnlyNotice({ season, currentSeason }: ReadOnlyNoticeProps) {
  const title = `Stagione ${season} in sola lettura`;
  return (
    <Card role="note" aria-labelledby="wc-readonly-title" className="flex items-start gap-3 p-4">
      <span
        aria-hidden="true"
        className="flex size-11 shrink-0 -rotate-4 items-center justify-center rounded-tile border-3 border-ink bg-sun text-ink"
      >
        <Icon name="lock" size={22} />
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <p id="wc-readonly-title" className="m-0 font-display text-lead leading-tight">
          {title}
        </p>
        <p className="m-0 text-caption text-mute">Qui non si registrano sedute: il verbale è chiuso a chiave.</p>
        {currentSeason !== null && currentSeason !== season && (
          <p className="m-0 text-caption text-mute">
            Per registrare, scegli il {currentSeason} dal selettore della stagione in alto.
          </p>
        )}
      </div>
    </Card>
  );
}
