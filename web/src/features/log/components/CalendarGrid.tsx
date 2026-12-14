import { toIsoDate } from "@/lib/romeTime";
import { WEEKDAY_SHORT, dayTitle, daysInMonth, leadingBlanks, monthName } from "../lib/monthCalendar";
import { DayCell } from "./DayCell";

interface CalendarGridProps {
  year: number;
  month: number;
  /** Log count per YYYY-MM-DD date; days without logs are simply absent. */
  counts: ReadonlyMap<string, number>;
  selectedDate: string | null;
  todayIso: string;
  onSelect: (date: string) => void;
}

export function CalendarGrid({ year, month, counts, selectedDate, todayIso, onSelect }: CalendarGridProps) {
  const blanks = leadingBlanks(year, month);
  const total = daysInMonth(year, month);

  return (
    <>
      <div aria-hidden="true" className="grid grid-cols-7 gap-0.5 text-center text-label font-black tracking-badge text-mute phone:gap-1">
        {WEEKDAY_SHORT.map((weekday) => (
          <div key={weekday}>{weekday}</div>
        ))}
      </div>
      <div role="group" aria-label={`Giorni di ${monthName(month)} ${year}`} className="grid grid-cols-7 gap-0.5 phone:gap-1">
        {Array.from({ length: blanks }, (_, index) => (
          <div key={`blank-${index}`} aria-hidden="true" className="h-[50px]" />
        ))}
        {Array.from({ length: total }, (_, index) => {
          const day = index + 1;
          const date = toIsoDate(year, month, day);
          const count = counts.get(date) ?? 0;
          const position = blanks + index;
          return (
            <DayCell
              key={date}
              day={day}
              label={`${dayTitle(date)}, ${count === 0 ? "nessun log" : `${count} log`}`}
              count={count}
              wave={Math.floor(position / 7) + (position % 7)}
              isToday={date === todayIso}
              isFuture={date > todayIso}
              selected={date === selectedDate}
              onSelect={() => onSelect(date)}
            />
          );
        })}
      </div>
    </>
  );
}
