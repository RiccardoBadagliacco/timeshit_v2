import type { ConfigOut } from "@/lib/api/types";
import type { StatsOut } from "../types";
import { DistributionSection } from "./DistributionSection";
import { MonthsSection } from "./MonthsSection";
import { PlacesSection } from "./PlacesSection";
import { PlayersSection } from "./PlayersSection";
import { RecordsSection } from "./RecordsSection";
import { TotalsSection } from "./TotalsSection";
import { WhenSection } from "./WhenSection";

interface StatsContentProps {
  data: StatsOut;
  config: ConfigOut | undefined;
}

export function StatsContent({ data, config }: StatsContentProps) {
  const hasPlaces = data.countries.length > 0 || data.cities.length > 0;
  return (
    <>
      <TotalsSection season={data.season} totals={data.totals} index={0} />
      <PlayersSection players={data.players} index={1} />
      <WhenSection byHour={data.by_hour} byWeekday={data.by_weekday} index={2} />
      <MonthsSection months={data.by_month} index={3} />
      <DistributionSection data={data} config={config} index={4} />
      {hasPlaces && <PlacesSection countries={data.countries} cities={data.cities} index={5} />}
      <RecordsSection records={data.records} index={6} />
    </>
  );
}
