"use client";

import "maplibre-gl/dist/maplibre-gl.css";
import { LngLatBounds, Map as MapLibreMap, Marker, getVersion, setWorkerUrl } from "maplibre-gl";
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { ErrorState } from "@/components/ui/ErrorState";
import { Icon } from "@/components/ui/Icon";
import { getWebApp } from "@/lib/telegram/webapp";
import { useReducedMotion } from "@/lib/useReducedMotion";
import { fetchMapStyle, transformMapRequest } from "../lib/mapStyle";
import { buildMarkers, type BubbleMarker, type PinMarker, type Places } from "../lib/markers";
import { GroupBubble } from "./GroupBubble";
import { OwnPin } from "./OwnPin";

// The worker is a same-origin file (copied to public/ at build time): no blob: source in the CSP.
setWorkerUrl(`/maplibre-gl-worker.js?v=${getVersion()}`);

const DEFAULT_CENTER: [number, number] = [12.5, 42.2];
const DEFAULT_ZOOM = 4.4;
// A single spot, or a handful of close ones, are never blown up to street level.
const FIT_MAX_ZOOM = 15;
const MAX_ZOOM = 18;
const FIT_MS = 600;

// The canvas itself is focusable: say how to move it without a pointer.
const LOCALE = { "Map.Title": "Area della mappa: frecce per spostarsi, più e meno per lo zoom" };

type Status = "loading" | "ready" | "error";

interface Placed {
  key: string;
  element: HTMLElement;
}

interface PlacedPin extends Placed {
  marker: PinMarker;
}

interface PlacedBubble extends Placed {
  marker: BubbleMarker;
}

interface GeoCanvasProps {
  places: Places;
  /** Changes when the camera should frame the data again (season or scope); null while that data is not in yet. */
  fitKey: string | null;
  /** Whether there is anything to recentre on. */
  canRecenter: boolean;
}

export default function GeoCanvas({ places, fitKey, canRecenter }: GeoCanvasProps) {
  const reduced = useReducedMotion();
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const placesRef = useRef(places);
  const reducedRef = useRef(reduced);
  const elements = useRef(new Map<string, { marker: Marker; element: HTMLElement }>());
  const lastFit = useRef<string | null>(null);
  const [status, setStatus] = useState<Status>("loading");
  const [attempt, setAttempt] = useState(0);
  const [pins, setPins] = useState<PlacedPin[]>([]);
  const [bubbles, setBubbles] = useState<PlacedBubble[]>([]);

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
    const map = mapRef.current;
    if (!map) return;
    const next = buildMarkers(placesRef.current, ({ lng, lat }) => map.project([lng, lat]));
    const wanted = new Map<string, { lng: number; lat: number; layer: string }>();
    for (const pin of next.pins) wanted.set(pin.key, { lng: pin.lng, lat: pin.lat, layer: "z-10" });
    for (const bubble of next.bubbles) wanted.set(bubble.key, { lng: bubble.lng, lat: bubble.lat, layer: "z-0" });

    for (const [key, entry] of elements.current) {
      if (wanted.has(key)) continue;
      entry.marker.remove();
      elements.current.delete(key);
    }
    for (const [key, { lng, lat, layer }] of wanted) {
      const known = elements.current.get(key);
      if (known) {
        known.marker.setLngLat([lng, lat]);
        continue;
      }
      const element = document.createElement("div");
      element.className = layer;
      elements.current.set(key, { marker: new Marker({ element, anchor: "center" }).setLngLat([lng, lat]).addTo(map), element });
    }

    const placed = <T extends { key: string }>(markers: T[]) =>
      markers.flatMap((marker) => {
        const element = elements.current.get(marker.key)?.element;
        return element ? [{ key: marker.key, element, marker }] : [];
      });
    setPins(placed(next.pins));
    setBubbles(placed(next.bubbles));
  }, []);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    let disposed = false;
    let map: MapLibreMap | null = null;
    const registry = elements.current;
    lastFit.current = null;

    fetchMapStyle()
      .then((style) => {
        if (disposed) return;
        map = new MapLibreMap({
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
        map.touchZoomRotate.disableRotation();
        map.on("moveend", syncMarkers);
        map.on("resize", syncMarkers);
        mapRef.current = map;
        setStatus("ready");
      })
      .catch(() => {
        if (!disposed) setStatus("error");
      });

    return () => {
      disposed = true;
      mapRef.current = null;
      registry.clear();
      map?.remove();
      setPins([]);
      setBubbles([]);
    };
  }, [attempt, syncMarkers]);

  const fit = useCallback((animate: boolean) => {
    const map = mapRef.current;
    const { own, cells } = placesRef.current;
    if (!map || own.length + cells.length === 0) return;
    const bounds = new LngLatBounds();
    for (const point of own) bounds.extend([point.lng, point.lat]);
    for (const cell of cells) bounds.extend([cell.lng, cell.lat]);
    const { clientWidth: width, clientHeight: height } = map.getCanvas();
    // Clear of the chips at the top and of the scope toggle and attribution at the bottom, without ever outgrowing a small frame.
    map.fitBounds(bounds, {
      padding: {
        top: Math.min(72, height * 0.2),
        bottom: Math.min(120, height * 0.28),
        left: Math.min(56, width * 0.15),
        right: Math.min(56, width * 0.15),
      },
      maxZoom: FIT_MAX_ZOOM,
      duration: animate && !reducedRef.current ? FIT_MS : 0,
    });
  }, []);

  useEffect(() => {
    placesRef.current = places;
  }, [places]);

  // Frame first, then place the markers: they are merged by their distance on screen, so they need the final camera.
  useEffect(() => {
    if (status !== "ready" || fitKey === null || lastFit.current === fitKey) return;
    fit(lastFit.current !== null);
    lastFit.current = fitKey;
  }, [status, fitKey, fit]);

  useEffect(() => {
    if (status === "ready") syncMarkers();
  }, [places, status, syncMarkers]);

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

  return (
    <>
      {/* maplibre-gl.css is unlayered and sets position: relative on its container, which would beat the layered utilities here. */}
      <div className="absolute inset-0">
        <div ref={containerRef} role="group" aria-label="Mappa interattiva" className="size-full" />
      </div>
      {pins.map(({ key, element, marker }, index) => createPortal(<OwnPin marker={marker} index={index} />, element, key))}
      {bubbles.map(({ key, element, marker }, index) => createPortal(<GroupBubble marker={marker} index={index} />, element, key))}
      {status === "ready" && canRecenter && (
        <button
          type="button"
          aria-label="Ricentra la mappa sui log"
          onClick={() => fit(true)}
          className="press press-drop-3 absolute top-14 right-3 z-10 flex size-11 cursor-pointer items-center justify-center rounded-tile border-3 border-ink bg-cream text-ink shadow-press"
        >
          <Icon name="locate" size={22} />
        </button>
      )}
    </>
  );
}
