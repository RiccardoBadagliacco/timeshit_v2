import { Skeleton } from "@/components/ui/Skeleton";

export function WcHeaderSkeleton() {
  return (
    <div role="status" aria-busy="true">
      <span className="sr-only">Caricamento del profilo</span>
      <Skeleton className="h-[172px] rounded-card" />
    </div>
  );
}
