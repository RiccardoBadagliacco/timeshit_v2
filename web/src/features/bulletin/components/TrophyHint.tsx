import Link from "next/link";
import { Icon } from "@/components/ui/Icon";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { useSeason } from "@/features/season/hooks/useSeason";
import { trophyHref } from "@/features/trofei/lib/links";
import type { NextTrophyOut } from "@/lib/api/types";
import { trophyProgress } from "../lib/where";

interface TrophyHintProps {
  trophy: NextTrophyOut;
}

export function TrophyHint({ trophy }: TrophyHintProps) {
  const { season } = useSeason();
  const progress = trophyProgress(trophy);
  return (
    <div className="flex flex-col gap-2 rounded-tile border-2 border-line bg-well px-3 py-3">
      <p className="m-0 text-caption font-black tracking-label text-mute">{trophy.unlocked ? "TROFEO SBLOCCATO" : "PROSSIMO TROFEO"}</p>
      <div className="flex items-center justify-between gap-2">
        <p className="m-0 flex min-w-0 items-center gap-2 font-display text-lead leading-tight">
          {trophy.unlocked && <Icon name="check" size={18} className="flex-none text-accent" />}
          {trophy.unlocked ? (
            <Link href={trophyHref(trophy.code, season)} className="-my-2 inline-flex min-h-11 items-center text-fg underline decoration-2 underline-offset-2">
              {trophy.title}
            </Link>
          ) : (
            trophy.title
          )}
        </p>
        <p className="m-0 flex-none text-caption font-black text-mute">{progress}</p>
      </div>
      {!trophy.unlocked && <ProgressBar value={trophy.have} max={trophy.target} tone="sun" label={`${trophy.title}: ${progress}`} />}
    </div>
  );
}
