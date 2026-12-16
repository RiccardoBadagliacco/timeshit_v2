"use client";

import "maplibre-gl/dist/maplibre-gl.css";
import { LngLatBounds, Map as MapLibreMap, Marker, getVersion, setWorkerUrl } from "maplibre-gl";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { ErrorState } from "@/components/ui/ErrorState";
import { Icon } from "@/components/ui/Icon";
import type { ConfigOut } from "@/lib/api/types";
import { useOverlayHistory } from "@/lib/navigation/overlayHistory";
import { getWebApp } from "@/lib/telegram/webapp";
import { useReducedMotion } from "@/lib/useReducedMotion";
import { fetchMapStyle, transformMapRequest } from "../lib/mapStyle";
import { buildMarkers, sameSpot, type ClusterMarker, type Marker as MarkerSpec, type PointMarker, type Session } from "../lib/markers";
import { AuthorPin } from "./AuthorPin";
import { ClusterBubble } from "./ClusterBubble";
import { MapPopup } from "./MapPopup";
import { OwnPin } from "./OwnPin";
import { SessionListPopup, SessionPopup } from "./SessionPopup";

// The worker is a same-origin file (copied to public/ at build time): no blob: source in the CSP.
setWorkerUrl(`/maplibre-gl-worker.js?v=${getVersion()}`);

const DEFAULT_CENTER: [number, number] = [12.5, 42.2];
const DEFAULT_ZOOM = 4.4;
// A single spot, or a handful of close ones, are never blown up to street level.
const FIT_MAX_ZOOM = 15;
const MAX_ZOOM = 18;
const FIT_MS = 600;
const ZOOM_MS = 300;
// Opening a cluster must at least gain this much zoom, or the sessions are listed instead of going nowhere.
const MIN_ZOOM_GAIN = 0.5;

// The canvas itself is focusable: say how to move it without a pointer.
const LOCALE = { "Map.Title": "Area della mappa: frecce per spostarsi, più e meno per lo zoom" };

const CONTROL =
  "press press-drop-3 flex size-11 cursor-pointer items-center justify-center rounded-tile border-3 border-ink bg-cream text-ink shadow-press";

type Status = "loading" | "ready" | "error";

interface Placed {
  key: string;
  element: HTMLElement;
  marker: MarkerSpec;
}

interface Selection {
  ids: string[];
  /** The camera framing it was opened under: a popup never outlives its season or scope. */
  fitKey: string | null;
  /** A fresh popup every time, even for the very session that is already open. */
  nonce: number;
}

function layerOf(marker: MarkerSpec): string {
  if (marker.kind === "cluster") return "z-10";
  return marker.session.author.is_me ? "z-20" : "z-0";
}

function fitPadding(width: number, height: number) {
  // Clear of the chips at the top and of the scope toggle and attribution at the bottom, without ever outgrowing a small frame.
  return {
    top: Math.min(72, height * 0.2),
    bottom: Math.min(120, height * 0.28),
    left: Math.min(56, width * 0.15),
    right: Math.min(56, width * 0.15),
  };
}

interface GeoCanvasProps {
  sessions: readonly Session[];
  /** Season config for the popups' emoji and labels; the popups fall back to the bare codes while it is not in. */
  config: ConfigOut | undefined;
  /** Changes when the camera should frame the data again (season or scope); null while that data is not in yet. */
  fitKey: string | null;
  /** Whether there is anything to recentre on. */
  canRecenter: boolean;
}

