import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

// Same box as RivalBox: the title line, the goal line (one text-body line each, 21px) and the bar.
export function RivalBoxSkeleton() {
  return (
    <SkeletonRegion
      label="Aggiorno il rivale"
      className="flex flex-col gap-2 rounded-key border-2 border-ink bg-cream px-3 py-3"
    >
      <span className="flex h-[21px] items-center">
        <Skeleton shape="line" tone="cream" className="h-3.5 w-4/5" />
      </span>
      <span className="flex h-[21px] items-center">
        <Skeleton shape="line" tone="cream" className="h-3.5 w-3/5" />
      </span>
      <Skeleton shape="line" tone="cream" className="h-2 w-full" />
    </SkeletonRegion>
  );
}
