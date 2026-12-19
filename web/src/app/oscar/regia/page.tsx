import type { Metadata } from "next";
import { RegiaView } from "@/features/oscar/components/RegiaView";

export const metadata: Metadata = { title: "Regia · La Notte dei Premi" };

export default function OscarRegiaPage() {
  return <RegiaView />;
}
