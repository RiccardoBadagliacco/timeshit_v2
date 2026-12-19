import type { Metadata } from "next";
import { TvView } from "@/features/oscar/components/TvView";

export const metadata: Metadata = { title: "TV · La Notte dei Premi" };

export default function OscarTvPage() {
  return <TvView />;
}
