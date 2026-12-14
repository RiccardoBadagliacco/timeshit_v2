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
          <Skeleton radius="trigger" tone="line" className="h-[54px] w-[99px] shrink-0" />
        </HudFrame>
      }
      footer={<Skeleton radius="card" className="h-[72px] w-full" />}
    >
      <Skeleton radius="card" className="h-40 w-full" />
    </ShellFrame>
  );
}
