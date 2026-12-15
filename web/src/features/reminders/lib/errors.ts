import { isApiError } from "@/lib/api/errors";

export interface ToastCopy {
  title: string;
  description: string;
}

export function isNothingToUndo(error: unknown): boolean {
  return isApiError(error) && error.status === 404 && error.detail === "nothing_to_undo";
}

export function describeUndoError(error: unknown): ToastCopy {
  if (!isApiError(error)) return { title: "Bicchiere non tolto", description: "Controlla la connessione e riprova." };
  if (isNothingToUndo(error)) return { title: "Niente da togliere", description: "Oggi non risulta nessun bicchiere: abbiamo aggiornato il conto." };
  if (error.status === 409) return { title: "Stagione chiusa", description: "L’acqua si segna solo a stagione in corso." };
  return { title: "Bicchiere non tolto", description: "Riprova tra un attimo." };
}

export function describeReminderError(error: unknown): ToastCopy {
  if (!isApiError(error)) return { title: "Promemoria non salvato", description: "Controlla la connessione e riprova." };
  if (error.status === 429) return { title: "Calma, campione", description: "Troppe modifiche di fila. Aspetta un attimo." };
  return { title: "Promemoria non salvato", description: "Riprova tra un attimo." };
}
