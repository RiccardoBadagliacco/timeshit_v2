interface ArchiveBadgeProps {
  season: number;
}

export function ArchiveBadge({ season }: ArchiveBadgeProps) {
  return (
    <p className="m-0 rounded-chip border-2 border-line px-2.5 py-1.5 text-label font-black tracking-badge text-mute">ARCHIVIO {season}</p>
  );
}
