"use client";

import { useId } from "react";
import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { Chip } from "@/components/ui/Chip";
import { Confetti } from "@/components/ui/Confetti";
import { PoopMascot } from "@/components/ui/PoopMascot";
import { stagger } from "@/components/ui/stagger";
import { displayName } from "@/features/profile/lib/profileDisplay";
import { cn } from "@/lib/cn";
import { useCelebrateOnce } from "../hooks/useCelebrateOnce";
import { daysText, formatCentiKg, formatInteger, formatPercent, toCentiKg } from "../lib/format";
import type { WrappedOut } from "../types";
import { TopTrophyCard } from "./TopTrophyCard";
import { WrappedStat } from "./WrappedStat";

interface WrappedHeroProps {
  data: WrappedOut;
}

function rankCaption(data: WrappedOut): string {
  if (data.rank === null) return "nessuna posizione in classifica";
  if (data.rank === 1) return "in testa al gruppo";
  if (data.rank <= 3) return "sul podio";
  if (data.podium_gap_kg !== null) return `a ${formatCentiKg(toCentiKg(data.podium_gap_kg))} dal podio`;
  return "nella mischia";
}

export function WrappedHero({ data }: WrappedHeroProps) {
  const headingId = useId();
  const { celebrating, stop } = useCelebrateOnce(data.season, !data.partial);
  const name = displayName(data.user);

  return (
    <section
      aria-labelledby={headingId}
      className="relative flex animate-pop-in flex-col gap-4 overflow-hidden rounded-card border-3 border-ink bg-sun px-4.5 py-5 text-ink shadow-sun"
    >
      <PoopMascot size={150} className="absolute -top-2.5 -right-5.5 rotate-14 motion-safe:animate-float" />
      <div className="relative z-10 flex flex-col gap-1">
        <div className="flex max-w-55 flex-col gap-1">
          {name && <p className="m-0 text-small leading-none font-black tracking-label">{name}</p>}
          <h2 id={headingId} className="m-0 font-display text-hero-lg leading-[0.95] uppercase">
            Poop
            <br />
            Wrapped
          </h2>
        </div>
        <p className="m-0 font-display text-stat leading-tight">
          {data.partial ? `Il tuo ${data.season} finora` : `Il tuo ${data.season} sul trono`}
        </p>
      </div>
      {data.partial && (
        <div className="relative z-10 flex">
          <Chip tone="ink" tilt="left">
            Anno in corso: dati fino a oggi
          </Chip>
        </div>
      )}
      <p className="relative z-10 m-0 flex -rotate-2 flex-col rounded-hud bg-ink px-4 py-3.5 text-cream">
        <span className="font-display text-display leading-none text-sun">
          <AnimatedNumber value={data.total} format={formatInteger} />
        </span>
        <span className="text-lead font-black">{data.total === 1 ? "seduta messa a verbale" : "sedute messe a verbale"}</span>
      </p>
      <dl className="relative z-10 m-0 grid grid-cols-2 gap-2.5">
        <WrappedStat
          label="Peso totale"
          value={<AnimatedNumber value={toCentiKg(data.kg)} format={formatCentiKg} />}
          caption={data.bucket_share_pct === null ? "nessun secchio da riempire" : `${formatPercent(data.bucket_share_pct)} del secchio comune`}
          className={cn("animate-pop-in", stagger(1))}
        />
        <WrappedStat
          label="Posizione in classifica"
          tone="sky"
          value={data.rank === null ? "—" : `#${data.rank} su ${data.players}`}
          caption={rankCaption(data)}
          className={cn("animate-pop-in", stagger(2))}
        />
        <WrappedStat
          label="Livello"
          value={
            <>
              LVL <AnimatedNumber value={data.level} format={formatInteger} />
            </>
          }
          caption={`${data.rank_title} · ${data.trophies_unlocked}/${data.trophies_total} trofei`}
          className={cn("animate-pop-in", stagger(3))}
        />
        <WrappedStat
          label="Record di giorni consecutivi"
          value={<AnimatedNumber value={data.streak_max} format={daysText} />}
          caption="di fila, il tuo record"
          className={cn("animate-pop-in", stagger(4))}
        />
      </dl>
      {data.top_trophy && <TopTrophyCard trophy={data.top_trophy} partial={data.partial} />}
      {celebrating && (
        <div className="pointer-events-none absolute inset-0 z-20">
          <Confetti onDone={stop} />
        </div>
      )}
    </section>
  );
}
