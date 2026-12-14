import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

const TILES = ["total", "active", "record"] as const;

export function MonthKpisSkeleton() {
  return (
    <SkeletonRegion label="Caricamento riepilogo" className="grid grid-cols-3 gap-2">
      {TILES.map((tile) => (
        <Skeleton key={tile} className="h-[76.5px]" />
      ))}
    </SkeletonRegion>
  );
}
