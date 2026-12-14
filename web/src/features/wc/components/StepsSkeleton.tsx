import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";
import { cn } from "@/lib/cn";

// Columns and tile counts of the four steps in the season config: the two-row shape and location groups are already two rows here.
const STEPS = [
  { key: "consistency", columns: "grid-cols-4", tiles: 4 },
  { key: "size", columns: "grid-cols-4", tiles: 4 },
  { key: "shape", columns: "grid-cols-3", tiles: 5 },
  { key: "location", columns: "grid-cols-3", tiles: 6 },
] as const;

export function StepsSkeleton() {
  return (
    <SkeletonRegion label="Caricamento delle opzioni" className="flex flex-col gap-4">
      {STEPS.map((step) => (
        <div key={step.key} className="flex flex-col gap-2.5">
          <div className="flex h-[21.25px] items-center">
            <Skeleton shape="line" className="h-4 w-32" />
          </div>
          <div className={cn("grid gap-2", step.columns)}>
            {Array.from({ length: step.tiles }, (_, index) => (
              <Skeleton key={index} className="h-[84px]" />
            ))}
          </div>
        </div>
      ))}
    </SkeletonRegion>
  );
}
