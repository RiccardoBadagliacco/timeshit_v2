from typing import Any

# Palette of the app (web/src/styles/globals.css); the map stays quiet so markers carry the screen.
BG = "#1c1a3d"
BG_DEEP = "#15132b"
BG_DOT = "#2b2859"
LINE = "#3d3980"
WATER = "#23407a"
PARK = "#24503f"
ROAD_MINOR = "#3d3980"
ROAD_MID = "#5651a8"
ROAD_MAJOR = "#7c76cc"
MUTE = "#b9b4e0"
DIM = "#8f8ab8"
IDLE = "#d9d5f5"
WATER_TEXT = "#7d9be0"

SOURCE = "openmaptiles"
REGULAR = ["Noto Sans Regular"]
BOLD = ["Noto Sans Bold"]
ITALIC = ["Noto Sans Italic"]

# Italian first, then the Latin transliteration, then whatever the place is called locally.
_NAME = ["coalesce", ["get", "name:it"], ["get", "name:latin"], ["get", "name"]]
_LINES = ["match", ["geometry-type"], ["LineString", "MultiLineString"], True, False]
_AREAS = ["match", ["geometry-type"], ["Polygon", "MultiPolygon"], True, False]
_POINTS = ["match", ["geometry-type"], ["Point", "MultiPoint"], True, False]


def _width(base: float, *stops: tuple[float, float]) -> list[Any]:
    return ["interpolate", ["exponential", base], ["zoom"], *[v for stop in stops for v in stop]]


def _layer(layer_id: str, kind: str, source_layer: str, **fields: Any) -> dict[str, Any]:
    return {"id": layer_id, "type": kind, "source": SOURCE, "source-layer": source_layer, **fields}


def _road(layer_id: str, classes: list[str], color: str, width: list[Any], **fields: Any):
    return _layer(
        layer_id,
        "line",
        "transportation",
        filter=["all", _LINES, ["match", ["get", "class"], classes, True, False]],
        layout={"line-cap": "round", "line-join": "round"},
        paint={"line-color": color, "line-width": width},
        **fields,
    )


def _place(
    layer_id: str, classes: list[str], size: Any, color: str, font: list[str], **fields: Any
):
    return _layer(
        layer_id,
        "symbol",
        "place",
        filter=["all", _POINTS, ["match", ["get", "class"], classes, True, False]],
        layout={
            "text-field": _NAME,
            "text-font": font,
            "text-size": size,
            "text-max-width": 8,
            "text-transform": "uppercase",
            "text-letter-spacing": 0.06,
        },
        paint={"text-color": color, "text-halo-color": BG_DEEP, "text-halo-width": 1.5},
        **fields,
    )


