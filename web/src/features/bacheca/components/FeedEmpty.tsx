import Link from "next/link";
import { EmptyState } from "@/components/ui/EmptyState";
import { buttonStyles } from "@/components/ui/buttonStyles";
import { withSeason } from "@/features/season/lib/seasonResolution";
import type { SeasonKind } from "@/features/season/types";

interface FeedEmptyProps {
  season: number;
  kind: SeasonKind;
}

export function FeedEmpty({ season, kind }: FeedEmptyProps) {
  if (kind === "upcoming") {
    return (
      <EmptyState
        icon="bacheca"
        title={`La stagione ${season} non è ancora iniziata`}
        description="La bacheca si riempie con le prime sedute del gruppo."
      />
    );
  }
  if (kind === "archive") {
    return (
      <EmptyState
        icon="bacheca"
        title={`Nessun post nel ${season}`}
        description="Quell'anno la bacheca è rimasta vuota."
      />
    );
  }
  return (
    <EmptyState
      icon="bacheca"
      title="Bacheca vuota"
      description="Appena qualcuno del gruppo mette a verbale una seduta, compare qui."
    >
      <Link href={withSeason("/wc/", season)} className={buttonStyles("primary", "md")}>
        Vai al WC
      </Link>
    </EmptyState>
  );
}
