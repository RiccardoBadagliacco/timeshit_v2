import { Skeleton } from "@/components/ui/Skeleton";

const STEPS = ["a", "b", "c", "d"] as const;
const TILES = ["1", "2", "3", "4"] as const;

export function StepsSkeleton() {
  return (
    <div role="status" aria-busy="true" className="flex flex-col gap-4">
      <span className="sr-only">Caricamento delle opzioni</span>
      {STEPS.map((step) => (
        <div key={step} className="flex flex-col gap-2.5">
          <Skeleton className="h-5 w-32" />
          <div className="grid grid-cols-4 gap-2">
            {TILES.map((tile) => (
              <Skeleton key={tile} className="h-[84px] rounded-tile" />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
