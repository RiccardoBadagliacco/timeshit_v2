"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Screen } from "@/components/ui/Screen";
import { Loader } from "@/components/ui/Loader";

const HOME = "/wc/";

// Keeps the query string so a shared /?season=YYYY link lands on the right season.
export function RedirectToHome() {
  const router = useRouter();
  useEffect(() => {
    router.replace(`${HOME}${window.location.search}`);
  }, [router]);

  return (
    <Screen>
      <Loader label="Apertura di Timeshit" />
      <noscript>
        <a href={HOME}>Apri Timeshit</a>
      </noscript>
    </Screen>
  );
}
