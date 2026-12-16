import { cn } from "@/lib/cn";
import { ICON_PATHS, type IconName } from "./iconPaths";

type IconSource = { name: IconName } | { path: string };

type IconProps = IconSource & {
  size?: number;
  strokeWidth?: number;
  className?: string;
  /** Provide only when the icon carries meaning on its own; decorative icons stay hidden from assistive tech. */
  label?: string;
  "data-icon"?: string;
};

export function Icon(props: IconProps) {
  const { size = 24, strokeWidth = 2.2, className, label } = props;
  const path = "path" in props ? props.path : ICON_PATHS[props.name];
  return (
    <svg
      viewBox="0 0 24 24"
      width={size}
      height={size}
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={cn("shrink-0", className)}
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      data-icon={props["data-icon"]}
    >
      <path d={path} />
    </svg>
  );
}
