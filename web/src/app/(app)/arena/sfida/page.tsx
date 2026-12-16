import type { Metadata } from "next";
import { SfidaView } from "@/features/challenge/components/SfidaView";

export const metadata: Metadata = { title: "Sfida" };

export default function SfidaPage() {
  return <SfidaView />;
}
