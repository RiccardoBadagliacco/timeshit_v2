import { hourInputs, hoursDescription, peakHourText, peakWeekdayText, weekdayDescription, weekdayInputs } from "../lib/charts";
import { BarChart } from "./BarChart";
import { ChartBlock } from "./ChartBlock";
import { StatsSection } from "./StatsSection";

interface WhenSectionProps {
  byHour: readonly number[];
  byWeekday: readonly number[];
  index: number;
}

export function WhenSection({ byHour, byWeekday, index }: WhenSectionProps) {
  return (
    <StatsSection title="Quando" aside="ora di Roma" index={index}>
      <ChartBlock title="Ore del giorno" caption={peakHourText(byHour)}>
        <BarChart inputs={hourInputs(byHour)} description={hoursDescription(byHour)} />
      </ChartBlock>
      <ChartBlock title="Giorni della settimana" caption={peakWeekdayText(byWeekday)}>
        <BarChart inputs={weekdayInputs(byWeekday)} description={weekdayDescription(byWeekday)} />
      </ChartBlock>
    </StatsSection>
  );
}
