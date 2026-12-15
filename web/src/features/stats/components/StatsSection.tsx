import { useId, type ReactNode } from "react";
import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";

interface StatsSectionProps {
  title: string;
  /** Beside the title, e.g. "5 giocatori". */
  aside?: string | null;
  /** Position of the section in the screen, for the staggered entrance. */
  index: number;
  children: ReactNode;
}

export function StatsSection({ title, aside, index, children }: StatsSectionProps) {
  const headingId = useId();
  return (
    <section
      aria-labelledby={headingId}
      className={cn("flex animate-slide-up flex-col gap-3.5 rounded-link border-2 border-line bg-surface p-3.5", stagger(index))}
    >
      <div className="flex items-baseline justify-between gap-2">
        <h2 id={headingId} className="m-0 font-display text-name leading-tight">
          {title}
        </h2>
        {aside && <p className="m-0 text-right text-label font-bold text-mute">{aside}</p>}
      </div>
      {children}
    </section>
  );
}
