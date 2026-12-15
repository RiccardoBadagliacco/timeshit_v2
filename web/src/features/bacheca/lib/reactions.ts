import type { IconName } from "@/components/ui/iconPaths";
import type { ReactionOut } from "@/lib/api/types";

export type ReactionId = ReactionOut["emoji"];

// The API's allowlist: these are icon ids of the design, not unicode emoji.
export const REACTIONS: ReadonlyArray<{ id: ReactionId; label: string; icon: IconName }> = [
  { id: "flush", label: "Sciacquone", icon: "flush" },
  { id: "rispetto", label: "Rispetto", icon: "rispetto" },
  { id: "naso", label: "Naso tappato", icon: "naso" },
];

export interface ReactionState {
  count: number;
  mine: boolean;
}

export function stateOf(reactions: readonly ReactionOut[], emoji: ReactionId): ReactionState {
  const found = reactions.find((reaction) => reaction.emoji === emoji);
  return { count: found?.count ?? 0, mine: found?.mine ?? false };
}

export function withState(reactions: readonly ReactionOut[], emoji: ReactionId, next: ReactionState): ReactionOut[] {
  if (!reactions.some((reaction) => reaction.emoji === emoji)) return [...reactions, { emoji, ...next }];
  return reactions.map((reaction) => (reaction.emoji === emoji ? { ...reaction, ...next } : reaction));
}

/** The caller's own reaction switched on or off: the count follows, and doing it twice changes nothing. */
export function withMine(reactions: readonly ReactionOut[], emoji: ReactionId, mine: boolean): ReactionOut[] {
  const current = stateOf(reactions, emoji);
  if (current.mine === mine) return [...reactions];
  return withState(reactions, emoji, { mine, count: Math.max(0, current.count + (mine ? 1 : -1)) });
}

export function reactionLabel(label: string, count: number): string {
  return `${label}, ${count} ${count === 1 ? "reazione" : "reazioni"}`;
}
