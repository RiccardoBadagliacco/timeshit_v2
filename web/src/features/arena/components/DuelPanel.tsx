"use client";

import { Button } from "@/components/ui/Button";
import { isApiError } from "@/lib/api/errors";
import { useDuel } from "../hooks/useDuel";
import { DuelResult } from "./DuelResult";
import { DuelSkeleton } from "./DuelSkeleton";

interface DuelPanelProps {
  season: number;
  opponent: string;
}

export function DuelPanel({ season, opponent }: DuelPanelProps) {
  const { data, isPending, error, refetch } = useDuel(season, opponent);
  if (data) return <DuelResult duel={data} />;
  if (isPending) return <DuelSkeleton />;
  const gone = isApiError(error) && error.status === 404;
  return (
    <div role="alert" className="flex flex-col items-start gap-2.5">
      <p className="m-0 font-display text-lead leading-tight">{gone ? "Avversario non trovato" : "Sfida non disponibile"}</p>
      <p className="m-0 text-body">
        {gone ? "Questo giocatore non è più in gara in questa stagione." : "Non riusciamo a caricare il confronto."}
      </p>
      {!gone && (
        <Button variant="primary" onClick={() => void refetch()}>
          Riprova
        </Button>
      )}
    </div>
  );
}
