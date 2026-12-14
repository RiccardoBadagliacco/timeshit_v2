import type { ReactNode } from "react";
import { Button } from "./Button";
import { Card } from "./Card";
import { Icon } from "./Icon";

interface ErrorStateProps {
  title: string;
  description?: string;
  onRetry?: () => void;
  compact?: boolean;
  /** Extra actions shown after the retry button. */
  children?: ReactNode;
}

export function ErrorState({ title, description, onRetry, compact = false, children }: ErrorStateProps) {
  return (
    <Card
      role="alert"
      radius={compact ? "hud" : "card"}
      className={compact ? "flex items-center gap-3 px-3 py-2.5" : "flex flex-col items-center gap-3 px-5 py-8 text-center"}
    >
      <div
        aria-hidden="true"
        className="flex size-11 shrink-0 animate-wiggle -rotate-4 items-center justify-center rounded-tile border-3 border-ink bg-sun text-ink"
      >
        <Icon name="refresh" size={22} />
      </div>
      <div className={compact ? "flex min-w-0 flex-1 flex-col gap-0.5" : "flex flex-col gap-1.5"}>
        <p className="m-0 font-display text-lead leading-tight">{title}</p>
        {description && <p className="m-0 text-small text-mute">{description}</p>}
      </div>
      {onRetry && (
        <Button variant={compact ? "outline" : "primary"} onClick={onRetry}>
          Riprova
        </Button>
      )}
      {children}
    </Card>
  );
}
