import Link from "next/link";
import { EmptyState } from "@/components/ui/EmptyState";
import { buttonStyles } from "@/components/ui/buttonStyles";
import { withSeason } from "@/features/season/lib/seasonResolution";
import type { SeasonKind } from "@/features/season/types";
import type { GeoScope } from "../types";

interface GeoEmptyProps {
  season: number;
  kind: SeasonKind;
  scope: GeoScope;
}

export function GeoEmpty({ season, kind, scope }: GeoEmptyProps) {
  if (kind === "upcoming") {
    return (
      <EmptyState
        icon="mappa"
        title={`La stagione ${season} non è ancora iniziata`}
        description="Il territorio si marca dalla prima seduta con posizione."
      />
    );
  }
  if (kind === "archive") {
    return scope === "mine" ? (
      <EmptyState
        icon="mappa"
        title={`Nessun territorio marcato nel ${season}`}
        description="Quell'anno nessuna tua seduta aveva la posizione."
      />
    ) : (
      <EmptyState
        icon="mappa"
        title={`Nessuna seduta del gruppo nel ${season}`}
        description="Quell'anno nessuna seduta aveva la posizione, o era a casa: le case restano fuori."
      />
    );
  }
  return (
    <EmptyState
      icon="mappa"
      title={scope === "mine" ? "Nessun territorio marcato" : "Mappa ancora vuota"}
      description={
        scope === "mine"
          ? "Aggiungi la posizione a una seduta e il tuo territorio compare qui."
          : "Le sedute del gruppo con posizione compaiono qui, case escluse. Marca la tua."
      }
    >
      <Link href={withSeason("/wc/", season)} className={buttonStyles("primary", "md")}>
        Vai al WC
      </Link>
    </EmptyState>
  );
}
