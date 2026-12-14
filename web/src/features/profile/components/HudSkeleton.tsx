import { Skeleton } from "@/components/ui/Skeleton";

export function HudSkeleton() {
  return (
    <div role="status" aria-busy="true" className="flex min-w-0 flex-1 items-center gap-2.5">
      <span className="sr-only">Caricamento profilo</span>
      <Skeleton className="size-[54px] shrink-0 rounded-tile" />
      <div className="flex min-w-0 flex-1 flex-col gap-[5px]">
        <Skeleton className="h-4 w-2/3" />
        <Skeleton className="h-[11px] w-1/3" />
        <Skeleton className="h-2 w-full rounded-pill" />
      </div>
    </div>
  );
}
