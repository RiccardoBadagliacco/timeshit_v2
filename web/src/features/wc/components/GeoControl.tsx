import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import type { GeoStatus } from "../hooks/useGeolocation";
import type { GeoFix } from "../lib/draft";

interface GeoControlProps {
  status: GeoStatus;
  fix: GeoFix | null;
  atHome: boolean;
  disabled: boolean;
  onAsk: () => void;
  onClear: () => void;
}

function message(status: GeoStatus, fix: GeoFix | null, atHome: boolean): string {
  if (atHome) {
    return fix
      ? "Sei a casa: la posizione allegata non verrà inviata."
      : "A casa la posizione non si salva mai.";
  }
  switch (status) {
    case "attached":
      return fix ? `Posizione allegata (precisione ${Math.round(fix.accuracy)} m).` : "";
    case "asking":
      return "Cerco la posizione…";
    case "denied":
      return "Permesso negato: la seduta parte senza posizione.";
    case "unavailable":
      return "Posizione non disponibile su questo dispositivo.";
    case "idle":
      return "Facoltativa: serve solo per la mappa e i trofei in giro per il mondo.";
  }
}

export function GeoControl({ status, fix, atHome, disabled, onAsk, onClear }: GeoControlProps) {
  return (
    <div className="flex flex-col gap-2">
      <p aria-live="polite" className="m-0 flex items-start gap-1.5 text-small font-bold text-mute">
        <Icon name="mappa" size={16} className="mt-px" />
        {message(status, fix, atHome)}
      </p>
      {fix ? (
        <Button variant="inset" disabled={disabled} onClick={onClear} className="self-start">
          Rimuovi posizione
        </Button>
      ) : (
        !atHome && (
          <Button variant="inset" disabled={disabled || status === "asking"} onClick={onAsk} className="self-start">
            Aggiungi posizione
          </Button>
        )
      )}
    </div>
  );
}
