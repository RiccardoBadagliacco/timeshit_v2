"use client";

import { Suspense, type ReactNode } from "react";
import { Hud } from "@/features/profile/components/Hud";
import { Nav } from "@/features/navigation/components/Nav";
import { SeasonProvider } from "@/features/season/components/SeasonProvider";
import { SeasonSwitcher } from "@/features/season/components/SeasonSwitcher";
import { ShellFrame } from "./ShellFrame";
import { ShellSkeleton } from "./ShellSkeleton";

interface AppShellProps {
  children: ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  // useSearchParams needs a Suspense boundary: the static export renders the skeleton and the
  // season (read from the URL) is resolved on the client.
  return (
    <Suspense fallback={<ShellSkeleton />}>
      <SeasonProvider fallback={<ShellSkeleton />}>
        <ShellFrame
          header={
            <div className="flex flex-col gap-4">
              <Hud />
              <SeasonSwitcher />
            </div>
          }
          footer={<Nav />}
        >
          {children}
        </ShellFrame>
      </SeasonProvider>
    </Suspense>
  );
}
