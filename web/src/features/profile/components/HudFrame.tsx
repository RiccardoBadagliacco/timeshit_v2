import type { ReactNode } from "react";

interface HudFrameProps {
  children: ReactNode;
}

export function HudFrame({ children }: HudFrameProps) {
  return (
    <div className="box-border flex h-[76px] w-full items-center gap-2 rounded-hud border-2 border-line bg-surface py-2 pr-2 pl-3 text-fg shadow-hud">
      {children}
    </div>
  );
}
