"use client";

import { useId } from "react";
import { Icon } from "@/components/ui/Icon";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { Medal } from "@/features/wall/components/Medal";
import { WallIcon } from "@/features/wall/components/WallIcon";
import type { WallAwardOut, WallCategoryOut, WallOut } from "@/features/wall/types";
import { cn } from "@/lib/cn";
import { playerName } from "@/lib/format";
import { awardKey } from "../lib/revealed";

interface AwardRowProps {
  award: WallAwardOut;
  selected: boolean;
  revealed: boolean;
  onSelect: () => void;
}

function AwardRow({ award, selected, revealed, onSelect }: AwardRowProps) {
  return (
    <li className="flex">
      <button
        type="button"
        aria-pressed={selected}
        disabled={award.podium.length === 0}
        onClick={onSelect}
        className={cn(
          "press flex w-full cursor-pointer flex-col gap-2 rounded-link border-2 p-3 text-left text-fg disabled:cursor-not-allowed disabled:opacity-60",
          selected ? "border-sun bg-surface shadow-select" : "border-line bg-surface",
        )}
      >
        <span className="flex items-center gap-2">
          <span className="flex size-[38px] flex-none items-center justify-center rounded-[11px] bg-ink text-sun">
            <WallIcon icon={award.icon} size={24} />
          </span>
          <span className="flex min-w-0 flex-1 flex-col gap-1">
            <span className="font-display text-lead leading-tight">{award.title}</span>
            <span className="text-caption font-bold text-mute">{award.subtitle}</span>
          </span>
          {revealed && (
            <span className="inline-flex flex-none items-center gap-1 rounded-pill border-2 border-line px-2 py-1 text-caption leading-none font-black text-mute">
              <Icon name="check" size={14} strokeWidth={2.6} />
              Già svelato
            </span>
          )}
        </span>
        {award.podium.length > 0 ? (
          <ol aria-label={`Podio: ${award.title}`} className="m-0 flex list-none flex-col gap-1 p-0">
            {award.podium.map((place) => (
              <li key={place.rank} className="flex items-center gap-2">
                <Medal rank={place.rank} size={22} />
                <span className="min-w-0 flex-1 text-label font-black break-words">
                  {place.entries.map((entry) => playerName(entry.user)).join(", ")}
                </span>
                <span className="flex-none text-label font-bold text-mute">{place.entries[0]?.display ?? ""}</span>
              </li>
            ))}
          </ol>
        ) : (
          <span className="text-caption font-bold text-mute">Nessun podio: non si può presentare.</span>
        )}
      </button>
    </li>
  );
}

function CategoryBlock({ category, season, selected, revealed, onSelect }: {
  category: WallCategoryOut;
  season: number;
  selected: string | null;
  revealed: ReadonlySet<string>;
  onSelect: (award: WallAwardOut) => void;
}) {
  const headingId = useId();
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-2">
      <h3 id={headingId} className="m-0 flex items-center gap-2 text-label leading-none font-black tracking-label text-accent uppercase">
        <WallIcon icon={category.icon} size={20} />
        {category.title}
      </h3>
      <ul className="m-0 grid list-none gap-2 p-0 sm:grid-cols-2 lg:gap-3 xl:grid-cols-3">
        {category.awards.map((award) => {
          const key = awardKey(season, award.code);
          return <AwardRow key={award.code} award={award} selected={selected === key} revealed={revealed.has(key)} onSelect={() => onSelect(award)} />;
        })}
      </ul>
    </section>
  );
}

interface RegiaAwardsProps {
  /** Null while the first answer is on its way. */
  wall: WallOut | null;
  loading: boolean;
  failed: boolean;
  empty: boolean;
  season: number;
  selected: string | null;
  revealed: ReadonlySet<string>;
  onSelect: (award: WallAwardOut) => void;
  onRetry: () => void;
}

export function RegiaAwards({ wall, loading, failed, empty, season, selected, revealed, onSelect, onRetry }: RegiaAwardsProps) {
  if (failed) {
    return <ErrorState compact title="Premi non disponibili" description="Non riesco a caricare i premi della stagione." onRetry={onRetry} />;
  }
  if (empty) return <p className="m-0 text-body text-mute">{`Per la stagione ${season} non ci sono ancora premi.`}</p>;
  if (loading || !wall) {
    return (
      <div className="flex flex-col gap-2" role="status" aria-busy="true">
        <span className="sr-only">Caricamento dei premi</span>
        <Skeleton radius="entry" className="h-28 w-full" />
        <Skeleton radius="entry" className="h-28 w-full" />
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-4 lg:gap-6">
      {wall.categories.map((category) => (
        <CategoryBlock key={category.code} category={category} season={season} selected={selected} revealed={revealed} onSelect={onSelect} />
      ))}
    </div>
  );
}
