import { HudSkeleton } from "@/features/profile/components/HudSkeleton";
import { Skeleton } from "@/components/ui/Skeleton";
import { ShellFrame } from "./ShellFrame";

export function ShellSkeleton() {
  return (
    <ShellFrame
      header={
        <div className="flex flex-col gap-4">
          <HudSkeleton />
          <Skeleton className="h-11 w-44" />
        </div>
      }
      footer={<Skeleton className="h-[72px] w-full rounded-card" />}
    >
      <Skeleton className="h-40 w-full rounded-card" />
    </ShellFrame>
  );
}
