import { Icon } from "@/components/ui/Icon";
import type { ConfigOut, EntryOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { STEP_ORDER, STEP_TITLES, labelOf, type StepKey } from "../lib/choices";
import { sameAsEntry, type Picks } from "../lib/draft";
import { lastSessionStamp } from "../lib/format";
import { glyphFor, type Glyph } from "../lib/glyphs";
import { LastSessionTile } from "./LastSessionTile";

function miniGlyph(step: StepKey, code: string): Glyph {
  const glyph = glyphFor(step, code, 1);
  return { ...glyph, size: step === "size" ? Math.round(glyph.size * 0.8) : 36 };
}

interface LastSessionCardProps {
  entry: EntryOut;
  config: ConfigOut | undefined;
  picks: Picks;
  now: number;
  onRepeat: () => void;
}

export function LastSessionCard({ entry, config, picks, now, onRepeat }: LastSessionCardProps) {
  const copied = sameAsEntry(picks, entry);
  return (
    <section
      aria-labelledby="wc-last-title"
      className={cn(
        "relative mt-2 flex animate-slide-up flex-col gap-3 rounded-hud border-3 border-ink p-4 text-ink transition-colors duration-base",
        copied ? "bg-sky shadow-sky" : "bg-sun shadow-sun",
      )}
    >
      <p className="absolute -top-3.5 left-3.5 m-0 -rotate-2 rounded-chip bg-ink px-3 py-2 font-display text-label leading-none tracking-badge text-sun">
        ULTIMA SEDUTA · {lastSessionStamp(entry.local_date, entry.occurred_at, now)}
      </p>
      <div className="flex items-center justify-between gap-2 pt-1">
        <h2 id="wc-last-title" className="m-0 font-display text-title leading-none">
          Come l&apos;ultima volta?
        </h2>
        <span className="rounded-chip bg-ink px-2 py-1 font-display text-caption leading-none whitespace-nowrap text-cream">+{entry.xp} XP</span>
      </div>
      <div className="grid grid-cols-2 gap-2">
        {STEP_ORDER.map((step) => {
          const code = entry[step];
          return (
            <LastSessionTile
              key={step}
              title={STEP_TITLES[step]}
              label={labelOf(config, step, code) ?? "—"}
              glyph={code === null ? null : miniGlyph(step, code)}
            />
          );
        })}
      </div>
      <button
        type="button"
        onClick={onRepeat}
        aria-pressed={copied}
        className={cn(
          "press flex min-h-[52px] cursor-pointer items-center justify-center gap-2 rounded-tile border-3 border-ink font-display text-title",
          copied ? "translate-y-[3px] bg-cream text-ink shadow-press" : "press-drop-4 bg-ink text-sun shadow-trigger-idle",
        )}
      >
        <Icon name="refresh" size={22} strokeWidth={2.5} />
        {copied ? "VERBALE COPIATO" : "RIPETI LA SEDUTA"}
      </button>
    </section>
  );
}
