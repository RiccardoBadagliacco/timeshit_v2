"use client";

import { useSyncExternalStore } from "react";
import type { InstallPlatform } from "../lib/detectPlatform";
import {
  getInstallServerSnapshot,
  getInstallSnapshot,
  promptInstall,
  subscribeInstall,
  type InstallOutcome,
} from "../lib/installStore";

export interface InstallPrompt {
  platform: InstallPlatform;
  /** True while a captured `beforeinstallprompt` is waiting for a user gesture. */
  canPrompt: boolean;
  /** Running from the Home Screen (standalone display mode, iOS `navigator.standalone`) or just installed. */
  installed: boolean;
  /** Opens the browser's install dialog; "unavailable" when there is no captured event (or it was rejected). */
  prompt: () => Promise<InstallOutcome>;
}

export function useInstallPrompt(): InstallPrompt {
  const { platform, canPrompt, installed } = useSyncExternalStore(
    subscribeInstall,
    getInstallSnapshot,
    getInstallServerSnapshot,
  );
  return { platform, canPrompt, installed, prompt: promptInstall };
}
