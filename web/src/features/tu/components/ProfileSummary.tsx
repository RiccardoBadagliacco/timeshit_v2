import { ProgressBar } from "@/components/ui/ProgressBar";
import { LevelTile } from "@/features/profile/components/LevelTile";
import { displayName } from "@/features/profile/lib/profileDisplay";
import type { MeOut } from "@/lib/api/types";

interface ProfileSummaryProps {
  me: MeOut;
}

export function ProfileSummary({ me }: ProfileSummaryProps) {
  const name = displayName(me.user) ?? "Giocatore";
  return (
    <section aria-label="Riepilogo profilo" className="flex items-center gap-3 rounded-hud border-2 border-line bg-surface p-4 text-fg shadow-hud">
      <LevelTile level={me.level} />
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <p className="m-0 truncate font-display text-title leading-none">{name}</p>
        <p className="m-0 truncate text-caption leading-none font-black text-mute">{me.rank_title}</p>
        <ProgressBar value={me.xp_in_level} max={me.xp_for_next} label={`Esperienza: ${me.xp_in_level} su ${me.xp_for_next}`} />
        <p className="m-0 text-label leading-none font-black text-mute">
          {me.xp_in_level} / {me.xp_for_next} XP
        </p>
      </div>
    </section>
  );
}
