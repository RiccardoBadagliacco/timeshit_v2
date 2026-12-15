"use client";

import { useId } from "react";
import type { LeaderboardRowOut } from "@/lib/api/types";
import type { OpenDuel } from "../hooks/useDuelSheet";
import { podiumInVisualOrder } from "../lib/podium";
import { LeaderboardRow } from "./LeaderboardRow";
import { PodiumSpot } from "./PodiumSpot";

const PODIUM_SIZE = 3;

interface LeaderboardProps {
  rows: readonly LeaderboardRowOut[];
  onDuel: OpenDuel;
}

export function Leaderboard({ rows, onDuel }: LeaderboardProps) {
  const headingId = useId();
  const podium = podiumInVisualOrder(rows.filter((row) => row.rank <= PODIUM_SIZE));
  const rest = rows.filter((row) => row.rank > PODIUM_SIZE);
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-3">
      <div className="flex flex-col gap-0.5">
        <h2 id={headingId} className="m-0 font-display text-title leading-tight">
          Classifica
        </h2>
        <p className="m-0 text-small text-mute">Tocca un giocatore per sfidarlo.</p>
      </div>
      <ul aria-label="Podio" className="m-0 grid list-none grid-cols-3 items-end gap-2.5 p-0">
        {podium.map((row) => (
          <PodiumSpot key={row.user.handle} row={row} onDuel={onDuel} />
        ))}
      </ul>
      {rest.length > 0 && (
        <ol aria-label="Resto della classifica" start={PODIUM_SIZE + 1} className="m-0 flex list-none flex-col gap-2 p-0">
          {rest.map((row, index) => (
            <LeaderboardRow key={row.user.handle} row={row} index={index} onDuel={onDuel} />
          ))}
        </ol>
      )}
    </section>
  );
}
