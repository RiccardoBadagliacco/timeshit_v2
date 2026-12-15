"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { SkeletonRegion } from "@/components/ui/SkeletonRegion";
import type { TelegramLoginApi, TelegramLoginResult } from "@/lib/telegram/types";
import { loadTelegramLogin } from "../lib/loadTelegramLogin";

interface TelegramLoginButtonProps {
  botId: number;
  onAuth: (result: TelegramLoginResult) => void;
}

type ScriptStatus = "loading" | "ready" | "failed";

// request_access stays off: only the identity is needed, never messaging rights.
export function TelegramLoginButton({ botId, onAuth }: TelegramLoginButtonProps) {
  const [status, setStatus] = useState<ScriptStatus>("loading");
  const [login, setLogin] = useState<TelegramLoginApi | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    loadTelegramLogin().then(
      (api) => {
        if (!active) return;
        setLogin(api);
        setStatus("ready");
      },
      () => {
        if (active) setStatus("failed");
      },
    );
    return () => {
      active = false;
    };
  }, [attempt]);

  function retry() {
    setStatus("loading");
    setAttempt((value) => value + 1);
  }

  if (status === "failed") {
    return (
      <ErrorState
        compact
        title="Pulsante Telegram non disponibile"
        description="Controlla la connessione o disattiva i blocchi dei contenuti."
        onRetry={retry}
      />
    );
  }

  if (status === "loading" || login === null) {
    return (
      <SkeletonRegion label="Caricamento accesso con Telegram" className="w-full">
        <Skeleton className="h-11 w-full" />
      </SkeletonRegion>
    );
  }

  return (
    <div className="flex w-full flex-col items-center gap-2">
      <Button className="w-full" onClick={() => login.auth({ bot_id: botId, request_access: false }, onAuth)}>
        Accedi con Telegram
      </Button>
      <p className="m-0 text-center text-caption text-mute">Si apre una finestra di Telegram: se non compare, consenti i popup.</p>
    </div>
  );
}
