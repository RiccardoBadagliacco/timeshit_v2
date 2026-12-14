import { cn } from "@/lib/cn";

interface PoopGlyphProps {
  size?: number;
  className?: string;
}

// The bare poop silhouette (no face), used as the entry icon.
export function PoopGlyph({ size = 36, className }: PoopGlyphProps) {
  return (
    <svg viewBox="0 0 48 48" width={size} height={size} aria-hidden="true" className={cn("shrink-0", className)}>
      <path
        d="M24 6c4 3 6 6 4 10 5 1 8 4 8 8v2c4 1 7 4 7 8 0 6-6 9-19 9S5 40 5 34c0-4 3-7 7-8v-2c0-4 3-7 8-8 2-1 4-4 4-10z"
        className="fill-brown stroke-ink"
        strokeWidth="2.5"
        strokeLinejoin="round"
      />
    </svg>
  );
}
