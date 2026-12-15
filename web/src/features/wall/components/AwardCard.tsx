import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import type { WallAwardOut } from "../types";
import { PodiumRow } from "./PodiumRow";
import { WallIcon } from "./WallIcon";

interface AwardCardProps {
  award: WallAwardOut;
  /** Position of the card in the screen, for the staggered entrance. */
  index: number;
}

export function AwardCard({ award, index }: AwardCardProps) {
  return (
    <li>
      <article
        aria-label={award.title}
        className={cn(
          "flex animate-slide-up flex-col gap-2.5 rounded-link border-2 border-line bg-surface p-3.5",
          stagger(index),
        )}
      >
        <header className="flex items-center gap-2.5">
          <span className="flex size-[38px] flex-none items-center justify-center rounded-[11px] bg-ink text-sun">
            <WallIcon icon={award.icon} size={24} />
          </span>
          <div className="flex min-w-0 flex-col gap-0.5">
            <h3 className="m-0 font-display text-name leading-tight">{award.title}</h3>
            <p className="m-0 text-label font-bold text-mute">{award.subtitle}</p>
          </div>
        </header>
        {award.podium.length > 0 ? (
          <ol aria-label={`Podio: ${award.title}`} className="m-0 flex list-none flex-col gap-1.5 p-0">
            {award.podium.map((place) => (
              <PodiumRow key={place.rank} award={award} place={place} />
            ))}
          </ol>
        ) : (
          <p className="m-0 text-small font-bold text-mute">Nessuno ha ancora i numeri per il podio.</p>
        )}
      </article>
    </li>
  );
}
