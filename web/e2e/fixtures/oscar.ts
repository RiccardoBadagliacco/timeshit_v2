import type { Page, WebSocketRoute } from "@playwright/test";

export type OscarRole = "cam" | "regia" | "tv";

export interface OscarMockOptions {
  role: OscarRole;
  /** Status POST /oscar/ticket answers while it is not 200: 404 is what a non-admin gets on regia and tv. */
  ticketStatus?: number;
}

export interface OscarMock {
  /** The `role` of every ticket asked for. */
  ticketRoles: string[];
  /** The ticket each socket said in its `hello`: never the same twice. */
  helloTickets: string[];
  /** Every socket the page opened, in order. */
  sockets: WebSocketRoute[];
  /** What the page sent, `hello` aside, parsed. */
  sent: Record<string, unknown>[];
  /** What the server says right after `welcome`, on every connection. */
  greeting: unknown[];
  /** The server speaks to the latest socket. */
  push(message: unknown): void;
  close(code: number): void;
}

/** A mocked backend for the room: the ticket endpoint and the socket. Register it after the API mock (later routes win). */
export async function mockOscar(page: Page, options: OscarMockOptions): Promise<OscarMock> {
  const mock: OscarMock = {
    ticketRoles: [],
    helloTickets: [],
    sockets: [],
    sent: [],
    greeting: [],
    push(message) {
      mock.sockets.at(-1)?.send(JSON.stringify(message));
    },
    close(code) {
      void mock.sockets.at(-1)?.close({ code, reason: "test" });
    },
  };

  await page.route("**/api/oscar/ticket**", (route) => {
    const body = route.request().postDataJSON() as { role?: string } | null;
    mock.ticketRoles.push(body?.role ?? "");
    if (options.ticketStatus) {
      return route.fulfill({ status: options.ticketStatus, contentType: "application/json", body: JSON.stringify({ detail: "Not Found" }) });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ ticket: `ticket-${mock.ticketRoles.length}`, expires_in_s: 30 }),
    });
  });

  await page.routeWebSocket("**/api/oscar/ws", (ws) => {
    mock.sockets.push(ws);
    ws.onMessage((raw) => {
      const message = JSON.parse(String(raw)) as Record<string, unknown>;
      if (message.type === "hello") {
        mock.helloTickets.push(String(message.ticket));
        ws.send(JSON.stringify({ type: "welcome", id: `conn-${mock.sockets.length}`, role: options.role }));
        for (const greeting of mock.greeting) ws.send(JSON.stringify(greeting));
        return;
      }
      mock.sent.push(message);
    });
  });

  return mock;
}

export interface NomineeData {
  user_id: number;
  name: string;
  photo_url: string | null;
  display: string | null;
  rank: 1 | 2 | 3 | null;
  winner: boolean;
}

export function nominee(userId: number, name: string, result?: { rank: 1 | 2 | 3; display: string; winner: boolean }): NomineeData {
  return { user_id: userId, name, photo_url: null, display: result?.display ?? null, rank: result?.rank ?? null, winner: result?.winner ?? false };
}

export function showState(scene: "nominees" | "envelope" | "winner", nominees: NomineeData[], seq = 1) {
  return {
    type: "state",
    state: {
      seq,
      scene,
      cam: null,
      show: { season: 2026, code: "trono_oro", title: "Trono d'Oro", icon: "crown", subtitle: "log totali", nominees },
    },
  };
}

export const IDLE_STATE = { type: "state", state: { seq: 1, scene: "idle", cam: null, show: null } };

/** What the TV is told before the reveal: no rank, no value, nobody a winner. */
export const HIDDEN_NOMINEES = [nominee(1, "Riccardo"), nominee(2, "Martina"), nominee(3, "Luca")];

/** The regia's own view of the same nominees: it knows the podium. */
export const PODIUM_NOMINEES = [
  nominee(1, "Riccardo", { rank: 1, display: "504", winner: true }),
  nominee(2, "Martina", { rank: 2, display: "489", winner: false }),
  nominee(3, "Luca", { rank: 3, display: "301", winner: false }),
];
