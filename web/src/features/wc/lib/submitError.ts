import { isApiError } from "@/lib/api/errors";

export type SubmitErrorKind = "offline" | "server" | "busy" | "closed" | "invalid" | "rate" | "forbidden" | "unknown";

export interface SubmitErrorInfo {
  kind: SubmitErrorKind;
  title: string;
  description: string;
  /** Retrying sends the same attempt again (same idempotency key), so it can never log twice. */
  retryable: boolean;
}

const INFO: Record<SubmitErrorKind, Omit<SubmitErrorInfo, "kind">> = {
  offline: {
    title: "Sei offline",
    description: "La seduta non è partita. Ricollegati e riprova: non verrà contata due volte.",
    retryable: true,
  },
  server: {
    title: "Il server ha fatto cilecca",
    description: "Problema nostro, non tuo. Riprova: non verrà contata due volte.",
    retryable: true,
  },
  busy: {
    title: "Trono occupato",
    description: "Troppe sedute in contemporanea. Riprova tra un attimo.",
    retryable: true,
  },
  closed: {
    title: "Stagione chiusa",
    description: "Questa stagione non accetta più sedute.",
    retryable: false,
  },
  invalid: {
    title: "Verbale non valido",
    description: "Qualcosa nelle scelte non torna. Controlla e riprova.",
    retryable: false,
  },
  rate: {
    title: "Calma, campione",
    description: "Troppe registrazioni di fila. Aspetta un minuto e riprova.",
    retryable: true,
  },
  forbidden: {
    title: "Operazione non permessa",
    description: "Ricarica l'app e riprova.",
    retryable: false,
  },
  unknown: {
    title: "Non è andata",
    description: "Qualcosa è andato storto. Riprova.",
    retryable: true,
  },
};

function kindOf(error: unknown, online: boolean): SubmitErrorKind {
  if (!isApiError(error)) return online ? "server" : "offline";
  if (error.status === 503) return "busy";
  if (error.status >= 500) return "server";
  if (error.status === 409) return "closed";
  if (error.status === 422) return "invalid";
  if (error.status === 429) return "rate";
  if (error.status === 401 || error.status === 403) return "forbidden";
  return "unknown";
}

export function describeSubmitError(error: unknown, online: boolean): SubmitErrorInfo {
  const kind = kindOf(error, online);
  return { kind, ...INFO[kind] };
}
