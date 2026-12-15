import { PlayerAvatar } from "@/features/arena/components/PlayerAvatar";
import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import { playerName } from "@/lib/format";
import { mvpText } from "../lib/format";
import type { WallMvpOut } from "../types";
import { WallIcon } from "./WallIcon";

interface MvpCardProps {
  mvp: WallMvpOut;
  index: number;
}

export function MvpCard({ mvp, index }: MvpCardProps) {
  return (
    <section
      aria-label="MVP della stagione"
      className={cn(
        "flex animate-slide-up items-center gap-3 rounded-hud border-3 border-ink bg-sun px-4 py-4 text-ink shadow-sun",
        stagger(index),
      )}
    >
      <PlayerAvatar player={mvp.user} size="md" />
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <p className="m-0 text-label leading-none font-black tracking-label">MVP DELLA STAGIONE</p>
        <p className="m-0 font-display text-heading leading-none break-words">{playerName(mvp.user)}</p>
        <p className="m-0 text-caption font-black">{mvpText(mvp)}</p>
      </div>
      <WallIcon icon="crown" size={34} className="-rotate-6" />
    </section>
  );
}
