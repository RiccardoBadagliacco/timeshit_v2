import type { RemindersIn } from "@/lib/api/types";

export type SwitchField = keyof RemindersIn;

export interface SwitchDef {
  field: SwitchField;
  title: string;
  description: string;
}

export const SWITCHES: readonly SwitchDef[] = [
  { field: "golden_hour", title: "Ora d’oro passata", description: "Alle 10:00, se oggi non hai ancora registrato" },
  {
    field: "water",
    title: "Bevi, campione",
    description: "Dalle 9 alle 21, ogni 2 ore: il bot ti scrive solo se sei indietro col ritmo della giornata",
  },
  { field: "overtake", title: "Sorpasso in classifica", description: "Quando qualcuno ti supera o ti si avvicina a meno di 1 kg" },
  { field: "sunday_bulletin", title: "Bollettino della domenica", description: "Il riepilogo della settimana alle 21:00" },
];

export function switchesOf(source: RemindersIn): RemindersIn {
  return {
    golden_hour: source.golden_hour,
    water: source.water,
    overtake: source.overtake,
    sunday_bulletin: source.sunday_bulletin,
  };
}
