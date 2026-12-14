import { Skeleton } from "@/components/ui/Skeleton";

export function HudSkeleton() {
  return (
    <div
      role="status"
      aria-busy="true"
      className="box-border flex min-h-[76px] w-full items-center gap-3 rounded-hud border-2 border-line bg-surface px-3 py-2.5 shadow-hud"
    >
      <span className="sr-only">Caricamento profilo</span>
      <Skeleton className="size-[50px] shrink-0 rounded-tile" />
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <Skeleton className="h-4 w-2/3" />
        <Skeleton className="h-2.5 w-full rounded-pill" />
      </div>
      <Skeleton className="h-9 w-[72px] shrink-0" />
    </div>
  );
}
