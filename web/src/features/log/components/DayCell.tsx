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
  let tone = "border-bg-dot bg-bg text-fg";
  if (isToday) tone = "border-ink bg-sky text-ink";
  else if (count > 0) tone = "border-ink bg-sun text-ink";
  else if (isFuture) tone = "border-bg-dot bg-bg text-dim";

  return (
    <div className={cn("relative min-w-0 animate-pop-in", stagger(wave))}>
      <button
        type="button"
        aria-label={label}
        aria-pressed={selected}
        aria-current={isToday ? "date" : undefined}
        disabled={isFuture}
        onClick={onSelect}
        className={cn(
          "press box-border flex h-[50px] w-full min-w-0 cursor-pointer flex-col items-center rounded-cell border-2 px-0 py-1 disabled:cursor-default",
          tone,
          selected && "shadow-select",
        )}
      >
        <span aria-hidden="true" className="text-body leading-none font-black">
          {day}
        </span>
      </button>
      {count > 0 && (
        // Outside the button so its visible text is the day alone, which the spoken name ("Lunedì 9 Novembre, 2 log") contains.
        <span className="pointer-events-none absolute inset-x-0 bottom-1.5 flex justify-center">
          <span
            aria-hidden="true"
            className="flex h-5 min-w-[22px] items-center justify-center rounded-count border-2 border-ink bg-brown px-1 font-display text-label leading-none text-white"
          >
            {count}
          </span>
        </span>
      )}
    </div>
  );
}
