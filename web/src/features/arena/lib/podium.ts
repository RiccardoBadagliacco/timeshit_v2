import type { LeaderboardRowOut } from "@/lib/api/types";

const VISUAL_ORDER = [2, 1, 3] as const;

/** Second, first, third: the order the podium is drawn in, so the DOM and the tab order match the screen. */
export function podiumInVisualOrder(rows: readonly LeaderboardRowOut[]): LeaderboardRowOut[] {
  return VISUAL_ORDER.flatMap((rank) => rows.filter((row) => row.rank === rank));
}
