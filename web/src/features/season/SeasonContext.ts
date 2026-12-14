"use client";

import { createContext } from "react";
import type { SeasonContextValue } from "./types";

export const SeasonContext = createContext<SeasonContextValue | null>(null);
