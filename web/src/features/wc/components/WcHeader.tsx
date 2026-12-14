import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { Icon } from "@/components/ui/Icon";
import { PoopMascot } from "@/components/ui/PoopMascot";
import type { MeOut } from "@/lib/api/types";
import { clockStamp } from "../lib/format";
import { HeaderCounter } from "./HeaderCounter";

interface WcHeaderProps {
  me: MeOut;
  now: number;
}

export function WcHeader({ me, now }: WcHeaderProps) {
  const logged = me.today > 0;
  return (
    <section
      aria-labelledby="wc-greeting"
      className="relative flex animate-slide-up flex-col gap-3.5 overflow-hidden rounded-card border-3 border-ink bg-sky p-4 text-ink shadow-sky"
    >
      <div className="relative z-10 flex max-w-[230px] flex-col items-start gap-2">
        <p className="m-0 flex -rotate-2 items-center gap-1.5 rounded-key bg-ink px-2.5 py-1.5 font-display text-label leading-none tracking-badge text-sun">
          <Icon name="clock" size={13} strokeWidth={2.5} />
          {clockStamp(now)}
        </p>
        <h1 id="wc-greeting" className="m-0 font-display text-heading leading-[0.95]">
          {logged ? "Seduta a verbale!" : "Il trono ti aspetta."}
        </h1>
        <p className="m-0 font-display text-small leading-snug">
          {logged ? "Il trono ringrazia. Vuoi fare il bis?" : "Oggi ancora niente a verbale. Tutto ok, campione?"}
        </p>
      </div>
      <div className="relative z-10 flex gap-2">
        <HeaderCounter label="OGGI">
          <AnimatedNumber value={me.today} />
        </HeaderCounter>
        <HeaderCounter label="TOTALE">
          <AnimatedNumber value={me.total} />
        </HeaderCounter>
      </div>
      <PoopMascot size={120} className="absolute -right-1.5 -bottom-3.5 rotate-10 motion-safe:animate-float" />
    </section>
  );
}
