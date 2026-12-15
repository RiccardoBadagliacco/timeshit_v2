import Link from "next/link";
import { buttonStyles } from "@/components/ui/buttonStyles";
import { EmptyState } from "@/components/ui/EmptyState";
import { Screen } from "@/components/ui/Screen";

export function NotFoundScreen() {
  return (
    <Screen>
      <EmptyState icon="mappa" title="Pagina non trovata" description="Questa pagina non esiste.">
        <Link href="/wc/" className={buttonStyles("primary", "md")}>
          Torna al WC
        </Link>
      </EmptyState>
    </Screen>
  );
}
