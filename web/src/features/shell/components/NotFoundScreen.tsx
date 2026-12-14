import { ButtonLink } from "@/components/ui/ButtonLink";
import { EmptyState } from "@/components/ui/EmptyState";
import { Screen } from "@/components/ui/Screen";

export function NotFoundScreen() {
  return (
    <Screen>
      <EmptyState icon="mappa" title="Pagina non trovata" description="Questa pagina non esiste.">
        <ButtonLink href="/wc/">Torna al WC</ButtonLink>
      </EmptyState>
    </Screen>
  );
}
