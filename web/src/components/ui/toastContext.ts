"use client";

import { createContext } from "react";

export type ToastSpec =
  | { variant: "xp"; amount: number }
  | { variant: "achievement"; title: string; description?: string }
  | { variant: "levelup"; level: number }
  | { variant: "success"; title: string; description?: string }
  | { variant: "error"; title: string; description?: string };

export type ToastVariant = ToastSpec["variant"];

export interface ToastApi {
  /** Returns the toast id, to pass to `dismiss` when it should go away before its timeout. */
  show: (toast: ToastSpec) => number;
  dismiss: (id: number) => void;
}

export const ToastContext = createContext<ToastApi | null>(null);
