import type { EntryCreate, EntryOut } from "@/lib/api/types";
import { HOME_LOCATION, STEP_ORDER, type StepKey } from "./choices";

export const NOTE_MAX = 280;
export const DURATION_MAX_S = 3600;
const ACCURACY_MAX_M = 100_000;

export type Picks = Record<StepKey, string | null>;

export interface Draft extends Picks {
  note: string;
  notePrivate: boolean;
  tags: readonly string[];
}

export interface GeoFix {
  lat: number;
  lng: number;
  accuracy: number;
}

export const EMPTY_DRAFT: Draft = {
  consistency: null,
  size: null,
  shape: null,
  location: null,
  note: "",
  notePrivate: false,
  tags: [],
};

export function stepsDone(draft: Picks): number {
  return STEP_ORDER.filter((step) => draft[step] !== null).length;
}

export function isComplete(draft: Picks): boolean {
  return stepsDone(draft) === STEP_ORDER.length;
}

export function picksOf(entry: EntryOut): Picks {
  return { consistency: entry.consistency, size: entry.size, shape: entry.shape, location: entry.location };
}

export function sameAsEntry(draft: Picks, entry: EntryOut): boolean {
  const last = picksOf(entry);
  return STEP_ORDER.every((step) => draft[step] === last[step]);
}

/** A position goes out only if the user attached one and is not at home. */
export function canAttachGeo(location: string | null): boolean {
  return location !== HOME_LOCATION;
}

export function buildEntry(draft: Draft, geo: GeoFix | null, durationS: number | null): EntryCreate | null {
  const { consistency, size, shape, location } = draft;
  if (consistency === null || size === null || location === null) return null;
  const note = draft.note.trim().slice(0, NOTE_MAX);
  const body: EntryCreate = {
    consistency,
    size,
    shape,
    location,
    note: note === "" ? null : note,
    note_private: note !== "" && draft.notePrivate,
    tags: [...draft.tags],
  };
  if (durationS !== null && durationS > 0) body.duration_s = Math.min(Math.round(durationS), DURATION_MAX_S);
  if (geo && canAttachGeo(location)) {
    body.lat = geo.lat;
    body.lng = geo.lng;
    body.accuracy = Math.min(Math.max(Math.round(geo.accuracy), 0), ACCURACY_MAX_M);
  }
  return body;
}
