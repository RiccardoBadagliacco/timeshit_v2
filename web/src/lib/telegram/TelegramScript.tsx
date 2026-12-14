"use client";

import Script from "next/script";
import { usePathname } from "next/navigation";

// The magic-link page carries a login token in its URL fragment: no third-party script may run there.
const SCRIPT_FREE_PREFIXES = ["/auth/magic"];

export function TelegramScript() {
  const pathname = usePathname();
  if (SCRIPT_FREE_PREFIXES.some((prefix) => pathname.startsWith(prefix))) return null;
  // eslint-disable-next-line @next/next/no-before-interactive-script-outside-document -- the root layout cannot see the pathname; this is rendered at the top of its body, where Next collects it before hydration
  return <Script src="https://telegram.org/js/telegram-web-app.js" strategy="beforeInteractive" />;
}
