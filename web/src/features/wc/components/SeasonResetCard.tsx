import { PoopMascot } from "@/components/ui/PoopMascot";
import { seasonHandover } from "../lib/seasonReset";
import { Countdown } from "./Countdown";

interface SeasonResetCardProps {
  year: number;
  /** The season running now, the one whose bucket gets emptied. */
  previousYear: number;
  startsAt: number;
  now: number;
}

export function SeasonResetCard({ year, previousYear, startsAt, now }: SeasonResetCardProps) {
  const handover = seasonHandover(startsAt);
  return (
    <section
      aria-labelledby="wc-reset-title"
      className="relative flex animate-slide-up flex-col gap-3 overflow-hidden rounded-card border-3 border-ink bg-sun p-4 text-ink shadow-sun-lg"
    >
      <p className="relative z-10 m-0 -rotate-2 self-start rounded-key bg-ink px-2.5 py-1.5 font-display text-label leading-none tracking-badge text-sun">
        STAGIONE {year} · IN ARRIVO
      </p>
      <h1 id="wc-reset-title" className="relative z-10 m-0 max-w-[230px] font-display text-heading leading-[0.95]">
        Il trono si azzera.
      </h1>
      <p className="relative z-10 m-0 max-w-[240px] text-[14px] leading-[1.35] font-black">
        Il {handover.closingDay} alle {handover.closingTime} il secchio {previousYear} viene tirato davanti a tutti: il Grande
        Sciacquone. Dal {handover.openingDay} si riparte da zero kg.
      </p>
      <Countdown startsAt={startsAt} now={now} />
      <PoopMascot size={96} className="absolute -right-2 top-[30px] -rotate-12 motion-safe:animate-float" />
    </section>
  );
}
