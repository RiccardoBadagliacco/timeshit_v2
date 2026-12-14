"use client";

import { useCallback, useEffect, useState } from "react";
import { DURATION_MAX_S } from "../lib/draft";

interface StopwatchState {
  startedAt: number | null;
  /** Seconds banked by previous runs; the running one is added on top. */
  elapsed: number;
}

const IDLE: StopwatchState = { startedAt: null, elapsed: 0 };

function secondsSince(startedAt: number, now: number): number {
  return Math.max(0, Math.floor((now - startedAt) / 1000));
}

export function useStopwatch() {
  const [state, setState] = useState<StopwatchState>(IDLE);
  const [now, setNow] = useState(0);
  const running = state.startedAt !== null;

  useEffect(() => {
    if (state.startedAt === null) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [state.startedAt]);

  const live = state.startedAt === null ? 0 : secondsSince(state.startedAt, Math.max(now, state.startedAt));
  const seconds = Math.min(state.elapsed + live, DURATION_MAX_S);

  const start = useCallback(() => {
    const at = Date.now();
    setNow(at);
    setState({ startedAt: at, elapsed: 0 });
  }, []);

  /** Stops and returns the banked seconds right away, so a submit never reads a value one tick stale. */
  const stop = useCallback((): number => {
    if (state.startedAt === null) return state.elapsed;
    const total = Math.min(state.elapsed + secondsSince(state.startedAt, Date.now()), DURATION_MAX_S);
    setState({ startedAt: null, elapsed: total });
    return total;
  }, [state]);

  const reset = useCallback(() => setState(IDLE), []);

  return { seconds, running, start, stop, reset };
}
