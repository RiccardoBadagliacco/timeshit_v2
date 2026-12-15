import type { PeakWindowOut } from "@/lib/api/types";

const TAIL = "Il bot ti scrive solo quando serve.";

export function subtitleText(peak: PeakWindowOut | null): string {
  if (peak === null) return `Metti a verbale qualche seduta e ti diremo a che ora ti scappa di solito. ${TAIL}`;
  return `Il ${peak.pct}% delle tue sedute cade tra le ${peak.start_hour} e le ${peak.end_hour}. ${TAIL}`;
}
