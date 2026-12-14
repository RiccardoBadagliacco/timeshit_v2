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
- I mesi del diario si ricavano da `starts_at`/`ends_at` della stagione (Europe/Rome, `ends_at` esclusivo), mai da gennaio-dicembre fissi (`features/log/lib/monthRange.ts`).
  I giorni futuri del calendario sono `disabled`. Sotto 390px (breakpoint `phone` in `@theme`) il calendario riduce gap e padding: celle sempre >= 44px anche a 360px.
- Ogni componente con dati ha stato di caricamento, errore e vuoto. Scritture disabilitate se `!isWritable`.
- Credenziali: dentro Telegram `Authorization: tma <initData>`, fuori cookie + `X-CSRF-Token`. Mai loggare initData o token.
- Login da browser (`features/auth`): `/login` (bottone nostro "Accedi con Telegram" che chiama `Telegram.Login.auth({ bot_id, request_access: false })`:
  popup di oauth.telegram.org, niente `data-onauth`, quindi niente `eval()` e niente `'unsafe-eval'`; richiede `NEXT_PUBLIC_BOT_USERNAME` e `NEXT_PUBLIC_BOT_ID`)
  e `/auth/magic#t=<token>`. `/login` ha `frame-ancestors 'none'`: non si apre in un iframe, dentro Telegram si usa la Mini App.
  Le chiamate di login/logout non passano da react-query: un 401/403 lì è una risposta attesa da mostrare nella pagina, non il gate di accesso.
  Il token del magic link si legge solo dal fragment e si toglie da URL e history prima di qualunque richiesta; la pagina non carica nulla di terze parti
  (`TelegramScript` salta `/auth/magic`). Il logout (voce "Esci" in "Altro") compare solo fuori da Telegram.

## Comandi
`npm run dev` (proxy `/api` verso 127.0.0.1:8000), `lint`, `typecheck`, `build` (export + `csp.generated.txt`), `e2e`.

## Test e2e
`npm run build && npm run e2e` (una tantum `npx playwright install chromium`). `e2e/static-server.mjs` serve `out/` come Caddy (`try_files`) con le stesse CSP
generate da `scripts/csp-hashes.mjs`; ogni test fallisce se il browser segnala una violazione CSP. Le chiamate `/api/**` sono intercettate con
`page.route` (`e2e/fixtures`: dati finti tipizzati sul contratto, orologio fissato al 2026-11-12 Europe/Rome), `telegram.org` e' stubbato: nessuna rete.
I test del login con popup richiedono la build (e l'esecuzione) con `NEXT_PUBLIC_BOT_USERNAME` e `NEXT_PUBLIC_BOT_ID` impostati (la CI usa `pooplog_ci_bot` e `1`) e vengono saltati altrimenti;
lo username deve avere 5-32 caratteri `[A-Za-z0-9_]`, l'id e' numerico.

## Deploy (Caddy)
`npm run build` scrive `csp.generated.txt`: snippet con tre matcher e tre CSP da incollare nel sito che serve `out/` (script-src con gli hash
degli script inline di Next, `style-src 'self'`, `connect-src 'self'` salvo `/login`):
- app (tutto tranne le due pagine sotto): `script-src` con `https://telegram.org`, `frame-ancestors` Telegram, `img-src` solo host delle foto profilo Telegram
  (lista unica in `src/lib/avatarHosts.json`, letta sia da `safeAvatarUrl` sia da `scripts/csp-hashes.mjs`);
- `/login`: `script-src` con `https://telegram.org` (nessun `'unsafe-eval'`, nessun `frame-src`: il login e' un popup), `connect-src 'self' https://oauth.telegram.org`
  perche' alla chiusura del popup lo script di Telegram legge l'esito con una XHR a `oauth.telegram.org/auth/get`, `img-src 'self'`, `frame-ancestors 'none'`;
- `/auth/magic`: nessuno script esterno (`script-src 'self'` + hash), `frame-ancestors 'none'`.

Servire `out/` con `try_files {path} {path}/index.html`, `/api` verso l'API con `handle_path`. `NEXT_PUBLIC_BOT_USERNAME` e `NEXT_PUBLIC_BOT_ID` vanno impostati
a build time (login da browser e link "Apri il bot"). `NEXT_PUBLIC_BOT_ID` e' la parte numerica del token del bot prima dei `:`, pubblica per natura (finisce nel bundle
e nell'URL del popup): mai il token intero, nemmeno nei `.env`. In produzione il token CSRF si legge solo dal cookie `__Host-pl_csrf`; `pl_csrf` vale solo in sviluppo.
