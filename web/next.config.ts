import type { NextConfig } from "next";

const isDev = process.env.NODE_ENV === "development";

const config: NextConfig = {
  trailingSlash: true,
  images: { unoptimized: true },
  poweredByHeader: false,
  reactStrictMode: true,
  // `rewrites` and `output: "export"` are mutually exclusive: development proxies /api to the local
  // API (Caddy does it in production), every other build is the static export.
  ...(isDev
    ? {
        // Otherwise trailingSlash turns /api/me into a 308 to /api/me/ before the rewrite runs.
        skipTrailingSlashRedirect: true,
        async rewrites() {
          return [{ source: "/api/:path*", destination: "http://127.0.0.1:8000/:path*" }];
        },
      }
    : { output: "export" as const }),
};

export default config;
