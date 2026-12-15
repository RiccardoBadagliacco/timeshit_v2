"use client";

import { useId, type ReactNode } from "react";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";
import type { RemindersOut } from "@/lib/api/types";
import { SWITCHES, type SwitchField } from "../lib/switches";
import { SwitchRow } from "./SwitchRow";

// The rows of the descriptions that wrap to two lines are taller than the one that does not.
const SKELETON_ROWS = ["h-[81px]", "h-[81px]", "h-[81px]", "h-16"] as const;

interface SwitchesCardProps {
  reminders: RemindersOut | undefined;
  failed: boolean;
  onToggle: (field: SwitchField, value: boolean) => void;
  onRetry: () => void;
}

export function SwitchesCard({ reminders, failed, onToggle, onRetry }: SwitchesCardProps) {
  const headingId = useId();

  let body: ReactNode;
  if (reminders) {
    body = (
      <>
        <div role="group" aria-labelledby={headingId} className="flex flex-col gap-2.5">
          {SWITCHES.map((def) => (
            <SwitchRow key={def.field} def={def} on={reminders[def.field]} onToggle={(value) => onToggle(def.field, value)} />
          ))}
        </div>
        <p className="m-0 text-small text-mute">Di notte il bot sta zitto: nessun messaggio dalle 22 alle 8.</p>
      </>
    );
  } else if (failed) {
    body = <ErrorState compact title="Promemoria non disponibili" onRetry={onRetry} />;
  } else {
    body = (
      <SkeletonRegion label="Caricamento promemoria" className="flex flex-col gap-2.5">
        {SWITCHES.map((def, index) => (
          <Skeleton key={def.field} radius="key" className={SKELETON_ROWS[index]} />
        ))}
        <span aria-hidden="true" className="flex h-[18px] items-center">
          <Skeleton shape="line" className="h-3 w-3/4" />
        </span>
      </SkeletonRegion>
    );
  }

  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-2.5 rounded-link border-2 border-line bg-surface p-3.5">
      <h2 id={headingId} className="m-0 font-display text-sub leading-tight">
        Quando ti scrive il bot
      </h2>
      {body}
    </section>
  );
}
