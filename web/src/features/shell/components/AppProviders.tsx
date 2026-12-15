"use client";

import { useState, type ReactNode } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { ToastProvider } from "@/components/ui/ToastProvider";
import { AccessGate } from "@/features/access/components/AccessGate";
import { ThemeSync } from "@/lib/theme/ThemeSync";
import { createQueryClient } from "@/lib/queryClient";
import { TelegramBootstrap } from "@/lib/telegram/TelegramBootstrap";

interface AppProvidersProps {
  children: ReactNode;
}

export function AppProviders({ children }: AppProvidersProps) {
  const [queryClient] = useState(createQueryClient);
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeSync />
      <TelegramBootstrap />
      <ToastProvider>
        <AccessGate>{children}</AccessGate>
      </ToastProvider>
    </QueryClientProvider>
  );
}
