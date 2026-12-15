import { displayName } from "@/features/profile/lib/profileDisplay";
import type { PlayerOut, RivalOut } from "@/lib/api/types";

const KG = new Intl.NumberFormat("it-IT", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const ROUND_KG = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 2 });
const PERCENT = new Intl.NumberFormat("it-IT", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

/** "3,70": what players weigh, always with two decimals like the design. */
export function formatKg(kg: number): string {
  return KG.format(kg);
}

/** "450": milestones and targets are round numbers and read better without ",00". */
export function formatRoundKg(kg: number): string {
  return ROUND_KG.format(kg);
}

export function formatPercent(percent: number): string {
  return `${PERCENT.format(percent)}%`;
}

export function playerName(player: PlayerOut): string {
  return displayName(player) ?? "Giocatore";
}

/** "3,70 kg al podio": the short goal shown next to the rival's name. */
export function goalShort(rival: RivalOut): string {
  const gap = `${formatKg(rival.gap_kg)} kg`;
  switch (rival.goal) {
    case "podium":
      return `${gap} al podio`;
    case "first_place":
      return `${gap} dalla vetta`;
    case "overtake":
      return `${gap} al sorpasso`;
    case "defend":
      return `${gap} di vantaggio`;
  }
}

/** "Martina, #3 in classifica": no ordinal words, the API does not know anybody's gender. */
export function rivalTitle(rival: RivalOut): string {
  return `${playerName(rival.user)}, #${rival.rank} in classifica`;
}
