import { ICON_PATHS } from "@/components/ui/iconPaths";

// Stroke icons on the same 24x24 grid as `ICON_PATHS`: one per icon key the API sends for categories and awards.
export const WALL_ICON_PATHS = {
  trophy: ICON_PATHS.trofei,
  volume: "M4 8l8-4 8 4v9l-8 4-8-4zM4 8l8 4 8-4M12 12v9",
  costanza: "M12 21a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM12 11v3.5l2 1.5M10 3h4M12 3v4M18.5 6.5l1.2-1.2",
  consistenza: "M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3M7.5 15h9",
  taglia: "M3 8h18v8H3zM7 8v3M11 8v4M15 8v3M19 8v4",
  viaggi: "M4 8h16v12H4zM9 8V5.5A1.5 1.5 0 0 1 10.5 4h3A1.5 1.5 0 0 1 15 5.5V8M4 13h16M10 13v2h4v-2",
  crown: "M3.5 8l4.5 4 4-7 4 7 4.5-4-1.5 10h-14zM6 21h12",
  scale:
    "M7 4h10a3 3 0 0 1 3 3v10a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3V7a3 3 0 0 1 3-3zM8 11a4 4 0 0 1 8 0M12 11l1.8-2.2",
  cork: "M9 3h6l.6 4H8.4zM9.5 7v5L6 15.5V21h12v-5.5L14.5 12V7",
  flame: ICON_PATHS.flame,
  watch: "M9 3h6l.5 4h-7zM9 21h6l.5-4h-7zM12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10zM12 9.5V12l1.8 1.2",
  collection: "M12 3l9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5",
  sparkle:
    "M11 4c.8 4.5 2.5 6.2 7 7-4.5.8-6.2 2.5-7 7-.8-4.5-2.5-6.2-7-7 4.5-.8 6.2-2.5 7-7zM19 3v4M17 5h4",
  pellets:
    "M7.5 18.8a2.8 2.8 0 1 0 0-5.6 2.8 2.8 0 0 0 0 5.6zM16.5 18.8a2.8 2.8 0 1 0 0-5.6 2.8 2.8 0 0 0 0 5.6zM12 10.8a2.8 2.8 0 1 0 0-5.6 2.8 2.8 0 0 0 0 5.6z",
  rock: "M3.5 17.5l3-8 5-4.5 6 1.5 3.5 6-2.5 6.5h-12zM9 9.5l3 3 4-1M12 12.5l-1 5",
  plunger: "M12 3v10M5 20c0-4 3-7 7-7s7 3 7 7z",
  heavy: "M8 8h8l4 12H4zM9 8V6a3 3 0 0 1 6 0v2",
  bomb: "M10 21a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM15 9l3-3M20 3v3M18.5 4.5h3M6.5 14a3.5 3.5 0 0 1 3-3",
  pinch: "M4 4l6 6M10 5.5V10H5.5M20 20l-6-6M14 18.5V14h4.5",
  passport:
    "M6 3h12v18H6zM12 7.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7zM8.5 18h7",
  globe: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c-4 3-4 15 0 18M12 3c4 3 4 15 0 18",
} as const;

export type WallIconKey = keyof typeof WALL_ICON_PATHS;

export const FALLBACK_WALL_ICON: WallIconKey = "trophy";

/** The API sends a stable key; one the client has not drawn yet falls back on the generic trophy. */
export function wallIconKey(icon: string): WallIconKey {
  return Object.hasOwn(WALL_ICON_PATHS, icon) ? (icon as WallIconKey) : FALLBACK_WALL_ICON;
}
