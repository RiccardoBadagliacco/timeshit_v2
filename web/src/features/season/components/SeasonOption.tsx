import { SheetRow } from "@/components/ui/SheetRow";
import type { SeasonOut } from "@/lib/api/types";
import type { SeasonKind } from "../types";

const DESCRIPTIONS: Record<SeasonKind, string> = {
  current: "In corso",
  archive: "Archivio, sola lettura",
  upcoming: "In arrivo, sola lettura",
};

const ICONS = { current: "clock", archive: "archive", upcoming: "hourglass" } as const;

interface SeasonOptionProps {
  season: SeasonOut;
  kind: SeasonKind;
  selected: boolean;
  onSelect: (year: number) => void;
}

export function SeasonOption({ season, kind, selected, onSelect }: SeasonOptionProps) {
  return (
    <SheetRow
      icon={ICONS[kind]}
      title={`Stagione ${season.year}`}
      description={DESCRIPTIONS[kind]}
      active={selected}
      trailing={selected ? "check" : null}
      onSelect={() => onSelect(season.year)}
    />
  );
}
