import type { MetadataRoute } from "next";

// Colors mirror the page background (--color-bg in globals.css): the splash screen blends into the first paint.
const BACKGROUND = "#15132b";

export const dynamic = "force-static";

export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/",
    name: "Timeshit",
    short_name: "Timeshit",
    description: "Il diario delle sedute del gruppo.",
    lang: "it",
    start_url: "/wc/",
    scope: "/",
    display: "standalone",
    orientation: "portrait",
    background_color: BACKGROUND,
    theme_color: BACKGROUND,
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icons/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
