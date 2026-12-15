import type { Metadata } from "next";
import { GeoView } from "@/features/geo/components/GeoView";

export const metadata: Metadata = { title: "Mappa" };

export default function MappaPage() {
  return <GeoView />;
}
