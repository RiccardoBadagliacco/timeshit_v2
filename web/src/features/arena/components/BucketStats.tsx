import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { Chip } from "@/components/ui/Chip";
import { ProgressBar } from "@/components/ui/ProgressBar";
import type { ArenaBucketOut } from "@/lib/api/types";
import { formatKg, formatPercent, formatRoundKg } from "@/lib/format";
import { bucketCopy } from "../lib/format";

interface BucketStatsProps {
  bucket: ArenaBucketOut;
}

const formatHundredths = (value: number) => `${formatKg(value / 100)} kg`;

export function BucketStats({ bucket }: BucketStatsProps) {
  return (
    <div className="flex flex-col gap-2 rounded-link border-2 border-line bg-surface p-4">
      <div className="flex items-center justify-between gap-2">
        <p className="m-0 font-display text-heading leading-none whitespace-nowrap">
          <span className="sr-only">Nel secchio: </span>
          <AnimatedNumber value={Math.round(bucket.total_kg * 100)} format={formatHundredths} />
        </p>
        <Chip tone="sun" tilt="right" size="md">
          {formatPercent(bucket.progress * 100)}
        </Chip>
      </div>
      <div className="flex items-center gap-2">
        <ProgressBar
          value={bucket.total_kg}
          max={bucket.target_kg}
          tone="brown"
          size="lg"
          label={`Secchio comune: ${formatKg(bucket.total_kg)} su ${formatRoundKg(bucket.target_kg)} kg`}
          className="flex-1"
        />
        <span className="text-body font-black">{formatRoundKg(bucket.target_kg)} kg</span>
      </div>
      <p className="m-0 text-body leading-snug text-mute">{bucketCopy(bucket)}</p>
    </div>
  );
}
