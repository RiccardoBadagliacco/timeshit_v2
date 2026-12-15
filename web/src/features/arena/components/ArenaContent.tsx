"use client";

import { EmptyState } from "@/components/ui/EmptyState";
import { Sheet } from "@/components/ui/Sheet";
import type { ArenaOut } from "@/lib/api/types";
import { useDuelSheet } from "../hooks/useDuelSheet";
import { playerName } from "../lib/format";
import { BucketSection } from "./BucketSection";
import { DuelPanel } from "./DuelPanel";
import { Leaderboard } from "./Leaderboard";
import { NotRankedCard } from "./NotRankedCard";
import { RivalCard } from "./RivalCard";

interface ArenaContentProps {
  arena: ArenaOut;
  writable: boolean;
}

export function ArenaContent({ arena, writable }: ArenaContentProps) {
  const { opponent, open, close } = useDuelSheet();
  const me = arena.leaderboard.find((row) => row.is_me);
  const empty = arena.leaderboard.length === 0;

  let standing = null;
  if (!empty && (arena.rank === null || !me)) standing = <NotRankedCard writable={writable} />;
  else if (me && arena.rival) standing = <RivalCard rival={arena.rival} chaser={arena.chaser} me={me} onDuel={open} />;

  return (
    <>
      <BucketSection bucket={arena.bucket} />
      {standing}
      {empty ? (
        <EmptyState
          icon="arena"
          title="Arena vuota"
          description={writable ? "Ancora nessun giocatore in classifica: apri tu le danze." : "Nessun giocatore in classifica in questa stagione."}
        />
      ) : (
        <Leaderboard rows={arena.leaderboard} onDuel={open} />
      )}
      <Sheet open={opponent !== null} onClose={close} title={opponent ? `Tu contro ${playerName(opponent)}` : ""}>
        {opponent && <DuelPanel season={arena.season} opponent={opponent.handle} />}
      </Sheet>
    </>
  );
}
