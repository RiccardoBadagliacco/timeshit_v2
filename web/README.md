# PoopLog web

Next.js (App Router, TypeScript strict, Tailwind v4), static export in `out/`. Telegram Mini App, 390px mobile first.

## Struttura `src/`
- `app/` solo route sottili: compongono feature component, niente fetch né logica. Server component di default.
- `components/ui/` primitive del design system (Button, Card, Chip, ProgressBar, Sheet, Icon, Skeleton, EmptyState, ErrorState).
- `features/<dominio>/` `components/`, `hooks/` (react-query: `useMe(season)`, `useSeasons()`), `lib/` helper puri, `api.ts` fetcher.
- `lib/` client API (`api/`), integrazione Telegram, `queryKeys.ts`, `queryClient.ts`, `storage/`, `env.ts`.
- `e2e/` test Playwright (chromium, viewport 390px) contro la build statica con API mockata; `playwright.config.ts` alla radice.
- `styles/globals.css` unica sede dei token (`@theme`): niente hex nei componenti.

## Regole
- Un componente per file, props tipizzate, niente `any`, niente export default anonimi.
- `"use client"` solo dove serve (provider, interattività).
- Ogni query key parte da `["season", anno]` (vedi `lib/queryKeys.ts`); la stagione si legge con `useSeason()`.
- Ogni componente con dati ha stato di caricamento, errore e vuoto. Scritture disabilitate se `!isWritable`.
- Credenziali: dentro Telegram `Authorization: tma <initData>`, fuori cookie + `X-CSRF-Token`. Mai loggare initData o token.
- Login da browser (`features/auth`): `/login` (Telegram Login Widget, `NEXT_PUBLIC_BOT_USERNAME`, senza `request_access`) e `/auth/magic#t=<token>`.
  Le chiamate di login/logout non passano da react-query: un 401/403 lì è una risposta attesa da mostrare nella pagina, non il gate di accesso.
  Il token del magic link si legge solo dal fragment e si toglie da URL e history prima di qualunque richiesta; la pagina non carica nulla di terze parti
  (`TelegramScript` salta `/auth/magic`). Il logout (voce "Esci" in "Altro") compare solo fuori da Telegram.

## Comandi
`npm run dev` (proxy `/api` verso 127.0.0.1:8000), `lint`, `typecheck`, `build` (export + `csp.generated.txt`), `e2e`.

## Test e2e
`npm run build && npm run e2e` (una tantum `npx playwright install chromium`). `e2e/static-server.mjs` serve `out/` come Caddy (`try_files`) con le stesse CSP
generate da `scripts/csp-hashes.mjs`; ogni test fallisce se il browser segnala una violazione CSP. Le chiamate `/api/**` sono intercettate con
`page.route` (`e2e/fixtures`: dati finti tipizzati sul contratto, orologio fissato al 2026-11-12 Europe/Rome), `telegram.org` e' stubbato: nessuna rete.
I test del login con widget richiedono la build con `NEXT_PUBLIC_BOT_USERNAME` impostato (la CI usa `pooplog_ci_bot`) e vengono saltati altrimenti.

## Deploy (Caddy)
`npm run build` scrive `csp.generated.txt`: snippet con tre matcher e tre CSP da incollare nel sito che serve `out/` (script-src con gli hash
degli script inline di Next, `connect-src 'self'`, `style-src 'self'`):
- app (tutto tranne le due pagine sotto): `script-src` con `https://telegram.org`, `frame-ancestors` Telegram, `img-src` solo host delle foto profilo Telegram;
- `/login`: in più `frame-src https://oauth.telegram.org` (il widget e' un iframe) e `'unsafe-eval'`, perche' lo script del widget trasforma
  `data-onauth` in funzione con `eval()`. Il permesso e' confinato a questa pagina, `frame-ancestors 'none'`;
- `/auth/magic`: nessuno script esterno (`script-src 'self'` + hash), `frame-ancestors 'none'`.

Servire `out/` con `try_files {path} {path}/index.html`, `/api` verso l'API con `handle_path`. `NEXT_PUBLIC_BOT_USERNAME` va impostato
a build time (widget di login e link "Apri il bot").
