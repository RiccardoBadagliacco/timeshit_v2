import type { ReactNode } from "react";
import { AppShell } from "@/features/shell/components/AppShell";
import { PageTransition } from "@/features/shell/components/PageTransition";

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <AppShell>
      <PageTransition>{children}</PageTransition>
    </AppShell>
  );
}
