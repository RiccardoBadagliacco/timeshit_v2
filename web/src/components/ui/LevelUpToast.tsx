import { AnimatedNumber } from "./AnimatedNumber";
import { Confetti } from "./Confetti";
import { ToastCloseButton } from "./ToastCloseButton";

interface LevelUpToastProps {
  level: number;
  onClose: () => void;
}

export function LevelUpToast({ level, onClose }: LevelUpToastProps) {
  return (
    <div className="relative flex min-w-[260px] items-center gap-3 rounded-link border-3 border-ink bg-sky p-3 text-ink shadow-sky">
      <div className="relative flex size-14 shrink-0 items-center justify-center rounded-tile border-3 border-ink bg-sun font-display text-heading leading-none">
        <AnimatedNumber value={level} from={Math.max(level - 1, 1)} durationMs={600} />
        <Confetti />
      </div>
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <p className="m-0 font-display text-title leading-none">Livello su!</p>
        <p className="m-0 text-body font-black">Sei al livello {level}</p>
      </div>
      <ToastCloseButton onClose={onClose} />
    </div>
  );
}
