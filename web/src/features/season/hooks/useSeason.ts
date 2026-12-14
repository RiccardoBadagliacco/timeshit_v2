"use client";

import { useContext } from "react";
import { SeasonContext } from "../SeasonContext";
import type { SeasonContextValue } from "../types";

export function useSeason(): SeasonContextValue {
  const value = useContext(SeasonContext);
  if (value === null) throw new Error("useSeason must be used inside <SeasonProvider>");
  return value;
}
