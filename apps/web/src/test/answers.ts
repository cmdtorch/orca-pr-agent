/** Answers of the played server. Each function gives a complete answer, and takes the fields that matter in a test. */
import type {
  Account, Attempt, Finding, HistoryEntry, Limits, LogEntry, OpenPullRequest, QueueEntry, Repository, Review, ReviewEntry,
  ReviewGroup, Setting, Settings, Statistics, Status,
} from '../api/types'

/** The time of the tests: the one of the screens, Tuesday 29 December 2026, 12:04 UTC. */
export const NOW = '2026-12-29T12:04:00Z'

/** A time before the present one of the test, for example `ago({ minutes: 5 })`. */
export function ago({ days = 0, hours = 0, minutes = 0, seconds = 0 }): string {
  return new Date(Date.now() - (((days * 24 + hours) * 60 + minutes) * 60 + seconds) * 1000).toISOString()
}

export const status = (fields: Partial<Status> = {}): Status => ({
  now: new Date().toISOString(),
  worker: { state: 'online', last_sign_of_life: ago({ seconds: 6 }) },
  max_parallel: 2,
  running: 0,
  waiting: 0,
  hold: null,
  ...fields,
})

/** A waiting review. */
export const queueEntry = (fields: Partial<QueueEntry> = {}): QueueEntry => ({
  id: 7,
  repository: 'acme/core-billing',
  number: 4821,
  title: 'feat: retry idempotency key for Stripe webhooks',
  state: 'waiting',
  attempts: 0,
  queued_at: ago({ minutes: 2 }),
  requested_by: null,
  not_before: null,
  started_at: null,
  steps: [],
  finished_at: null,
  error: null,
  cancelled_by: null,
  ...fields,
})

/** A failed review in the queue. */
export const failedEntry = (fields: Partial<QueueEntry> = {}): QueueEntry => queueEntry({
  state: 'failed',
  attempts: 3,
  queued_at: ago({ hours: 2 }),
  finished_at: ago({ hours: 1 }),
  error: 'The model did not answer',
  ...fields,
})

/** A pull request in the list of reviews. It has one review. */
export const reviewEntry = (fields: Partial<ReviewEntry> = {}): ReviewEntry => ({
  review_id: 7,
  repository: 'acme/core-billing',
  number: 4818,
  title: 'fix: round tax to two digits',
  author: 'alexey-k',
  queued_at: '2026-12-29T10:42:03Z',
  state: 'done',
  verdict: 'not ready',
  risk: 'medium',
  findings: 0,
  findings_before: null,
  reviews: 1,
  tokens: 212_000,
  url: 'https://github.com/acme/core-billing/pull/4818#pullrequestreview-1',
  ...fields,
})

export const historyEntry = (fields: Partial<HistoryEntry> = {}): HistoryEntry => ({
  id: 7,
  number: 1,
  state: 'done',
  verdict: 'not ready',
  findings: 0,
  commit: '9f31c0e4b7a2d5c8e1f6a3b0d9c7e2f4a5b8c1d6',
  queued_at: '2026-12-29T10:42:03Z',
  ...fields,
})

export const attempt = (fields: Partial<Attempt> = {}): Attempt => ({
  number: 1,
  started_at: '2026-12-29T10:42:05Z',
  finished_at: '2026-12-29T10:48:10Z',
  error: null,
  steps: [
    { name: 'code ready', at: '2026-12-29T10:42:20Z' },
    { name: 'reviewer asked', at: '2026-12-29T10:42:26Z' },
    { name: 'reviewer answered', at: '2026-12-29T10:48:03Z' },
    { name: 'published', at: '2026-12-29T10:48:10Z' },
  ],
  ...fields,
})

export const finding = (fields: Partial<Finding> = {}): Finding => ({
  severity: 'critical',
  category: 'bug',
  confidence: 9,
  confirmed: true,
  title: 'The invoice total can differ from its lines',
  text: 'Each line is rounded before the sum.',
  file: 'src/tax/round.ts',
  line: 41,
  ...fields,
})

