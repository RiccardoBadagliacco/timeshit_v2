import { isApiError } from "@/lib/api/errors";

export interface ReactionErrorInfo {
  title: string;
  description: string;
}

export function describeReactionError(error: unknown): ReactionErrorInfo {
  if (!isApiError(error)) return { title: "Reazione non salvata", description: "Controlla la connessione e riprova." };
  if (error.status === 409) return { title: "Stagione chiusa", description: "Le reazioni di questa stagione sono chiuse." };
  if (error.status === 404) return { title: "Post sparito", description: "Questo post non esiste più." };
  if (error.status === 503) return { title: "Trono occupato", description: "Troppe richieste insieme. Riprova tra un attimo." };
  if (error.status === 429) return { title: "Calma, campione", description: "Troppe reazioni di fila. Aspetta un attimo." };
  return { title: "Reazione non salvata", description: "Riprova tra un attimo." };
}
