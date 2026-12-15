export type TelegramColorScheme = "light" | "dark";

export type TelegramThemeParams = Readonly<Partial<Record<string, string>>>;

export interface TelegramBackButton {
  show(): void;
  hide(): void;
  onClick(callback: () => void): void;
  offClick(callback: () => void): void;
}

export type HapticImpact = "light" | "medium" | "heavy" | "rigid" | "soft";
export type HapticNotification = "error" | "success" | "warning";

export interface TelegramHapticFeedback {
  impactOccurred(style: HapticImpact): void;
  notificationOccurred(type: HapticNotification): void;
  selectionChanged(): void;
}

export type TelegramEventName = "themeChanged";

export interface TelegramWebApp {
  readonly initData: string;
  /** "android", "ios", "tdesktop", ... */
  readonly platform?: string;
  readonly colorScheme: TelegramColorScheme;
  readonly themeParams: TelegramThemeParams;
  readonly BackButton: TelegramBackButton;
  readonly HapticFeedback: TelegramHapticFeedback;
  ready(): void;
  expand(): void;
  /** Bot API 7.7+: without it a downward drag on a map minimizes the Mini App. */
  disableVerticalSwipes?(): void;
  enableVerticalSwipes?(): void;
  isVersionAtLeast(version: string): boolean;
  setHeaderColor(color: string): void;
  setBackgroundColor(color: string): void;
  /** Opens the link in the system browser; `try_browser` (Bot API 7.6+) names the preferred one. */
  openLink(url: string, options?: { try_browser?: string }): void;
  onEvent(event: TelegramEventName, callback: () => void): void;
  offEvent(event: TelegramEventName, callback: () => void): void;
}

export interface TelegramLoginOptions {
  bot_id: number;
  request_access?: boolean;
}

/** `false` when the popup was closed or Telegram refused, otherwise the signed user fields. */
export type TelegramLoginResult = false | Record<string, unknown>;

export interface TelegramLoginApi {
  auth(options: TelegramLoginOptions, callback: (result: TelegramLoginResult) => void): void;
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp; Login?: TelegramLoginApi };
  }
}
