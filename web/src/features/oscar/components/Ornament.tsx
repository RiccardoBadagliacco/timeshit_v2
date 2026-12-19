import { cn } from "@/lib/cn";
import { ORNAMENT_PATHS, type OrnamentName } from "../lib/ornaments";

interface OrnamentProps {
  name: OrnamentName;
  size?: number;
  className?: string;
}

/** A drawn ornament (diamond, star, sparkle): decorative, never a character that a platform could turn into an emoji. */
export function Ornament({ name, size = 14, className }: OrnamentProps) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} fill="currentColor" aria-hidden="true" className={cn("shrink-0", className)}>
      <path d={ORNAMENT_PATHS[name]} />
    </svg>
  );
}
