import { withSeason } from "@/features/season/lib/seasonResolution";

export const TROPHY_PARAM = "trofeo";

export function trophyHref(code: string, season: number): string {
  return `${withSeason("/trofei/", season)}&${TROPHY_PARAM}=${encodeURIComponent(code)}`;
}
