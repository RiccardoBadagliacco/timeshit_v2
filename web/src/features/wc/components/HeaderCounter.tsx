import type { ReactNode } from "react";

interface HeaderCounterProps {
  label: string;
  children: ReactNode;
}

export function HeaderCounter({ label, children }: HeaderCounterProps) {
  return (
    <p className="m-0 flex items-baseline gap-2 rounded-chip border-2 border-ink bg-cream px-3 py-1.5">
      <span className="text-label font-black tracking-label">{label}</span>
      <span className="font-display text-title leading-none">{children}</span>
    </p>
  );
}
