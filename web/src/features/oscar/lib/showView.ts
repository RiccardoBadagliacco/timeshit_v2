import type { ConnId, Nominee, ShowInfo } from "../types";

export type EnvelopeStage = "closed" | "shake" | "open" | "out" | "flipped";

export type TvStep =
  | { kind: "intro" }
  | { kind: "solo"; index: number }
  | { kind: "grid"; reveal: boolean; envelope: EnvelopeStage; decided: boolean }
  | { kind: "winner" };

/** What the TV draws. Only the director writes it, and only the server's `state` drives the director. */
export type TvView =
  | { kind: "idle" }
  | { kind: "live"; cam: ConnId }
  | {
      kind: "show";
      show: ShowInfo;
      /** "winner" once the server has revealed: the envelope sequence and the final layout both carry it. */
      scene: "nominees" | "envelope" | "winner";
      curtainsOpen: boolean;
      step: TvStep;
      /** Mounted straight in its final layout (a join or a reconnect): no entrance animation. */
      instant: boolean;
    };

export function showKey(show: ShowInfo): string {
  return `${show.season}/${show.code}/${show.nominees.map((nominee) => nominee.user_id).join(",")}`;
}

/** Ties give several winners. Empty until the server reveals: the TV never gets `winner: true` before. */
export function winnersOf(show: ShowInfo): Nominee[] {
  const flagged = show.nominees.filter((nominee) => nominee.winner);
  return flagged.length > 0 ? flagged : show.nominees.filter((nominee) => nominee.rank === 1);
}

export function rankingOf(show: ShowInfo): Nominee[] {
  const order = (nominee: Nominee) => nominee.rank ?? 99;
  return show.nominees
    .map((nominee, index) => ({ nominee, index }))
    .sort((a, b) => order(a.nominee) - order(b.nominee) || a.index - b.index)
    .map((entry) => entry.nominee);
}

export function winnersLabel(winners: readonly Nominee[]): string {
  return winners.map((winner) => winner.name).join(" · ");
}

export function nomineeInitial(nominee: Pick<Nominee, "name">): string {
  const first = Array.from(nominee.name.trim().replace(/^@/, ""))[0];
  return first ? first.toUpperCase() : "?";
}

/** Many nominees: each solo shot is shorter. The shutters' delays in OscarShow.module.css follow SOLO_MS and SOLO_SHORT_MS. */
export function hasQuickSolos(show: Pick<ShowInfo, "nominees">): boolean {
  return show.nominees.length > 5;
}

/** CSS variables of the nominees grid, in px: the layout depends on how many nominees there are and on the screen. */
export function gridVariables(count: number, width: number, height: number): Record<string, string> {
  const n = Math.max(count, 1);
  const cols = n <= 4 ? n : n <= 6 ? 3 : n <= 8 ? 4 : 5;
  const rows = Math.ceil(n / cols);
  const vw = width / 100;
  const vh = height / 100;
  const byWidth = (88 * vw - (cols - 1) * 1.4 * vw) / cols;
  const byHeight = ((((rows === 1 ? 52 : 60) * vh - (rows - 1) * 7 * vh) / rows) * 1.6);
  const w = Math.min(byWidth, byHeight, 30 * vw);
  const ws = Math.min((92 * vw - (n - 1) * 0.8 * vw) / n, 20 * vw);
  return {
    "--cols": String(cols),
    "--w": `${w}px`,
    "--n": String(n),
    "--ws": `${ws}px`,
    "--ph": `${w * 0.32}px`,
    "--phs": `${ws * 0.3}px`,
    "--nm": `${Math.max(11, Math.min(1.8 * vh, w * 0.07))}px`,
    "--nms": `${Math.max(9, Math.min(1.4 * vh, ws * 0.08))}px`,
  };
}
