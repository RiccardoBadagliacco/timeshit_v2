import { Button } from "./Button";
import { Icon } from "./Icon";

interface ToastCloseButtonProps {
  onClose: () => void;
}

export function ToastCloseButton({ onClose }: ToastCloseButtonProps) {
  return (
    <Button variant="light" size="icon" onClick={onClose} aria-label="Chiudi notifica" className="-my-1 shrink-0">
      <Icon name="close" size={18} strokeWidth={3} />
    </Button>
  );
}
