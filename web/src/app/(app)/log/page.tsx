import type { Metadata } from "next";
import { LogView } from "@/features/log/components/LogView";

export const metadata: Metadata = { title: "Calendario" };

export default function LogPage() {
  return <LogView />;
}
