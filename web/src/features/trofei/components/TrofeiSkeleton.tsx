import { Skeleton } from "@/components/ui/Skeleton";

export function TrofeiSkeleton() {
  return (
    <div role="status" aria-busy="true" className="flex flex-col gap-4">
      <span className="sr-only">Caricamento trofei</span>
      <Skeleton className="h-[104px] rounded-card" />
      <Skeleton className="h-6 w-32" />
      <Skeleton className="h-[92px] rounded-entry" />
      <Skeleton className="h-[92px] rounded-entry" />
      <Skeleton className="h-11 rounded-key" />
      {Array.from({ length: 4 }, (_, index) => (
        <Skeleton key={index} className="h-[84px] rounded-entry" />
      ))}
    </div>
  );
}
