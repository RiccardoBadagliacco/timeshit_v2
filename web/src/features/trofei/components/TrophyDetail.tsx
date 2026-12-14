import { Chip, type ChipTone } from "@/components/ui/Chip";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { categoryLabel } from "../lib/categories";
import { counterText, formatUnlockDate, rarityText } from "../lib/format";
import { trophyState, type TrophyState } from "../lib/trophyState";
import type { AchievementOut } from "../types";
import { TrophyGlyph, type GlyphTone } from "./TrophyGlyph";

const STATUS: Record<TrophyState, { label: string; chip: ChipTone; glyph: GlyphTone }> = {
  done: { label: "SBLOCCATO", chip: "sun", glyph: "sun" },
  progress: { label: "DA SBLOCCARE", chip: "sky", glyph: "sky" },
  locked: { label: "DA SBLOCCARE", chip: "sky", glyph: "sky" },
  soon: { label: "PRESTO DISPONIBILE", chip: "cream", glyph: "mute" },
  secret: { label: "SEGRETO", chip: "ink", glyph: "mute" },
};

interface TrophyDetailProps {
  trophy: AchievementOut;
}

export function TrophyDetail({ trophy }: TrophyDetailProps) {
  const state = trophyState(trophy);
  const status = STATUS[state];
  const date = formatUnlockDate(trophy.unlocked_at, "long");
  const rarity = rarityText(trophy.unlocked_by_pct);
  const { progress } = trophy;

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center gap-3.5">
        <TrophyGlyph emoji={trophy.emoji} tone={status.glyph} size="lg" muted={state !== "done"} />
        <div className="flex min-w-0 flex-col items-start gap-2">
          <div className="flex flex-wrap gap-1.5">
            <Chip tone={status.chip}>{status.label}</Chip>
            {state === "done" && trophy.hidden && <Chip tone="ink">SEGRETO SVELATO</Chip>}
          </div>
          <p className="m-0 text-small font-black text-ink-mute">{categoryLabel(trophy.category)}</p>
        </div>
      </div>
      <p className="m-0 text-lead leading-snug">{trophy.description}</p>
      {progress && (
        <div className="flex flex-col gap-1.5">
          <div className="flex justify-between gap-2 text-body font-black">
            <span>{progress.label}</span>
            <span>{counterText(progress)}</span>
          </div>
          <ProgressBar
            value={progress.current}
            max={progress.target}
            tone="sky"
            label={`${progress.label}: ${Math.min(progress.current, progress.target)} su ${progress.target}`}
          />
        </div>
      )}
      <div className="flex flex-col gap-1 text-body font-black text-ink-mute">
        {state === "done" && <p className="m-0">{date ? `Sbloccato il ${date}` : "Sbloccato"}</p>}
        {state === "soon" && <p className="m-0">Questo trofeo non si può ancora sbloccare: arriva presto.</p>}
        {rarity && <p className="m-0">{rarity}</p>}
        {trophy.source === "legacy" && <p className="m-0 text-small">Importato dallo storico</p>}
      </div>
    </div>
  );
}
