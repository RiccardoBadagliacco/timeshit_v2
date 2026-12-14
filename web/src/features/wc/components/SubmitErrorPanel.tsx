import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import type { SubmitErrorInfo } from "../lib/submitError";

interface SubmitErrorPanelProps {
  error: SubmitErrorInfo;
  pending: boolean;
  onRetry: () => void;
}

// The error toast already announces the failure; this panel keeps the message and the retry next to the button.
export function SubmitErrorPanel({ error, pending, onRetry }: SubmitErrorPanelProps) {
  return (
    <div
      data-error-kind={error.kind}
      className="flex animate-shake items-center gap-3 rounded-hud border-3 border-ink bg-danger px-3 py-2.5 text-ink shadow-danger"
    >
      <Icon name="alert" size={24} />
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <p className="m-0 font-display text-lead leading-tight">{error.title}</p>
        <p className="m-0 text-small font-bold">{error.description}</p>
      </div>
      {error.retryable && (
        <Button variant="light" disabled={pending} onClick={onRetry}>
          Riprova
        </Button>
      )}
    </div>
  );
}
