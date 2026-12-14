"use client";

import { useId } from "react";
import { Chip } from "@/components/ui/Chip";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import type { OpenTrophy } from "../hooks/useTrophyDetail";
import { counterText, formatUnlockDate, rarityText, trophyLabel } from "../lib/format";
import { trophyState, type TrophyState } from "../lib/trophyState";
import type { AchievementOut } from "../types";
import { TrophyGlyph, type GlyphTone } from "./TrophyGlyph";

const LOCKED_SHELL = "border-2 border-line bg-surface text-cream";
const MYSTERY_SHELL = "border-2 border-dashed border-dim bg-transparent text-cream";

const SHELLS: Record<TrophyState, string> = {
  done: "press-drop-5 border-3 border-ink bg-cream text-ink shadow-entry",
  progress: LOCKED_SHELL,
  locked: LOCKED_SHELL,
  soon: MYSTERY_SHELL,
  secret: MYSTERY_SHELL,
};

const GLYPH_TONES: Record<TrophyState, GlyphTone> = {
  done: "sun",
  progress: "sky",
  locked: "sky",
  soon: "mute",
  secret: "mute",
};

interface TrophyCardProps {
  trophy: AchievementOut;
  /** Position in its list, for the staggered entrance. */
  index: number;
  onOpen: OpenTrophy;
}

export function TrophyCard({ trophy, index, onOpen }: TrophyCardProps) {
  const state = trophyState(trophy);
  const descriptionId = useId();
  const done = state === "done";
  const date = formatUnlockDate(trophy.unlocked_at, "short");
  const rarity = rarityText(trophy.unlocked_by_pct);

  const content = (
    <>
      <TrophyGlyph emoji={trophy.emoji} tone={GLYPH_TONES[state]} muted={state !== "done"} celebrate={done} />
      <span className="flex min-w-0 flex-1 flex-col gap-1">
        <span className={cn("font-display text-lead leading-[1.15]", done && "pr-14")}>{trophy.title}</span>
        <span id={descriptionId} className={cn("text-body leading-[1.3]", done ? "text-ink-mute" : "text-mute")}>
          {trophy.description}
        </span>
        {done && (
          <span className="flex flex-col gap-0.5 text-small leading-tight font-black text-ink-mute">
            <span>{date ? `Sbloccato il ${date}` : "Sbloccato"}</span>
            {rarity && <span>{rarity}</span>}
          </span>
        )}
        {state === "progress" && trophy.progress && (
          <span className="mt-1 flex flex-col gap-1">
            <span className="flex justify-between gap-2 text-small font-black">
              <span>{trophy.progress.label}</span>
              <span>{counterText(trophy.progress)}</span>
            </span>
            <ProgressBar value={trophy.progress.current} max={trophy.progress.target} tone="sky" />
          </span>
        )}
        {state === "soon" && (
          <span className="mt-1 self-start">
            <Chip tone="cream">PRESTO DISPONIBILE</Chip>
          </span>
        )}
      </span>
      {done && (
        <span
          aria-hidden="true"
          className="absolute top-2.5 right-2.5 rotate-6 animate-pop rounded-lg border-2 border-ink bg-sun px-[7px] py-1 font-display text-label leading-none text-ink anim-delay-500"
        >
          FATTO
        </span>
      )}
    </>
  );

  const layout = "relative flex w-full items-start gap-3 rounded-entry p-3 text-left";

  return (
    <li className={cn("animate-slide-up", stagger(index))}>
      {state === "secret" ? (
        <div className={cn(layout, SHELLS[state])}>{content}</div>
      ) : (
        <button
          type="button"
          aria-label={trophyLabel(trophy)}
          aria-describedby={descriptionId}
          onClick={(event) => onOpen(trophy.code, event.currentTarget)}
          className={cn(layout, "press cursor-pointer", SHELLS[state])}
        >
          {content}
        </button>
      )}
    </li>
  );
}
