"use client";

import { useCallback, useRef, useState } from "react";
import type { GeoFix } from "../lib/draft";

export type GeoStatus = "idle" | "asking" | "attached" | "denied" | "unavailable";

const OPTIONS: PositionOptions = { enableHighAccuracy: true, timeout: 15_000, maximumAge: 60_000 };

// Asked only from an explicit tap; the fix lives in memory for this draft and is never logged.
export function useGeolocation() {
  const [status, setStatus] = useState<GeoStatus>("idle");
  const [fix, setFix] = useState<GeoFix | null>(null);
  const request = useRef(0);

  const ask = useCallback(() => {
    if (typeof navigator === "undefined" || !("geolocation" in navigator)) {
      setStatus("unavailable");
      return;
    }
    const id = ++request.current;
    setStatus("asking");
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        if (id !== request.current) return;
        setFix({ lat: coords.latitude, lng: coords.longitude, accuracy: coords.accuracy });
        setStatus("attached");
      },
      (error) => {
        if (id !== request.current) return;
        setFix(null);
        setStatus(error.code === error.PERMISSION_DENIED ? "denied" : "unavailable");
      },
      OPTIONS,
    );
  }, []);

  const clear = useCallback(() => {
    request.current += 1;
    setFix(null);
    setStatus("idle");
  }, []);

  return { status, fix, ask, clear };
}
