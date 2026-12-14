import type { ReactNode } from "react";
import type { Metadata, Viewport } from "next";
import { Bowlby_One, Nunito } from "next/font/google";
import { AppProviders } from "@/features/shell/components/AppProviders";
import { TelegramScript } from "@/lib/telegram/TelegramScript";
import "@/styles/globals.css";

// Self-hosted at build time: the browser never contacts Google Fonts.
const bowlby = Bowlby_One({ weight: "400", subsets: ["latin"], display: "swap", variable: "--font-bowlby" });
const nunito = Nunito({ weight: ["700", "900"], subsets: ["latin"], display: "swap", variable: "--font-nunito" });

export const metadata: Metadata = {
  title: { default: "PoopLog", template: "%s · PoopLog" },
  description: "Il diario delle sedute del gruppo.",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, viewportFit: "cover" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    // The Telegram script writes theme/viewport CSS variables on <html> before hydration.
    <html lang="it" className={`${bowlby.variable} ${nunito.variable}`} suppressHydrationWarning>
      <body>
        <TelegramScript />
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
