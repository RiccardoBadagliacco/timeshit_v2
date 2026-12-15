import type { WrappedOut } from "../types";
import { daysText, formatKg, sessionsText } from "./format";

// Only the caller's own numbers: no handles, no group figures, nothing about anybody else.
export function shareText(data: WrappedOut): string {
  const title = `Il mio Poop Wrapped ${data.season} su Timeshit`;
  const lines = [
    data.partial ? `${title} (dati fino a oggi)` : title,
    `${sessionsText(data.total)} · ${formatKg(data.kg)}`,
    `Livello ${data.level} · ${data.rank_title}`,
  ];
  if (data.rank !== null) lines.push(`#${data.rank} in classifica`);
  if (data.streak_max > 0) lines.push(`Record: ${daysText(data.streak_max)} di fila`);
  if (data.top_trophy) lines.push(`${data.partial ? "Trofeo più raro" : "Trofeo dell'anno"}: ${data.top_trophy.emoji} ${data.top_trophy.title}`);
  return lines.join("\n");
}
