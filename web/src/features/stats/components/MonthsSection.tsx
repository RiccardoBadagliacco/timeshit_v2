import { monthInputs, monthsDescription, peakMonthText } from "../lib/charts";
import type { StatsMonthOut } from "../types";
import { BarChart } from "./BarChart";
import { ChartBlock } from "./ChartBlock";
import { StatsSection } from "./StatsSection";

interface MonthsSectionProps {
  months: readonly StatsMonthOut[];
  index: number;
}

export function MonthsSection({ months, index }: MonthsSectionProps) {
  return (
    <StatsSection title="Mese per mese" index={index}>
      <ChartBlock title="Log al mese" caption={peakMonthText(months)}>
        <BarChart inputs={monthInputs(months)} description={monthsDescription(months)} />
      </ChartBlock>
    </StatsSection>
  );
}
