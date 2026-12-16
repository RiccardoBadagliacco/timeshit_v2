"use client";

import { useRef, useState } from "react";
import { SheetRow } from "@/components/ui/SheetRow";
import { useToast } from "@/components/ui/useToast";
import { requestMagicLink } from "@/features/auth/api";
import { openInBrowser } from "@/lib/telegram";
import { installLinkFailure } from "../lib/installLink";

export function TelegramInstallRow() {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const running = useRef(false);

  async function install() {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    try {
      const outcome = await requestMagicLink();
      if (outcome.ok) {
        openInBrowser(outcome.url);
      } else {
        toast.show({ variant: "error", ...installLinkFailure(outcome) });
      }
    } catch {
      toast.show({ variant: "error", ...installLinkFailure({ ok: false, status: null, retryAfterS: null }) });
    } finally {
      running.current = false;
      setBusy(false);
    }
  }

  return (
    <ul aria-label="App" className="m-0 flex list-none flex-col gap-2 p-0">
      <li>
        <SheetRow
          icon="install"
          title="Installa l'app"
          description={busy ? "Un attimo…" : "Si apre nel browser, come un'app"}
          trailing={null}
          disabled={busy}
          onSelect={() => void install()}
        />
      </li>
    </ul>
  );
}
