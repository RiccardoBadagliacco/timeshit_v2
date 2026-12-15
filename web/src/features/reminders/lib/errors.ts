import { isApiError } from "@/lib/api/errors";

export interface ToastCopy {
  title: string;
  description: string;
}

export function describeReminderError(error: unknown): ToastCopy {
  if (!isApiError(error)) return { title: "Promemoria non salvato", description: "Controlla la connessione e riprova." };
  if (error.status === 429) return { title: "Calma, campione", description: "Troppe modifiche di fila. Aspetta un attimo." };
  return { title: "Promemoria non salvato", description: "Riprova tra un attimo." };
}
