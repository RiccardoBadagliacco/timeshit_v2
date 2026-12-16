import { cn } from "@/lib/cn";

interface KpiTileProps {
  label: string;
  value: string;
  caption: string;
  /** 24x24 stroked icon path. */
  icon: string;
  className?: string;
}

// Lives inside a <dl>: label, value and caption are announced together, so they are the only children of the group (the icon is decoration).
export function KpiTile({ label, value, caption, icon, className }: KpiTileProps) {
  return (
    <div className={cn("grid min-w-0 grid-cols-[38px_minmax(0,1fr)] items-center gap-x-2 gap-y-1 rounded-tile border-2 border-line bg-surface p-3", className)}>
      <span aria-hidden="true" className="row-span-3 flex size-[38px] items-center justify-center self-center rounded-[11px] bg-ink">
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" className="stroke-sun">
          <path d={icon} />
        </svg>
      </span>
      <dt className="col-start-2 text-caption leading-tight font-black tracking-label text-mute">{label}</dt>
      <dd className="col-start-2 m-0 font-display text-title leading-none whitespace-nowrap">{value}</dd>
      <dd className="col-start-2 m-0 text-label leading-tight font-bold break-words text-mute">{caption}</dd>
    </div>
  );
}
