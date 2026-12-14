import { Skeleton } from "@/components/ui/Skeleton";

export function CalendarSkeleton() {
  return (
    <div role="status" aria-busy="true" className="grid grid-cols-7 gap-0.5 phone:gap-1">
      <span className="sr-only">Caricamento calendario</span>
      {Array.from({ length: 35 }, (_, index) => (
        <Skeleton key={index} className="h-[50px] rounded-cell" />
      ))}
    </div>
  );
}
