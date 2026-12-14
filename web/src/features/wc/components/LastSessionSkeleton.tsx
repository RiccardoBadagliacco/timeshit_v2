import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

const TILES = ["consistency", "size", "shape", "location"] as const;

// Same box as LastSessionCard: title and XP row, the four picks, the repeat button.
export function LastSessionSkeleton() {
  return (
    <SkeletonRegion label="Caricamento ultima seduta" className="mt-2 flex h-[228px] flex-col gap-3 rounded-hud border-2 border-line bg-surface p-3.5">
      <div className="flex items-center justify-between gap-2.5 pt-1">
        <Skeleton shape="line" className="h-5 w-32" />
        <Skeleton radius="chip" tone="line" className="h-6 w-16" />
      </div>
      <div className="grid grid-cols-4 gap-2">
        {TILES.map((tile) => (
          <Skeleton key={tile} tone="line" className="h-[84px]" />
        ))}
      </div>
      <Skeleton radius="key" tone="line" className="mt-auto h-12 w-full" />
    </SkeletonRegion>
  );
}
