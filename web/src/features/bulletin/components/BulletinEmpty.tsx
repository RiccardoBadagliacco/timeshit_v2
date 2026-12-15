import Link from "next/link";
import { EmptyState } from "@/components/ui/EmptyState";
import { buttonStyles } from "@/components/ui/buttonStyles";
import { withSeason } from "@/features/season/lib/seasonResolution";
import type { SeasonKind } from "@/features/season/types";

interface BulletinEmptyProps {
  season: number;
  /** What the selected season is: an upcoming one has nothing to log yet, a running one does. */
  kind: SeasonKind;
}

export function BulletinEmpty({ season, kind }: BulletinEmptyProps) {
  if (kind === "upcoming") {
    return (
      <EmptyState
        icon="bollettino"
        title={`La stagione ${season} non è ancora iniziata`}
        description="Il bollettino si compila dalla prima seduta."
      />
    );
  }
  if (kind === "archive") {
    return (
      <EmptyState
        icon="bollettino"
        title={`Nessuna seduta registrata nel ${season}`}
        description="In quell’anno non c’è niente da mettere a verbale."
      />
    );
  }
  return (
    <EmptyState
      icon="bollettino"
      title={`Nessuna seduta nel ${season}`}
      description="Metti a verbale la prima seduta: il bollettino si compila da lì."
    >
      <Link href={withSeason("/wc/", season)} className={buttonStyles("primary", "md")}>
        Vai al WC
      </Link>
    </EmptyState>
  );
}
