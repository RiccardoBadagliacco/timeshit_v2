import type { components } from "@contracts/schema";

type Schemas = components["schemas"];

export type AchievementsOut = Schemas["AchievementsOut"];
export type AchievementOut = Schemas["AchievementOut"];
export type TargetOut = Schemas["TargetOut"];
export type CounterOut = Schemas["CounterOut"];
export type AchievementCategory = AchievementOut["category"];
