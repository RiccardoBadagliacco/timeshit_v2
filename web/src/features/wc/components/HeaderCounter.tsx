import type { ReactNode } from "react";

interface HeaderCounterProps {
  label: string;
  children: ReactNode;
}

export function HeaderCounter({ label, children }: HeaderCounterProps) {
  return (
    <p className="m-0 flex flex-col items-center justify-center gap-1 rounded-chip border-2 border-ink bg-cream px-3 py-1">
      <span className="text-caption leading-none font-black tracking-label">{label}</span>
      <span className="font-display text-title leading-none">{children}</span>
    </p>
  );
}
