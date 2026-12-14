import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";
import { WEEKDAY_SHORT, daysInMonth, leadingBlanks } from "../lib/monthCalendar";

interface CalendarSkeletonProps {
  year: number;
  month: number;
}

// Sits under the real MonthNav and has the weekday row plus as many 50px weeks as CalendarGrid will, so the month does not jump when it loads.
export function CalendarSkeleton({ year, month }: CalendarSkeletonProps) {
  const weeks = Math.ceil((leadingBlanks(year, month) + daysInMonth(year, month)) / 7);
  return (
    <SkeletonRegion label="Caricamento calendario" className="flex flex-col gap-3">
      <div className="grid grid-cols-7 gap-0.5 phone:gap-1">
        {WEEKDAY_SHORT.map((weekday) => (
          <div key={weekday} className="flex h-[16.5px] items-center justify-center">
            <Skeleton shape="line" className="h-[11px] w-7" />
          </div>
        ))}
      </div>
      <div className="grid grid-cols-7 gap-0.5 phone:gap-1">
        {Array.from({ length: weeks * 7 }, (_, index) => (
          <Skeleton key={index} radius="cell" className="h-[50px]" />
        ))}
      </div>
    </SkeletonRegion>
  );
}
