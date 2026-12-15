import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

// Pins and bubbles on the map's own frame: the frame is already on screen, so only the markers are placeholders.
export function GeoSkeleton() {
  return (
    <SkeletonRegion label="Caricamento mappa" className="pointer-events-none absolute inset-0">
      <Skeleton shape="circle" tone="surface" className="absolute top-[150px] left-[60px] size-[46px]" />
      <Skeleton shape="circle" tone="surface" className="absolute top-[128px] left-[196px] size-[46px]" />
      <Skeleton shape="circle" tone="surface" className="absolute top-[206px] left-[262px] size-[46px]" />
      <Skeleton shape="circle" tone="surface" className="absolute top-[262px] left-[120px] size-[46px]" />
      <Skeleton shape="circle" tone="surface" className="absolute top-[318px] left-[232px] size-[46px]" />
    </SkeletonRegion>
  );
}
