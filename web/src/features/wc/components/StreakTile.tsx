import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import type { MeOut } from "@/lib/api/types";
import { StatTile } from "./StatTile";

interface StreakTileProps {
  me: MeOut;
}

export function StreakTile({ me }: StreakTileProps) {
  return (
    <StatTile
      className="animate-pop-in stagger-0"
      label="STREAK"
      value={<AnimatedNumber value={me.streak_cur} />}
      caption={`record ${me.streak_max}`}
    />
  );
}
