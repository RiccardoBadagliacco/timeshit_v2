"use client";

import { useCallback, useMemo, useRef, useState, type ReactNode } from "react";
import { ToastViewport, type ToastEntry } from "./ToastViewport";
import { ToastContext, type ToastApi, type ToastSpec } from "./toastContext";

const MAX_VISIBLE = 3;

interface ToastProviderProps {
  children: ReactNode;
}

export function ToastProvider({ children }: ToastProviderProps) {
  const [toasts, setToasts] = useState<readonly ToastEntry[]>([]);
  const lastId = useRef(0);

  const show = useCallback((spec: ToastSpec) => {
    lastId.current += 1;
    const id = lastId.current;
    setToasts((current) => [...current, { id, spec, leaving: false }].slice(-MAX_VISIBLE));
    return id;
  }, []);

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.map((toast) => (toast.id === id ? { ...toast, leaving: true } : toast)));
  }, []);

  const remove = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const api = useMemo<ToastApi>(() => ({ show, dismiss }), [show, dismiss]);

  return (
    <ToastContext.Provider value={api}>
      {children}
      <ToastViewport toasts={toasts} onDismiss={dismiss} onRemove={remove} />
    </ToastContext.Provider>
  );
}
