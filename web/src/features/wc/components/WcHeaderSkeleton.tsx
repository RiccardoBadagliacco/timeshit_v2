import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

// Same box as WcHeader (stamp, greeting, two counters) so the sky card replaces it without moving the page.
export function WcHeaderSkeleton() {
  return (
    <SkeletonRegion label="Caricamento del profilo" className="flex h-[216px] flex-col justify-between rounded-card border-2 border-line bg-surface p-4">
      <div className="flex flex-col gap-2">
        <Skeleton radius="key" tone="line" className="h-[23px] w-24" />
        <Skeleton shape="line" className="h-7 w-48" />
        <Skeleton shape="line" className="h-3 w-40" />
      </div>
      <div className="flex gap-2">
        <Skeleton radius="chip" tone="line" className="h-[34px] w-[88px]" />
        <Skeleton radius="chip" tone="line" className="h-[34px] w-[104px]" />
      </div>
    </SkeletonRegion>
  );
}
