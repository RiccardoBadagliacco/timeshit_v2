import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

// Same box as WcHeader (stamp, greeting, streak, two counters, calendar link) so the sky card replaces it without moving the page.
export function WcHeaderSkeleton() {
  return (
    <SkeletonRegion label="Caricamento del profilo" className="flex h-[345px] flex-col justify-between rounded-card border-2 border-line bg-surface p-4">
      <div className="flex flex-col gap-2">
        <Skeleton radius="key" tone="line" className="h-[23px] w-24" />
        <Skeleton shape="line" className="h-7 w-48" />
        <Skeleton shape="line" className="h-3 w-40" />
      </div>
      <Skeleton radius="tile" tone="line" className="h-14 w-full" />
      <div className="flex gap-2">
        <Skeleton radius="chip" tone="line" className="h-9 w-[88px]" />
        <Skeleton radius="chip" tone="line" className="h-9 w-[104px]" />
      </div>
      <Skeleton radius="tile" tone="line" className="h-12 w-full" />
    </SkeletonRegion>
  );
}
