import type { Ref } from "react";
import { cn } from "@/lib/cn";
import { STEP_TITLES, type Choice, type StepKey } from "../lib/choices";
import { glyphFor } from "../lib/glyphs";
import { ChoiceTile } from "./ChoiceTile";

const COLUMNS: Record<StepKey, string> = {
  consistency: "grid-cols-4",
  size: "grid-cols-4",
  shape: "grid-cols-3",
  location: "grid-cols-3",
};

interface StepGroupProps {
  step: StepKey;
  number: number;
  choices: readonly Choice[];
  value: string | null;
  disabled: boolean;
  headingRef: Ref<HTMLHeadingElement>;
  onPick: (step: StepKey, code: string) => void;
}

export function StepGroup({ step, number, choices, value, disabled, headingRef, onPick }: StepGroupProps) {
  const headingId = `wc-step-${step}`;
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-2.5">
      <h2 id={headingId} ref={headingRef} tabIndex={-1} className="m-0 font-display text-name leading-tight">
        <span className="text-accent">{number}</span> {STEP_TITLES[step]}
      </h2>
      <div role="radiogroup" aria-labelledby={headingId} aria-required="true" className={cn("grid gap-2", COLUMNS[step])}>
        {choices.map((choice, index) => (
          <ChoiceTile
            key={choice.code}
            name={`wc-${step}`}
            code={choice.code}
            label={choice.label}
            glyph={glyphFor(step, choice.code, index)}
            checked={value === choice.code}
            disabled={disabled}
            index={index}
            alignEnd={step === "size"}
            onPick={(code) => onPick(step, code)}
          />
        ))}
      </div>
    </section>
  );
}
