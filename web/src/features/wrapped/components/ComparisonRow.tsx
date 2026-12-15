import { Chip } from "@/components/ui/Chip";

interface ComparisonRowProps {
  label: string;
  mine: string;
  average: string;
  /** "+8,72 kg" or "-3,10 kg" against the group average. */
  delta: string;
  above: boolean;
}

export function ComparisonRow({ label, mine, average, delta, above }: ComparisonRowProps) {
  return (
    <li className="flex items-center justify-between gap-3">
      <div className="flex min-w-0 flex-col gap-1">
        <span className="text-label leading-none font-black tracking-label text-mute uppercase">{label}</span>
        <span className="font-display text-heading leading-none">{mine}</span>
        <span className="text-caption leading-tight font-black text-mute">media del gruppo {average}</span>
      </div>
      <Chip tone={above ? "sun" : "cream"} size="sm">
        <span className="sr-only">{above ? "Sopra" : "Sotto"} la media di </span>
        {delta}
      </Chip>
    </li>
  );
}
