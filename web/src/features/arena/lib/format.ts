import type { ArenaBucketOut, LeaderboardRowOut, RivalOut } from "@/lib/api/types";
import { formatKg, formatPercent, formatRoundKg, playerName } from "@/lib/format";

function capitalize(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function bucketCopy(bucket: ArenaBucketOut): string {
  const parts: string[] = [];
  if (bucket.last_milestone) parts.push(`${capitalize(bucket.last_milestone.label)} raggiunto.`);
  if (bucket.next_milestone) {
    parts.push(`Prossimo traguardo: ${bucket.next_milestone.label} (${formatRoundKg(bucket.next_milestone.kg)} kg). Forza con le fibre.`);
  } else if (bucket.milestones_total > 0) {
    parts.push("Tutti i traguardi raggiunti.");
  }
  const people = bucket.players === 1 ? "1 partecipante" : `${bucket.players} partecipanti`;
  parts.push(`${bucket.entries} log da ${people}.`);
  return parts.join(" ");
}

export function goalSentence(rival: RivalOut): string {
  const gap = `${formatKg(rival.gap_kg)} kg`;
  const name = playerName(rival.user);
  switch (rival.goal) {
    case "podium":
      return `Ti mancano ${gap} per il podio.`;
    case "first_place":
      return `Ti mancano ${gap} per prenderti il primo posto.`;
    case "overtake":
      return `Ti mancano ${gap} per superare ${name}.`;
    case "defend":
      return `Sei in testa con ${gap} di vantaggio su ${name}.`;
  }
}

export function chaserSentence(chaser: RivalOut): string {
  return `Occhio alle spalle: ${playerName(chaser.user)} insegue a ${formatKg(chaser.gap_kg)} kg.`;
}

export function rowMeta(row: LeaderboardRowOut): string {
  const share = row.share_pct === null ? "" : ` · ${formatPercent(row.share_pct)}`;
  return `${row.entries} log${share}`;
}

/** "3° posto, Martina, 54,72 kg": the accessible name of a leaderboard entry. */
export function rowLabel(row: LeaderboardRowOut): string {
  const me = row.is_me ? " (tu)" : "";
  return `${row.rank}° posto, ${playerName(row.user)}${me}, ${formatKg(row.kg)} kg`;
}