export default function GeoCanvas({ sessions, config, fitKey, canRecenter }: GeoCanvasProps) {
  const reduced = useReducedMotion();
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const sessionsRef = useRef(sessions);
  const reducedRef = useRef(reduced);
  const elements = useRef(new Map<string, { marker: Marker; element: HTMLElement }>());
  const markerOf = useRef(new Map<string, string>());
  const lastFit = useRef<string | null>(null);
  const opened = useRef(0);
  const [status, setStatus] = useState<Status>("loading");
  const [attempt, setAttempt] = useState(0);
  const [map, setMap] = useState<MapLibreMap | null>(null);
  const [placed, setPlaced] = useState<Placed[]>([]);
  const [selection, setSelection] = useState<Selection | null>(null);

  useEffect(() => {
    reducedRef.current = reduced;
  }, [reduced]);

  // A one-finger drag on the map must not be read by Telegram as "minimize the Mini App".
  useEffect(() => {
    const webApp = getWebApp();
    webApp?.disableVerticalSwipes?.();
    return () => webApp?.enableVerticalSwipes?.();
  }, []);

  const syncMarkers = useCallback(() => {
    const current = mapRef.current;
    if (!current) return;
    const next = buildMarkers(sessionsRef.current, ({ lng, lat }) => current.project([lng, lat]));
    const wanted = new Map(next.map((marker) => [marker.key, marker]));

    for (const [key, entry] of elements.current) {
      if (wanted.has(key)) continue;
      entry.marker.remove();
      elements.current.delete(key);
    }
    markerOf.current.clear();
    for (const marker of next) {
      for (const session of marker.kind === "cluster" ? marker.sessions : [marker.session]) markerOf.current.set(session.id, marker.key);
      const known = elements.current.get(marker.key);
      if (known) {
        known.marker.setLngLat([marker.lng, marker.lat]);
        continue;
      }
      const element = document.createElement("div");
      element.className = layerOf(marker);
      elements.current.set(marker.key, {
        marker: new Marker({ element, anchor: "center" }).setLngLat([marker.lng, marker.lat]).addTo(current),
        element,
      });
    }

    setPlaced(
      next.flatMap((marker) => {
        const element = elements.current.get(marker.key)?.element;
        return element ? [{ key: marker.key, element, marker }] : [];
      }),
    );
  }, []);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    let disposed = false;
    let created: MapLibreMap | null = null;
    const registry = elements.current;
    lastFit.current = null;

    fetchMapStyle()
      .then((style) => {
        if (disposed) return;
        created = new MapLibreMap({
          container,
          style,
          center: DEFAULT_CENTER,
          zoom: DEFAULT_ZOOM,
          minZoom: 1,
          maxZoom: MAX_ZOOM,
          maxPitch: 0,
          dragRotate: false,
          pitchWithRotate: false,
          renderWorldCopies: false,
          attributionControl: false,
          fadeDuration: reducedRef.current ? 0 : 200,
          transformRequest: transformMapRequest,
          locale: LOCALE,
        });
        created.touchZoomRotate.disableRotation();
        created.on("moveend", syncMarkers);
        created.on("resize", syncMarkers);
        mapRef.current = created;
        setMap(created);
        setStatus("ready");
      })
      .catch(() => {
        if (!disposed) setStatus("error");
      });

    return () => {
      disposed = true;
      mapRef.current = null;
      registry.clear();
      created?.remove();
      setMap(null);
      setPlaced([]);
      setSelection(null);
    };
  }, [attempt, syncMarkers]);

  const fit = useCallback((animate: boolean) => {
    const current = mapRef.current;
    const all = sessionsRef.current;
    if (!current || all.length === 0) return;
    const bounds = new LngLatBounds();
    for (const session of all) bounds.extend([session.lng, session.lat]);
    const { clientWidth: width, clientHeight: height } = current.getCanvas();
    current.fitBounds(bounds, {
      padding: fitPadding(width, height),
      maxZoom: FIT_MAX_ZOOM,
      duration: animate && !reducedRef.current ? FIT_MS : 0,
    });
  }, []);

  const zoomBy = useCallback((direction: "in" | "out") => {
    const options = { duration: reducedRef.current ? 0 : ZOOM_MS };
    if (direction === "in") mapRef.current?.zoomIn(options);
    else mapRef.current?.zoomOut(options);
  }, []);

  useEffect(() => {
    sessionsRef.current = sessions;
  }, [sessions]);

  useEffect(() => {
    setSelection(null);
  }, [fitKey]);

  // Frame first, then place the markers: they are merged by their distance on screen, so they need the final camera.
  useEffect(() => {
    if (status !== "ready" || fitKey === null || lastFit.current === fitKey) return;
    fit(lastFit.current !== null);
    lastFit.current = fitKey;
  }, [status, fitKey, fit]);

  useEffect(() => {
    if (status === "ready") syncMarkers();
  }, [sessions, status, syncMarkers]);

  const open = useCallback(
    (ids: string[]) => {
      opened.current += 1;
      setSelection({ ids, fitKey, nonce: opened.current });
    },
    [fitKey],
  );

  const openPoint = useCallback((marker: PointMarker) => open([marker.session.id]), [open]);

  // Tapping a cluster pulls its sessions apart by zooming onto them; when no zoom could (one spot, or already as close as the map goes) they are listed.
  const openCluster = useCallback(
    (marker: ClusterMarker) => {
      const current = mapRef.current;
      const ids = marker.sessions.map((session) => session.id);
      if (!current || sameSpot(marker.sessions)) return open(ids);
      const bounds = new LngLatBounds();
      for (const session of marker.sessions) bounds.extend([session.lng, session.lat]);
      const { clientWidth: width, clientHeight: height } = current.getCanvas();
      const padding = fitPadding(width, height);
      const target = current.cameraForBounds(bounds, { padding, maxZoom: MAX_ZOOM });
      if (!target?.zoom || target.zoom < current.getZoom() + MIN_ZOOM_GAIN) return open(ids);
      setSelection(null);
      current.fitBounds(bounds, { padding, maxZoom: MAX_ZOOM, duration: reducedRef.current ? 0 : FIT_MS });
    },
    [open],
  );

  const chosen = useMemo(() => {
    if (!selection || selection.fitKey !== fitKey) return [];
    const byId = new Map(sessions.map((session) => [session.id, session]));
    return selection.ids.flatMap((id) => byId.get(id) ?? []);
  }, [selection, fitKey, sessions]);

  // Back to the marker the popup came from, or to the bubble that swallowed it since.
  const closePopup = () => {
    const [first] = chosen;
    setSelection(null);
    const key = first && markerOf.current.get(first.id);
    elements.current.get(key ?? "")?.element.querySelector("button")?.focus({ preventScroll: true });
  };
  useOverlayHistory(Boolean(map && selection && chosen.length > 0), closePopup);

  if (status === "error") {
    return (
      <div className="absolute inset-x-3 top-14 z-10">
        <ErrorState
          title="Mappa non disponibile"
          description="Il disegno della mappa non è partito."
          onRetry={() => {
            setStatus("loading");
            setAttempt((value) => value + 1);
          }}
        />
      </div>
    );
  }

  const [anchor] = chosen;
  return (
    <>
      {/* maplibre-gl.css is unlayered and sets position: relative on its container, which would beat the layered utilities here. */}
      <div className="absolute inset-0">
        <div ref={containerRef} role="group" aria-label="Mappa interattiva" className="size-full" />
      </div>
      {placed.map(({ key, element, marker }, index) =>
        createPortal(
          marker.kind === "cluster" ? (
            <ClusterBubble marker={marker} index={index} onOpen={openCluster} />
          ) : marker.session.author.is_me ? (
            <OwnPin marker={marker} index={index} onOpen={openPoint} />
          ) : (
            <AuthorPin marker={marker} index={index} onOpen={openPoint} />
          ),
          element,
          key,
        ),
      )}
      {map && anchor && selection && (
        <MapPopup key={selection.nonce} map={map} lng={anchor.lng} lat={anchor.lat} onClose={closePopup}>
          {chosen.length === 1 ? (
            <SessionPopup session={anchor} config={config} onClose={closePopup} />
          ) : (
            <SessionListPopup sessions={chosen} config={config} onClose={closePopup} />
          )}
        </MapPopup>
      )}
      {status === "ready" && (
        <div className="absolute top-14 right-3 z-10 flex flex-col gap-2">
          {canRecenter && (
            <button type="button" aria-label="Ricentra la mappa sui log" onClick={() => fit(true)} className={CONTROL}>
              <Icon name="locate" size={22} />
            </button>
          )}
          <button type="button" aria-label="Ingrandisci la mappa" onClick={() => zoomBy("in")} className={CONTROL}>
            <Icon name="plus" size={22} />
          </button>
          <button type="button" aria-label="Riduci la mappa" onClick={() => zoomBy("out")} className={CONTROL}>
            <Icon name="minus" size={22} />
          </button>
        </div>
      )}
    </>
  );
}
