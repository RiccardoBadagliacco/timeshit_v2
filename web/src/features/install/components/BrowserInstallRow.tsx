"use client";

import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { SheetRow } from "@/components/ui/SheetRow";
import { useToast } from "@/components/ui/useToast";
import { useInstallPrompt } from "../hooks/useInstallPrompt";
import { INSTALL_PARAM } from "../lib/installParam";
import { InstallInstructionsSheet } from "./InstallInstructionsSheet";

const DONE = () => undefined;

// A finished install stays visible as a disabled row, so nobody wonders where the option went.
export function BrowserInstallRow() {
  const { platform, canPrompt, installed, prompt } = useInstallPrompt();
  const toast = useToast();
  const [instructionsOpen, setInstructionsOpen] = useState(false);
  const searchParams = useSearchParams();
  const opened = useRef(false);

  // The login link made for the install (Telegram's "Installa l'app") lands here with ?installa=1: the
  // parameter leaves the URL first, so the sheet's history entry sits on the clean address. The season
  // resolution may write the stale address back once, hence the sheet opens once per visit.
  useEffect(() => {
    if (searchParams.get(INSTALL_PARAM) !== "1") return;
    const url = new URL(window.location.href);
    url.searchParams.delete(INSTALL_PARAM);
    window.history.replaceState(null, "", `${url.pathname}${url.search}`);
    if (opened.current) return;
    opened.current = true;
    if (!installed) setInstructionsOpen(true);
  }, [searchParams, installed]);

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

  // The browser's dialog needs a tap: a page that was just opened by a link has none, so the sheet offers it as a button.
  function installFromSheet() {
    setInstructionsOpen(false);
    void install();
  }

  return (
    <>
      <ul aria-label="App" className="m-0 flex list-none flex-col gap-2 p-0">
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
      <InstallInstructionsSheet
        open={instructionsOpen}
        onClose={() => setInstructionsOpen(false)}
        platform={platform}
        onInstall={canPrompt ? installFromSheet : undefined}
      />
    </>
  );
}
