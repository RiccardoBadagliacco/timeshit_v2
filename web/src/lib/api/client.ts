import createClient from "openapi-fetch";
import type { paths } from "@contracts/schema";
import { API_BASE } from "../env";
import { authMiddleware } from "./auth";
import { ApiError, detailCodeOf } from "./errors";

export const api = createClient<paths>({ baseUrl: API_BASE, credentials: "include" });
api.use(authMiddleware);

interface FetchResult<T> {
  data?: T;
  error?: unknown;
  response: Response;
}

export async function unwrap<T>(request: Promise<FetchResult<T>>): Promise<T> {
  const { data, error, response } = await request;
  if (error !== undefined || !response.ok || data === undefined) {
    throw new ApiError(response.status, detailCodeOf(error));
  }
  return data;
}
