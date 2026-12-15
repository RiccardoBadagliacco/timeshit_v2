import { countdownTo, plural } from "../lib/seasonReset";

interface CountdownProps {
  startsAt: number;
  now: number;
}

export function Countdown({ startsAt, now }: CountdownProps) {
  const { days, hours, minutes } = countdownTo(startsAt, now);
  const parts = [
    { value: days, label: plural(days, "GIORNO", "GIORNI") },
    { value: hours, label: plural(hours, "ORA", "ORE") },
    { value: minutes, label: plural(minutes, "MINUTO", "MINUTI") },
  ];
  return (
    <div>
      <p className="sr-only">
        Mancano {days} {plural(days, "giorno", "giorni")}, {hours} {plural(hours, "ora", "ore")} e {minutes}{" "}
        {plural(minutes, "minuto", "minuti")}.
      </p>
      <div aria-hidden="true" className="grid grid-cols-3 gap-2">
        {parts.map((part) => (
          <p
            key={part.label}
            className="m-0 flex flex-col items-center gap-[3px] rounded-key bg-ink px-1 py-2.5 text-sun"
          >
            <span className="font-display text-heading leading-none">{part.value}</span>
            <span className="text-tiny font-black tracking-label text-cream">{part.label}</span>
          </p>
        ))}
      </div>
    </div>
  );
}
