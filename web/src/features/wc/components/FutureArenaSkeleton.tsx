import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

// Same boxes as SeasonFrameCard and BucketVote, so the cards replace it without moving the page.
export function FutureArenaSkeleton() {
  return (
    <SkeletonRegion label="Caricamento della classifica" className="flex flex-col gap-4">
      <Skeleton radius="entry" className="h-[133px] w-full" />
      <Skeleton radius="card" className="h-[214px] w-full" />
    </SkeletonRegion>
  );
}
