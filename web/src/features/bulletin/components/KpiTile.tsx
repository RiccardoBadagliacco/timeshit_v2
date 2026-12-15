import { cn } from "@/lib/cn";

interface KpiTileProps {
  label: string;
  value: string;
  caption: string;
  /** 24x24 stroked icon path. */
  icon: string;
  className?: string;
}

// Lives inside a <dl>: label, value and caption are announced together.
export function KpiTile({ label, value, caption, icon, className }: KpiTileProps) {
  return (
    <div className={cn("flex min-w-0 items-center gap-2 rounded-tile border-2 border-line bg-surface p-3", className)}>
      <span aria-hidden="true" className="flex size-[38px] flex-none items-center justify-center rounded-[11px] bg-ink">
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" className="stroke-sun">
          <path d={icon} />
        </svg>
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <dt className="text-caption leading-tight font-black tracking-label text-mute">{label}</dt>
        <dd className="m-0 font-display text-title leading-none whitespace-nowrap">{value}</dd>
        <dd className="m-0 text-label leading-tight font-bold break-words text-mute">{caption}</dd>
      </div>
    </div>
  );
}
