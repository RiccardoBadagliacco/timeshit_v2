import Link from "next/link";
import { EmptyState } from "@/components/ui/EmptyState";
import { buttonStyles } from "@/components/ui/buttonStyles";
import { withSeason } from "@/features/season/lib/seasonResolution";
import type { SeasonKind } from "@/features/season/types";

interface WrappedEmptyProps {
  season: number;
  /** What the selected season is: an upcoming one has nothing to log yet, a running one does. */
  kind: SeasonKind;
}

export function WrappedEmpty({ season, kind }: WrappedEmptyProps) {
  if (kind === "upcoming") {
    return (
      <EmptyState
        icon="wrapped"
        title={`La stagione ${season} non è ancora iniziata`}
        description="Il tuo Poop Wrapped prende forma dalla prima seduta."
      />
    );
  }
  if (kind === "archive") {
    return (
      <EmptyState
        icon="wrapped"
        title={`Nessuna seduta registrata nel ${season}`}
        description="Quell'anno il trono è rimasto vuoto: non c'è niente da riepilogare."
      />
    );
  }
  return (
    <EmptyState
      icon="wrapped"
      title={`Nessuna seduta nel ${season}`}
      description="Metti a verbale la prima seduta: il tuo Poop Wrapped prende forma da lì."
    >
      <Link href={withSeason("/wc/", season)} className={buttonStyles("primary", "md")}>
        Vai al WC
      </Link>
    </EmptyState>
  );
}
