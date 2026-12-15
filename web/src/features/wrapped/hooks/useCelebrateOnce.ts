"use client";

import { useCallback, useEffect, useState } from "react";
import { takeSessionFlag } from "../lib/sessionFlag";

const KEY_PREFIX = "pl_wrapped_celebrated_";

/** True once per browser session and season, the first time `enabled` holds; `stop` ends the celebration. */
export function useCelebrateOnce(season: number, enabled: boolean): { celebrating: boolean; stop: () => void } {
  const [celebrating, setCelebrating] = useState(false);

  useEffect(() => {
    if (enabled && takeSessionFlag(`${KEY_PREFIX}${season}`)) setCelebrating(true);
  }, [season, enabled]);

  const stop = useCallback(() => setCelebrating(false), []);
  return { celebrating, stop };
}
