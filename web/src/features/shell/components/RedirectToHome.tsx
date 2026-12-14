"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Screen } from "@/components/ui/Screen";
import { Skeleton } from "@/components/ui/Skeleton";

const HOME = "/wc/";

// Keeps the query string so a shared /?season=YYYY link lands on the right season.
export function RedirectToHome() {
  const router = useRouter();
  useEffect(() => {
    router.replace(`${HOME}${window.location.search}`);
  }, [router]);

  return (
    <Screen>
      <Skeleton className="h-40 w-full rounded-card" />
      <noscript>
        <a href={HOME}>Apri PoopLog</a>
      </noscript>
    </Screen>
  );
}
