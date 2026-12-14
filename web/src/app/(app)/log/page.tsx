import type { Metadata } from "next";
import { LogView } from "@/features/log/components/LogView";

export const metadata: Metadata = { title: "Diario" };

export default function LogPage() {
  return <LogView />;
}
