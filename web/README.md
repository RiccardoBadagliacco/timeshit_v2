# PoopLog web

Next.js (App Router, TypeScript strict, Tailwind v4), static export in `out/`. Telegram Mini App, 390px mobile first.

## Struttura `src/`
- `app/` solo route sottili: compongono feature component, niente fetch né logica. Server component di default.
- `components/ui/` primitive del design system (Button, Card, Chip, ProgressBar, Sheet, Icon, Skeleton, EmptyState, ErrorState).
- `features/<dominio>/` `components/`, `hooks/` (react-query: `useMe(season)`, `useSeasons()`), `lib/` helper puri, `api.ts` fetcher.
- `lib/` client API (`api/`), integrazione Telegram, `queryKeys.ts`, `queryClient.ts`, `storage/`, `env.ts`.
- `styles/globals.css` unica sede dei token (`@theme`): niente hex nei componenti.

## Regole
- Un componente per file, props tipizzate, niente `any`, niente export default anonimi.
- `"use client"` solo dove serve (provider, interattività).
- Ogni query key parte da `["season", anno]` (vedi `lib/queryKeys.ts`); la stagione si legge con `useSeason()`.
- Ogni componente con dati ha stato di caricamento, errore e vuoto. Scritture disabilitate se `!isWritable`.
- Credenziali: dentro Telegram `Authorization: tma <initData>`, fuori cookie + `X-CSRF-Token`. Mai loggare initData o token.

## Comandi
`npm run dev` (proxy `/api` verso 127.0.0.1:8000), `lint`, `typecheck`, `build` (export + `csp.generated.txt`).

## Deploy (Caddy)
`npm run build` scrive `csp.generated.txt`: snippet `header { ... }` con CSP (script-src con gli hash degli script inline di Next,
`https://telegram.org`, `connect-src 'self'`, `frame-ancestors` Telegram) da incollare nel sito che serve `out/`. `img-src` ammette
solo gli host delle foto profilo Telegram. Servire `out/` con `try_files {path} {path}/index.html`, `/api` verso l'API con `handle_path`.
