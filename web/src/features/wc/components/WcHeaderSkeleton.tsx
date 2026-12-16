import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

// Same box as WcHeader (stamp + calendar, greeting, one row of chips) so the sky card replaces it without moving the page.
export function WcHeaderSkeleton() {
  return (
    <SkeletonRegion label="Caricamento del profilo" className="flex h-[186px] flex-col justify-between rounded-card border-2 border-line bg-surface p-4">
      <div className="flex justify-between">
        <Skeleton radius="key" tone="line" className="h-[26px] w-36" />
        <Skeleton radius="key" tone="line" className="h-11 w-28" />
      </div>
      <Skeleton shape="line" className="h-5 w-48" />
      <div className="flex gap-2">
        <Skeleton radius="chip" tone="line" className="h-11 flex-1" />
        <Skeleton radius="chip" tone="line" className="h-11 w-14" />
        <Skeleton radius="chip" tone="line" className="h-11 w-[72px]" />
      </div>
    </SkeletonRegion>
  );
}
