import { cn } from "@/lib/cn";

export type GlyphTone = "sun" | "sky" | "mute" | "cream";
export type GlyphSize = "md" | "lg";

const TONES: Record<GlyphTone, string> = {
  sun: "bg-sun",
  sky: "bg-sky",
  mute: "bg-lilac",
  cream: "bg-cream",
};

const SIZES: Record<GlyphSize, string> = {
  md: "size-[52px] text-title",
  lg: "size-16 text-heading",
};

interface TrophyGlyphProps {
  emoji: string;
  tone: GlyphTone;
  size?: GlyphSize;
  /** A locked trophy keeps its emoji but drained of colour. */
  muted?: boolean;
  /** Unlocked trophies: spring entrance and a soft halo (idle motion only without reduced motion). */
  celebrate?: boolean;
}

export function TrophyGlyph({ emoji, tone, size = "md", muted = false, celebrate = false }: TrophyGlyphProps) {
  return (
    <span aria-hidden="true" className={cn("relative flex shrink-0", celebrate && "animate-pop-in")}>
      {celebrate && <span className="absolute -inset-1 rounded-pill bg-sun opacity-60 blur-md motion-safe:animate-glow" />}
      <span
        className={cn(
          "relative flex -rotate-4 items-center justify-center rounded-key border-3 border-ink leading-none",
          SIZES[size],
          TONES[tone],
        )}
      >
        <span className={cn(muted && "opacity-60 grayscale")}>{emoji}</span>
      </span>
    </span>
  );
}
