import type { ProfileOut } from "@/lib/api/types";
import avatarHosts from "@/lib/avatarHosts.json";

// Same list as the img-src of the CSP (scripts/csp-hashes.mjs), same matching as a CSP host source:
// "*.host" is any subdomain of host (not host itself), anything else is that exact host.
export function isAvatarHost(hostname: string): boolean {
  return avatarHosts.some((pattern) =>
    pattern.startsWith("*.") ? hostname.endsWith(pattern.slice(1)) : hostname === pattern,
  );
}

// photo_url comes from Telegram through the API; only https URLs on Telegram hosts are ever loaded,
// so a crafted value can neither track the viewer nor run as a script/data URL.
export function safeAvatarUrl(photoUrl: string | null): string | null {
  if (!photoUrl) return null;
  try {
    const url = new URL(photoUrl);
    if (url.protocol !== "https:" || url.port || url.username || url.password) return null;
    return isAvatarHost(url.hostname) ? url.toString() : null;
  } catch {
    return null;
  }
}

export function displayName(profile: ProfileOut): string | null {
  if (profile.username) return `@${profile.username}`;
  return profile.first_name?.trim() || null;
}

export function avatarInitial(profile: ProfileOut): string | null {
  const source = (profile.username ?? profile.first_name ?? "").trim();
  const first = Array.from(source)[0];
  return first ? first.toUpperCase() : null;
}
