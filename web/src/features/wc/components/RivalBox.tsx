import { ProgressBar } from "@/components/ui/ProgressBar";
import { goalShort, playerName, rivalTitle } from "@/features/arena/lib/format";
import type { RivalOut } from "@/lib/api/types";

interface RivalBoxProps {
  rival: RivalOut;
}

export function RivalBox({ rival }: RivalBoxProps) {
  const defending = rival.goal === "defend";
  return (
    <div className="flex animate-slide-up flex-col gap-1.5 rounded-key border-2 border-ink bg-cream px-3 py-2.5 stagger-3">
      <p className="m-0 text-body font-black">
        {defending ? "Alle calcagna" : "Nel mirino"}: {rivalTitle(rival)}
      </p>
      <p className="m-0 text-body font-bold">
        {goalShort(rival)}. {defending ? "Tieni duro." : "Insisti."}
      </p>
      <ProgressBar
        value={rival.progress}
        max={1}
        tone="sky"
        label={`${defending ? "Distacco da" : "Avvicinamento a"} ${playerName(rival.user)}: ${Math.round(rival.progress * 100)}%`}
      />
    </div>
  );
}
