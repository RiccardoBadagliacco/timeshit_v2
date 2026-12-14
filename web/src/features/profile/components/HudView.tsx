import { Chip } from "@/components/ui/Chip";
import { Icon } from "@/components/ui/Icon";
import { ProgressBar } from "@/components/ui/ProgressBar";
import type { MeOut } from "@/lib/api/types";
import { displayName } from "../lib/profileDisplay";
import { Avatar } from "./Avatar";

interface HudViewProps {
  me: MeOut;
}

export function HudView({ me }: HudViewProps) {
  const name = displayName(me.user) ?? "Giocatore";
  return (
    <section
      aria-label="Il tuo profilo"
      className="box-border flex min-h-[76px] w-full items-center gap-3 rounded-hud border-2 border-line bg-surface px-3 py-2.5 text-cream shadow-hud"
    >
      <Avatar profile={me.user} />
      <div className="flex min-w-0 flex-1 flex-col gap-[3px]">
        <p className="m-0 truncate font-display text-name leading-none">{name}</p>
        <p className="m-0 flex items-center gap-2.5 text-small leading-none font-black text-mute">
          <span className="flex items-center gap-1">
            <Icon name="flame" size={13} strokeWidth={2.5} />
            <span className="sr-only">Serie in corso:</span>
            {me.streak_cur}
          </span>
          <span>Oggi {me.today}</span>
        </p>
        <ProgressBar
          value={me.xp_in_level}
          max={me.xp_for_next}
          label={`Esperienza: ${me.xp_in_level} su ${me.xp_for_next}`}
        />
      </div>
      <Chip tone="sky" tilt="right" size="md">
        <span className="sr-only">Livello</span>
        <span aria-hidden="true">LVL</span> {me.level}
      </Chip>
    </section>
  );
}
