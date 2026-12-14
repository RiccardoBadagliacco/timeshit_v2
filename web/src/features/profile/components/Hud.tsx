"use client";

import { SeasonSwitcher } from "@/features/season/components/SeasonSwitcher";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useMe } from "../hooks/useMe";
import { HudError } from "./HudError";
import { HudFrame } from "./HudFrame";
import { HudSkeleton } from "./HudSkeleton";
import { HudView } from "./HudView";

// The season popover is positioned against this wrapper, right under the card, and floats above the page below it.
export function Hud() {
  const { season, isWritable } = useSeason();
  const { data, isPending, isError, refetch } = useMe(season);

  let profile = null;
  if (data) profile = <HudView me={data} />;
  else if (isPending) profile = <HudSkeleton />;
  else if (isError) profile = <HudError onRetry={() => void refetch()} />;

  return (
    <div className="relative z-20">
      {!isWritable && <span className="sr-only">Stagione in sola lettura</span>}
      <HudFrame>
        {profile}
        <SeasonSwitcher />
      </HudFrame>
    </div>
  );
}
