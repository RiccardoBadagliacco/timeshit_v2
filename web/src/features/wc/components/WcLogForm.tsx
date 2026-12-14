"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { ErrorState } from "@/components/ui/ErrorState";
import { useConfig } from "@/features/config/hooks/useConfig";
import type { EntryCreate } from "@/lib/api/types";
import { useDraft } from "../hooks/useDraft";
import { useGeolocation } from "../hooks/useGeolocation";
import { useLastEntry } from "../hooks/useLastEntry";
import { useStopwatch } from "../hooks/useStopwatch";
import { STEP_ORDER, choicesOf, type StepKey } from "../lib/choices";
import { buildEntry, picksOf, stepsDone } from "../lib/draft";
import type { SubmitErrorInfo } from "../lib/submitError";
import { DetailsSection } from "./DetailsSection";
import { LastSessionCard } from "./LastSessionCard";
import { LastSessionSkeleton } from "./LastSessionSkeleton";
import { StepGroup } from "./StepGroup";
import { StepsSkeleton } from "./StepsSkeleton";
import { SubmitBar } from "./SubmitBar";

type HeadingKey = StepKey | "details";

interface WcLogFormProps {
  season: number;
  writable: boolean;
  /** After "Un'altra" the keyboard lands on the first step instead of the top of the page. */
  focusOnMount: boolean;
  pending: boolean;
  error: SubmitErrorInfo | null;
  onSubmit: (body: EntryCreate) => void;
}

export function WcLogForm({ season, writable, focusOnMount, pending, error, onSubmit }: WcLogFormProps) {
  const config = useConfig(season);
  const last = useLastEntry(season, writable);
  const { draft, pick, applyPicks, setNote, setNotePrivate, toggleTag } = useDraft();
  const geo = useGeolocation();
  const stopwatch = useStopwatch();
  const [now] = useState(() => Date.now());
  const headings = useRef<Partial<Record<HeadingKey, HTMLHeadingElement | null>>>({});
  const viaPointer = useRef(false);
  const disabled = !writable || pending;
  const configLoaded = config.data !== undefined;

  const headingRef = useCallback(
    (key: HeadingKey) => (element: HTMLHeadingElement | null) => {
      headings.current[key] = element;
    },
    [],
  );

  useEffect(() => {
    if (focusOnMount && configLoaded) headings.current.consistency?.focus();
  }, [focusOnMount, configLoaded]);

  // Native radios fire onChange on arrow keys too: moving focus then would pull a keyboard user out of the group they are arrowing in.
  function handlePick(step: StepKey, code: string) {
    const firstAnswer = draft[step] === null;
    pick(step, code);
    if (!firstAnswer || !viaPointer.current) return;
    const next = STEP_ORDER[STEP_ORDER.indexOf(step) + 1] ?? "details";
    headings.current[next]?.focus();
  }

  function send() {
    if (!writable) return;
    const duration = stopwatch.running ? stopwatch.stop() : stopwatch.seconds;
    const body = buildEntry(draft, geo.fix, duration);
    if (body) onSubmit(body);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    send();
  }

  let lastCard = null;
  if (writable && last.data) {
    const entry = last.data;
    lastCard = (
      <LastSessionCard
        entry={entry}
        config={config.data}
        picks={draft}
        now={now}
        onRepeat={() => applyPicks(picksOf(entry))}
      />
    );
  } else if (writable && last.isPending) {
    lastCard = <LastSessionSkeleton />;
  } else if (writable && last.isError) {
    lastCard = <ErrorState compact title="Ultima seduta non disponibile" onRetry={() => void last.refetch()} />;
  }

  let steps = null;
  if (config.data) {
    const data = config.data;
    steps = STEP_ORDER.map((step, index) => (
      <StepGroup
        key={step}
        step={step}
        number={index + 1}
        choices={choicesOf(data, step)}
        value={draft[step]}
        disabled={disabled}
        headingRef={headingRef(step)}
        onPick={handlePick}
      />
    ));
  } else if (config.isPending) {
    steps = <StepsSkeleton />;
  } else if (config.isError) {
    steps = <ErrorState title="Opzioni non disponibili" description="Non riesco a caricare il verbale." onRetry={() => void config.refetch()} />;
  }

  return (
    <form
      aria-label="Registra una seduta"
      noValidate
      onSubmit={handleSubmit}
      onPointerDown={() => {
        viaPointer.current = true;
      }}
      onKeyDown={() => {
        viaPointer.current = false;
      }}
      className="flex flex-col gap-4"
    >
      {lastCard}
      {steps}
      {configLoaded && (
        <DetailsSection
          draft={draft}
          disabled={disabled}
          headingRef={headingRef("details")}
          stopwatch={stopwatch}
          geo={geo}
          onNote={setNote}
          onPrivate={setNotePrivate}
          onToggleTag={toggleTag}
        />
      )}
      {configLoaded && writable && (
        <SubmitBar done={stepsDone(draft)} pending={pending} error={error} onRetry={send} />
      )}
    </form>
  );
}
