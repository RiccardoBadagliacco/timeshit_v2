"use client";

import { useSyncExternalStore } from "react";
import { canShareText } from "../lib/share";

function subscribe(): () => void {
  return () => {};
}

// False on the server and on the first client render, so the static HTML and hydration agree.
export function useShareSupport(): boolean {
  return useSyncExternalStore(subscribe, canShareText, () => false);
}
