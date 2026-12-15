"use client";

import { useState } from "react";
import { SheetRow } from "@/components/ui/SheetRow";
import { useToast } from "@/components/ui/useToast";
import { useTelegram, useTelegramHomeScreen } from "@/lib/telegram";
import { useInstallPrompt } from "../hooks/useInstallPrompt";
import { InstallInstructionsSheet } from "./InstallInstructionsSheet";

const DONE = () => undefined;

// Inside Telegram the Mini App API adds the shortcut (Bot API 8.0+); in a browser it is the PWA install.
// A finished install stays visible as a disabled row, so nobody wonders where the option went.
export function InstallRow() {
  const telegram = useTelegram();
  const homeScreen = useTelegramHomeScreen();
  const { platform, canPrompt, installed, prompt } = useInstallPrompt();
  const toast = useToast();
  const [instructionsOpen, setInstructionsOpen] = useState(false);

  async function install() {
    if (!canPrompt) {
      setInstructionsOpen(true);
      return;
    }
    const outcome = await prompt();
    if (outcome === "accepted") {
      toast.show({ variant: "success", title: "App installata", description: "Trovi Timeshit nella schermata Home" });
    } else if (outcome === "unavailable") {
      setInstructionsOpen(true);
    }
  }

  if (telegram !== null) {
    if (homeScreen.status === null) return null;
    return (
      <ul aria-label="App" className="m-0 flex list-none flex-col gap-2.5 p-0">
        <li>
          {homeScreen.status === "added" ? (
            <SheetRow icon="check" title="Già nella schermata Home" trailing={null} disabled onSelect={DONE} />
          ) : (
            <SheetRow
              icon="install"
              title="Aggiungi alla schermata Home"
              description="Apri Timeshit con un tocco, senza cercare il bot"
              trailing={null}
              onSelect={homeScreen.add}
            />
          )}
        </li>
      </ul>
    );
  }

  return (
    <>
      <ul aria-label="App" className="m-0 flex list-none flex-col gap-2.5 p-0">
        <li>
          {installed ? (
            <SheetRow
              icon="check"
              title="App già installata"
              description="Stai usando Timeshit dalla schermata Home"
              trailing={null}
              disabled
              onSelect={DONE}
            />
          ) : (
            <SheetRow
              icon="install"
              title="Installa l'app"
              description="Aggiungila alla schermata Home"
              trailing={null}
              onSelect={() => void install()}
            />
          )}
        </li>
      </ul>
      <InstallInstructionsSheet open={instructionsOpen} onClose={() => setInstructionsOpen(false)} platform={platform} />
    </>
  );
}
