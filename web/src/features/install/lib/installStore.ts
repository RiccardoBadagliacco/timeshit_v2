import type { BeforeInstallPromptEvent } from "./beforeInstallPrompt";
import { detectPlatform, type InstallPlatform } from "./detectPlatform";

export type InstallOutcome = "accepted" | "dismissed" | "unavailable";

export interface InstallSnapshot {
  platform: InstallPlatform;
  canPrompt: boolean;
  installed: boolean;
}

const SERVER_SNAPSHOT: InstallSnapshot = { platform: "other", canPrompt: false, installed: false };
const STANDALONE_QUERY = "(display-mode: standalone)";

// Module state, not component state: Chromium fires beforeinstallprompt once, possibly before any
// component has mounted, so the listener is attached as soon as this module is evaluated in the browser.
let deferred: BeforeInstallPromptEvent | null = null;
let appInstalled = false;
let snapshot: InstallSnapshot | null = null;
const listeners = new Set<() => void>();

function compute(): InstallSnapshot {
  const standalone = window.matchMedia(STANDALONE_QUERY).matches || navigator.standalone === true;
  return {
    platform: detectPlatform(navigator),
    canPrompt: deferred !== null,
    installed: standalone || appInstalled,
  };
}

function refresh(): void {
  snapshot = compute();
  listeners.forEach((listener) => listener());
}

if (typeof window !== "undefined") {
  // Without preventDefault Chromium shows its own mini-infobar: the "Installa l'app" row replaces it.
  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    deferred = event;
    refresh();
  });
  window.addEventListener("appinstalled", () => {
    deferred = null;
    appInstalled = true;
    refresh();
  });
  window.matchMedia(STANDALONE_QUERY).addEventListener("change", refresh);
}

export function subscribeInstall(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function getInstallSnapshot(): InstallSnapshot {
  snapshot ??= compute();
  return snapshot;
}

export function getInstallServerSnapshot(): InstallSnapshot {
  return SERVER_SNAPSHOT;
}

// A captured event is single use: it is dropped even when the user dismisses, and Chromium fires a new one if it wants to.
export async function promptInstall(): Promise<InstallOutcome> {
  const event = deferred;
  if (event === null) return "unavailable";
  deferred = null;
  refresh();
  try {
    await event.prompt();
    return (await event.userChoice).outcome;
  } catch {
    return "unavailable";
  }
}
