import type { Metadata } from "next";
import { WcView } from "@/features/wc/components/WcView";

export const metadata: Metadata = { title: "WC" };

export default function WcPage() {
  return <WcView />;
}
