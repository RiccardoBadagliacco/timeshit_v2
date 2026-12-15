import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";
import { cn } from "@/lib/cn";

const LINES = ["l0", "l1", "l2", "l3", "l4", "l5"] as const;
// The second row's captions wrap to two lines, which makes it taller.
const KPIS = [
  { key: "massa", height: "h-[87px]" },
  { key: "peso", height: "h-[87px]" },
  { key: "giocatori", height: "h-[103.5px]" },
  { key: "giorni", height: "h-[103.5px]" },
] as const;

// A section card keeps a plausible height and draws a title and a few rows inside it.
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

// Same order as StatsContent: totals, then the section cards.
export function StatsSkeleton() {
  return (
    <SkeletonRegion label="Caricamento statistiche" className="flex flex-col gap-3">
      <div className="flex flex-col gap-2">
        <Skeleton radius="hud" className="h-[91px]" />
        <div className="grid grid-cols-2 gap-2">
          {KPIS.map((kpi) => (
            <Skeleton key={kpi.key} radius="tile" className={kpi.height} />
          ))}
        </div>
      </div>
      <SectionSkeleton height="h-[420px]" />
      <SectionSkeleton height="h-[360px]" />
      <SectionSkeleton height="h-[200px]" />
    </SkeletonRegion>
  );
}
