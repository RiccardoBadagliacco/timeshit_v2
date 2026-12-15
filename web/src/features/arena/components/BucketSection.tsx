import type { ArenaBucketOut } from "@/lib/api/types";
import { BucketGraphic } from "./BucketGraphic";
import { BucketStats } from "./BucketStats";
import { MilestoneLadder } from "./MilestoneLadder";

interface BucketSectionProps {
  bucket: ArenaBucketOut;
}

export function BucketSection({ bucket }: BucketSectionProps) {
  return (
    <section aria-label="Il secchio comune" className="flex flex-col gap-4">
      <div className="flex items-stretch gap-3.5">
        <BucketGraphic progress={bucket.progress} />
        <MilestoneLadder milestones={bucket.milestones} next={bucket.next_milestone} />
      </div>
      <BucketStats bucket={bucket} />
    </section>
  );
}
