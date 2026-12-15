import type { ReactNode } from "react";
import type { Metadata, Viewport } from "next";
import { Bowlby_One, Nunito } from "next/font/google";
import { AppProviders } from "@/features/shell/components/AppProviders";
import { THEME_SCRIPT } from "@/lib/theme/themeScript";
import { TelegramScript } from "@/lib/telegram/TelegramScript";
import "@/styles/globals.css";

// Self-hosted at build time: the browser never contacts Google Fonts.
const bowlby = Bowlby_One({ weight: "400", subsets: ["latin"], display: "swap", variable: "--font-bowlby" });
const nunito = Nunito({ weight: ["700", "900"], subsets: ["latin"], display: "swap", variable: "--font-nunito" });

export const metadata: Metadata = {
  title: { default: "Timeshit", template: "%s · Timeshit" },
  description: "Il diario delle sedute del gruppo.",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
  icons: {
    icon: [
      { url: "/icons/favicon-32.png", sizes: "32x32", type: "image/png" },
      { url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
    ],
    apple: [{ url: "/icons/apple-touch-icon.png", sizes: "180x180", type: "image/png" }],
  },
  appleWebApp: { capable: true, title: "Timeshit", statusBarStyle: "black-translucent" },
  // Next 15 renders `capable` as mobile-web-app-capable only; Safari on iOS still keys on the Apple name.
  other: { "apple-mobile-web-app-capable": "yes" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  // Dark --color-bg; ThemeSync rewrites it when the light theme is active.
  themeColor: "#15132b",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    // The Telegram script writes theme/viewport CSS variables on <html> before hydration; the theme script sets data-theme.
    <html lang="it" className={`${bowlby.variable} ${nunito.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body>
        <TelegramScript />
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
