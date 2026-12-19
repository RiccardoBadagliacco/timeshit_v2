import { API_BASE } from "@/lib/env";
import { isApiError } from "@/lib/api/errors";
import type { ClientMessage, OscarRole, ServerMessage, SocketPhase } from "../types";
import {
  CLOSE_FULL,
  CLOSE_REPLACED,
  MAX_MESSAGE_CHARS,
  RECONNECT_BASE_MS,
  RECONNECT_FULL_MIN_MS,
  RECONNECT_MAX_MS,
  SOCKET_PATH,
} from "./constants";
import { parseServerMessage } from "./messages";

export interface OscarSocketOptions {
  role: OscarRole;
  /** A new ticket on every call: a ticket works once. */
  fetchTicket: (role: OscarRole) => Promise<string>;
  onMessage: (message: ServerMessage) => void;
  /** `denied` carries the HTTP status of the ticket request (401, 403 or 404). */
  onPhase: (phase: SocketPhase, denied: number | null) => void;
}

/** wss on https, under API_BASE at the page's own origin: the CSP only allows the origin itself. */
export function socketUrl(): string {
  const url = new URL(`${API_BASE.replace(/\/+$/, "")}${SOCKET_PATH}`, window.location.href);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  return url.toString();
}

const DENIED = new Set([401, 403, 404]);

export function reconnectDelay(attempt: number, closeCode: number | null, random: number): number {
  const exponential = Math.min(RECONNECT_BASE_MS * 2 ** attempt, RECONNECT_MAX_MS);
  const floor = closeCode === CLOSE_FULL ? RECONNECT_FULL_MIN_MS : 0;
  return Math.max(floor, Math.round(exponential * (0.75 + random * 0.5)));
}

// One logical connection: ticket -> socket -> hello. It reconnects with a backoff and a NEW ticket every time,
// except when another connection of the same user replaced it (4409): that one stays closed until resume().
export class OscarSocket {
  private socket: WebSocket | null = null;
  private timer: number | null = null;
  private generation = 0;
  private attempt = 0;
  private running = false;
  private phase: SocketPhase = "idle";

  constructor(private readonly options: OscarSocketOptions) {}

  start(): void {
    if (this.running) return;
    this.running = true;
    this.attempt = 0;
    window.addEventListener("online", this.retryNow);
    void this.connect();
  }

  /** After a replacement: the user asked to take the room back. */
  resume(): void {
    this.stop();
    this.start();
  }

  stop(): void {
    this.running = false;
    this.generation += 1;
    window.removeEventListener("online", this.retryNow);
    this.clearTimer();
    this.detach();
    this.setPhase("idle", null);
  }

  send(message: ClientMessage): boolean {
    if (this.socket?.readyState !== WebSocket.OPEN) return false;
    this.socket.send(JSON.stringify(message));
    return true;
  }

  private readonly retryNow = (): void => {
    if (this.running && this.timer !== null) {
      this.clearTimer();
      void this.connect();
    }
  };

  private setPhase(phase: SocketPhase, denied: number | null): void {
    this.phase = phase;
    this.options.onPhase(phase, denied);
  }

  private clearTimer(): void {
    if (this.timer !== null) window.clearTimeout(this.timer);
    this.timer = null;
  }

  private detach(): void {
    const socket = this.socket;
    this.socket = null;
    if (!socket) return;
    socket.onopen = socket.onmessage = socket.onclose = socket.onerror = null;
    if (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING) socket.close(1000);
  }

  private async connect(): Promise<void> {
    const generation = ++this.generation;
    this.setPhase(this.attempt === 0 && this.phase !== "reconnecting" ? "connecting" : "reconnecting", null);
    let ticket: string;
    try {
      ticket = await this.options.fetchTicket(this.options.role);
    } catch (error) {
      if (generation !== this.generation) return;
      if (isApiError(error) && DENIED.has(error.status)) {
        this.running = false;
        window.removeEventListener("online", this.retryNow);
        this.setPhase("denied", error.status);
        return;
      }
      this.scheduleRetry(null);
      return;
    }
    if (generation !== this.generation) return;

    const socket = new WebSocket(socketUrl());
    this.socket = socket;
    // The ticket only ever travels in this first frame, never in the URL.
    socket.onopen = () => socket.send(JSON.stringify({ type: "hello", ticket }));
    socket.onmessage = (event) => {
      if (generation !== this.generation || typeof event.data !== "string" || event.data.length > MAX_MESSAGE_CHARS) return;
      let raw: unknown;
      try {
        raw = JSON.parse(event.data);
      } catch {
        return;
      }
      const message = parseServerMessage(raw);
      if (!message) return;
      if (message.type === "welcome") {
        this.attempt = 0;
        this.setPhase("open", null);
      }
      this.options.onMessage(message);
    };
    socket.onclose = (event) => {
      if (generation !== this.generation) return;
      this.socket = null;
      if (event.code === CLOSE_REPLACED) {
        this.running = false;
        window.removeEventListener("online", this.retryNow);
        this.setPhase("replaced", null);
        return;
      }
      this.scheduleRetry(event.code);
    };
  }

  private scheduleRetry(closeCode: number | null): void {
    if (!this.running) return;
    this.setPhase("reconnecting", null);
    const delay = reconnectDelay(this.attempt, closeCode, Math.random());
    this.attempt += 1;
    this.clearTimer();
    this.timer = window.setTimeout(() => {
      this.timer = null;
      void this.connect();
    }, delay);
  }
}
