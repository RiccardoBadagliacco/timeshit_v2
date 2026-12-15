"use client";

import { useCallback, useEffect, useRef, useSyncExternalStore } from "react";

// Each open overlay owns one history entry (same URL) whose state records how many overlays were open on it.
// Landing on an entry with depth d (back, OS gesture, Telegram BackButton) closes every overlay above the first d.
const DEPTH_KEY = "__overlayDepth";

interface OverlayEntry {
  depth: number;
  close: () => void;
  released: boolean;
}

let stack: OverlayEntry[] = [];
let pendingBacks = 0;
let afterSettled: (() => void)[] = [];
let listening = false;
const listeners = new Set<() => void>();

function emit() {
  for (const listener of listeners) listener();
}

function depthOf(state: unknown): number {
  if (typeof state !== "object" || state === null) return 0;
  const depth = (state as Record<string, unknown>)[DEPTH_KEY];
  return typeof depth === "number" ? depth : 0;
}

function flushSettled() {
  if (pendingBacks > 0) return;
  const callbacks = afterSettled;
  afterSettled = [];
  for (const callback of callbacks) callback();
}

function onPopState(event: PopStateEvent) {
  if (pendingBacks > 0) pendingBacks -= 1;
  const depth = depthOf(event.state);
  if (stack.length > depth) {
    const closing = stack.slice(depth).reverse();
    stack = stack.slice(0, depth);
    for (const entry of closing) {
      entry.released = true;
      entry.close();
    }
    emit();
  }
  flushSettled();
}

function openOverlay(close: () => void): OverlayEntry {
  if (!listening) {
    window.addEventListener("popstate", onPopState);
    listening = true;
  }
  const entry: OverlayEntry = { depth: stack.length + 1, close, released: false };
  stack = [...stack, entry];
  // Spreading the router's own state keeps the entry a valid Next.js history entry for the same URL.
  const current: unknown = window.history.state;
  const base = typeof current === "object" && current !== null ? current : {};
  window.history.pushState({ ...base, [DEPTH_KEY]: entry.depth }, "");
  emit();
  return entry;
}

function releaseOverlay(entry: OverlayEntry) {
  if (entry.released) return;
  entry.released = true;
  stack = stack.filter((candidate) => candidate !== entry);
  emit();
  // Only pop the entry while it is still the current one: after a navigation away it is history, not ours to undo.
  if (depthOf(window.history.state) === entry.depth) {
    pendingBacks += 1;
    window.history.back();
  }
}

/** Closes the top overlay through history, as the browser back button would. */
export function closeTopOverlay() {
  if (stack.length > 0) window.history.back();
}

/** Runs once the history entries of closed overlays are popped: a URL change must not land on an overlay's entry. */
export function whenOverlayHistorySettled(callback: () => void) {
  afterSettled.push(callback);
  flushSettled();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

const getCount = () => stack.length;
const getServerCount = () => 0;

export function useOpenOverlayCount(): number {
  return useSyncExternalStore(subscribe, getCount, getServerCount);
}

/**
 * Ties an overlay to the history: opening it pushes an entry, back closes it, and closing it from its own UI pops that entry.
 * The returned function releases the entry right away, for a close that is followed by a URL change.
 */
export function useOverlayHistory(open: boolean, onClose: () => void): () => void {
  const closeRef = useRef(onClose);
  const entryRef = useRef<OverlayEntry | null>(null);

  useEffect(() => {
    closeRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    if (!open) return;
    const entry = openOverlay(() => closeRef.current());
    entryRef.current = entry;
    return () => {
      releaseOverlay(entry);
      if (entryRef.current === entry) entryRef.current = null;
    };
  }, [open]);

  return useCallback(() => {
    if (entryRef.current) releaseOverlay(entryRef.current);
  }, []);
}
