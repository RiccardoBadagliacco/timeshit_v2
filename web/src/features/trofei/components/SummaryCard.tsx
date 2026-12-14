import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { Chip } from "@/components/ui/Chip";
import { ProgressBar } from "@/components/ui/ProgressBar";

interface SummaryCardProps {
  unlocked: number;
  total: number;
}

export function SummaryCard({ unlocked, total }: SummaryCardProps) {
  const percent = total > 0 ? Math.round((unlocked / total) * 100) : 0;
  return (
    <section
      aria-label="Riepilogo trofei"
      className="flex animate-pop-in flex-col gap-3 rounded-card border-3 border-ink bg-sun px-4 py-3.5 text-ink shadow-sun"
    >
      <div className="flex items-center justify-between gap-3">
        <div className="flex flex-col gap-1.5">
          <p className="m-0 text-label leading-none font-black tracking-label">TROFEI SBLOCCATI</p>
          <p className="m-0 font-display text-season-big leading-none">
            <AnimatedNumber value={unlocked} /> su {total}
          </p>
        </div>
        <Chip tone="ink" tilt="right" size="md">
          {percent}%
        </Chip>
      </div>
      <ProgressBar value={unlocked} max={total} label="Trofei sbloccati" tone="sun" />
    </section>
  );
}
