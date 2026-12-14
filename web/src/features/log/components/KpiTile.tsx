interface KpiTileProps {
  value: number;
  label: string;
}

export function KpiTile({ value, label }: KpiTileProps) {
  return (
    <div className="flex min-w-0 flex-col items-center gap-[3px] rounded-tile border-2 border-line bg-surface px-1 py-2.5 text-center">
      <span className="font-display text-stat leading-none text-sun">{value}</span>
      <span className="text-label leading-tight font-black tracking-kpi text-mute">{label}</span>
    </div>
  );
}
