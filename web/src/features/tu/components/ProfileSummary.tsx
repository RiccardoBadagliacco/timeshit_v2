import type { ReactNode } from "react";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { LevelTile } from "@/features/profile/components/LevelTile";
import { displayName } from "@/features/profile/lib/profileDisplay";
import type { MeOut } from "@/lib/api/types";
import { formatKg } from "@/lib/format";

interface ProfileSummaryProps {
  me: MeOut;
}

interface StatProps {
  label: string;
  value: ReactNode;
  caption?: string;
}

// The group is the <div> a description list allows around a term and its details.
function Stat({ label, value, caption }: StatProps) {
  return (
    <div className="flex min-w-0 flex-col gap-1 rounded-tile bg-well px-3 py-3">
      <dt className="text-caption leading-none font-black tracking-label text-mute uppercase">{label}</dt>
      <dd className="m-0 flex flex-col gap-1">
        <span className="font-display text-title leading-none">{value}</span>
        {caption && <span className="text-caption leading-none font-black text-mute">{caption}</span>}
      </dd>
    </div>
  );
}

export function ProfileSummary({ me }: ProfileSummaryProps) {
  const name = displayName(me.user) ?? "Giocatore";
  const missing = me.xp_for_next - me.xp_in_level;
  const xpText = `${me.xp_in_level} / ${me.xp_for_next} XP`;
  return (
    <section aria-label="Riepilogo profilo" className="flex flex-col gap-4 rounded-hud border-2 border-line bg-surface p-4 text-fg shadow-hud">
      <div className="flex items-center gap-3">
        <LevelTile level={me.level} />
        <div className="flex min-w-0 flex-1 flex-col gap-2">
          <p className="m-0 truncate font-display text-title leading-none">{name}</p>
          <p className="m-0 truncate text-label leading-none font-black text-mute">{me.rank_title}</p>
        </div>
      </div>
      <div className="flex flex-col gap-2">
        <ProgressBar value={me.xp_in_level} max={me.xp_for_next} size="lg" label={`Esperienza: ${me.xp_in_level} su ${me.xp_for_next}`} />
        <p className="m-0 text-label font-black text-mute">
          {missing > 0 ? `${xpText} · ancora ${missing} per il livello ${me.level + 1}` : xpText}
        </p>
      </div>
      <div className="flex flex-col gap-2 border-t-2 border-line pt-4">
        <p className="m-0 text-caption leading-none font-black tracking-label text-mute uppercase">Stagione {me.season}</p>
        <dl className="m-0 grid grid-cols-3 gap-2">
          <Stat label="Sedute" value={me.total} />
          <Stat label="Kg" value={formatKg(me.weight_g / 1000)} />
          <Stat label="Serie" value={me.streak_cur} caption={`record ${me.streak_max}`} />
        </dl>
      </div>
    </section>
  );
}
