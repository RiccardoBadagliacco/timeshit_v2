import type { ReactionOut } from "@/lib/api/types";
import { REACTIONS, stateOf, type ReactionId } from "../lib/reactions";
import { ReactionChip } from "./ReactionChip";

interface ReactionBarProps {
  reactions: readonly ReactionOut[];
  /** False in a closed season: the chips stay, as a read-only count, and the empty ones go. */
  interactive: boolean;
  onCream: boolean;
  onToggle: (emoji: ReactionId, mine: boolean) => void;
}

export function ReactionBar({ reactions, interactive, onCream, onToggle }: ReactionBarProps) {
  const shown = REACTIONS.map((reaction) => ({ ...reaction, ...stateOf(reactions, reaction.id) })).filter(
    (reaction) => interactive || reaction.count > 0,
  );
  if (shown.length === 0) return null;
  return (
    <div role="group" aria-label="Reazioni" className="-my-1 flex flex-wrap gap-x-2">
      {shown.map(({ id, label, icon, count, mine }) => (
        <ReactionChip
          key={id}
          label={label}
          icon={icon}
          count={count}
          mine={mine}
          onCream={onCream}
          interactive={interactive}
          onToggle={() => onToggle(id, mine)}
        />
      ))}
    </div>
  );
}
