import type { ChallengeOut, ChallengeTeamOut } from "@/lib/api/types";

const WEEKDAY = new Intl.DateTimeFormat("it-IT", { timeZone: "UTC", weekday: "short" });

function utc(isoDate: string): number {
  const [year = 0, month = 1, day = 1] = isoDate.split("-").map(Number);
  return Date.UTC(year, month - 1, day);
}

/** "FINISCE DOM", or "FINISCE OGGI" on the last day; the week of a season's edge can end on another day than Sunday. */
export function endsBadge(weekEnd: string, today: string): string {
  if (today === weekEnd) return "FINISCE OGGI";
  return `FINISCE ${WEEKDAY.format(utc(weekEnd)).replace(".", "").toUpperCase()}`;
}

/** An archived season's last week is over, even if the API has not frozen it. */
export function isOver(challenge: ChallengeOut, archived: boolean): boolean {
  return archived || challenge.status === "closed";
}

export type Outcome = "a" | "b" | "draw" | null;

export function outcomeOf(challenge: ChallengeOut, over: boolean): Outcome {
  if (!over) return null;
  if (challenge.winner) return challenge.winner;
  const [a, b] = challenge.teams;
  if (!a || !b) return null;
  if (a.score === b.score) return "draw";
  return a.score > b.score ? a.key : b.key;
}

/** The teams of an uneven week score on a scale: the UI says so. */
export function sizesNote(teams: readonly ChallengeTeamOut[]): string | null {
  const [a, b] = teams;
  if (!a || !b || a.size === b.size) return null;
  return `${a.size} contro ${b.size} giocatori: punteggio normalizzato`;
}

export function pointsText(score: number): string {
  return `${score} ${score === 1 ? "punto" : "punti"}`;
}
