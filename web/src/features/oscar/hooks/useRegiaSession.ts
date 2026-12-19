"use client";

import { useCallback, useReducer } from "react";
import type { CamInfo, ConnId, OscarTheme, ServerMessage, ShowState } from "../types";
import { useOscarSocket, type OscarConnection } from "./useOscarSocket";

export type RegiaError = "award_unavailable" | "other";

interface RegiaData {
  state: ShowState | null;
  cams: CamInfo[];
  tvs: number | null;
  theme: OscarTheme;
  error: RegiaError | null;
}

const INITIAL: RegiaData = { state: null, cams: [], tvs: null, theme: "oscar", error: null };

type Action = ServerMessage | { type: "dismiss" } | { type: "disconnected" };

function reduce(data: RegiaData, action: Action): RegiaData {
  switch (action.type) {
    case "state":
      return { ...data, state: action.state };
    case "cams":
      return { ...data, cams: action.cams };
    case "tvs":
      return { ...data, tvs: action.count };
    case "theme":
      return { ...data, theme: action.theme };
    case "error":
      return { ...data, error: action.code === "award_unavailable" ? "award_unavailable" : "other" };
    case "dismiss":
      return data.error === null ? data : { ...data, error: null };
    case "disconnected":
      // What the room looks like is unknown until the server tells it again on rejoin.
      return { ...INITIAL, theme: data.theme };
    default:
      return data;
  }
}

export interface RegiaSession extends RegiaData {
  connection: OscarConnection;
  present: (season: number, award: string) => void;
  openEnvelope: () => void;
  reveal: () => void;
  clear: () => void;
  goLive: (cam: ConnId) => void;
  setTheme: (theme: OscarTheme) => void;
}

export function useRegiaSession(): RegiaSession {
  const [data, dispatch] = useReducer(reduce, INITIAL);
  const connection = useOscarSocket({
    role: "regia",
    onMessage: (message) => dispatch(message),
    onPhase: (phase) => {
      if (phase === "reconnecting" || phase === "replaced") dispatch({ type: "disconnected" });
    },
  });
  const { send } = connection;

  const present = useCallback(
    (season: number, award: string) => {
      dispatch({ type: "dismiss" });
      send({ type: "present", season, award });
    },
    [send],
  );
  const openEnvelope = useCallback(() => {
    send({ type: "open" });
  }, [send]);
  const reveal = useCallback(() => {
    send({ type: "reveal" });
  }, [send]);
  const clear = useCallback(() => {
    dispatch({ type: "dismiss" });
    send({ type: "clear" });
  }, [send]);
  const goLive = useCallback((cam: ConnId) => void send({ type: "live", cam }), [send]);
  const setTheme = useCallback(
    (theme: OscarTheme) => {
      dispatch({ type: "theme", theme });
      send({ type: "theme", theme });
    },
    [send],
  );

  return { ...data, connection, present, openEnvelope, reveal, clear, goLive, setTheme };
}
