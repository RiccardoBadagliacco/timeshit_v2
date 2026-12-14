"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Chip";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { useSeason } from "../hooks/useSeason";
import { seasonKind } from "../lib/seasonResolution";
import { SeasonOption } from "./SeasonOption";

export function SeasonSwitcher() {
  const { season, seasons, kind, setSeason } = useSeason();
  const [open, setOpen] = useState(false);
  const now = Date.now();

  function choose(year: number) {
    setSeason(year);
    setOpen(false);
  }

  return (
    <div className="flex items-center gap-2.5">
      <Button variant="outline" onClick={() => setOpen(true)} aria-haspopup="dialog" aria-expanded={open}>
        <Icon name="log" size={18} />
        <span>Stagione {season}</span>
        <Icon name="chevron-down" size={16} strokeWidth={3} />
      </Button>
      {kind !== "current" && (
        <Chip tone="sun" tilt="left">
          {kind === "archive" ? "ARCHIVIO" : "IN ARRIVO"}
          <span className="sr-only">: sola lettura</span>
        </Chip>
      )}
      <Sheet open={open} onClose={() => setOpen(false)} title="Stagione">
        <div className="flex flex-col gap-2.5">
          {seasons.map((candidate) => (
            <SeasonOption
              key={candidate.year}
              season={candidate}
              kind={seasonKind(candidate, now)}
              selected={candidate.year === season}
              onSelect={choose}
            />
          ))}
        </div>
      </Sheet>
    </div>
  );
}
