import { MutationCache, QueryCache, QueryClient, useQuery } from '@tanstack/react-query'
import { ApiError } from '../api/client'
import { keys, sessionQuery } from '../api/queries'
import type { Session } from '../api/types'

/** One client keeps the data of all pages. An answer 401 ends the session on the page. */
export function createQueryClient(): QueryClient {
  const onError = (error: Error) => {
    if (error instanceof ApiError && error.status === 401) setSession(client, null)
  }
  const client = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: {
      // `always`: the browser can say "offline" while the server answers, and a page must show an error, not wait.
      queries: { retry: false, networkMode: 'always' },
      // `gcTime`: a change that is done is not kept, because it can hold a password.
      mutations: { networkMode: 'always', gcTime: 0 },
    },
  })
  return client
}

/** Signs in or out on the page. No data of the session before stays. */
export function setSession(client: QueryClient, session: Session | null): void {
  void client.cancelQueries({ queryKey: keys.session })
  client.setQueryData<Session | null>(keys.session, session)
  client.removeQueries({ predicate: ({ queryKey }) => queryKey[0] !== keys.session[0] })
}

/** The login of the signed-in team lead. undefined: the server has not said it yet. */
export function useLogin(): string | undefined {
  return useQuery(sessionQuery()).data?.login
}
