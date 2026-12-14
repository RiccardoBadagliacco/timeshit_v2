import type { Metadata } from "next";
import { MagicLoginView } from "@/features/auth/components/MagicLoginView";

export const metadata: Metadata = { title: "Accesso", referrer: "no-referrer" };

export default function MagicLoginPage() {
  return <MagicLoginView />;
}
