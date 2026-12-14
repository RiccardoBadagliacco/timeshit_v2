import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

// Sits inside HudFrame, next to the season button: same 54px level tile and three-row column as HudView.
export function HudSkeleton() {
  return (
    <SkeletonRegion label="Caricamento profilo" className="flex min-w-0 flex-1 items-center gap-2.5">
      <Skeleton tone="line" className="size-[54px] shrink-0" />
      <div className="flex min-w-0 flex-1 flex-col gap-[5px]">
        <Skeleton shape="line" className="h-4 w-2/3" />
        <Skeleton shape="line" className="h-[11px] w-1/3" />
        <Skeleton shape="line" className="h-2 w-full" />
      </div>
    </SkeletonRegion>
  );
}
