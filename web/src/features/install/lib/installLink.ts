import type { MagicLinkOutcome } from "@/features/auth/api";

export interface InstallLinkFailure {
  title: string;
  description: string;
}

type Failed = Extract<MagicLinkOutcome, { ok: false }>;

export function installLinkFailure({ status, retryAfterS }: Failed): InstallLinkFailure {
  if (status === 429) {
    const minutes = Math.max(1, Math.ceil((retryAfterS ?? 60) / 60));
    return { title: "Troppi tentativi", description: `Riprova tra ${minutes} ${minutes === 1 ? "minuto" : "minuti"}.` };
  }
  if (status === null) {
    return { title: "Qualcosa è andato storto", description: "Controlla la connessione e riprova." };
  }
  return { title: "Installazione non disponibile", description: "Riprova tra poco." };
}
