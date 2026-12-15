"use client";

import { useCallback, useRef, useState } from "react";
import { useOverlayHistory, whenOverlayHistorySettled } from "@/lib/navigation/overlayHistory";
import { useSeason } from "../hooks/useSeason";
import { usePopoverDismiss } from "../hooks/usePopoverDismiss";
import { SeasonPopover } from "./SeasonPopover";
import { SeasonTrigger } from "./SeasonTrigger";

// Lives inside the HUD: the trigger sits in the card, the popover opens below it.
export function SeasonSwitcher() {
  const { season, seasons, kind, setSeason } = useSeason();
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const popoverRef = useRef<HTMLDivElement>(null);

  const close = useCallback((restoreFocus: boolean) => {
    setOpen(false);
    if (restoreFocus) triggerRef.current?.focus();
  }, []);

  usePopoverDismiss({ open, onClose: close, popoverRef, triggerRef });
  const releaseHistory = useOverlayHistory(open, () => close(false));

  function choose(year: number) {
    releaseHistory();
    close(true);
    whenOverlayHistorySettled(() => setSeason(year));
  }

  return (
    <>
      <SeasonTrigger ref={triggerRef} year={season} kind={kind} open={open} onToggle={() => setOpen((value) => !value)} />
      {open && (
        <SeasonPopover
          ref={popoverRef}
          seasons={seasons}
          selected={season}
          now={Date.now()}
          onSelect={choose}
          onClose={() => close(true)}
        />
      )}
    </>
  );
}
