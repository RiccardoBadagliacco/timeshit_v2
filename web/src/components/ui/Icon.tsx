import { cn } from "@/lib/cn";
import { ICON_PATHS, type IconName } from "./iconPaths";

interface IconProps {
  name: IconName;
  size?: number;
  strokeWidth?: number;
  className?: string;
  /** Provide only when the icon carries meaning on its own; decorative icons stay hidden from assistive tech. */
  label?: string;
}

export function Icon({ name, size = 24, strokeWidth = 2.2, className, label }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      width={size}
      height={size}
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={cn("shrink-0", className)}
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    >
      <path d={ICON_PATHS[name]} />
    </svg>
  );
}
