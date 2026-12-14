import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

interface StatTileSkeletonProps {
  label: string;
}

// Same box as StatTile and WaterTile (they share a grid row): label, big number, bar, caption.
export function StatTileSkeleton({ label }: StatTileSkeletonProps) {
  return (
    <SkeletonRegion label={label} className="flex h-full min-h-[94.5px] min-w-0 flex-col gap-[7px] rounded-tile border-2 border-line bg-surface px-2.5 pt-2.5 pb-2">
      <Skeleton shape="line" className="h-2.5 w-1/3" />
      <Skeleton shape="line" className="h-[22px] w-1/2" />
      <Skeleton shape="line" className="h-1.5 w-full" />
      <Skeleton shape="line" className="h-[11px] w-2/3" />
    </SkeletonRegion>
  );
}
