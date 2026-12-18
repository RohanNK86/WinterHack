"use client";

// MapLibre GL on Amazon Location Maps (API key, no third-party map provider). Without a key, or if
// the style is refused, it falls back to a plain background and still draws every overlay.

import { useEffect, useRef, useState } from "react";
import type {
  GeoJSONSource,
  Map as MlMap,
  StyleSpecification,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { config } from "@/lib/config";
import { circle, type LonLat } from "@/lib/geo";

export interface MapViewProps {
  home?: LonLat;
  /** Usual walking loop; drawn as the 40 m corridor line. */
  corridor?: LonLat[];
  /** Where he has walked (simulator trace). */
  path?: LonLat[];
  papa?: LonLat | null;
  routeHome?: LonLat[] | null;
  className?: string;
  label?: string;
}

const BLANK: StyleSpecification = {
  version: 8,
  sources: {},
  layers: [
    { id: "bg", type: "background", paint: { "background-color": "#e9eddf" } },
  ],
};

const styleUrl = () =>
  `https://maps.geo.${config.region}.amazonaws.com/v2/styles/Standard/descriptor?color-scheme=Light&variant=Default&key=${encodeURIComponent(config.mapsApiKey)}`;

type FC = GeoJSON.FeatureCollection;
const fc = (features: GeoJSON.Feature[]): FC => ({
  type: "FeatureCollection",
  features,
});
const line = (
  coords: LonLat[] | null | undefined,
  kind: string,
): GeoJSON.Feature[] =>
  coords && coords.length > 1
    ? [
        {
          type: "Feature",
          properties: { kind },
          geometry: { type: "LineString", coordinates: coords },
        },
      ]
    : [];
const pt = (c: LonLat | null | undefined, kind: string): GeoJSON.Feature[] =>
  c
    ? [
        {
          type: "Feature",
          properties: { kind },
          geometry: { type: "Point", coordinates: c },
        },
      ]
    : [];

function overlays(p: MapViewProps) {
  return {
    areas: fc(
      p.home
        ? [
            {
              type: "Feature",
              properties: { kind: "home" },
              geometry: { type: "Polygon", coordinates: [circle(p.home, 60)] },
            },
          ]
        : [],
    ),
    lines: fc([
      ...line(p.corridor ? [...p.corridor, p.corridor[0]] : null, "corridor"),
      ...line(p.routeHome, "route"),
      ...line(p.path, "path"),
    ]),
    points: fc([...pt(p.home, "home"), ...pt(p.papa, "papa")]),
  };
}

function addLayers(m: MlMap, p: MapViewProps, fitted: { current: boolean }) {
  const o = overlays(p);
  for (const [id, data] of Object.entries(o))
    if (!m.getSource(id)) m.addSource(id, { type: "geojson", data });
  const add = (layer: Parameters<MlMap["addLayer"]>[0]) =>
    !m.getLayer(layer.id) && m.addLayer(layer);
  add({
    id: "home-area",
    type: "fill",
    source: "areas",
    paint: { "fill-color": "#2f7a4f", "fill-opacity": 0.15 },
  });
  add({
    id: "corridor",
    type: "line",
    source: "lines",
    filter: ["==", ["get", "kind"], "corridor"],
    paint: {
      "line-color": "#2f7a4f",
      "line-opacity": 0.25,
      "line-width": [
        "interpolate",
        ["exponential", 2],
        ["zoom"],
        12,
        3,
        18,
        120,
      ],
    },
  });
  add({
    id: "route",
    type: "line",
    source: "lines",
    filter: ["==", ["get", "kind"], "route"],
    paint: {
      "line-color": "#233047",
      "line-width": 5,
      "line-dasharray": [1.5, 1],
    },
  });
  add({
    id: "path",
    type: "line",
    source: "lines",
    filter: ["==", ["get", "kind"], "path"],
    paint: { "line-color": "#c2621a", "line-width": 4 },
  });
  add({
    id: "points",
    type: "circle",
    source: "points",
    paint: {
      "circle-radius": ["match", ["get", "kind"], "papa", 10, 7],
      "circle-color": ["match", ["get", "kind"], "papa", "#b3261e", "#2f7a4f"],
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": 3,
    },
  });
  update(m, p, fitted);
}

function update(m: MlMap, p: MapViewProps, fitted: { current: boolean }) {
  const o = overlays(p);
  for (const [id, data] of Object.entries(o))
    (m.getSource(id) as GeoJSONSource | undefined)?.setData(data);
  const all: LonLat[] = [
    ...(p.corridor ?? []),
    ...(p.routeHome ?? []),
    ...(p.path ?? []),
    ...(p.home ? [p.home] : []),
    ...(p.papa ? [p.papa] : []),
  ];
  if (all.length === 0) return;
  if (!fitted.current || (p.papa && !m.getBounds().contains(p.papa))) {
    const lons = all.map((c) => c[0]);
    const lats = all.map((c) => c[1]);
    m.fitBounds(
      [
        [Math.min(...lons), Math.min(...lats)],
        [Math.max(...lons), Math.max(...lats)],
      ],
      { padding: 40, maxZoom: 17, duration: fitted.current ? 600 : 0 },
    );
    fitted.current = true;
  }
}

export default function MapView(props: MapViewProps) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<MlMap | null>(null);
  const latest = useRef(props);
  const fitted = useRef(false);
  const [plain, setPlain] = useState(!config.mapsApiKey);

  useEffect(() => {
    latest.current = props;
  });

  useEffect(() => {
    let cancelled = false;
    let m: MlMap | null = null;
    let resizeObserver: ResizeObserver | null = null;
    (async () => {
      const ml = await import("maplibre-gl");
      if (cancelled || !el.current) return;
      const start = props.papa ?? props.home ?? [80.9462, 26.8467];
      m = new ml.Map({
        container: el.current,
        style: config.mapsApiKey ? styleUrl() : BLANK,
        center: start,
        zoom: 15,
        attributionControl: { compact: true },
      });
      map.current = m;
      resizeObserver = new ResizeObserver(() => {
        if (!m || cancelled) return;
        fitted.current = false;
        m.resize();
        if (m.isStyleLoaded()) {
          update(m, latest.current, fitted);
        }
      });
      resizeObserver.observe(el.current);
      m.addControl(
        new ml.NavigationControl({ showCompass: false }),
        "top-right",
      );
      let fellBack = !config.mapsApiKey;
      m.on("error", (e) => {
        // Style refused (bad key / missing permission): keep working on a plain background.
        if (!fellBack && !m?.isStyleLoaded()) {
          fellBack = true;
          setPlain(true);
          console.warn(
            "Amazon Location map style failed; using plain background",
            e.error,
          );
          m?.setStyle(BLANK);
        }
      });
      m.on("style.load", () => {
        fitted.current = false;
        addLayers(m!, latest.current, fitted);
      });
      // An inline style can finish loading before the listener above is attached.
      m.on("load", () => {
        fitted.current = false;
        addLayers(m!, latest.current, fitted);
      });
      if (m.isStyleLoaded()) addLayers(m, latest.current, fitted);
    })();
    return () => {
      cancelled = true;
      resizeObserver?.disconnect();
      m?.remove();
      map.current = null;
      fitted.current = false;
    };
    // Create the map once; data changes are applied below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const m = map.current;
    if (m && m.isStyleLoaded()) update(m, latest.current, fitted);
  });

  return (
    <div
      className={`map-frame relative overflow-hidden rounded-2xl ${props.className ?? "h-80"}`}
    >
      <div
        ref={el}
        className="h-full w-full"
        aria-label={props.label ?? "Map"}
        role="img"
      />
      {plain && (
        <div className="map-placeholder-label pointer-events-none absolute bottom-3 left-3 rounded-lg px-3 py-2">
          Route view · street map unavailable
        </div>
      )}
    </div>
  );
}
