"use client";

import { useState, type ReactNode } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { AccessGate } from "@/features/access/components/AccessGate";
import { createQueryClient } from "@/lib/queryClient";
import { TelegramBootstrap } from "@/lib/telegram/TelegramBootstrap";

interface AppProvidersProps {
  children: ReactNode;
}

export function AppProviders({ children }: AppProvidersProps) {
  const [queryClient] = useState(createQueryClient);
  return (
    <QueryClientProvider client={queryClient}>
      <TelegramBootstrap />
      <AccessGate>{children}</AccessGate>
    </QueryClientProvider>
  );
}
