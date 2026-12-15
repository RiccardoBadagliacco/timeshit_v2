import type { ReactNode } from "react";
import { Card } from "./Card";
import { Icon } from "./Icon";
import type { IconName } from "./iconPaths";

interface EmptyStateProps {
  icon: IconName;
  title: string;
  description?: string;
  children?: ReactNode;
}

export function EmptyState({ icon, title, description, children }: EmptyStateProps) {
  return (
    <Card className="flex flex-col items-center gap-3 px-4 py-8 text-center">
      <div
        aria-hidden="true"
        className="flex size-14 animate-pop-in -rotate-4 items-center justify-center rounded-tile border-3 border-ink bg-sun text-ink"
      >
        <Icon name={icon} size={28} />
      </div>
      <h2 className="font-display text-title leading-none">{title}</h2>
      {description && <p className="m-0 max-w-[28ch] text-body text-mute">{description}</p>}
      {children}
    </Card>
  );
}
