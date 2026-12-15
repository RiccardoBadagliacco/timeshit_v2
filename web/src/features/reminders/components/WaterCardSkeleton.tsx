import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

// The height of the water card with its glasses and the two buttons.
export function WaterCardSkeleton() {
  return (
    <SkeletonRegion label="Caricamento acqua">
      <Skeleton radius="hud" className="h-[209px]" />
    </SkeletonRegion>
  );
}
