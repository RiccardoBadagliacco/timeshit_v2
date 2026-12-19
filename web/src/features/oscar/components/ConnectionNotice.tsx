import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import type { SocketPhase } from "../types";

interface ReplacedNoticeProps {
  what: string;
  onResume: () => void;
}

/** Another connection of the same user took the room (4409): this one stays closed until the user asks for it back. */
export function ReplacedNotice({ what, onResume }: ReplacedNoticeProps) {
  return (
    <EmptyState
      icon="alert"
      title="Sala aperta altrove"
      description={`Hai aperto ${what} da un altro dispositivo o da un'altra scheda, e questa connessione è stata chiusa.`}
    >
      <Button onClick={onResume}>Riprendi qui</Button>
    </EmptyState>
  );
}

export function DeniedNotice() {
  return (
    <EmptyState icon="lock" title="Solo per membri del gruppo" description="Questo account non può entrare nella serata." />
  );
}

/** Short text for the connection states worth telling while the page is otherwise usable. */
export function connectionNotice(phase: SocketPhase): string | null {
  if (phase === "reconnecting") return "Connessione persa, riconnetto…";
  if (phase === "connecting") return "Collegamento in corso…";
  return null;
}
