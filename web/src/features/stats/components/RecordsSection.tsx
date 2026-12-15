import { PlayerAvatar } from "@/features/arena/components/PlayerAvatar";
import { Icon } from "@/components/ui/Icon";
import { playerName } from "@/lib/format";
import { STATS_ICONS, recordIcon } from "../lib/icons";
import { recordValueText, recordWhenText } from "../lib/records";
import type { StatsRecordOut } from "../types";
import { StatsSection } from "./StatsSection";

interface RecordsSectionProps {
  records: readonly StatsRecordOut[];
  index: number;
}

function RecordCard({ record }: { record: StatsRecordOut }) {
  const when = recordWhenText(record);
  return (
    <li className="flex min-w-0 flex-col gap-1.5 rounded-tile border-2 border-line bg-bg p-2.5" data-record={record.code}>
      <div className="flex items-center gap-2">
        <span aria-hidden="true" className="flex size-[30px] flex-none items-center justify-center rounded-[9px] bg-ink text-sun">
          <Icon path={STATS_ICONS[recordIcon(record.code)]} size={18} />
        </span>
        <h3 className="m-0 text-micro leading-tight font-black tracking-label text-mute uppercase">{record.title}</h3>
      </div>
      <p className="m-0 font-display text-stat leading-none">{recordValueText(record)}</p>
      {record.user && (
        <p className="m-0 flex min-w-0 items-center gap-1.5">
          <PlayerAvatar player={record.user} />
          <span className="min-w-0 truncate text-body font-black">{playerName(record.user)}</span>
        </p>
      )}
      {when && <p className="m-0 text-label font-bold text-mute">{when}</p>}
    </li>
  );
}

export function RecordsSection({ records, index }: RecordsSectionProps) {
  if (records.length === 0) return null;
  return (
    <StatsSection title="Record" index={index}>
      <ul aria-label="Record della stagione" className="m-0 grid list-none grid-cols-2 gap-2 p-0">
        {records.map((record) => (
          <RecordCard key={record.code} record={record} />
        ))}
      </ul>
    </StatsSection>
  );
}
