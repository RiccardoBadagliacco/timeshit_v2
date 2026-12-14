import { isApiError } from "@/lib/api/errors";

export function describeWaterError(error: unknown): string {
  if (!isApiError(error)) return "Controlla la connessione e riprova.";
  if (error.status === 422 && error.detail === "water_daily_limit") return "Hai raggiunto il limite di acqua per oggi.";
  if (error.status === 409 && error.detail === "season_closed") return "La stagione è chiusa.";
  return "Riprova tra un attimo.";
}
