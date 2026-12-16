# PoopLog web

Next.js (App Router, TypeScript strict, Tailwind v4), static export in `out/`. Telegram Mini App, 390px mobile first.

## Struttura `src/`
- `app/` solo route sottili: compongono feature component, niente fetch né logica. Server component di default.
- `components/ui/` primitive del design system (Button, Card, Chip, ProgressBar, Sheet, Icon, Skeleton, Loader, EmptyState, ErrorState, AnimatedNumber, Confetti, Toast*).
- `features/<dominio>/` `components/`, `hooks/` (react-query: `useMe(season)`, `useSeasons()`), `lib/` helper puri, `api.ts` fetcher.
- `lib/` client API (`api/`), integrazione Telegram, `queryKeys.ts`, `queryClient.ts`, `storage/`, `env.ts`, `format.ts` (formatter condivisi tra feature: kg, percentuali, nome giocatore, testi del rivale).
- `e2e/` test Playwright (chromium, viewport 390px) contro la build statica con API mockata; `playwright.config.ts` alla radice.
- `styles/globals.css` unica sede dei token (`@theme`): niente hex nei componenti.

## Regole
- Un componente per file, props tipizzate, niente `any`, niente export default anonimi.
- `"use client"` solo dove serve (provider, interattività).
- Ogni query key parte da `["season", anno]` (vedi `lib/queryKeys.ts`); la stagione si legge con `useSeason()`.
- I mesi del diario si ricavano da `starts_at`/`ends_at` della stagione (Europe/Rome, `ends_at` esclusivo), mai da gennaio-dicembre fissi (`features/log/lib/monthRange.ts`).
  I giorni futuri del calendario sono `disabled`. Sotto 390px (breakpoint `phone` in `@theme`) il calendario riduce gap e padding: celle sempre >= 44px anche a 360px.
- Il selettore di stagione vive nell'HUD (`profile/components/Hud` ospita `season/components/SeasonSwitcher`): bottone nella card, popover non modale sotto di essa
  (chiude con Escape, click fuori, scelta o focus che esce; il focus torna al bottone). Non esiste un secondo selettore.
- Ogni componente con dati ha stato di caricamento, errore e vuoto. Scritture disabilitate se `!isWritable`.
- Credenziali: dentro Telegram `Authorization: tma <initData>`, fuori cookie + `X-CSRF-Token`. Mai loggare initData o token.
- Login da browser (`features/auth`): `/login` (bottone nostro "Accedi con Telegram" che chiama `Telegram.Login.auth({ bot_id, request_access: false })`:
  popup di oauth.telegram.org, niente `data-onauth`, quindi niente `eval()` e niente `'unsafe-eval'`; richiede `NEXT_PUBLIC_BOT_USERNAME` e `NEXT_PUBLIC_BOT_ID`)
  e `/auth/magic#t=<token>`. `/login` ha `frame-ancestors 'none'`: non si apre in un iframe, dentro Telegram si usa la Mini App.
  Le chiamate di login/logout non passano da react-query: un 401/403 lì è una risposta attesa da mostrare nella pagina, non il gate di accesso.
  Il token del magic link si legge solo dal fragment e si toglie da URL e history prima di qualunque richiesta; la pagina non carica nulla di terze parti
  (`TelegramScript` salta `/auth/magic`). Il logout (voce "Esci" in "Altro") compare solo fuori da Telegram.

## Motion
Tutto il movimento e' CSS-first (nessuna libreria) e usa solo `transform`/`opacity`. Nessuna animazione ritarda i dati o blocca un click.
- Token in `styles/globals.css`: durate `--duration-fast|base|slow` (120/220/400ms), easing `--ease-standard|emphasized|spring` (spring = overshoot), `--stagger-step` (30ms).
  Utility `duration-fast|base|slow` e `ease-standard|emphasized|spring`.
- Keyframe come utility `animate-*`: `fade-in`, `slide-up`, `pop-in` (entrata), `pop`, `wiggle`, `shake` (errore), `bounce`, `float`, `glow`, `live` (idle, infinite),
  `shine`, `bar-fill`, `bucket-fill`, `confetti`, `shimmer`, `popover-in`, `sheet-in`, `toast-in|out`, `xp-out`. Nuove animazioni: keyframe + `--animate-*` in `@theme inline`, mai in un componente.
