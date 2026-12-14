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

export interface TelegramWebApp {
  readonly initData: string;
  readonly colorScheme: TelegramColorScheme;
  readonly themeParams: TelegramThemeParams;
  readonly BackButton: TelegramBackButton;
  readonly HapticFeedback: TelegramHapticFeedback;
  ready(): void;
  expand(): void;
  isVersionAtLeast(version: string): boolean;
  setHeaderColor(color: string): void;
  setBackgroundColor(color: string): void;
  onEvent(event: "themeChanged", callback: () => void): void;
  offEvent(event: "themeChanged", callback: () => void): void;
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
