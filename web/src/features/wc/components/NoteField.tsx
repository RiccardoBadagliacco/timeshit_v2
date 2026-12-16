import { NOTE_MAX } from "../lib/draft";

interface NoteFieldProps {
  note: string;
  notePrivate: boolean;
  disabled: boolean;
  onNote: (note: string) => void;
  onPrivate: (value: boolean) => void;
}

export function NoteField({ note, notePrivate, disabled, onNote, onPrivate }: NoteFieldProps) {
  return (
    <div className="flex flex-col gap-2">
      <label className="flex flex-col gap-1 text-caption font-black text-mute">
        Nota per i posteri
        <input
          type="text"
          value={note}
          maxLength={NOTE_MAX}
          disabled={disabled}
          onChange={(event) => onNote(event.target.value)}
          placeholder="Es. il kebab di ieri sera si è fatto sentire"
          aria-describedby="wc-note-visibility"
          className="min-h-11 w-full rounded-chip border-2 border-line bg-bg px-3 text-input font-bold text-fg placeholder:text-dim disabled:opacity-60"
        />
      </label>
      <label className="flex min-h-11 cursor-pointer items-center gap-2 text-body font-black has-[:disabled]:cursor-not-allowed">
        <input
          type="checkbox"
          checked={notePrivate}
          disabled={disabled}
          onChange={(event) => onPrivate(event.target.checked)}
          className="size-5 shrink-0 cursor-pointer text-input accent-sun"
        />
        Nota privata
      </label>
      <p id="wc-note-visibility" className="m-0 text-caption font-bold text-mute">
        {notePrivate ? "La nota resta solo tua." : "Senza spunta la nota compare nella bacheca degli amici."}
      </p>
    </div>
  );
}
