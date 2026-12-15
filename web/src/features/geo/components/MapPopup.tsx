"use client";

import { Popup, type Map as MapLibreMap, type MapMouseEvent } from "maplibre-gl";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import "./geoPopup.css";

// Clear of the marker it belongs to (a marker is at most 64 px tall).
const OFFSET = 30;
const WIDTH = "none";
// Keeps the card clear of the chips at the top and of the scope toggle and attribution at the bottom.
const PADDING = { top: 56, bottom: 130, left: 8, right: 8 };

interface MapPopupProps {
  map: MapLibreMap;
  lng: number;
  lat: number;
  /** The popup was dismissed: Escape or a tap on the map. */
  onClose: () => void;
  /** The card; its root has role="dialog" and tabIndex={-1}, so it can take focus. */
  children: ReactNode;
}

/** A MapLibre popup whose content is React: the card is rendered into a detached node the popup then adopts. */
export function MapPopup({ map, lng, lat, onClose, children }: MapPopupProps) {
  const [content] = useState(() => document.createElement("div"));
  const closeRef = useRef(onClose);

  useEffect(() => {
    closeRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    const dismissed = () => closeRef.current();
    const popup = new Popup({
      className: "geo-popup",
      closeButton: false,
      closeOnClick: false,
      focusAfterOpen: false,
      maxWidth: WIDTH,
      offset: OFFSET,
      padding: PADDING,
    });
    popup.setLngLat([lng, lat]).setDOMContent(content).addTo(map);
    content.querySelector<HTMLElement>('[role="dialog"]')?.focus({ preventScroll: true });

    // The map's own closeOnClick would also take the very tap that opened the popup: React handles a marker's click
    // first (it listens on the marker), then the click reaches the map. A tap on a marker opens or swaps, it never dismisses.
    const onMapClick = (event: MapMouseEvent) => {
      if (event.originalEvent.target instanceof Element && event.originalEvent.target.closest(".maplibregl-marker")) return;
      dismissed();
    };
    map.on("click", onMapClick);

    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.stopPropagation();
      dismissed();
    };
    document.addEventListener("keydown", onKey, true);

    return () => {
      document.removeEventListener("keydown", onKey, true);
      map.off("click", onMapClick);
      popup.remove();
    };
  }, [map, content, lng, lat]);

  return createPortal(children, content);
}