- Ritardi a classi, non con `style`: `stagger-N` (N x 30ms) e `anim-delay-N` (N ms). Il CSP ha `style-src 'self'`, quindi niente `style={{ "--i": n }}` (l'HTML statico porterebbe un
  attributo `style` bloccato): le classi vanno scritte per intero nel sorgente, per questo `components/ui/stagger.ts` (`stagger(index)`, tetto a 11 = 330ms) elenca i nomi.
- Press: `press` (scale 0.96 su `:active`, transizione 120ms; gia' su Button, ButtonLink, LinkCard, SheetRow, NavTab, DayCell) e `press-drop-N` per i controlli con ombra
  a rilievo: l'ombra sparisce e l'elemento scende di N px (N = offset dell'ombra, es. `press-drop-3` con `shadow-press`).
- `prefers-reduced-motion: reduce`: regola globale in `globals.css` (animazioni e transizioni a ~0ms, senza ritardi: ogni elemento mostra subito lo stato finale). Il movimento guidato da JS
  usa `useReducedMotion()` (`lib/`). Le animazioni infinite sono solo decorative e con `motion-safe:`.
- Componenti (`components/ui/`):
  - `AnimatedNumber` conteggio con requestAnimationFrame; ai lettori di schermo da' sempre il valore finale. Per numeri che cambiano dopo un salvataggio (XP, livello, KPI).
  - `ProgressBar` (`tone`, `size`; senza `label` e' decorativa): il riempimento entra da sinistra al mount e a ogni cambio di valore.
  - `Loader` pallini rimbalzanti per attese senza forma (login, redirect); dove c'e' un layout da imitare si usa `Skeleton`, mai `Loader`.
  - `Skeleton` (`shape` `line|block|circle`, `radius` per i blocchi, `tone` `surface|line|cream`; misure solo con classi fisse, mai `style`) e `SkeletonRegion` (`role="status"` `aria-busy="true"`
    con etichetta `sr-only` "Caricamento..."; le forme sono `aria-hidden`). Lo scorrimento e' un gradiente `animate-shimmer` (solo `transform`) su `::after` e c'e' solo sotto `motion-safe:`:
    con `prefers-reduced-motion` le forme restano ferme. Gli scheletri stanno nella feature (`<X>Skeleton.tsx`), copiano altezze e griglia del contenuto vero (misurate, quindi niente salti
    quando arrivano i dati): se cambi un layout reale, aggiorna la sua versione scheletro.
  - `Confetti` burst di 24 pezzi dal centro dell'antenato posizionato, si smonta da solo (`onDone`); montarlo = lanciarlo. Niente sotto reduced motion.
  - `ToastProvider` (gia' in `AppProviders`, regione fissa `role="status"` `aria-live="polite"`, max 3) e `useToast()`:
    `show({ variant: "xp", amount })`, `{ variant: "achievement", title, description? }`, `{ variant: "levelup", level }`, `{ variant: "success", title, description? }` (conferme neutre, 4s), `{ variant: "error", title, description? }`; ritorna un id per `dismiss(id)`. Oltre 3 toast esce il piu' vecchio non-xp: il toast XP non viene spinto fuori da sblocchi e livello.
    Chiamarlo dopo un salvataggio riuscito (xp, e achievement/levelup se la risposta li porta) o fallito (error). Sparisce da solo (2,4s xp, 4,8s achievement/levelup, 5s error).
  - Entrata di pagina: `features/shell/components/PageTransition` (nel layout `(app)`) rimonta solo il contenuto al cambio di pathname, mai shell e provider.
- e2e: `playwright.config.ts` forza `reducedMotion: "reduce"` per avere sempre lo stato finale (le misure dei bounding box non vedono celle a meta' pop). Le specifiche sul movimento
  (`e2e/motion.spec.ts`) tornano a `no-preference` con `test.use`.

## PWA / installazione
Il sito e' installabile (nessun service worker: Chrome non lo richiede piu' per l'installazione, e l'app non lavora offline).
- Manifest: `src/app/manifest.ts` (`force-static`, finisce in `out/manifest.webmanifest`; Next aggiunge da solo il `<link rel="manifest">`). `start_url` `/wc/`, `scope` `/`, `display` standalone;
  `background_color`/`theme_color` = `--color-bg`. `<head>`: `metadata.icons`, `metadata.appleWebApp`, `viewport.themeColor` in `app/layout.tsx`
  (`apple-mobile-web-app-capable` e' in `metadata.other`: Next 15 emette solo `mobile-web-app-capable`).
- Icone in `public/icons` (192/512 `any`, 512 `maskable` con la cacca dentro la safe zone dell'80%, `apple-touch-icon` 180, `favicon-32`): sono generate, non disegnate a mano.
  Sorgenti `assets/icon.svg` (tile arrotondata) e `assets/icon-maskable.svg` (a pieno campo); `scripts/gen-icons.sh` (solo macOS, usa `sips`, che mantiene l'alfa: `qlmanage` appiattirebbe gli angoli su bianco) le rigenera e stampa le misure.
- `features/install`: `lib/installStore` ascolta `beforeinstallprompt` (preventDefault, evento tipato in `lib/beforeInstallPrompt`) e `appinstalled` fin dalla valutazione del modulo, perche' il browser spara l'evento una volta sola,
  forse prima del mount dei componenti. `useInstallPrompt()` -> `{ platform, canPrompt, installed, prompt() }`; `installed` = `display-mode: standalone` o `navigator.standalone` (iOS).
  La riga "Installa l'app" sta in Tu e porta sempre a un'app installata che apre il sito nel browser, mai la Mini App:
  dentro Telegram (`TelegramInstallRow`) chiede `POST /api/auth/magic-link` (link magico monouso di 5 minuti, stesso limite del `/login` del bot, token nel fragment, `next=install`)
  e lo apre con `Telegram.WebApp.openLink` nel browser di sistema; la pagina `/auth/magic/` fa l'accesso e porta a `/tu/?installa=1`, che apre le istruzioni.
  Fuori da Telegram (`BrowserInstallRow`) la riga usa il prompt catturato o apre `InstallInstructionsSheet` (iOS: Condividi, Aggiungi alla schermata Home; Android: menu); se gia' installata e' disattivata.
  Su iOS l'app nella Home ha cookie suoi: al primo avvio senza sessione si arriva a `/login/` ("Accedi con Telegram per usare l'app."). L'`addToHomeScreen` di Telegram non si usa: apre sempre Telegram.
  Il prompt catturato e' monouso: dopo un rifiuto su Android la riga mostra le istruzioni. `Sheet` ignora i `close` dei dialog figli (React li fa risalire).

## Comandi
`npm run dev` (proxy `/api` verso 127.0.0.1:8000), `lint`, `typecheck`, `build` (export + `csp.generated.txt`), `e2e`. `dev` e `build` copiano prima il worker di MapLibre in `public/maplibre-gl-worker.js` (file generato, ignorato da git).

## Test e2e
`npm run build && npm run e2e` (una tantum `npx playwright install chromium`). `e2e/static-server.mjs` serve `out/` come Caddy (`try_files`) con le stesse CSP
generate da `scripts/csp-hashes.mjs` (anche `.webmanifest` come `application/manifest+json`); ogni test fallisce se il browser segnala una violazione CSP. Le chiamate `/api/**` sono intercettate con
`page.route` (`e2e/fixtures`: dati finti tipizzati sul contratto, orologio fissato al 2026-11-12 Europe/Rome), `telegram.org` e' stubbato: nessuna rete.
I test del login con popup richiedono la build (e l'esecuzione) con `NEXT_PUBLIC_BOT_USERNAME` e `NEXT_PUBLIC_BOT_ID` impostati (la CI usa `pooplog_ci_bot` e `1`) e vengono saltati altrimenti;
lo username deve avere 5-32 caratteri `[A-Za-z0-9_]`, l'id e' numerico.

## Mappa (`/mappa`)
Mappa vera (MapLibre) con stile scuro: stile, tile e glifi arrivano solo da `/api/maps/*` (l'API li scarica da OpenFreeMap, li mette in cache e li serve ai soli membri), quindi il telefono non parla
con nessun altro host e nessuno vede quali zone guardiamo. `src/features/geo/lib/mapStyle.ts` scarica lo stile e, con `transformRequest`, aggiunge a ogni richiesta le credenziali della sessione
(cookie in browser, `Authorization: tma ...` dentro Telegram). MapLibre e' caricato con `next/dynamic` (chunk a parte, nessun peso sulle altre pagine); il suo worker e' il file same-origin
`/maplibre-gl-worker.js` (`setWorkerUrl`), per questo la CSP dell'app ha `worker-src 'self'` e nessun `blob:`. Non si usano i controlli di MapLibre (icone in `data:` URI vietate da `img-src`):
attribuzione e tasto "ricentra" sono React.
I segnaposto sono elementi DOM agganciati alla mappa (`Marker` + portali React): bottoni con nome accessibile ("Seduta di @x, 12 dic"). Ogni seduta e' un punto esatto (`lib/markers.ts`): le proprie sono
pin col glifo sul sole, quelle degli altri un tondo con avatar o iniziale (le case altrui e le note private non arrivano nemmeno dall'API). Se a meno di ~30 px si fondono in una bolla col conteggio: un tap la apre
con `fitBounds` sui suoi membri, e se nessuno zoom li separerebbe (stesse coordinate, o gia' al massimo) mostra una lista. Il tap su un punto apre un `Popup` MapLibre il cui contenuto e' React (`setDOMContent` +
portale, `MapPopup.tsx`): focus dentro la scheda all'apertura, Esc / tap sulla mappa / bottone "Chiudi" la chiudono e il focus torna al segnaposto. L'inquadratura segue stagione e scelta IO/TUTTI (`fitBounds`, senza animazione con `prefers-reduced-motion`). La scheda occupa l'altezza della
pagina (niente `cooperativeGestures`: un dito muove la mappa) e dentro Telegram si chiama `disableVerticalSwipes()` finche' la mappa e' montata, altrimenti trascinare verso il basso minimizza l'app.
Nei test e2e `e2e/fixtures/maps.ts` risponde a `/api/maps/*` con uno stile minimo e tile vuoti; il progetto Playwright concede il WebGL software a Chromium (`--enable-unsafe-swiftshader`).

## Deploy (Caddy)
Su Render non serve Caddy: il `Dockerfile` della radice costruisce `out/` e l'API lo serve da sola con le stesse CSP (`csp.generated.json`), vedi `api/README.md`, "Deploy su Render". Quanto segue vale per un Caddy davanti.
`npm run build` scrive `csp.generated.txt`: snippet con tre matcher e tre CSP da incollare nel sito che serve `out/` (script-src con gli hash
degli script inline di Next, `style-src 'self'`, `manifest-src 'self'`, `connect-src 'self'` salvo `/login`):
- app (tutto tranne le due pagine sotto): `script-src` con `https://telegram.org`, `worker-src 'self'` (il worker della mappa), `frame-ancestors` Telegram, `img-src` solo host delle foto profilo Telegram
  (lista unica in `src/lib/avatarHosts.json`, letta sia da `safeAvatarUrl` sia da `scripts/csp-hashes.mjs`);
- `/login`: `script-src` con `https://telegram.org` (nessun `'unsafe-eval'`, nessun `frame-src`: il login e' un popup), `connect-src 'self' https://oauth.telegram.org`
  perche' alla chiusura del popup lo script di Telegram legge l'esito con una XHR a `oauth.telegram.org/auth/get`, `img-src 'self'`, `frame-ancestors 'none'`;
- `/auth/magic`: nessuno script esterno (`script-src 'self'` + hash), `frame-ancestors 'none'`.

Servire `out/` con `try_files {path} {path}/index.html`, `/api` verso l'API con `handle_path`. `NEXT_PUBLIC_BOT_USERNAME` e `NEXT_PUBLIC_BOT_ID` vanno impostati
a build time (login da browser e link "Apri il bot"). `NEXT_PUBLIC_BOT_ID` e' la parte numerica del token del bot prima dei `:`, pubblica per natura (finisce nel bundle
e nell'URL del popup): mai il token intero, nemmeno nei `.env`. In produzione il token CSRF si legge solo dal cookie `__Host-pl_csrf`; `pl_csrf` vale solo in sviluppo.
`/manifest.webmanifest` e `/icons/*` sono file statici di `out/` come gli altri (stessa CSP dell'app: `manifest-src 'self'`, icone coperte da `img-src 'self'`). Se Caddy non conosce `.webmanifest`
lo serve come `application/octet-stream`: Chrome lo legge lo stesso, ma volendo si aggiunge `@pl_manifest path /manifest.webmanifest` e `header @pl_manifest Content-Type application/manifest+json`.
