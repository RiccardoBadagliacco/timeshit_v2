import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

// One EntryCard tall: most days have a single log, and an empty day is shorter than any list.
export function EntriesSkeleton() {
  return (
    <SkeletonRegion label="Caricamento log">
      <Skeleton radius="entry" className="h-[82px]" />
    </SkeletonRegion>
  );
}
