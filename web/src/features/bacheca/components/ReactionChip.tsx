import { Icon } from "@/components/ui/Icon";
import type { IconName } from "@/components/ui/iconPaths";
import { cn } from "@/lib/cn";
import { reactionLabel } from "../lib/reactions";

interface ReactionChipProps {
  label: string;
  icon: IconName;
  count: number;
  mine: boolean;
  /** On the caller's own (cream) card the idle chips are drawn dark on light. */
  onCream: boolean;
  interactive: boolean;
  onToggle: () => void;
}

export function ReactionChip({ label, icon, count, mine, onCream, interactive, onToggle }: ReactionChipProps) {
  return (
    <button
      type="button"
      aria-pressed={mine}
      aria-label={reactionLabel(label, count)}
      disabled={!interactive}
      onClick={onToggle}
      className={cn(
        "press flex min-h-9 cursor-pointer items-center gap-1.5 rounded-pill border-2 px-2.5 text-body font-black disabled:cursor-default",
        mine
          ? "border-ink bg-sun text-ink"
          : onCream
            ? "border-ink bg-transparent text-ink"
            : "border-line bg-transparent text-cream",
      )}
    >
      <Icon name={icon} size={16} strokeWidth={2.5} />
      <span aria-hidden="true">{count}</span>
    </button>
  );
}
