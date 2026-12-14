import type { TelegramLoginApi } from "@/lib/telegram/types";

const WIDGET_SRC = "https://telegram.org/js/telegram-widget.js?22";

let pending: Promise<TelegramLoginApi> | null = null;

// The widget script is only used for Telegram.Login.auth (popup flow). Without a data-telegram-login
// attribute it renders no iframe and never calls eval(), so the page needs no 'unsafe-eval'.
export function loadTelegramLogin(): Promise<TelegramLoginApi> {
  const loaded = window.Telegram?.Login;
  if (loaded) return Promise.resolve(loaded);
  pending ??= new Promise<TelegramLoginApi>((resolve, reject) => {
    const script = document.createElement("script");
    const fail = () => {
      pending = null;
      script.remove();
      reject(new Error("Telegram login script unavailable"));
    };
    script.async = true;
    script.src = WIDGET_SRC;
    script.onload = () => {
      const login = window.Telegram?.Login;
      if (login) resolve(login);
      else fail();
    };
    script.onerror = fail;
    document.head.appendChild(script);
  });
  return pending;
}
