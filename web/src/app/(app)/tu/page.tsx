import type { Metadata } from "next";
import { TuView } from "@/features/tu/components/TuView";

export const metadata: Metadata = { title: "Tu" };

export default function TuPage() {
  return <TuView />;
}
