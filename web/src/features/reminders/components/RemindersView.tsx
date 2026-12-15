"use client";

import { Skeleton } from "@/components/ui/Skeleton";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useReminders } from "../hooks/useReminders";
import { useSetReminder } from "../hooks/useSetReminder";
import { subtitleText } from "../lib/subtitle";
import { BotBlockedNotice } from "./BotBlockedNotice";
import { PausedNotice } from "./PausedNotice";
import { SwitchesCard } from "./SwitchesCard";
import { WaterCard } from "./WaterCard";

export function RemindersView() {
  const { season, seasons } = useSeason();
  const reminders = useReminders();
  const setReminder = useSetReminder();
  const { data } = reminders;
  const paused = data?.active_season_live === false;
  const waterSeason = seasons.find((item) => item.is_current)?.year ?? season;

  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        subtitle={
          <>
            Cosa ti dice <span className="text-sun">il bot</span>
          </>
        }
      >
        {data && <p className="m-0 text-lead leading-[1.35] text-mute">{subtitleText(data.peak_window)}</p>}
        {!data && !reminders.isError && (
          <span aria-hidden="true" className="flex h-[40.5px] flex-col justify-center gap-2">
            <Skeleton shape="line" className="h-3 w-full" />
            <Skeleton shape="line" className="h-3 w-2/3" />
          </span>
        )}
      </PageHeader>
      {data?.dm_status === "blocked" && <BotBlockedNotice />}
      {paused && <PausedNotice />}
      <WaterCard season={waterSeason} paused={paused} />
      <SwitchesCard
        reminders={data}
        failed={reminders.isError}
        onToggle={setReminder}
        onRetry={() => void reminders.refetch()}
      />
    </div>
  );
}
