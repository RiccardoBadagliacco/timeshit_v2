import type { Metadata } from "next";
import { CamView } from "@/features/oscar/components/CamView";

export const metadata: Metadata = { title: "Camera · La Notte dei Premi" };

export default function OscarCamPage() {
  return <CamView />;
}
