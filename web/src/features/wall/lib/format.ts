import { formatInteger } from "@/features/wrapped/lib/format";
import { formatDayMonth } from "@/lib/format";
import type { WallMvpOut, WallOut } from "../types";

const KG = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 1 });

/** "293 log · 56,4 kg · 5 giocatori" */
export function totalsText(totals: WallOut["totals"]): string {
  const players = totals.players === 1 ? "giocatore" : "giocatori";
  return `${formatInteger(totals.logs)} log · ${KG.format(totals.kg)} kg · ${formatInteger(totals.players)} ${players}`;
}

/** "Dati al 14 dic": the day of the last log of the season. */
export function asOfText(asOf: string): string {
  return `Dati al ${formatDayMonth(asOf)}`;
}

/** "3 ori · 7 podi" */
export function mvpText(mvp: Pick<WallMvpOut, "golds" | "podiums">): string {
  const golds = mvp.golds === 1 ? "oro" : "ori";
  const podiums = mvp.podiums === 1 ? "podio" : "podi";
  return `${formatInteger(mvp.golds)} ${golds} · ${formatInteger(mvp.podiums)} ${podiums}`;
}