def _layers() -> list[dict[str, Any]]:
    return [
        {"id": "background", "type": "background", "paint": {"background-color": BG}},
        _layer(
            "landcover",
            "fill",
            "landcover",
            filter=["all", _AREAS, ["match", ["get", "class"], ["wood", "grass"], True, False]],
            paint={"fill-color": PARK, "fill-opacity": 0.5},
        ),
        _layer(
            "park",
            "fill",
            "landuse",
            filter=["all", _AREAS, ["match", ["get", "class"], ["park", "cemetery"], True, False]],
            paint={"fill-color": PARK, "fill-opacity": 0.8},
        ),
        _layer(
            "water",
            "fill",
            "water",
            filter=["all", _AREAS, ["!=", ["get", "brunnel"], "tunnel"]],
            paint={"fill-color": WATER},
        ),
        _layer(
            "waterway",
            "line",
            "waterway",
            filter=_LINES,
            paint={"line-color": WATER, "line-width": _width(1.3, (8, 0.6), (20, 6))},
        ),
        _layer(
            "building",
            "fill",
            "building",
            minzoom=13,
            filter=_AREAS,
            paint={"fill-color": BG_DOT, "fill-outline-color": LINE, "fill-opacity": 0.9},
        ),
        _layer(
            "boundary-region",
            "line",
            "boundary",
            minzoom=4,
            filter=["all", ["==", ["get", "admin_level"], 4], ["!=", ["get", "maritime"], 1]],
            layout={"line-join": "round"},
            paint={"line-color": ROAD_MID, "line-width": 1, "line-dasharray": [3, 3]},
        ),
        _layer(
            "boundary-country",
            "line",
            "boundary",
            filter=["all", ["==", ["get", "admin_level"], 2], ["!=", ["get", "maritime"], 1]],
            layout={"line-join": "round"},
            paint={
                "line-color": ROAD_MAJOR,
                "line-width": _width(1.2, (2, 0.8), (12, 2)),
                "line-dasharray": [4, 2],
            },
        ),
        _road(
            "road-path",
            ["path"],
            ROAD_MINOR,
            _width(1.2, (14, 0.6), (20, 4)),
            minzoom=14,
        ),
        _road(
            "road-minor",
            ["minor", "service", "track"],
            ROAD_MINOR,
            _width(1.5, (12, 0.6), (14, 1.6), (20, 16)),
            minzoom=12,
        ),
        _road(
            "road-major-casing",
            ["primary", "secondary", "tertiary", "trunk"],
            BG_DEEP,
            _width(1.3, (8, 1.5), (14, 5), (20, 24)),
            minzoom=10,
        ),
        _road(
            "road-major",
            ["primary", "secondary", "tertiary", "trunk"],
            ROAD_MID,
            _width(1.3, (8, 0.8), (14, 3.5), (20, 20)),
            minzoom=8,
        ),
        _road(
            "road-motorway-casing",
            ["motorway"],
            BG_DEEP,
            _width(1.4, (6, 1.5), (14, 6), (20, 30)),
            minzoom=8,
        ),
        _road(
            "road-motorway",
            ["motorway"],
            ROAD_MAJOR,
            _width(1.4, (4, 0.8), (14, 4), (20, 26)),
            minzoom=4,
        ),
        _layer(
            "railway",
            "line",
            "transportation",
            minzoom=13,
            filter=["all", _LINES, ["==", ["get", "class"], "rail"]],
            paint={"line-color": LINE, "line-width": 1.5, "line-dasharray": [3, 3]},
        ),
        _layer(
            "water-name",
            "symbol",
            "water_name",
            filter=_LINES,
            layout={
                "symbol-placement": "line",
                "text-field": _NAME,
                "text-font": ITALIC,
                "text-size": 11,
            },
            paint={"text-color": WATER_TEXT, "text-halo-color": BG_DEEP, "text-halo-width": 1},
        ),
        _layer(
            "road-name",
            "symbol",
            "transportation_name",
            minzoom=14,
            filter=_LINES,
            layout={
                "symbol-placement": "line",
                "text-field": _NAME,
                "text-font": REGULAR,
                "text-size": 11,
                "text-max-angle": 30,
            },
            paint={"text-color": MUTE, "text-halo-color": BG_DEEP, "text-halo-width": 1.5},
        ),
        _place(
            "place-small",
            ["hamlet", "isolated_dwelling", "neighbourhood"],
            10,
            DIM,
            REGULAR,
            minzoom=13,
            maxzoom=16,
        ),
        _place("place-suburb", ["suburb"], 10, DIM, REGULAR, minzoom=11, maxzoom=16),
        _place("place-village", ["village"], 11, MUTE, REGULAR, minzoom=9, maxzoom=15),
        _place("place-town", ["town"], 12, MUTE, BOLD, minzoom=7, maxzoom=15),
        _place("place-city", ["city"], _width(1.2, (4, 11), (12, 15)), IDLE, BOLD, maxzoom=15),
        _place("place-state", ["state"], 10, DIM, REGULAR, minzoom=4, maxzoom=8),
        _place("place-country", ["country"], _width(1.4, (1, 10), (4, 13)), IDLE, BOLD, maxzoom=7),
    ]


def build_style(public_base: str) -> dict[str, Any]:
    """MapLibre style whose every URL points back at this API, reached as `public_base`."""
    return {
        "version": 8,
        "name": "Timeshit",
        "sources": {
            SOURCE: {
                "type": "vector",
                "tiles": [f"{public_base}/maps/tiles/{{z}}/{{x}}/{{y}}.pbf"],
                "minzoom": 0,
                "maxzoom": 14,
            }
        },
        "glyphs": f"{public_base}/maps/fonts/{{fontstack}}/{{range}}.pbf",
        "layers": _layers(),
    }
