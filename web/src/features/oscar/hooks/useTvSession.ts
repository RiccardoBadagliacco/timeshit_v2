"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ShowDirector } from "../lib/director";
import type { ShowAudio } from "../lib/showAudio";
import type { TvView } from "../lib/showView";
import { TvReceiver } from "../lib/tvReceiver";
import type { CamInfo, ConnId, OscarTheme, ServerMessage, ShowState, SocketPhase } from "../types";
import { useOscarSocket, type OscarConnection } from "./useOscarSocket";

export interface TvSession {
  /** Null until the screen has been started and the server has said what is on. */
  view: TvView | null;
  cams: CamInfo[];
  theme: OscarTheme;
  streams: ReadonlyMap<ConnId, MediaStream>;
  connection: OscarConnection;
}

const NO_STREAMS: ReadonlyMap<ConnId, MediaStream> = new Map();

/**
 * Connects as soon as the page opens (a non-admin learns right away that there is nothing here), but plays nothing until the
 * screen is `started`: that tap is what unlocks audio. The first state after that, or after any reconnection, is a join.
 */
export function useTvSession(started: boolean, audio: ShowAudio): TvSession {
  const [view, setView] = useState<TvView | null>(null);
  const [cams, setCams] = useState<CamInfo[]>([]);
  const [theme, setTheme] = useState<OscarTheme>("oscar");
  const [streams, setStreams] = useState<ReadonlyMap<ConnId, MediaStream>>(NO_STREAMS);
  const directorRef = useRef<ShowDirector | null>(null);
  const receiverRef = useRef<TvReceiver | null>(null);
  const sendRef = useRef<OscarConnection["send"]>(() => false);
  const latestState = useRef<ShowState | null>(null);
  const startedRef = useRef(started);
  const freshRef = useRef(true);

  const onMessage = useCallback((message: ServerMessage) => {
    const receiver = receiverRef.current;
    switch (message.type) {
      case "welcome":
        freshRef.current = true;
        break;
      case "theme":
        setTheme(message.theme);
        break;
      case "cams":
        setCams(message.cams);
        receiver?.keepOnly(message.cams.map((cam) => cam.id));
        break;
      case "state":
        latestState.current = message.state;
        if (startedRef.current) {
          directorRef.current?.apply(message.state, freshRef.current);
          freshRef.current = false;
        }
        break;
      case "offer":
        void receiver?.handleOffer(message.from, message.data);
        break;
      case "ice":
        void receiver?.handleIce(message.from, message.data);
        break;
      case "bye":
        receiver?.bye(message.peer);
        break;
    }
  }, []);

  const onPhase = useCallback((phase: SocketPhase) => {
    // The video links die with the socket's signalling: the cameras offer again when the TV rejoins.
    if (phase !== "open") receiverRef.current?.closeAll();
  }, []);

  const connection = useOscarSocket({ role: "tv", onMessage, onPhase });

  useEffect(() => {
    sendRef.current = connection.send;
  });

  useEffect(() => {
    const director = new ShowDirector({ audio, emit: setView });
    const receiver = new TvReceiver({ send: (message) => sendRef.current(message), onChange: setStreams });
    directorRef.current = director;
    receiverRef.current = receiver;
    return () => {
      director.dispose();
      receiver.closeAll();
      directorRef.current = null;
      receiverRef.current = null;
    };
  }, [audio]);

  useEffect(() => {
    startedRef.current = started;
    if (!started) return;
    const state = latestState.current;
    if (state) {
      directorRef.current?.apply(state, true);
      freshRef.current = false;
    }
  }, [started]);

  return { view, cams, theme, streams, connection };
}
