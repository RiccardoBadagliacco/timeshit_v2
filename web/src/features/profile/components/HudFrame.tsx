import type { ReactNode } from "react";

interface HudFrameProps {
  children: ReactNode;
}

export function HudFrame({ children }: HudFrameProps) {
  return (
    <div className="box-border flex h-[76px] w-full items-center gap-2.5 rounded-hud border-2 border-line bg-surface py-[9px] pr-[9px] pl-3 text-cream shadow-hud">
      {children}
    </div>
  );
}
