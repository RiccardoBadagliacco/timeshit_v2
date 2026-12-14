import { cn } from "@/lib/cn";

interface ProgressBarProps {
  value: number;
  max: number;
  label: string;
  className?: string;
}

// The fill is an SVG attribute (not an inline style) so it also works under a strict style-src CSP.
export function ProgressBar({ value, max, label, className }: ProgressBarProps) {
  const ratio = max > 0 ? Math.min(Math.max(value / max, 0), 1) : 0;
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={Math.min(Math.max(value, 0), max)}
      className={cn("h-2.5 overflow-hidden rounded-pill bg-ink", className)}
    >
      <svg width="100%" height="100%" aria-hidden="true" className="block">
        <rect width={`${ratio * 100}%`} height="100%" rx="5" className="fill-sun" />
      </svg>
    </div>
  );
}
