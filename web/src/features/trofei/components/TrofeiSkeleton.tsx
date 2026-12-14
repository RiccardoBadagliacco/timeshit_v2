import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

const TARGETS = ["first", "second", "third"] as const;
const FILTERS = ["all", "done", "todo"] as const;
const TROPHIES = ["first", "second", "third"] as const;

// Same order as TrofeiContent: summary card, "Nel mirino" with three goals, the status filter, the first trophy section.
export function TrofeiSkeleton() {
  return (
    <SkeletonRegion label="Caricamento trofei" className="flex flex-col gap-4">
      <div className="flex h-[97px] flex-col justify-between rounded-card border-2 border-line bg-surface px-4 py-3.5">
        <div className="flex items-center justify-between gap-3">
          <div className="flex flex-col gap-1.5">
            <Skeleton shape="line" className="h-[11px] w-28" />
            <Skeleton shape="line" className="h-[26px] w-36" />
          </div>
          <Skeleton radius="chip" tone="line" className="h-8 w-14" />
        </div>
        <Skeleton shape="line" className="h-2 w-full" />
      </div>
      <div className="flex flex-col gap-3">
        <div className="flex h-[22.5px] items-center">
          <Skeleton shape="line" className="h-4 w-28" />
        </div>
        <div className="flex flex-col gap-3.5">
          {TARGETS.map((target) => (
            <Skeleton key={target} radius="entry" className="h-[85.3px]" />
          ))}
        </div>
      </div>
      <div className="grid grid-cols-3 gap-2">
        {FILTERS.map((filter) => (
          <Skeleton key={filter} radius="key" className="h-11" />
        ))}
      </div>
      <div className="flex flex-col gap-3">
        <div className="flex h-[22.5px] items-center">
          <Skeleton shape="line" className="h-4 w-32" />
        </div>
        <div className="flex flex-col gap-3">
          {TROPHIES.map((trophy) => (
            <Skeleton key={trophy} radius="entry" className="h-[110px]" />
          ))}
        </div>
      </div>
    </SkeletonRegion>
  );
}
