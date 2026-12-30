/** What the pages read: `useQuery(queueQuery())`. `keys` are the names under which the answers are kept. An action names
 *  the ones that it changes, and they load again. */
import { keepPreviousData, queryOptions } from '@tanstack/react-query'
import { ApiError, request } from './client'
import type {
  Account, Choices, Direction, Limits, LogPage, OpenPullRequest, QueueEntry, Repository, Review, ReviewPage, ReviewSort,
  Session, Settings, Statistics, Status,
} from './types'

export const keys = {
  session: ['session'],
  status: ['status'],
  queue: ['queue'],
  /** the list with all its filters, and every single review */
  reviews: ['reviews'],
  choices: ['choices'],
  pullRequests: ['pull-requests'],
  repositories: ['repositories'],
  /** the common settings and the rules of all repositories: a common value shows in both */
  settings: ['settings'],
  limits: ['limits'],
  statistics: ['statistics'],
  log: ['log'],
  accounts: ['accounts'],
} as const

const SECOND = 1000

/** Without data the page shows the error with "Try again". A refresh would replace it with placeholders each time. */
function every(seconds: number) {
  return (query: { state: { data: unknown } }) => (query.state.data === undefined ? false : seconds * SECOND)
}

/** null: nobody is signed in. Any other request that gets 401 sets it to null too, so it needs no refresh. */
export const sessionQuery = () =>
  queryOptions({
    queryKey: keys.session,
    queryFn: async ({ signal }): Promise<Session | null> => {
      try {
        return await request<Session>('GET', '/session', { signal })
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null
        throw error
      }
    },
    staleTime: Infinity,
    refetchInterval: (query) => (query.state.status === 'error' ? 30 * SECOND : false),
  })

/** It also refreshes in a hidden tab: this keeps the session of an open page. */
export const statusQuery = () =>
  queryOptions({
    queryKey: keys.status,
    queryFn: ({ signal }) => request<Status>('GET', '/status', { signal }),
    refetchInterval: 30 * SECOND,
    refetchIntervalInBackground: true,
  })

export const queueQuery = () =>
  queryOptions({
    queryKey: keys.queue,
    queryFn: ({ signal }) => request<QueueEntry[]>('GET', '/queue', { signal }),
    refetchInterval: every(5),
  })

export interface ReviewFilters {
  /** a part of the title, or of "#" with the number */
  search?: string
  repository?: string
  author?: string
  /** of the last review of a pull request, as the period */
  state?: string
  /** the first and the last day, as in 2026-12-29 */
  from?: string
  to?: string
  sort?: ReviewSort
  direction?: Direction
  page?: number
}

export const reviewsQuery = (filters: ReviewFilters = {}) =>
  queryOptions({
    queryKey: [...keys.reviews, 'list', filters],
    queryFn: ({ signal }) => request<ReviewPage>('GET', '/reviews', { signal, query: { ...filters } }),
    placeholderData: keepPreviousData,
  })

/** `id` can come from the address. The server answers 404 for a text that is no number only when it is asked so. */
export const reviewQuery = (id: string | number) =>
  queryOptions({
    queryKey: [...keys.reviews, 'one', String(id)],
    queryFn: ({ signal }) => {
      if (!/^\d+$/.test(String(id))) throw new ApiError('The review does not exist', 404)
      return request<Review>('GET', `/reviews/${id}`, { signal })
    },
    refetchInterval: (query) => {
      const state = query.state.data?.state
      return state === 'waiting' || state === 'running' ? 5 * SECOND : false
    },
  })

export const choicesQuery = () =>
  queryOptions({
    queryKey: keys.choices,
    queryFn: ({ signal }) => request<Choices>('GET', '/choices', { signal }),
  })

export const pullRequestsQuery = () =>
  queryOptions({
    queryKey: keys.pullRequests,
    queryFn: ({ signal }) => request<OpenPullRequest[]>('GET', '/pull-requests', { signal }),
  })

export const repositoriesQuery = () =>
  queryOptions({
    queryKey: keys.repositories,
    queryFn: ({ signal }) => request<Repository[]>('GET', '/repositories', { signal }),
  })

/** The common settings, or the rules of one repository, as in "owner/name". */
export const settingsQuery = (repository?: string) =>
  queryOptions({
    queryKey: [...keys.settings, repository ?? null],
    queryFn: ({ signal }) => request<Settings>('GET', settingsPath(repository), { signal }),
  })

export function settingsPath(repository?: string): string {
  return repository === undefined ? '/settings' : `${repositoryPath(repository)}/settings`
}

export function repositoryPath(repository: string): string {
  return `/repositories/${repository.split('/').map(encodeURIComponent).join('/')}`
}

export const limitsQuery = () =>
  queryOptions({
    queryKey: keys.limits,
    queryFn: ({ signal }) => request<Limits>('GET', '/limits', { signal }),
    refetchInterval: every(30),
  })

export const statisticsQuery = (filters: { days: number; repository?: string }) =>
  queryOptions({
    queryKey: [...keys.statistics, filters],
    queryFn: ({ signal }) => request<Statistics>('GET', '/statistics', { signal, query: { ...filters } }),
    placeholderData: keepPreviousData,
  })

/** The log is sorted by the time only, so it has no `sort`. */
export interface LogFilters {
  /** a part of the text */
  search?: string
  repository?: string
  from?: string
  to?: string
  only_problems?: boolean
  direction?: Direction
  page?: number
}

export const logQuery = (filters: LogFilters = {}) =>
  queryOptions({
    queryKey: [...keys.log, filters],
    queryFn: ({ signal }) => request<LogPage>('GET', '/log', { signal, query: { ...filters } }),
    placeholderData: keepPreviousData,
  })

export const accountsQuery = () =>
  queryOptions({
    queryKey: keys.accounts,
    queryFn: ({ signal }) => request<Account[]>('GET', '/accounts', { signal }),
  })
