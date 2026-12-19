"use client";

import { useCallback, useEffect, useReducer, useRef } from "react";
import { CamPublisher, type LinkSummary } from "../lib/camPublisher";
import type { OscarTheme, ServerMessage, SocketPhase } from "../types";
import { useOscarSocket, type OscarConnection } from "./useOscarSocket";

export type VideoLink = "waiting" | "live" | "failed";

export interface CamUi {
  onAir: boolean;
  /** Category the phone's owner is nominated for, while the nominees are on the TV. */
  nominee: string | null;
  /** Category the phone's owner has won. */
  win: string | null;
  theme: OscarTheme;
  link: VideoLink;
}

const INITIAL: CamUi = { onAir: false, nominee: null, win: null, theme: "oscar", link: "waiting" };

type Action = { type: "message"; message: ServerMessage } | { type: "link"; summary: LinkSummary } | { type: "reset" };

function reduce(state: CamUi, action: Action): CamUi {
  if (action.type === "reset") return { ...INITIAL, theme: state.theme };
  if (action.type === "link") {
    const { connected, failed } = action.summary;
    return { ...state, link: connected > 0 ? "live" : failed > 0 ? "failed" : "waiting" };
  }
  const { message } = action;
  switch (message.type) {
    case "theme":
      return { ...state, theme: message.theme };
    case "onair":
      return message.on ? { ...state, onAir: true } : { ...state, onAir: false, win: null };
    case "cue":
      return message.kind === "nominee" ? { ...state, nominee: message.category } : { ...state, nominee: null, win: null };
    case "win":
      return { ...state, nominee: null, win: message.category };
    default:
      return state;
  }
}

function vibrate(pattern: number | number[]): void {
  if (typeof navigator !== "undefined" && typeof navigator.vibrate === "function") navigator.vibrate(pattern);
}

export interface CamSession extends Pick<OscarConnection, "phase" | "denied" | "resume"> {
  ui: CamUi;
}

/** The phone's side of the room: socket, one offer per TV the server names, and what the regia cues on this phone. */
export function useCamSession(stream: MediaStream | null): CamSession {
  const [ui, dispatch] = useReducer(reduce, INITIAL);
  const publisherRef = useRef<CamPublisher | null>(null);
  const sendRef = useRef<OscarConnection["send"]>(() => false);

  const onMessage = useCallback((message: ServerMessage) => {
    const publisher = publisherRef.current;
    switch (message.type) {
      case "start":
        void publisher?.start(message.peer);
        return;
      case "answer":
        void publisher?.handleAnswer(message.from, message.data);
        return;
      case "ice":
        void publisher?.handleIce(message.from, message.data);
        return;
      case "bye":
        publisher?.bye(message.peer);
        return;
      case "cue":
        if (message.kind === "nominee") vibrate(120);
        break;
      case "win":
        vibrate([200, 100, 200, 100, 500]);
        break;
    }
    dispatch({ type: "message", message });
  }, []);

  const onPhase = useCallback((phase: SocketPhase) => {
    if (phase === "open") return;
    // A dropped socket takes the signalling down with it: the offers are made again when the server sends `start`.
    publisherRef.current?.closeAll();
    dispatch({ type: "reset" });
  }, []);

  const connection = useOscarSocket({ role: "cam", enabled: stream !== null, onMessage, onPhase });

  useEffect(() => {
    sendRef.current = connection.send;
  });

  useEffect(() => {
    if (!stream) return;
    const publisher = new CamPublisher({
      stream,
      send: (message) => sendRef.current(message),
      onChange: (summary) => dispatch({ type: "link", summary }),
    });
    publisherRef.current = publisher;
    return () => {
      publisher.closeAll();
      if (publisherRef.current === publisher) publisherRef.current = null;
    };
  }, [stream]);

  return { ui, phase: connection.phase, denied: connection.denied, resume: connection.resume };
}
