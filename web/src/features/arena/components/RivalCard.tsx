"use client";

import { useId } from "react";
import { ProgressBar } from "@/components/ui/ProgressBar";
import type { LeaderboardRowOut, RivalOut } from "@/lib/api/types";
import { formatKg, playerName } from "@/lib/format";
import type { OpenDuel } from "../hooks/useDuelSheet";
import { chaserSentence, goalSentence } from "../lib/format";
import { DuelSide } from "./DuelSide";

interface RivalCardProps {
  rival: RivalOut;
  chaser: RivalOut | null;
  me: LeaderboardRowOut;
  onDuel: OpenDuel;
}

export function RivalCard({ rival, chaser, me, onDuel }: RivalCardProps) {
  const headingId = useId();
  const name = playerName(rival.user);
  const defending = rival.goal === "defend";
  return (
    <section
      aria-labelledby={headingId}
      className="flex animate-slide-up flex-col gap-3 rounded-card border-3 border-ink bg-sky p-4 text-ink shadow-sky stagger-2"
    >
      <div className="flex items-center justify-between gap-2.5">
        <h2 id={headingId} className="m-0 font-display text-title leading-none">
          {defending ? "Difendi il trono" : "Operazione sorpasso"}
        </h2>
        <span className="rounded-count bg-ink px-2 py-1.5 text-label font-black tracking-label text-sun">DUELLO</span>
      </div>
      <div className="flex items-center gap-2.5">
        <DuelSide name="Tu" rank={me.rank} kg={formatKg(me.kg)} tone="cream" />
        <span aria-hidden="true" className="font-display text-handle">
          VS
        </span>
        <DuelSide name={name} rank={rival.rank} kg={formatKg(rival.kg)} tone="sun" />
      </div>
      <ProgressBar value={rival.progress} max={1} tone="cream" size="lg" />
      <p className="m-0 text-lead leading-snug font-black">
        {goalSentence(rival)}
        {chaser && ` ${chaserSentence(chaser)}`}
      </p>
      <button
        type="button"
        aria-haspopup="dialog"
        onClick={(event) => onDuel(rival.user, event.currentTarget)}
        className="press flex min-h-12 cursor-pointer items-center justify-center rounded-key border-0 bg-ink text-lead font-black text-cream"
      >
        Sfida {name}
      </button>
    </section>
  );
}
