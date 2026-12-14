import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";

interface DayCellProps {
  day: number;
  /** Spoken name, e.g. "Giovedì 12 Novembre, 1 log". */
  label: string;
  count: number;
  /** Diagonal distance from the top-left cell: the month pops in as a wave. */
  wave: number;
  isToday: boolean;
  isFuture: boolean;
  selected: boolean;
  onSelect: () => void;
}

export function DayCell({ day, label, count, wave, isToday, isFuture, selected, onSelect }: DayCellProps) {
  let tone = "border-bg-dot bg-bg text-cream";
  if (isToday) tone = "border-ink bg-sky text-ink";
  else if (count > 0) tone = "border-ink bg-sun text-ink";
  else if (isFuture) tone = "border-bg-dot bg-bg text-dim";

  return (
    <button
      type="button"
      aria-label={label}
      aria-pressed={selected}
      aria-current={isToday ? "date" : undefined}
      disabled={isFuture}
      onClick={onSelect}
      className={cn(
        "press box-border flex h-[50px] min-w-0 cursor-pointer flex-col items-center justify-between rounded-cell border-2 px-0 py-[5px] animate-pop-in disabled:cursor-default",
        stagger(wave),
        tone,
        selected && "shadow-select",
      )}
    >
      <span aria-hidden="true" className="text-body leading-none font-black">
        {day}
      </span>
      {count > 0 && (
        <span
          aria-hidden="true"
          className="flex h-5 min-w-[22px] items-center justify-center rounded-count border-2 border-ink bg-brown px-1 font-display text-label leading-none text-white"
        >
          {count}
        </span>
      )}
    </button>
  );
}
