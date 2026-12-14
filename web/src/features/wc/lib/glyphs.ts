import type { StepKey } from "./choices";

export const POOP_PATH =
  "M24 6c4 3 6 6 4 10 5 1 8 4 8 8v2c4 1 7 4 7 8 0 6-6 9-19 9S5 40 5 34c0-4 3-7 7-8v-2c0-4 3-7 8-8 2-1 4-4 4-10z";

export interface Glyph {
  /** 48x48 filled shapes for the poop steps, 24x24 stroked icons for locations. */
  viewBox: 24 | 48;
  path: string;
  fill: "fill-brown" | "fill-brown-dark" | "fill-brown-light" | "fill-sky" | "fill-none";
  size: number;
}

const CONSISTENCY: Record<string, Pick<Glyph, "path" | "fill">> = {
  dura: { path: "M10 36l-4-10 6-10 10-5 12 2 8 9 1 10-6 7H16z", fill: "fill-brown-dark" },
  normale: { path: POOP_PATH, fill: "fill-brown" },
  morbida: { path: POOP_PATH, fill: "fill-brown-light" },
  liquida: {
    path: "M9 30c-4-6 2-12 8-10 0-6 8-9 12-4 5-4 12 0 10 6 6 2 6 10 0 12 1 6-8 8-11 4-4 5-12 3-12-2-5 1-9-2-7-6z",
    fill: "fill-brown",
  },
};

const SIZE_PX: Record<string, number> = { piccola: 18, media: 28, grande: 38, boss: 48 };
const SIZE_FALLBACK_PX = [18, 28, 38, 48] as const;

const SHAPE: Record<string, string> = {
  serpente: "M6 30c0-8 8-10 14-6s10 2 12-4 10-6 10 2-6 10-12 8-10-2-12 4-12 6-12-4z",
  salsiccia: "M8 20h32a6 6 0 0 1 0 12H8a6 6 0 0 1 0-12zM16 20v12M24 20v12M32 20v12",
  tronchetto: "M10 16h28v16H10zM10 16a4 8 0 0 0 0 16M38 16a4 8 0 0 1 0 16",
  pezzetti: "M6 20h10v8H6zM20 14h10v9H20zM32 22h10v8H32zM16 30h10v8H16z",
  palline:
    "M13 17a5 5 0 1 0 .01 0zM27 10a5 5 0 1 0 .01 0zM37 22a5 5 0 1 0 .01 0zM23 27a5 5 0 1 0 .01 0zM10 32a4 4 0 1 0 .01 0z",
};

const LOCATION: Record<string, string> = {
  casa: "M3 11l9-7 9 7M5 10v10h14V10M10 20v-6h4v6",
  lavoro: "M3 8h18v12H3zM9 8V5h6v3M3 13h18",
  natura: "M12 3l6 8h-3l4 6H5l4-6H6zM12 17v4",
  pubblico: "M4 4h16v16H4zM12 4v16M8 9v6M6.5 15h3M15 9h3l-1.5 6z",
  viaggio: "M5 8h14v12H5zM9 8V4h6v4M9 12v4M15 12v4",
  ospite: "M6 21V3h12v18M4 21h16M14 12h.01",
};

const LOCATION_FALLBACK = "M12 21s-7-6-7-11a7 7 0 0 1 14 0c0 5-7 11-7 11zM12 12a2 2 0 1 0 0-4 2 2 0 0 0 0 4z";

// Codes come from the season config: an unknown one still gets a sensible picture instead of nothing.
export function glyphFor(step: StepKey, code: string, index: number): Glyph {
  switch (step) {
    case "consistency": {
      const known = CONSISTENCY[code];
      return { viewBox: 48, path: known?.path ?? POOP_PATH, fill: known?.fill ?? "fill-brown", size: 40 };
    }
    case "size": {
      const size = SIZE_PX[code] ?? SIZE_FALLBACK_PX[Math.min(index, SIZE_FALLBACK_PX.length - 1)] ?? 28;
      return { viewBox: 48, path: POOP_PATH, fill: "fill-brown", size };
    }
    case "shape":
      return { viewBox: 48, path: SHAPE[code] ?? POOP_PATH, fill: "fill-brown", size: 40 };
    case "location":
      return { viewBox: 24, path: LOCATION[code] ?? LOCATION_FALLBACK, fill: "fill-none", size: 30 };
  }
}
