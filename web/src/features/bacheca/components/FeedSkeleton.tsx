import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

const CARDS = ["c0", "c1", "c2", "c3", "c4"] as const;

// The height of a post without a note: header, one line of codes and the reactions.
export function FeedSkeleton() {
  return (
    <SkeletonRegion label="Caricamento bacheca" className="m-0 flex flex-col gap-2.5">
      {CARDS.map((card) => (
        <Skeleton key={card} radius="entry" className="h-[143.5px]" />
      ))}
    </SkeletonRegion>
  );
}
