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
      <div className="relative z-10 flex max-w-[220px] flex-col items-start gap-2">
        <p className="m-0 flex -rotate-2 items-center gap-2 rounded-key bg-ink px-3 py-2 font-display text-label leading-none tracking-badge text-sun">
          <Icon name="clock" size={13} strokeWidth={2.5} />
          {clockStamp(now)}
        </p>
        <h2 id="wc-greeting" className="m-0 font-display text-heading leading-[0.95]">
          {logged ? "Seduta a verbale!" : "Il trono ti aspetta."}
        </h2>
        <p className="m-0 font-display text-caption leading-snug">
          {logged ? "Il trono ringrazia. Vuoi fare il bis?" : "Oggi ancora niente a verbale. Tutto ok, campione?"}
        </p>
      </div>
      <StreakBadge current={me.streak_cur} record={me.streak_max} />
      <div className="relative z-10 flex gap-2">
        <HeaderCounter label="OGGI">
          <AnimatedNumber value={me.today} />
        </HeaderCounter>
        <HeaderCounter label="TOTALE">
          <AnimatedNumber value={me.total} />
        </HeaderCounter>
      </div>
      <Link
        href={withSeason("/log/", season)}
        className="press relative z-10 flex min-h-12 items-center justify-between gap-2 rounded-tile bg-ink px-4 font-display text-lead leading-none text-cream no-underline"
      >
        <span className="flex items-center gap-2">
          <Icon name="log" size={20} className="text-sun" />
          Calendario
        </span>
        <Icon name="arrow-right" size={20} strokeWidth={2.5} className="text-sun" />
      </Link>
      <PoopMascot size={96} className="absolute -top-1 -right-2.5 rotate-10 motion-safe:animate-float" />
    </section>
  );
}
