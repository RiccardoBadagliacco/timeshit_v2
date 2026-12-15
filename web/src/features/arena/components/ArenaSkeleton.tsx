import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

const STEPS = ["s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9"] as const;
const ROWS = ["r4", "r5", "r6"] as const;

// Same order and heights as ArenaContent: bucket and ladder, the stats card, the rival card, the podium, the first rows.
export function ArenaSkeleton() {
  return (
    <SkeletonRegion label="Caricamento arena" className="flex flex-col gap-4">
      <div className="flex gap-3.5">
        <Skeleton radius="tile" className="h-[336px] w-[150px] flex-none" />
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          {STEPS.map((step) => (
            <Skeleton key={step} radius="cell" className="h-[30px]" />
          ))}
        </div>
      </div>
      <Skeleton radius="card" className="h-[168.4px]" />
      <Skeleton radius="card" className="h-[289.3px]" />
      <div className="flex h-[45px] flex-col justify-center gap-1.5">
        <Skeleton shape="line" className="h-5 w-32" />
        <Skeleton shape="line" className="h-3 w-48" />
      </div>
      <div className="grid grid-cols-3 items-end gap-2.5">
        <Skeleton radius="tile" className="h-[168px]" />
        <Skeleton radius="tile" className="h-[204px]" />
        <Skeleton radius="tile" className="h-[153px]" />
      </div>
      <div className="flex flex-col gap-2">
        {ROWS.map((row) => (
          <Skeleton key={row} radius="key" className="h-[59.5px]" />
        ))}
      </div>
    </SkeletonRegion>
  );
}
