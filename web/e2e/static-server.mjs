// Serves the static export (out/) the way Caddy does in production: try_files {path} {path}/index.html.
import { createServer } from "node:http";
import { readFile, stat } from "node:fs/promises";
import { existsSync } from "node:fs";
import { extname, join, normalize, sep } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../out", import.meta.url));
const port = Number(process.env.E2E_PORT ?? 4173);

// Same Content-Security-Policy the production build generates (scripts/csp-hashes.mjs), per page type.
const policiesFile = fileURLToPath(new URL("../csp.generated.json", import.meta.url));
if (!existsSync(root) || !existsSync(policiesFile)) {
  console.error("Missing out/ or csp.generated.json: run `npm run build` before the e2e tests.");
  process.exit(1);
}
const policies = JSON.parse(await readFile(policiesFile, "utf8"));

function policyFor(pathname) {
  if (/^\/login(\/|$)/.test(pathname)) return policies.login;
  if (/^\/auth\/magic(\/|$)/.test(pathname)) return policies.magic;
  return policies.app;
}

const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".webmanifest": "application/manifest+json; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".ico": "image/x-icon",
  ".woff2": "font/woff2",
  ".woff": "font/woff",
};

async function fileAt(path) {
  try {
    return (await stat(path)).isFile() ? path : null;
  } catch {
    return null;
  }
}

async function resolveFile(pathname) {
  let decoded;
  try {
    decoded = decodeURIComponent(pathname);
  } catch {
    return null;
  }
  const target = normalize(join(root, decoded));
  if (target !== root && !target.startsWith(root + sep)) return null;
  return (await fileAt(target)) ?? (await fileAt(join(target, "index.html")));
}

const server = createServer(async (request, response) => {
  const { pathname } = new URL(request.url ?? "/", "http://localhost");
  const file = await resolveFile(pathname);
  const served = file ?? (await fileAt(join(root, "404.html")));
  if (!served) {
    response.writeHead(404).end("Not found");
    return;
  }
  const body = await readFile(served);
  response.writeHead(file ? 200 : 404, {
    "Content-Type": TYPES[extname(served)] ?? "application/octet-stream",
    "Cache-Control": "no-store",
    "Content-Security-Policy": policyFor(pathname),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
  });
  response.end(body);
});

server.listen(port, "127.0.0.1", () => {
  console.log(`static export on http://127.0.0.1:${port}`);
});
