"use client";

import { useCallback, useRef, useState } from "react";
import { postLogout } from "../api";

export type LogoutStatus = "idle" | "pending" | "failed";

// Not a react-query mutation: its global 401 handler would replace the app with the access gate
// before the redirect to /login, and an already expired session is a fine reason to leave anyway.
export function useLogout() {
  const [status, setStatus] = useState<LogoutStatus>("idle");
  const running = useRef(false);

  const logout = useCallback(async () => {
    if (running.current) return;
    running.current = true;
    setStatus("pending");
    const outcome = await postLogout();
    if (outcome.ok || outcome.status === 401) {
      // Full navigation: drops every in-memory cache of the signed-in session.
      window.location.replace("/login/");
      return;
    }
    running.current = false;
    setStatus("failed");
  }, []);

  return { status, logout };
}
