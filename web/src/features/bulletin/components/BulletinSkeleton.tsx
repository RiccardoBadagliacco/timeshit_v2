import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";
import { cn } from "@/lib/cn";

const LINES = ["l0", "l1", "l2", "l3", "l4", "l5", "l6", "l7"] as const;
// The last tile's label wraps to two lines, which makes the second row taller.
const KPIS = [
  { key: "massa", height: "h-[76px]" },
  { key: "xp", height: "h-[76px]" },
  { key: "streak", height: "h-[87px]" },
  { key: "record", height: "h-[87px]" },
] as const;

// A section card keeps its measured height (a full bulletin) and draws a title and a few rows inside it.
function SectionSkeleton({ height }: { height: string }) {
  return (
    <div aria-hidden="true" className={cn("flex flex-col gap-3 overflow-hidden rounded-link border-2 border-line bg-surface p-3.5", height)}>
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
    <SkeletonRegion label="Caricamento bollettino" className="flex flex-col gap-3.5">
      <Skeleton radius="card" className="h-[197px]" />
      <div className="flex flex-col gap-2.5">
        <Skeleton radius="hud" className="h-[144px]" />
        <div className="grid grid-cols-2 gap-2">
          {KPIS.map((kpi) => (
            <Skeleton key={kpi.key} radius="tile" className={kpi.height} />
          ))}
        </div>
      </div>
      <SectionSkeleton height="h-[541px]" />
      <SectionSkeleton height="h-[400px]" />
      <SectionSkeleton height="h-[458px]" />
    </SkeletonRegion>
  );
}
