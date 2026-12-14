import type { ReactNode } from "react";

interface ShellFrameProps {
  header: ReactNode;
  footer: ReactNode;
  children: ReactNode;
}

export function ShellFrame({ header, footer, children }: ShellFrameProps) {
  return (
    <div className="min-h-dvh bg-dots">
      <div className="mx-auto flex min-h-dvh w-full max-w-app flex-col gap-4 px-4 pt-[max(1rem,env(safe-area-inset-top))]">
        {header}
        <main id="contenuto" className="flex flex-1 flex-col gap-4">
          {children}
        </main>
        <div className="sticky bottom-0 z-30 -mx-4 mt-auto bg-linear-to-t from-bg from-70% to-transparent px-4 pt-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
          {footer}
        </div>
      </div>
    </div>
  );
}
