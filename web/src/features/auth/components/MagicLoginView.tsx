"use client";

import { useEffect, useRef, useState } from "react";
import { ButtonLink } from "@/components/ui/ButtonLink";
import { ErrorState } from "@/components/ui/ErrorState";
import { Screen } from "@/components/ui/Screen";
import { Loader } from "@/components/ui/Loader";
import { BOT_URL } from "@/lib/env";
import { postMagicLogin } from "../api";
import { loginFailure, type LoginFailure } from "../lib/loginErrors";
import { takeMagicLogin } from "../lib/magicToken";

const HOME = "/wc/";

export function MagicLoginView() {
  const [failure, setFailure] = useState<LoginFailure | null>(null);
  // The token leaves the URL on the first run, so a repeated effect (Strict Mode) must not read it again.
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;

    const login = takeMagicLogin();
    if (login === null) {
      setFailure(loginFailure("magic", 401));
      return;
    }
    void postMagicLogin(login.token).then((outcome) => {
      if (outcome.ok) {
        window.location.replace(login.destination ?? HOME);
      } else {
        setFailure(loginFailure("magic", outcome.status));
      }
    });
  }, []);

  return (
    <Screen>
      {failure ? (
        <ErrorState title={failure.title} description={failure.description}>
          {BOT_URL && (
            <ButtonLink href={BOT_URL} rel="noopener noreferrer">
              Apri il bot
            </ButtonLink>
          )}
          <ButtonLink href="/login/" variant="outline">
            Accedi con Telegram
          </ButtonLink>
        </ErrorState>
      ) : (
        <Loader label="Accesso in corso" />
      )}
    </Screen>
  );
}
