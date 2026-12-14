import { cn } from "@/lib/cn";

interface PoopMascotProps {
  size?: number;
  className?: string;
}

export function PoopMascot({ size = 38, className }: PoopMascotProps) {
  return (
    <svg viewBox="0 0 64 64" width={size} height={size} aria-hidden="true" className={cn("shrink-0", className)}>
      <path
        d="M32 6c5 4 8 8 6 13 6 1 10 5 10 10v3c5 1 9 5 9 11 0 8-7 13-25 13S7 51 7 43c0-6 4-10 9-11v-3c0-5 4-9 10-10 3-1 6-5 6-13z"
        className="fill-brown stroke-ink"
        strokeWidth="3"
        strokeLinejoin="round"
      />
      <circle cx="24" cy="38" r="5" className="fill-white stroke-ink" strokeWidth="2" />
      <circle cx="40" cy="38" r="5" className="fill-white stroke-ink" strokeWidth="2" />
      <circle cx="25" cy="39" r="2" className="fill-ink" />
      <circle cx="41" cy="39" r="2" className="fill-ink" />
      <path d="M25 48c4 4 10 4 14 0" fill="none" className="stroke-ink" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}
