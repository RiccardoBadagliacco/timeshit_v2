// Chromium-only event: not part of lib.dom, so it is declared here and registered on WindowEventMap.
export interface BeforeInstallPromptEvent extends Event {
  readonly platforms: readonly string[];
  readonly userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
  prompt(): Promise<void>;
}

declare global {
  interface WindowEventMap {
    beforeinstallprompt: BeforeInstallPromptEvent;
  }
  interface Navigator {
    /** iOS Safari only: true when the page runs from the Home Screen. */
    readonly standalone?: boolean;
  }
}
