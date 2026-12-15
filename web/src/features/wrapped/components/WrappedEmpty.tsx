import Link from "next/link";
import { EmptyState } from "@/components/ui/EmptyState";
import { buttonStyles } from "@/components/ui/buttonStyles";
import { withSeason } from "@/features/season/lib/seasonResolution";

interface WrappedEmptyProps {
  season: number;
  /** The season is still running: there is something to do about it. */
  partial: boolean;
}

export function WrappedEmpty({ season, partial }: WrappedEmptyProps) {
  return (
    <EmptyState
      icon="wrapped"
      title={`Nessuna seduta nel ${season}`}
      description={
        partial
          ? "Metti a verbale la prima seduta: il tuo Poop Wrapped prende forma da lì."
          : "Quell'anno il trono è rimasto vuoto: non c'è niente da riepilogare."
      }
    >
      {partial && (
        <Link href={withSeason("/wc/", season)} className={buttonStyles("primary", "md")}>
          Vai al WC
        </Link>
      )}
    </EmptyState>
  );
}
