import { HudFrame } from "@/features/profile/components/HudFrame";
import { HudSkeleton } from "@/features/profile/components/HudSkeleton";
import { Skeleton } from "@/components/ui/Skeleton";
import { ShellFrame } from "./ShellFrame";

export function ShellSkeleton() {
  return (
    <ShellFrame
      header={
        <HudFrame>
          <HudSkeleton />
          <Skeleton className="h-[54px] w-[88px] shrink-0 rounded-trigger" />
        </HudFrame>
      }
      footer={<Skeleton className="h-[72px] w-full rounded-card" />}
    >
      <Skeleton className="h-40 w-full rounded-card" />
    </ShellFrame>
  );
}
