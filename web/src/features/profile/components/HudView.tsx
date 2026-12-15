"use client";

import Link from "next/link";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { useSeason } from "@/features/season/hooks/useSeason";
import { withSeason } from "@/features/season/lib/seasonResolution";
import type { MeOut } from "@/lib/api/types";
import { displayName } from "../lib/profileDisplay";
import { LevelTile } from "./LevelTile";

interface HudViewProps {
  me: MeOut;
}

export function HudView({ me }: HudViewProps) {
  const { season } = useSeason();
  const name = displayName(me.user) ?? "Giocatore";
  return (
    <section aria-label="Il tuo profilo" className="flex min-w-0 flex-1">
      <Link
        href={withSeason("/tu/", season)}
        aria-label={`${name}, livello ${me.level}: apri il tuo profilo`}
        className="press flex min-w-0 flex-1 items-center gap-2.5 rounded-tile text-cream no-underline"
      >
        <LevelTile level={me.level} />
        <div className="flex min-w-0 flex-1 flex-col gap-[5px]">
          <p className="m-0 truncate font-display text-handle leading-none">{name}</p>
          <p className="m-0 truncate text-label leading-none font-black text-mute">{me.rank_title}</p>
          <ProgressBar value={me.xp_in_level} max={me.xp_for_next} label={`Esperienza: ${me.xp_in_level} su ${me.xp_for_next}`} />
        </div>
      </Link>
    </section>
  );
}
