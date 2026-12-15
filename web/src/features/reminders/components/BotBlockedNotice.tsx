import { useId } from "react";
import { ButtonLink } from "@/components/ui/ButtonLink";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";
import { BOT_URL } from "@/lib/env";

export function BotBlockedNotice() {
  const titleId = useId();
  return (
    <Card role="note" aria-labelledby={titleId} className="flex items-start gap-3 p-3.5">
      <span
        aria-hidden="true"
        className="flex size-11 flex-none -rotate-4 items-center justify-center rounded-tile border-3 border-ink bg-sun text-ink"
      >
        <Icon name="alert" size={22} />
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <p id={titleId} className="m-0 font-display text-lead leading-tight">
          Scrivi /start al bot
        </p>
        <p className="m-0 text-small text-mute">
          Telegram non gli lascia più scriverti: finché non gli mandi /start non ti arriva nessun promemoria.
        </p>
        {BOT_URL && (
          <ButtonLink href={BOT_URL} variant="outline" rel="noopener noreferrer" className="self-start">
            Apri il bot su Telegram
          </ButtonLink>
        )}
      </div>
    </Card>
  );
}
