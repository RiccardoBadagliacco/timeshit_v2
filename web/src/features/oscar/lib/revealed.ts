import { SHOW_SESSION_KEY } from "./constants";

export function awardKey(season: number, code: string): string {
  return `${season}/${code}`;
}

// Per browser session on purpose: the regia remembers what it has already shown tonight, a new session starts clean.
export function readRevealed(): Set<string> {
  try {
    const raw = window.sessionStorage.getItem(SHOW_SESSION_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    return new Set(Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string") : []);
  } catch {
    return new Set();
  }
}

export function writeRevealed(keys: ReadonlySet<string>): void {
  try {
    window.sessionStorage.setItem(SHOW_SESSION_KEY, JSON.stringify([...keys]));
  } catch {
    // Best effort: a blocked storage only loses the "already revealed" marks.
  }
}
