export type LoginMethod = "widget" | "magic";

export interface LoginFailure {
  title: string;
  description: string;
}

// status is null when the request never got an answer (offline, blocked).
export function loginFailure(method: LoginMethod, status: number | null): LoginFailure {
  if (status === 403) {
    return { title: "Solo per membri del gruppo", description: "Questo account Telegram non fa parte del gruppo di PoopLog." };
  }
  if (status === 401) {
    return method === "magic"
      ? { title: "Link non valido o scaduto", description: "Chiedi al bot un nuovo link di accesso." }
      : { title: "Accesso non riuscito", description: "Telegram non ha confermato l'accesso. Riprova." };
  }
  if (status === 429) {
    return { title: "Troppi tentativi", description: "Aspetta un minuto e riprova." };
  }
  return { title: "Qualcosa è andato storto", description: "Controlla la connessione e riprova." };
}
