import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";
import { reportIfAccessError } from "./api/accessIssue";
import { isAccessError } from "./api/errors";

const MAX_RETRIES = 2;

export function createQueryClient(): QueryClient {
  return new QueryClient({
    queryCache: new QueryCache({ onError: (error) => reportIfAccessError(error) }),
    // A 403 on a write can also mean a failed CSRF/origin check, so only 401 is global there.
    mutationCache: new MutationCache({ onError: (error) => reportIfAccessError(error, 401) }),
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        retry: (failureCount, error) => !isAccessError(error) && failureCount < MAX_RETRIES,
      },
    },
  });
}
