import { ButtonLink } from "@/components/ui/ButtonLink";
import { EmptyState } from "@/components/ui/EmptyState";
import { Button } from "@/components/ui/Button";
import { Screen } from "@/components/ui/Screen";
import type { AccessIssue } from "@/lib/api/accessIssue";
import { BOT_URL } from "@/lib/env";
import { useTelegram } from "@/lib/telegram";
import { loginHref } from "@/features/auth/lib/returnPath";

interface AccessScreenProps {
  issue: AccessIssue;
}

export function AccessScreen({ issue }: AccessScreenProps) {
  const telegram = useTelegram();
  if (issue === 403) {
    return (
      <Screen>
        <EmptyState
          icon="lock"
          title="Solo per membri del gruppo"
          description="Questo account non fa parte del gruppo di Timeshit."
        />
      </Screen>
    );
  }
  return (
    <Screen>
      <EmptyState
        icon="send"
        title="Apri da Telegram"
        description="Timeshit si usa dentro Telegram: apri il bot e tocca il pulsante per entrare."
      >
        {BOT_URL ? (
          <ButtonLink href={BOT_URL} rel="noopener noreferrer">
            Apri il bot
          </ButtonLink>
        ) : null}
        <Button variant="outline" onClick={() => window.location.reload()}>
          Riprova
        </Button>
        {telegram === null && (
          <ButtonLink href={loginHref(window.location.pathname)} variant="outline">
            Accedi dal browser
          </ButtonLink>
        )}
      </EmptyState>
    </Screen>
  );
}
