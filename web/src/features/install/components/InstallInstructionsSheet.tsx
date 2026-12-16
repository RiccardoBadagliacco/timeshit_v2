"use client";

import { Button } from "@/components/ui/Button";
import { Sheet } from "@/components/ui/Sheet";
import type { InstallPlatform } from "../lib/detectPlatform";
import { InstallStep } from "./InstallStep";

interface InstallInstructionsSheetProps {
  open: boolean;
  onClose: () => void;
  platform: InstallPlatform;
  /** Set while the browser has an install dialog ready: it needs a tap, so the sheet carries the button. */
  onInstall?: () => void;
}

// No install API here (iOS) or no captured prompt (Android): the user has to go through the browser menu.
export function InstallInstructionsSheet({ open, onClose, platform, onInstall }: InstallInstructionsSheetProps) {
  const ios = platform === "ios";
  return (
    <Sheet open={open} onClose={onClose} title="Installa Timeshit">
      {onInstall && <Button onClick={onInstall}>Installa ora</Button>}
      <ol aria-label="Come installare" className="m-0 flex list-none flex-col gap-2 p-0">
        {ios ? (
          <>
            <InstallStep number={1} icon="share" title="Tocca Condividi" description="Il quadrato con la freccia, in Safari" />
            <InstallStep number={2} icon="plus-square" title="Aggiungi alla schermata Home" description="Scorri il menu se non lo vedi" />
            <InstallStep number={3} icon="check" title="Aggiungi" description="In alto a destra" />
          </>
        ) : (
          <>
            <InstallStep number={1} icon="menu-dots" title="Apri il menu ⋮" description="I tre puntini del browser, in alto a destra" />
            <InstallStep number={2} icon="plus-square" title="Installa app" description="Oppure Aggiungi a schermata Home" />
            <InstallStep number={3} icon="check" title="Conferma" />
          </>
        )}
      </ol>
      <p className="m-0 text-caption font-bold text-ink-mute">
        Nell&apos;app installata accedi con il pulsante Telegram (il link magico si apre {ios ? "in Safari" : "nel browser"}).
      </p>
    </Sheet>
  );
}
