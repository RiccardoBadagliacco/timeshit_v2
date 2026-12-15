import type { SeasonKind } from "@/features/season/types";
import type { BulletinOut, ConfigOut } from "@/lib/api/types";
import { BreakdownSection } from "./BreakdownSection";
import { RegularityCard } from "./RegularityCard";
import { SummarySection } from "./SummarySection";
import { WhenSection } from "./WhenSection";
import { WhereSection } from "./WhereSection";

interface BulletinContentProps {
  data: BulletinOut;
  config: ConfigOut | undefined;
  kind: SeasonKind;
}

export function BulletinContent({ data, config, kind }: BulletinContentProps) {
  return (
    <>
      <RegularityCard regularity={data.regularity} streak={data.streak} kind={kind} index={0} />
      <SummarySection data={data} index={1} />
      <BreakdownSection data={data} config={config} running={kind === "current"} index={2} />
      <WhenSection data={data} index={3} />
      <WhereSection places={data.places} index={4} />
    </>
  );
}
