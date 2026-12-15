import { ProgressBar } from "@/components/ui/ProgressBar";
import { formatPercent } from "../lib/format";

interface BeatsRowProps {
  label: string;
  /** Percent of the other players the caller is ahead of. */
  percent: number;
}

export function BeatsRow({ label, percent }: BeatsRowProps) {
  const text = formatPercent(percent);
  return (
    <li className="flex flex-col gap-1.5">
      <div className="flex items-baseline justify-between gap-2 text-body font-black">
        <span>{label}</span>
        <span aria-hidden="true" className="font-display text-lead">
          {text}
        </span>
      </div>
      <ProgressBar value={percent} max={100} tone="sky" label={`${label}: ne batti il ${text}`} />
    </li>
  );
}
