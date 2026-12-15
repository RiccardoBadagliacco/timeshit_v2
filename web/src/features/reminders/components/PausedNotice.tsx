import { useId } from "react";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";

export function PausedNotice() {
  const titleId = useId();
  return (
    <Card role="note" aria-labelledby={titleId} className="flex items-start gap-3 p-4">
      <span
        aria-hidden="true"
        className="flex size-11 flex-none -rotate-4 items-center justify-center rounded-tile border-3 border-ink bg-sun text-ink"
      >
        <Icon name="clock" size={22} />
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <p id={titleId} className="m-0 font-display text-lead leading-tight">
          Promemoria in pausa
        </p>
        <p className="m-0 text-caption text-mute">
          Il bot riprende a scriverti quando inizia la stagione. Intanto puoi scegliere cosa ricevere.
        </p>
      </div>
    </Card>
  );
}
