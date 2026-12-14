import { cn } from "@/lib/cn";

interface TagToggleProps {
  label: string;
  pressed: boolean;
  disabled: boolean;
  onToggle: () => void;
}

export function TagToggle({ label, pressed, disabled, onToggle }: TagToggleProps) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      disabled={disabled}
      onClick={onToggle}
      className={cn(
        "press min-h-11 cursor-pointer rounded-pill border-2 px-3 text-body font-black disabled:cursor-not-allowed disabled:opacity-60",
        pressed ? "border-ink bg-sun text-ink" : "border-line bg-transparent text-cream",
      )}
    >
      {label}
    </button>
  );
}
