"use client";

import { useEffect, useRef, useState } from "react";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";

const WIDGET_SRC = "https://telegram.org/js/telegram-widget.js?22";

interface TelegramLoginWidgetProps {
  botUsername: string;
  onAuth: (user: unknown) => void;
}

type WidgetStatus = "loading" | "ready" | "failed";

// The official widget reads its settings from the attributes of its own <script> tag, so the tag is
// created here. request_access is left out: only the identity is needed, never messaging rights.
export function TelegramLoginWidget({ botUsername, onAuth }: TelegramLoginWidgetProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const onAuthRef = useRef(onAuth);
  const [status, setStatus] = useState<WidgetStatus>("loading");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    onAuthRef.current = onAuth;
  }, [onAuth]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    window.onTelegramAuth = (user) => onAuthRef.current(user);

    const script = document.createElement("script");
    script.async = true;
    script.src = WIDGET_SRC;
    script.setAttribute("data-telegram-login", botUsername);
    script.setAttribute("data-size", "large");
    script.setAttribute("data-radius", "12");
    script.setAttribute("data-onauth", "onTelegramAuth(user)");
    script.onload = () => setStatus("ready");
    script.onerror = () => setStatus("failed");
    container.appendChild(script);

    return () => {
      delete window.onTelegramAuth;
      container.replaceChildren();
    };
  }, [botUsername, attempt]);

  function retry() {
    setStatus("loading");
    setAttempt((value) => value + 1);
  }

  return (
    <div className="flex flex-col items-center gap-3">
      {status === "failed" && (
        <ErrorState
          compact
          title="Pulsante Telegram non disponibile"
          description="Controlla la connessione o disattiva i blocchi dei contenuti."
          onRetry={retry}
        />
      )}
      {status === "loading" && (
        <div role="status" aria-busy="true" className="w-full">
          <span className="sr-only">Caricamento accesso con Telegram</span>
          <Skeleton className="h-10 w-[238px] max-w-full" />
        </div>
      )}
      <div ref={containerRef} className="flex min-h-10 justify-center" />
    </div>
  );
}