/** Without a `history` it is the only review of its pull request. */
export const review = (fields: Partial<Review> = {}): Review => {
  const answer = {
    id: 7,
    repository: 'acme/core-billing',
    number: 4818,
    title: 'fix: round tax to two digits',
    author: 'alexey-k',
    commit: '9f31c0e4b7a2d5c8e1f6a3b0d9c7e2f4a5b8c1d6',
    url: 'https://github.com/acme/core-billing/pull/4818#pullrequestreview-1',
    state: 'done',
    queued_at: '2026-12-29T10:42:03Z',
    finished_at: '2026-12-29T10:48:10Z',
    published_at: '2026-12-29T10:48:10Z',
    verdict: 'not ready',
    risk: 'medium',
    summary: 'The change rounds the tax of each invoice line.',
    model: 'opus',
    duration_seconds: 365,
    error: null,
    note: null,
    cancelled_by: null,
    cancel_reason: null,
    tokens: 212_000,
    findings: [],
    attempts: [attempt()],
    ...fields,
  } satisfies Partial<Review>
  const { id, state, verdict, findings, commit, queued_at, tokens } = answer
  return {
    history: [historyEntry({ id, state, verdict, findings: verdict && findings.length, commit, queued_at })],
    history_tokens: tokens,
    ...answer,
  }
}

export const pullRequest = (fields: Partial<OpenPullRequest> = {}): OpenPullRequest => ({
  repository: 'acme/core-billing',
  number: 4818,
  title: 'fix: round tax to two digits',
  author: 'alexey-k',
  url: 'https://github.com/acme/core-billing/pull/4818',
  opened_at: ago({ hours: 2 }),
  age_seconds: 7200,
  state: 'no review yet',
  last_commit_reviewed: false,
  review_id: null,
  ...fields,
})

export const repository = (fields: Partial<Repository> = {}): Repository => ({
  name: 'acme/core-billing',
  is_on: true,
  turned_off_by: null,
  own_rules: 0,
  ...fields,
})

export const setting = (value: unknown, fields: Partial<Setting> = {}): Setting => ({
  value,
  source: 'config',
  team_value: null,
  read_only: false,
  ...fields,
})

export const settings = (fields: Settings['settings'] = {}): Settings => ({ settings: fields })

export const limits = (fields: Partial<Limits> = {}): Limits => ({
  five_hour: null,
  week: null,
  reported_at: null,
  weeks: [],
  hold: null,
  ...fields,
})

export const reviewGroup = (fields: Partial<ReviewGroup> = {}): ReviewGroup => ({
  name: 'acme/core-billing',
  reviews: 0,
  pull_requests: 0,
  open_pull_requests: 0,
  findings: 0,
  critical_findings: 0,
  ready_reviews: 0,
  tokens: null,
  tokens_per_review: null,
  ...fields,
})

/** Without a review: the last `days` days with 0. */
export const statistics = (fields: Partial<Statistics> = {}, days = 7): Statistics => {
  const list = Array.from({ length: days }, (_, index) => ago({ days: days - 1 - index }).slice(0, 10))
  return {
    from: list[0]!,
    to: list.at(-1)!,
    totals: { reviews: 0, pull_requests: 0, findings: 0, ready_percent: null, tokens: null, tokens_per_review: null },
    medians: { first_review_seconds: null, merge_seconds: null, review_seconds: null },
    days: list.map((day) => ({ day, reviews: 0 })),
    severities: ['critical', 'major', 'minor'].map((name) => ({ name, findings: 0 })),
    categories: [],
    repositories: [],
    authors: [],
    ...fields,
  }
}

export const logEntry = (fields: Partial<LogEntry> = {}): LogEntry => ({
  id: 1,
  at: '2026-12-29T12:02:11Z',
  text: 'The review started',
  problem: false,
  login: null,
  repository: 'acme/core-billing',
  number: 4821,
  ...fields,
})

export const account = (fields: Partial<Account> = {}): Account => ({
  login: 'anna',
  state: 'active',
  last_sign_in_at: '2026-12-29T08:47:00Z',
  ...fields,
})
