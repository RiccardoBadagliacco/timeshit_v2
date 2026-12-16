import { Icon } from "@/components/ui/Icon";
import type { IconName } from "@/components/ui/iconPaths";

interface InstallStepProps {
  number: number;
  icon: IconName;
  title: string;
  description?: string;
}

export function InstallStep({ number, icon, title, description }: InstallStepProps) {
  return (
    <li className="flex min-h-[60px] items-center gap-3 rounded-tile border-2 border-cream-line px-3 py-2">
      <span
        aria-hidden="true"
        className="flex size-[42px] shrink-0 -rotate-4 items-center justify-center rounded-chip border-2 border-ink bg-sky"
      >
        <Icon name={icon} />
      </span>
      <span className="flex min-w-0 flex-1 flex-col gap-1">
        <span aria-hidden="true" className="text-label leading-none font-black tracking-label text-ink-mute">
          PASSO {number}
        </span>
        <span className="font-display text-lead leading-tight">{title}</span>
        {description && <span className="text-caption font-bold text-ink-mute">{description}</span>}
      </span>
    </li>
  );
}
