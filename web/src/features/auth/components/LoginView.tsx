"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ButtonLink } from "@/components/ui/ButtonLink";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { PoopMascot } from "@/components/ui/PoopMascot";
import { Screen } from "@/components/ui/Screen";
import { Skeleton } from "@/components/ui/Skeleton";
import { BOT_ID, BOT_URL, BOT_USERNAME } from "@/lib/env";
import { useTelegram } from "@/lib/telegram";
import { postWidgetLogin } from "../api";
import { loginFailure, type LoginFailure } from "../lib/loginErrors";
import { parseWidgetUser } from "../lib/widgetUser";
import { TelegramLoginButton } from "./TelegramLoginButton";

const HOME = "/wc/";

export function LoginView() {
  const telegram = useTelegram();
  const router = useRouter();
  const [failure, setFailure] = useState<LoginFailure | null>(null);
  const [signingIn, setSigningIn] = useState(false);
  const busy = useRef(false);

  // Inside Telegram the Mini App already authenticates with initData: there is nothing to log into.
  useEffect(() => {
    if (telegram !== null) router.replace(HOME);
  }, [telegram, router]);

  const handleAuth = useCallback(async (raw: unknown) => {
    if (busy.current) return;
    const fields = parseWidgetUser(raw);
    if (fields === null) {
      setFailure(loginFailure("widget", 401));
      return;
    }
    busy.current = true;
    setSigningIn(true);
    setFailure(null);
    const outcome = await postWidgetLogin(fields);
    if (outcome.ok) {
      // Full navigation so the app starts clean with the new session cookie.
      window.location.replace(HOME);
      return;
    }
    busy.current = false;
    setSigningIn(false);
    setFailure(loginFailure("widget", outcome.status));
  }, []);

  if (telegram !== null) {
    return (
      <Screen>
        <Skeleton className="h-40 w-full rounded-card" />
      </Screen>
    );
  }

  return (
    <Screen>
      <div className="flex flex-col items-center gap-2 text-center">
        <PoopMascot size={64} />
        <h1 className="m-0 font-display text-heading leading-[1.05]">
          Accedi a<br />
          <span className="text-sun">PoopLog</span>
        </h1>
        <p className="m-0 max-w-[30ch] text-body text-mute">
          Entra con il tuo account Telegram. Possono accedere solo i membri del gruppo.
        </p>
      </div>

      {failure && <ErrorState title={failure.title} description={failure.description} />}

      {BOT_USERNAME === null || BOT_ID === null ? (
        <EmptyState
          icon="lock"
          title="Accesso dal browser non disponibile"
          description="Apri PoopLog da Telegram per entrare."
        />
      ) : (
        <Card className="flex flex-col items-center gap-3 px-4 py-6">
          {signingIn ? (
            <p role="status" className="m-0 text-body font-black">
              Accesso in corso…
            </p>
          ) : (
            <TelegramLoginButton botId={BOT_ID} onAuth={handleAuth} />
          )}
        </Card>
      )}

      {BOT_URL && (
        <ButtonLink href={BOT_URL} variant="outline" rel="noopener noreferrer">
          Apri il bot su Telegram
        </ButtonLink>
      )}
    </Screen>
  );
}
