import type { ReactNode } from "react";

interface ScreenProps {
  children: ReactNode;
}

export function Screen({ children }: ScreenProps) {
  return (
    <main className="min-h-dvh bg-dots">
      <div className="mx-auto flex min-h-dvh w-full max-w-app flex-col justify-center gap-4 p-4 pt-[max(1rem,env(safe-area-inset-top))] pb-[max(1rem,env(safe-area-inset-bottom))]">
        {children}
      </div>
    </main>
  );
}
