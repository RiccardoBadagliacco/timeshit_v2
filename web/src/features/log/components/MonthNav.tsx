import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { monthName } from "../lib/monthCalendar";

interface MonthNavProps {
  season: number;
  month: number;
  /** Total logs of the month, null while it is not known. */
  total: number | null;
  canPrev: boolean;
  canNext: boolean;
  onPrev: () => void;
  onNext: () => void;
}

export function MonthNav({ season, month, total, canPrev, canNext, onPrev, onNext }: MonthNavProps) {
  return (
    <div className="flex items-center gap-2.5">
      <Button variant="inset" size="icon" aria-label="Mese precedente" disabled={!canPrev} onClick={onPrev}>
        <Icon name="chevron-left" size={20} strokeWidth={3} />
      </Button>
      <div aria-live="polite" className="flex flex-1 flex-col items-center gap-[3px]">
        <h2 className="m-0 font-display text-title leading-none">
          {monthName(month)} {season}
        </h2>
        <p className="m-0 text-body font-black text-mute">Loot Totale: {total ?? "–"}</p>
      </div>
      <Button variant="inset" size="icon" aria-label="Mese successivo" disabled={!canNext} onClick={onNext}>
        <Icon name="chevron-right" size={20} strokeWidth={3} />
      </Button>
    </div>
  );
}
