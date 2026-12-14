export type InstallPlatform = "android" | "ios" | "other";

interface PlatformSignals {
  userAgent: string;
  platform: string;
  maxTouchPoints: number;
}

// iPadOS 13+ asks for the desktop site and reports itself as a Mac: the touch points give it away.
export function detectPlatform({ userAgent, platform, maxTouchPoints }: PlatformSignals): InstallPlatform {
  if (/iPhone|iPad|iPod/.test(userAgent)) return "ios";
  if (platform === "MacIntel" && maxTouchPoints > 1) return "ios";
  if (/Android/.test(userAgent)) return "android";
  return "other";
}
