import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

// The height of the card of a running week with even teams: the title wraps beside the badge and the rule takes three lines.
export function ChallengeSkeleton() {
  return (
    <SkeletonRegion label="Caricamento sfida">
      <Skeleton radius="hud" className="h-[236.5px]" />
    </SkeletonRegion>
  );
}
