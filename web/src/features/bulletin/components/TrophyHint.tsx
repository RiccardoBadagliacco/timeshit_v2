import { Icon } from "@/components/ui/Icon";
import { ProgressBar } from "@/components/ui/ProgressBar";
import type { NextTrophyOut } from "@/lib/api/types";
import { trophyProgress } from "../lib/where";

interface TrophyHintProps {
  trophy: NextTrophyOut;
}

export function TrophyHint({ trophy }: TrophyHintProps) {
  const progress = trophyProgress(trophy);
  return (
    <div className="flex flex-col gap-1.5 rounded-tile border-2 border-line bg-ink/60 px-3 py-2.5">
      <p className="m-0 text-tiny font-black tracking-label text-mute">{trophy.unlocked ? "TROFEO SBLOCCATO" : "PROSSIMO TROFEO"}</p>
      <div className="flex items-center justify-between gap-2">
        <p className="m-0 flex min-w-0 items-center gap-1.5 font-display text-lead leading-tight">
          {trophy.unlocked && <Icon name="check" size={18} className="flex-none text-sun" />}
          {trophy.title}
        </p>
        <p className="m-0 flex-none text-small font-black text-mute">{progress}</p>
      </div>
      {!trophy.unlocked && <ProgressBar value={trophy.have} max={trophy.target} tone="sun" label={`${trophy.title}: ${progress}`} />}
    </div>
  );
}
