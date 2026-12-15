import { Icon } from "@/components/ui/Icon";
import { WALL_ICON_PATHS, wallIconKey } from "../lib/wallIcons";

interface WallIconProps {
  /** The icon key of a category or award, as the API sends it. */
  icon: string;
  size?: number;
  className?: string;
}

export function WallIcon({ icon, size = 22, className }: WallIconProps) {
  const key = wallIconKey(icon);
  return <Icon path={WALL_ICON_PATHS[key]} data-icon={key} size={size} className={className} />;
}
