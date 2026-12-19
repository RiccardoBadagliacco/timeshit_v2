"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { fetchTicket } from "../api";
import { OscarSocket } from "../lib/socket";
import type { ClientMessage, OscarRole, ServerMessage, SocketPhase } from "../types";

interface UseOscarSocketOptions {
  role: OscarRole;
  /** Nothing is opened (and no ticket is asked) while false. */
  enabled?: boolean;
  onMessage: (message: ServerMessage) => void;
  /** Called on every change of the connection, including each drop before the reconnection. */
  onPhase?: (phase: SocketPhase) => void;
}

export interface OscarConnection {
  phase: SocketPhase;
  /** HTTP status of the refused ticket: 401, 403 or 404 (a non-admin on regia/tv). */
  denied: number | null;
  send: (message: ClientMessage) => boolean;
  /** Takes the room back after another connection of the same user replaced this one. */
  resume: () => void;
}

export function useOscarSocket({ role, enabled = true, onMessage, onPhase }: UseOscarSocketOptions): OscarConnection {
  const [phase, setPhase] = useState<SocketPhase>("idle");
  const [denied, setDenied] = useState<number | null>(null);
  const socketRef = useRef<OscarSocket | null>(null);
  const onMessageRef = useRef(onMessage);
  const onPhaseRef = useRef(onPhase);

  useEffect(() => {
    onMessageRef.current = onMessage;
    onPhaseRef.current = onPhase;
  });

  useEffect(() => {
    if (!enabled) return;
    const socket = new OscarSocket({
      role,
      fetchTicket,
      onMessage: (message) => onMessageRef.current(message),
      onPhase: (next, status) => {
        setPhase(next);
        setDenied(status);
        onPhaseRef.current?.(next);
      },
    });
    socketRef.current = socket;
    socket.start();
    return () => {
      socket.stop();
      if (socketRef.current === socket) socketRef.current = null;
    };
  }, [role, enabled]);

  const send = useCallback((message: ClientMessage) => socketRef.current?.send(message) ?? false, []);
  const resume = useCallback(() => socketRef.current?.resume(), []);
  return { phase, denied, send, resume };
}
