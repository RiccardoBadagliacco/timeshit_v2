// Carries the status and the API's machine code (`detail`, e.g. "season_closed"): response bodies and request headers never end up in error messages or logs.
export class ApiError extends Error {
  readonly status: number;
  readonly detail: string | null;

  constructor(status: number, detail: string | null = null) {
    super(`HTTP ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

const DETAIL_CODE = /^[a-z][a-z0-9_]{0,63}$/;

/** The `detail` of an API error body when it is a machine code; validation errors (arrays) and free text give null. */
export function detailCodeOf(body: unknown): string | null {
  if (typeof body !== "object" || body === null || !("detail" in body)) return null;
  const { detail } = body;
  return typeof detail === "string" && DETAIL_CODE.test(detail) ? detail : null;
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

export function isAccessError(error: unknown): error is ApiError {
  return isApiError(error) && (error.status === 401 || error.status === 403);
}
