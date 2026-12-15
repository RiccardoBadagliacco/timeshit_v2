import { formatDayMonth } from "@/lib/format";
import { daysText } from "@/features/wrapped/lib/format";
import type { StatsRecordOut } from "../types";
import { logsText, monthLong } from "./format";

const COUNT_RECORDS = new Set(["most_in_a_day", "group_best_day", "best_month"]);

/** "3 log", "16 giorni" or "05:12": the display of the API with the unit its code implies. */
export function recordValueText(record: Pick<StatsRecordOut, "code" | "value" | "display">): string {
  if (COUNT_RECORDS.has(record.code)) return logsText(record.value);
  if (record.code === "longest_streak") return daysText(record.value);
  return record.display;
}

/** "14 mag", "Dicembre 2026" for a month, or "di fila" when the record has no day. */
export function recordWhenText(record: Pick<StatsRecordOut, "code" | "date">): string | null {
  if (record.date === null) return record.code === "longest_streak" ? "di fila, senza saltare" : null;
  return record.code === "best_month" ? monthLong(record.date) : formatDayMonth(record.date);
}
