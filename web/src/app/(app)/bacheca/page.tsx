import type { Metadata } from "next";
import { BachecaView } from "@/features/bacheca/components/BachecaView";

export const metadata: Metadata = { title: "Bacheca" };

export default function BachecaPage() {
  return <BachecaView />;
}
