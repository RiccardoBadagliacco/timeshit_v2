import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

const CARDS = ["c0", "c1", "c2"] as const;

export function WallSkeleton() {
  return (
    <SkeletonRegion label="Caricamento Wall of WC" className="flex flex-col gap-3.5">
      <Skeleton radius="hud" className="h-[88px]" />
      <Skeleton shape="line" className="h-3 w-24" />
      {CARDS.map((card) => (
        <Skeleton key={card} radius="entry" className="h-[188px]" />
      ))}
    </SkeletonRegion>
  );
}
