"use client";

import { useState } from "react";
import { SheetRow } from "@/components/ui/SheetRow";
import { useToast } from "@/components/ui/useToast";
import { useTelegram } from "@/lib/telegram";
import { useInstallPrompt } from "../hooks/useInstallPrompt";
import { InstallInstructionsSheet } from "./InstallInstructionsSheet";

interface InstallRowProps {
  /** Closes the "Altro" sheet this row lives in. */
  onClose: () => void;
}

// Inside Telegram the Mini App is already an app, and an installed PWA has nothing left to install.
export function InstallRow({ onClose }: InstallRowProps) {
  const telegram = useTelegram();
  const { platform, canPrompt, installed, prompt } = useInstallPrompt();
  const toast = useToast();
  const [instructionsOpen, setInstructionsOpen] = useState(false);

  if (telegram !== null || installed) return null;
  if (!canPrompt && platform === "other") return null;

  async function install() {
    if (!canPrompt) {
      setInstructionsOpen(true);
      return;
    }
    const outcome = await prompt();
    if (outcome === "accepted") {
      onClose();
      toast.show({ variant: "success", title: "App installata", description: "Trovi Timeshit nella schermata Home" });
    } else if (outcome === "unavailable") {
      setInstructionsOpen(true);
    }
  }

  return (
    <>
      <ul aria-label="App" className="m-0 flex list-none flex-col gap-2.5 p-0">
        <li>
          <SheetRow
            icon="install"
            title="Installa app"
            description="Aggiungila alla schermata Home"
            trailing={null}
            onSelect={() => void install()}
          />
        </li>
      </ul>
      <InstallInstructionsSheet open={instructionsOpen} onClose={() => setInstructionsOpen(false)} platform={platform} />
    </>
  );
}
