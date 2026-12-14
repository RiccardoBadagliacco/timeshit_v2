import type { AchievementOut, CounterOut, TargetOut } from "../types";
import { trophyState } from "./trophyState";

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

// The card's accessible name: status first, so a list of trophies can be scanned by ear.
export function trophyLabel(trophy: AchievementOut): string {
  const name = `Trofeo ${trophy.title}`;
  const state = trophyState(trophy);
  if (state === "done") {
    const date = formatUnlockDate(trophy.unlocked_at, "long");
    return date ? `${name}, sbloccato il ${date}` : `${name}, sbloccato`;
  }
  if (state === "soon") return `${name}, presto disponibile`;
  if (state === "progress" && trophy.progress) {
    return `${name}, bloccato, ${trophy.progress.current} su ${trophy.progress.target}`;
  }
  return `${name}, bloccato`;
}

export function targetLabel(target: TargetOut): string {
  const { current, target: goal } = target.progress;
  return `Trofeo ${target.title}, bloccato, ${current} su ${goal}`;
}
