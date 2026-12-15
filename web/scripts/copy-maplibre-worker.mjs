// MapLibre's worker is served from our own origin (public/) instead of a blob: URL, so the
// Content-Security-Policy keeps script-src 'self' and no blob: source. Copied (not committed) so it
// always matches the installed maplibre-gl version.
import { copyFileSync } from "node:fs";

const source = new URL("../node_modules/maplibre-gl/dist/maplibre-gl-worker.mjs", import.meta.url);
const target = new URL("../public/maplibre-gl-worker.js", import.meta.url);
copyFileSync(source, target);
console.log("maplibre-gl worker copied to public/maplibre-gl-worker.js");
