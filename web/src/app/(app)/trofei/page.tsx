import type { Metadata } from "next";
import { TrofeiView } from "@/features/trofei/components/TrofeiView";

export const metadata: Metadata = { title: "Trofei" };

export default function TrofeiPage() {
  return <TrofeiView />;
}
