import type { DuelOut } from "@/lib/api/types";
import { formatKg, playerName } from "../lib/format";
import { DuelCategory } from "./DuelCategory";
import { DuelSide } from "./DuelSide";

const NUMBER = new Intl.NumberFormat("it-IT");

interface DuelResultProps {
  duel: DuelOut;
}

export function DuelResult({ duel }: DuelResultProps) {
  const name = playerName(duel.opponent.user);
  const { me, opponent, wins, score } = duel;
  const categories = [
    { key: "kg", label: "Peso", mine: `${formatKg(me.kg)} kg`, theirs: `${formatKg(opponent.kg)} kg`, winner: wins.kg },
    { key: "entries", label: "Log", mine: NUMBER.format(me.entries), theirs: NUMBER.format(opponent.entries), winner: wins.entries },
    { key: "xp", label: "XP", mine: NUMBER.format(me.xp), theirs: NUMBER.format(opponent.xp), winner: wins.xp },
    {
      key: "streak",
      label: "Serie record",
      mine: `${me.streak_max} gg`,
      theirs: `${opponent.streak_max} gg`,
      winner: wins.streak_max,
    },
  ] as const;
  return (
    <div className="flex flex-col gap-3">
      <p className="m-0 animate-pop-in text-center font-display text-season-big leading-none">
        <span className="sr-only">Punteggio: tu {score.me}, {name} {score.opponent}</span>
        <span aria-hidden="true">
          {score.me} – {score.opponent}
        </span>
      </p>
      <div className="flex items-center gap-2.5">
        <DuelSide name="Tu" rank={me.rank} kg={formatKg(me.kg)} tone="cream" />
        <span aria-hidden="true" className="font-display text-handle">
          VS
        </span>
        <DuelSide name={name} rank={opponent.rank} kg={formatKg(opponent.kg)} tone="sun" />
      </div>
      <ul aria-label="Categorie" className="m-0 flex list-none flex-col gap-2.5 p-0">
        {categories.map((category, index) => (
          <DuelCategory
            key={category.key}
            label={category.label}
            mine={category.mine}
            theirs={category.theirs}
            winner={category.winner}
            opponentName={name}
            index={index}
          />
        ))}
      </ul>
    </div>
  );
}
