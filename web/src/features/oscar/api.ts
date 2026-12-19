import { api, unwrap } from "@/lib/api/client";
import { reportIfAccessError } from "@/lib/api/accessIssue";
import type { OscarRole } from "./types";

/** A single-use ticket (30 s) for the socket's first message. It is never logged and never put in a URL. */
export async function fetchTicket(role: OscarRole): Promise<string> {
  try {
    const out = await unwrap(api.POST("/oscar/ticket", { body: { role } }));
    return out.ticket;
  } catch (error) {
    // Like every write: only 401 swaps the app for the access screen (a 403 can also be a failed CSRF check);
    // 404 (a non-admin on regia/tv) and 403 are left to the page.
    reportIfAccessError(error, 401);
    throw error;
  }
}
