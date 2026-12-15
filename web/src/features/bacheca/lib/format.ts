import type { ConfigOut, FeedItemOut } from "@/lib/api/types";
import { STEP_ORDER, labelOf } from "@/features/wc/lib/choices";
import { TAGS } from "@/features/wc/lib/tags";
import { formatDayMonth } from "@/lib/format";
import { formatRomeTime, romeToday } from "@/lib/romeTime";

const DAY_MS = 86_400_000;

function dayNumber(isoDate: string): number {
  const [year = 0, month = 1, day = 1] = isoDate.split("-").map(Number);
  return Date.UTC(year, month - 1, day) / DAY_MS;
}

/** "oggi · 12:50", "ieri · 12:41" or "9 nov · 07:41", in Rome time like the rest of the game. */
export function feedWhen(localDate: string, occurredAt: string, now: number): string {
  const time = formatRomeTime(occurredAt);
  const daysAgo = dayNumber(romeToday(now).iso) - dayNumber(localDate);
  if (daysAgo === 0) return `oggi · ${time}`;
  if (daysAgo === 1) return `ieri · ${time}`;
  return `${formatDayMonth(localDate)} · ${time}`;
}

/** "Normale · Media · Serpente · Casa": the WC log's labels, in the WC log's order; the shape is optional. */
export function sessionLine(item: FeedItemOut, config: ConfigOut | undefined): string {
  return STEP_ORDER.map((step) => labelOf(config, step, item[step])).filter((label) => label !== null).join(" · ");
}

export function tagLabel(slug: string): string {
  return TAGS.find((tag) => tag.slug === slug)?.label ?? slug;
}
