import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";
import { cn } from "@/lib/cn";

const LINES = ["l0", "l1", "l2", "l3", "l4", "l5", "l6", "l7"] as const;
// The second row's captions wrap to two lines, which makes it taller.
const KPIS = [
  { key: "massa", height: "h-[87px]" },
  { key: "xp", height: "h-[87px]" },
  { key: "streak", height: "h-[118.5px]" },
  { key: "record", height: "h-[118.5px]" },
] as const;

// A section card keeps its measured height (a full bulletin) and draws a title and a few rows inside it.
function SectionSkeleton({ height }: { height: string }) {
  return (
    <div aria-hidden="true" className={cn("flex flex-col gap-3 overflow-hidden rounded-link border-2 border-line bg-surface p-4", height)}>
      <Skeleton shape="line" className="h-4 w-28" />
      {LINES.map((line) => (
        <Skeleton key={line} shape="line" className="h-2.5 w-full" />
      ))}
    </div>
  );
}

// Same order as BulletinContent: regularity, summary, then the three section cards.
export function BulletinSkeleton() {
  return (
    <SkeletonRegion label="Caricamento bollettino" className="flex flex-col gap-3">
      <Skeleton radius="card" className="h-[261px]" />
      <div className="flex flex-col gap-2">
        <Skeleton radius="hud" className="h-[147.5px]" />
        <div className="grid grid-cols-2 gap-2">
          {KPIS.map((kpi) => (
            <Skeleton key={kpi.key} radius="tile" className={kpi.height} />
          ))}
        </div>
      </div>
      <SectionSkeleton height="h-[571px]" />
      <SectionSkeleton height="h-[419.5px]" />
      <SectionSkeleton height="h-[493.5px]" />
    </SkeletonRegion>
  );
}
