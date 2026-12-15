import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

const CATEGORIES = ["kg", "entries", "xp", "streak"] as const;

// Same blocks as DuelResult: score line, the two sides, four category rows.
export function DuelSkeleton() {
  return (
    <SkeletonRegion label="Caricamento della sfida" className="flex flex-col gap-3">
      <Skeleton shape="line" tone="line" className="h-[26px] w-40 self-center" />
      <div className="flex gap-2.5">
        <Skeleton radius="key" tone="line" className="h-[61px] flex-1" />
        <Skeleton radius="key" tone="line" className="h-[61px] flex-1" />
      </div>
      <div className="flex flex-col gap-2.5">
        {CATEGORIES.map((category) => (
          <Skeleton key={category} radius="cell" tone="line" className="h-[50px]" />
        ))}
      </div>
    </SkeletonRegion>
  );
}
