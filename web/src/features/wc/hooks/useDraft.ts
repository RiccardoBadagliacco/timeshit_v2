"use client";

import { useCallback, useMemo, useReducer } from "react";
import type { StepKey } from "../lib/choices";
import { EMPTY_DRAFT, NOTE_MAX, type Draft, type Picks } from "../lib/draft";

type Action =
  | { type: "pick"; step: StepKey; code: string }
  | { type: "picks"; picks: Picks }
  | { type: "note"; note: string }
  | { type: "private"; value: boolean }
  | { type: "tag"; slug: string }
  | { type: "reset" };

function reduce(draft: Draft, action: Action): Draft {
  switch (action.type) {
    case "pick":
      return { ...draft, [action.step]: action.code };
    case "picks":
      return { ...draft, ...action.picks };
    case "note":
      return { ...draft, note: action.note.slice(0, NOTE_MAX) };
    case "private":
      return { ...draft, notePrivate: action.value };
    case "tag":
      return {
        ...draft,
        tags: draft.tags.includes(action.slug)
          ? draft.tags.filter((slug) => slug !== action.slug)
          : [...draft.tags, action.slug],
      };
    case "reset":
      return EMPTY_DRAFT;
  }
}

export function useDraft() {
  const [draft, dispatch] = useReducer(reduce, EMPTY_DRAFT);
  const pick = useCallback((step: StepKey, code: string) => dispatch({ type: "pick", step, code }), []);
  const applyPicks = useCallback((picks: Picks) => dispatch({ type: "picks", picks }), []);
  const setNote = useCallback((note: string) => dispatch({ type: "note", note }), []);
  const setNotePrivate = useCallback((value: boolean) => dispatch({ type: "private", value }), []);
  const toggleTag = useCallback((slug: string) => dispatch({ type: "tag", slug }), []);
  const reset = useCallback(() => dispatch({ type: "reset" }), []);
  return useMemo(
    () => ({ draft, pick, applyPicks, setNote, setNotePrivate, toggleTag, reset }),
    [draft, pick, applyPicks, setNote, setNotePrivate, toggleTag, reset],
  );
}
