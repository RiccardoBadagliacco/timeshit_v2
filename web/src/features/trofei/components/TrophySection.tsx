"use client";

import { useId } from "react";
import type { OpenTrophy } from "../hooks/useTrophyDetail";
import type { TrophyGroup } from "../lib/categories";
import { TrophyCard } from "./TrophyCard";

interface TrophySectionProps {
  group: TrophyGroup;
  onOpen: OpenTrophy;
}

export function TrophySection({ group, onOpen }: TrophySectionProps) {
  const headingId = useId();
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <h2 id={headingId} className="m-0 font-display text-title leading-tight">
          {group.label}
        </h2>
        <span aria-hidden="true" className="text-body font-black text-mute">
          {group.unlocked}/{group.total}
        </span>
        <span className="sr-only">
          {group.unlocked} su {group.total} sbloccati
        </span>
      </div>
      <ul aria-labelledby={headingId} className="m-0 flex list-none flex-col gap-3 p-0">
        {group.items.map((trophy, index) => (
          <TrophyCard key={trophy.code} trophy={trophy} index={index} onOpen={onOpen} />
        ))}
      </ul>
    </section>
  );
}
