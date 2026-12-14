// Carries only the status: response bodies and request headers never end up in error messages or logs.
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number) {
    super(`HTTP ${status}`);
    this.name = "ApiError";
    this.status = status;
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

export function isAccessError(error: unknown): error is ApiError {
  return isApiError(error) && (error.status === 401 || error.status === 403);
}
