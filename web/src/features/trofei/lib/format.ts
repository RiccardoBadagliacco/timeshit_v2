import type { CounterOut } from "../types";

const SHORT_DATE = new Intl.DateTimeFormat("it-IT", {
  timeZone: "Europe/Rome",
  day: "numeric",
  month: "short",
  year: "numeric",
});

const LONG_DATE = new Intl.DateTimeFormat("it-IT", {
  timeZone: "Europe/Rome",
  day: "numeric",
  month: "long",
  year: "numeric",
});

const PERCENT = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 1 });

export function formatUnlockDate(isoDateTime: string | null, style: "short" | "long"): string | null {
  if (isoDateTime === null) return null;
  const time = Date.parse(isoDateTime);
  if (Number.isNaN(time)) return null;
  return (style === "short" ? SHORT_DATE : LONG_DATE).format(time);
}

/** How many players hold the trophy; null when the season has no active player to compare with. */
export function rarityText(percent: number | null): string | null {
  if (percent === null) return null;
  if (percent <= 0) return "Nessun giocatore lo ha ancora sbloccato";
  return `Sbloccato dal ${PERCENT.format(percent)}% dei giocatori`;
}

// The API already clamps current to target; the min() keeps the display coherent should that ever change.
export function counterText(counter: CounterOut): string {
  return `${Math.min(counter.current, counter.target)}/${counter.target}`;
}
