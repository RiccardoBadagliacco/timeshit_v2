import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";

const STATS = ["weight", "rank", "level", "streak"] as const;
const FAVOURITES = ["consistency", "size", "shape", "location"] as const;
const RHYTHMS = ["day", "hour", "month", "active"] as const;

// Same order as WrappedContent: recap card, share button, favourites, rhythms, group. Heights are the measured ones of a typical recap.
export function WrappedSkeleton() {
  return (
    <SkeletonRegion label="Caricamento Poop Wrapped" className="flex flex-col gap-4">
      <div className="flex flex-col gap-4 rounded-card border-3 border-line bg-surface px-4.5 py-5">
        <div className="flex flex-col gap-1">
          <Skeleton shape="line" className="h-3 w-24" />
          <Skeleton radius="chip" tone="line" className="h-[76px] w-48" />
          <Skeleton radius="chip" tone="line" className="h-7 w-52" />
        </div>
        <Skeleton radius="hud" tone="line" className="h-[115px]" />
        <div className="grid grid-cols-2 gap-2.5">
          {STATS.map((stat) => (
            <Skeleton key={stat} radius="tile" tone="line" className="h-[82px]" />
          ))}
        </div>
        <Skeleton radius="tile" tone="line" className="h-[103px]" />
      </div>
      <Skeleton radius="entry" className="h-15" />
      <div className="flex flex-col gap-3">
        <div className="flex h-[22.5px] items-center">
          <Skeleton shape="line" className="h-4 w-32" />
        </div>
        <div className="grid grid-cols-2 gap-3">
          {FAVOURITES.map((favourite) => (
            <Skeleton key={favourite} radius="tile" className="h-[139px]" />
          ))}
        </div>
      </div>
      <div className="flex flex-col gap-3">
        <div className="flex h-[22.5px] items-center">
          <Skeleton shape="line" className="h-4 w-28" />
        </div>
        <div className="grid grid-cols-2 gap-3">
          {RHYTHMS.map((rhythm) => (
            <Skeleton key={rhythm} radius="tile" className="h-[82px]" />
          ))}
        </div>
      </div>
      <div className="flex flex-col gap-3">
        <div className="flex h-[22.5px] items-center">
          <Skeleton shape="line" className="h-4 w-24" />
        </div>
        <Skeleton radius="card" className="h-[434px]" />
      </div>
    </SkeletonRegion>
  );
}
