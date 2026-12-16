import Link from "next/link";
import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { Icon } from "@/components/ui/Icon";
import { PoopMascot } from "@/components/ui/PoopMascot";
import type { MeOut } from "@/lib/api/types";
import { withSeason } from "@/features/season/lib/seasonResolution";
import { clockStamp } from "../lib/format";
import { HeaderCounter } from "./HeaderCounter";
import { StreakBadge } from "./StreakBadge";

interface WcHeaderProps {
  me: MeOut;
  now: number;
  season: number;
}

export function WcHeader({ me, now, season }: WcHeaderProps) {
  const logged = me.today > 0;
  return (
    <section
      aria-labelledby="wc-greeting"
      className="relative flex animate-slide-up flex-col gap-3 overflow-hidden rounded-card border-3 border-ink bg-sky p-4 text-ink shadow-sky"
    >
      <div className="flex items-center justify-between gap-2">
        <p className="m-0 flex -rotate-2 items-center gap-1.5 rounded-key bg-ink px-2.5 py-1.5 font-display text-caption leading-none tracking-badge whitespace-nowrap text-sun">
          <Icon name="clock" size={12} strokeWidth={2.5} />
          {clockStamp(now)}
        </p>
        <Link
          href={withSeason("/log/", season)}
          aria-label="Calendario"
          title="Calendario"
          className="press flex size-11 shrink-0 items-center justify-center rounded-key bg-ink text-sun no-underline"
        >
          <Icon name="log" size={22} />
        </Link>
      </div>
      <div className="flex items-center justify-between gap-2">
        <h2 id="wc-greeting" className="m-0 font-display text-title leading-tight">
          {logged ? "Seduta a verbale!" : "Il trono ti aspetta."}
        </h2>
        <PoopMascot size={48} className="-my-2 shrink-0 rotate-10 motion-safe:animate-float" />
      </div>
      <div className="flex items-stretch gap-2">
        <StreakBadge current={me.streak_cur} record={me.streak_max} />
        <HeaderCounter label="OGGI">
          <AnimatedNumber value={me.today} />
        </HeaderCounter>
        <HeaderCounter label="TOTALE">
          <AnimatedNumber value={me.total} />
        </HeaderCounter>
      </div>
    </section>
  );
}
