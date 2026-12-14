import type { Ref } from "react";
import { TAGS } from "../lib/tags";
import { HOME_LOCATION } from "../lib/choices";
import type { Draft, GeoFix } from "../lib/draft";
import type { GeoStatus } from "../hooks/useGeolocation";
import { GeoControl } from "./GeoControl";
import { NoteField } from "./NoteField";
import { StopwatchButton } from "./StopwatchButton";
import { TagToggle } from "./TagToggle";

interface DetailsSectionProps {
  draft: Draft;
  disabled: boolean;
  headingRef: Ref<HTMLHeadingElement>;
  stopwatch: { seconds: number; running: boolean; start: () => void; stop: () => void };
  geo: { status: GeoStatus; fix: GeoFix | null; ask: () => void; clear: () => void };
  onNote: (note: string) => void;
  onPrivate: (value: boolean) => void;
  onToggleTag: (slug: string) => void;
}

export function DetailsSection({ draft, disabled, headingRef, stopwatch, geo, onNote, onPrivate, onToggleTag }: DetailsSectionProps) {
  return (
    <section
      aria-labelledby="wc-step-details"
      className="flex flex-col gap-3 rounded-link border-2 border-line bg-surface p-3.5"
    >
      <div className="flex items-center justify-between gap-2.5">
        <h2 id="wc-step-details" ref={headingRef} tabIndex={-1} className="m-0 font-display text-name leading-tight">
          <span className="text-sun">5</span> Dettagli <span className="font-sans text-small font-black text-mute">facoltativi</span>
        </h2>
        <StopwatchButton
          seconds={stopwatch.seconds}
          running={stopwatch.running}
          disabled={disabled}
          onStart={stopwatch.start}
          onStop={stopwatch.stop}
        />
      </div>
      <div role="group" aria-label="Etichette" className="flex flex-wrap gap-1.5">
        {TAGS.map((tag) => (
          <TagToggle
            key={tag.slug}
            label={tag.label}
            pressed={draft.tags.includes(tag.slug)}
            disabled={disabled}
            onToggle={() => onToggleTag(tag.slug)}
          />
        ))}
      </div>
      <NoteField note={draft.note} notePrivate={draft.notePrivate} disabled={disabled} onNote={onNote} onPrivate={onPrivate} />
      <GeoControl
        status={geo.status}
        fix={geo.fix}
        atHome={draft.location === HOME_LOCATION}
        disabled={disabled}
        onAsk={geo.ask}
        onClear={geo.clear}
      />
    </section>
  );
}
