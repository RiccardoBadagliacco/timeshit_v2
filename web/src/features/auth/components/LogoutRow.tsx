"use client";

import { SheetRow } from "@/components/ui/SheetRow";
import { useTelegram } from "@/lib/telegram";
import { useLogout } from "../hooks/useLogout";

// Inside Telegram the identity comes from Telegram itself and there is no session to close.
export function LogoutRow() {
  const telegram = useTelegram();
  const { status, logout } = useLogout();
  if (telegram !== null) return null;

  return (
    <div className="flex flex-col gap-2">
      <ul className="m-0 flex list-none flex-col gap-2 p-0">
        <li>
          <SheetRow
            icon="logout"
            tone="danger"
            title="Esci"
            description={status === "pending" ? "Uscita in corso…" : "Chiudi la sessione su questo dispositivo"}
            trailing={null}
            onSelect={() => void logout()}
          />
        </li>
      </ul>
      {status === "failed" && (
        <p role="alert" className="m-0 px-1 text-caption font-black text-danger-edge">
          Uscita non riuscita. Riprova.
        </p>
      )}
    </div>
  );
}
