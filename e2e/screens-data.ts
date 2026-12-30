/** The data of the approved screens in `openspec/changes/archive/2026-12-29-build-web-interface/sources/ui/`, for
 *  `screens.spec.ts`. */
import * as answers from '../apps/web/src/test/answers'
import type { QueueEntry } from '../apps/web/src/api/types'

export const NOW = answers.NOW
const at = (time: string, day = 29) => `2026-12-${String(day).padStart(2, '0')}T${time.length === 5 ? `${time}:00` : time}Z`
const before = (seconds: number) => new Date(Date.parse(NOW) - seconds * 1000).toISOString()

const [BILLING, AUTH, CHECKOUT, ML, DOCS] =
  ['acme/core-billing', 'acme/auth-gateway', 'acme/checkout-ui', 'acme/ml-inference', 'acme/docs-site'] as const
const WEEK_END = '2026-12-31T09:00:00Z'
export const HOLD = { limits: ['week' as const], until: WEEK_END }

const { queueEntry, reviewEntry, historyEntry, finding, attempt, pullRequest, setting } = answers

export const status = {
  now: NOW, worker: { state: 'online' as const, last_sign_of_life: before(6) }, max_parallel: 2, running: 2, waiting: 4, hold: null,
}

export const waiting: QueueEntry[] = [
  queueEntry({ id: 3, repository: CHECKOUT, number: 2208, title: 'refactor: extract cart discount calculator',
    queued_at: before(120), requested_by: 'anna' }),
  queueEntry({ id: 4, repository: BILLING, number: 4825, title: 'feat: add invoice export', queued_at: before(540) }),
  queueEntry({ id: 5, repository: ML, number: 912, title: 'perf: batch tensor allocation in worker', attempts: 1,
    queued_at: before(3700), not_before: at('12:07'), error: 'The model did not answer' }),
  queueEntry({ id: 6, repository: DOCS, number: 77, title: 'docs: describe the release steps', queued_at: before(30),
    not_before: at('12:05') }),
]
export const failed: QueueEntry[] = [
  queueEntry({ id: 7, state: 'failed', repository: ML, number: 905, title: 'fix: release GPU memory after a batch', attempts: 3,
    error: 'The model did not answer', finished_at: at('18:22', 28) }),
  queueEntry({ id: 8, state: 'failed', repository: DOCS, number: 71, title: 'docs: move the setup guide', attempts: 3,
    error: 'The server stopped during the review', finished_at: at('09:14', 26) }),
]
const running: QueueEntry[] = [
  queueEntry({ id: 1, state: 'running', attempts: 1, queued_at: at('11:57'), started_at: before(372), steps: [
    { name: 'code ready', at: at('11:58') }, { name: 'reviewer asked', at: at('11:59') }] }),
  queueEntry({ id: 2, state: 'running', repository: AUTH, number: 1094, title: 'fix: rotate JWT signing keys on startup', attempts: 1,
    queued_at: at('12:01'), started_at: before(100) }),
]

const entry = (review_id: number, repository: string, number: number, title: string, author: string, queued_at: string,
  more: Parameters<typeof reviewEntry>[0] = {}) => reviewEntry({ review_id, repository, number, title, author, queued_at, ...more })
const NO_RESULT = { verdict: null, risk: null, findings: null }
const reviews = {
  total: 61,
  pull_requests: [
    entry(1, BILLING, 4821, 'feat: retry idempotency key for Stripe webhooks', 'alexey-k', at('11:57'),
      { state: 'running', ...NO_RESULT, reviews: 2, tokens: 148_000 }),
    entry(9, BILLING, 4818, 'fix: round tax to two digits', 'alexey-k', at('10:42'),
      { findings: 3, findings_before: 7, reviews: 4, tokens: 820_000 }),
    entry(10, AUTH, 1092, 'feat: block a login after ten tries', 'maria-s', at('09:30'),
      { verdict: 'ready', risk: 'low', findings_before: 2, reviews: 3, tokens: 402_000 }),
    entry(11, CHECKOUT, 2205, 'refactor: extract cart discount calculator', 'elena-p', at('08:51'),
      { verdict: 'ready', risk: 'low', tokens: 96_000 }),
    entry(7, ML, 905, 'fix: release GPU memory after a batch', 'dmitry-v', at('16:20', 28), { state: 'failed', ...NO_RESULT, tokens: null }),
    entry(12, CHECKOUT, 2199, 'feat: save the cart between visits', 'elena-p', at('15:04', 28),
      { state: 'cancelled', ...NO_RESULT, reviews: 2, tokens: 131_000 }),
    entry(13, BILLING, 4809, 'feat: delete old invoices', 'dmitry-v', at('13:37', 28),
      { risk: 'high', findings: 6, findings_before: 4, reviews: 2, tokens: 611_000 }),
  ],
}

const steps = (ready: string, asked: string, answered?: string, published?: string, day = 29) => [
  { name: 'code ready' as const, at: at(ready, day) }, { name: 'reviewer asked' as const, at: at(asked, day) },
  ...(answered ? [{ name: 'reviewer answered' as const, at: at(answered, day) }] : []),
  ...(published ? [{ name: 'published' as const, at: at(published, day) }] : []),
]
const [LAST_COMMIT, EARLIER_COMMIT] = ['9f31c0e4b7a2d5c8e1f6a3b0d9c7e2f4a5b8c1d6', '41ab7d2c9e0f4a6b8d1c3e5f7a9b0c2d4e6f8a1b']
const history = {
  history: [
    historyEntry({ id: 9, number: 4, findings: 3, commit: LAST_COMMIT, queued_at: at('10:42:03') }),
    historyEntry({ id: 42, number: 3, state: 'failed', verdict: null, findings: null, commit: LAST_COMMIT, queued_at: at('17:20', 28) }),
    historyEntry({ id: 41, number: 2, findings: 7, commit: EARLIER_COMMIT, queued_at: at('14:05', 28) }),
    historyEntry({ id: 40, findings: 10, commit: 'c07e55b1d3f5a7c9e0b2d4f6a8c1e3b5d7f9a0c2', queued_at: at('16:31', 27) }),
  ],
  history_tokens: 820_000,
}
const done = answers.review({
  id: 9, ...history, commit: LAST_COMMIT, queued_at: at('10:42:03'), finished_at: at('10:59:15'),
  published_at: at('10:59:15'), duration_seconds: 365,
  summary: 'The change rounds the tax of each invoice line. The sum of the rounded lines can differ from the rounded total by one '
    + 'cent. The new function has no test for a negative amount.',
  findings: [
    finding({ text: 'Each line is rounded before the sum. Round the total and give the difference to the last line.' }),
    finding({ severity: 'major', category: 'tests', confidence: 8, title: 'No test for a negative amount',
      file: 'src/tax/round.test.ts', line: 12, text: 'A credit note has negative lines. Math.round goes to the wrong side for them.' }),
    finding({ severity: 'minor', category: 'rules', confidence: 5, confirmed: false, title: 'The function name does not say its unit',
      line: 7, text: 'The team rule asks for the unit in the name of an amount.' }),
  ],
  attempts: [
    attempt({ started_at: at('10:42:05'), finished_at: at('10:48:10'), error: 'The model answered with an error: overloaded',
      steps: steps('10:42:20', '10:42:26') }),
    attempt({ number: 2, started_at: at('10:53:10'), finished_at: at('10:59:15'),
      steps: steps('10:53:24', '10:53:31', '10:59:08', '10:59:15') }),
  ],
})
const earlier = answers.review({
  id: 41, ...history, commit: EARLIER_COMMIT, queued_at: at('14:05', 28), finished_at: at('14:11:15', 28),
  published_at: at('14:11:15', 28), tokens: 236_000, summary: done.summary,
  findings: Array.from({ length: 7 }, (_, index) => done.findings[index % 3]!),
  attempts: [attempt({ started_at: at('14:05:10', 28), finished_at: at('14:11:15', 28),
    steps: steps('14:05:24', '14:05:31', '14:11:08', '14:11:15', 28) })],
})
const SLOW = 'The model did not answer in 40 minutes'
const failedReview = answers.review({
  id: 7, repository: ML, number: 905, title: 'fix: release GPU memory after a batch', author: 'dmitry-v', state: 'failed',
  queued_at: at('16:20', 28), verdict: null, risk: null, tokens: null, commit: '51d0c7a4b7a2d5c8e1f6a3b0d9c7e2f4a5b8c1d6',
  published_at: null, summary: null, model: null, duration_seconds: null, finished_at: at('17:50:45', 28), findings: [],
  error: 'GitHub refused the access token ***',
  attempts: [
    attempt({ started_at: at('16:20:14', 28), finished_at: at('17:00:20', 28), error: SLOW, steps: steps('16:20:30', '16:20:40', undefined, undefined, 28) }),
    attempt({ number: 2, started_at: at('17:05:20', 28), finished_at: at('17:45:31', 28), error: SLOW,
      steps: steps('17:05:40', '17:05:50', undefined, undefined, 28) }),
    attempt({ number: 3, started_at: at('17:50:31', 28), finished_at: at('17:50:45', 28), error: 'GitHub refused the access token ***',
      steps: [{ name: 'code ready', at: at('17:50:44', 28) }] }),
  ],
})

const DAY = 86_400
const pull = (repository: string, number: number, title: string, author: string, age_seconds: number,
  more: Parameters<typeof pullRequest>[0]) => pullRequest({
  repository, number, title, author, age_seconds, url: `https://github.com/${repository}/pull/${number}`, last_commit_reviewed: true, ...more })
const pullRequests = [
  pull(ML, 887, 'feat: load models from the registry', 'dmitry-v', 12 * DAY, { state: 'not ready', review_id: 20 }),
  pull(CHECKOUT, 2181, 'feat: new address form', 'elena-p', 6 * DAY, { state: 'ready', review_id: 21, last_commit_reviewed: false }),
  pull(BILLING, 4790, 'chore: move to the new tax tables', 'alexey-k', 4 * DAY, { state: 'draft', last_commit_reviewed: false }),
  pull(AUTH, 1092, 'feat: block a login after ten tries', 'maria-s', 3 * 3600, { state: 'ready', review_id: 10 }),
  pull(BILLING, 4818, 'fix: round tax to two digits', 'alexey-k', 2 * 3600, { state: 'not ready', review_id: 9 }),
  // In the approved image this one can be asked for although #77 waits. So here it is another one.
  pull(DOCS, 78, 'docs: describe the release steps', 'elena-p', 60, { last_commit_reviewed: false }),
]

const repositories = [
  answers.repository({ name: BILLING, own_rules: 3 }), answers.repository({ name: AUTH }),
  answers.repository({ name: CHECKOUT, own_rules: 1 }), answers.repository({ name: ML, own_rules: 2 }),
  answers.repository({ name: DOCS }),
  answers.repository({ name: 'acme/legacy-reports', is_on: false, turned_off_by: 'server_file' }),
]

const own = (value: unknown, source: 'team_repository' | 'team_common') => setting(value, { source, team_value: value })
/** The first number is not the one of the image: the test enters that one, so that "Save changes" can be pressed. */
export const RULES_BEFORE = 6
const rules = answers.settings({
  max_findings: own(RULES_BEFORE, 'team_repository'),
  min_confidence: setting(8, { source: 'team_common' }),
  language: setting('English', { source: 'server' }),
  quiet_minutes: setting(1, { source: 'team_common' }),
  skip_drafts: own(true, 'team_repository'),
  skip_titles: setting(['^\\[?wip\\b'], { source: 'team_common' }),
  skip_base_branches: setting([]),
  skip_head_branches: setting(['^release/'], { source: 'repository_file' }),
  skip_authors: setting(['dependabot'], { source: 'repository_file' }),
  skip_labels: setting(['no-review']),
  diff_ignore: setting(['*.lock', '*.min.js', '*.snap']),
  context_files: own(['AGENTS.md', 'CLAUDE.md', 'docs/api.md'], 'team_repository'),
})
export const SETTINGS_BEFORE = 3
const settings = answers.settings({
  max_parallel: own(SETTINGS_BEFORE, 'team_common'),
  quiet_minutes: setting(1, { source: 'server' }),
  max_findings: setting(10),
  min_confidence: own(8, 'team_common'),
  language: setting('English'),
  model: setting('opus', { source: 'server' }),
  effort: setting('high'),
  skip_titles: setting(['^\\[?wip\\b']),
  approve_max_changed_lines: setting(500, { read_only: true }),
  approve_others: setting(false, { read_only: true }),
  approve_needs_ci: setting(true, { read_only: true }),
  approve_block_sensitive: setting(['Migrations', 'Dependencies', 'CI and deployment'], { read_only: true }),
})

const weeks = [48, 71, 100, 66, 82, 91, 77, 63].map((used_percent, index) => {
  const reset = (later: number) => new Date(Date.parse(WEEK_END) - (7 - index + later) * 7 * DAY * 1000).toISOString()
  return { starts_at: reset(1), resets_at: reset(0), used_percent }
})
const limits = answers.limits({
  five_hour: { used_percent: 42, resets_at: at('14:00') }, week: { used_percent: 63, resets_at: WEEK_END },
  reported_at: before(125), weeks,
})
export const limitsUsedUp = {
  ...limits, hold: HOLD, week: { used_percent: 100, resets_at: WEEK_END },
  weeks: weeks.map((week, index) => (index === 7 ? { ...week, used_percent: 100 } : week)),
}

const group = (name: string, reviews: number, pull_requests: number, open_pull_requests: number, findings: number,
  critical_findings: number, ready_reviews: number, tokens = 0, tokens_per_review = 0) => answers.reviewGroup({
  name, reviews, pull_requests, open_pull_requests, findings, critical_findings, ready_reviews, tokens, tokens_per_review })
const named = (numbers: Record<string, number>) => Object.entries(numbers).map(([name, findings]) => ({ name, findings }))
const statistics = answers.statistics({
  from: '2026-12-23', to: '2026-12-29',
  totals: { reviews: 96, pull_requests: 61, findings: 148, ready_percent: 37.5, tokens: 18_400_000, tokens_per_review: 192_000 },
  medians: { first_review_seconds: 420, merge_seconds: 19_200, review_seconds: 400 },
  days: [18, 21, 16, 4, 6, 19, 12].map((reviews, index) => ({ day: `2026-12-${23 + index}`, reviews })),
  severities: named({ critical: 9, major: 52, minor: 87 }),
  categories: named({ bug: 46, tests: 24, performance: 19, security: 14, rules: 13, data: 12, api: 11, spec: 9 }),
  repositories: [
    group(BILLING, 31, 18, 4, 58, 5, 8, 6_900_000, 223_000), group(AUTH, 24, 16, 3, 31, 2, 11, 4_300_000, 179_000),
    group(CHECKOUT, 22, 15, 5, 29, 1, 10, 3_900_000, 177_000), group(ML, 12, 7, 2, 24, 1, 3, 2_400_000, 200_000),
    group(DOCS, 7, 5, 1, 6, 0, 4, 900_000, 129_000),
  ],
  authors: [
    group('alexey-k', 29, 17, 4, 47, 4, 9), group('maria-s', 26, 17, 3, 33, 2, 12), group('dmitry-v', 21, 13, 4, 41, 3, 6),
    group('elena-p', 20, 14, 4, 27, 0, 9),
  ],
})

const line = (id: number, time: string, repository: string | null, number: number | null, text: string, login: string | null = null,
  problem = false) => answers.logEntry({ id, at: at(time), repository, number, text, login, problem })
const log = {
  total: 130,
  entries: [
    line(8, '12:02:11', AUTH, 1094, 'Review started'),
    line(7, '12:02:07', ML, 912, 'Attempt 1 failed: the model did not answer in 40 minutes', null, true),
    line(6, '12:01:58', CHECKOUT, 2208, 'A review was requested', 'anna'),
    line(5, '11:58:03', BILLING, 4821, 'Review started'),
    line(4, '11:40:26', null, null, 'An event of GitHub was refused: the signature is wrong', null, true),
    line(3, '10:59:15', BILLING, 4818, 'Review published: not ready, 3 findings'),
    line(2, '10:31:40', null, null, 'The common settings were changed: min_confidence = 8', 'pavel'),
    line(1, '09:12:02', CHECKOUT, 2199, 'The review was cancelled', 'anna'),
  ],
}

const accounts = [
  answers.account(), answers.account({ login: 'pavel', last_sign_in_at: at('10:20') }),
  answers.account({ login: 'irina', last_sign_in_at: at('17:05', 23) }),
  answers.account({ login: 'oleg', state: 'blocked', last_sign_in_at: at('11:31', 2) }),
]

/** The answer to each GET, by its path without `/api/v1/`. */
export const ANSWERS: Record<string, unknown> = {
  session: { login: 'anna' },
  status,
  queue: [...running, ...waiting, ...failed],
  reviews,
  'reviews/9': done,
  'reviews/41': earlier,
  'reviews/7': failedReview,
  choices: { repositories: repositories.map(({ name }) => name).sort(), authors: ['alexey-k', 'dmitry-v', 'elena-p', 'maria-s'] },
  'pull-requests': pullRequests,
  repositories,
  [`repositories/${BILLING}/settings`]: rules,
  settings,
  limits,
  statistics,
  log,
  accounts,
}

export const EMPTY = {
  statistics: answers.statistics({ ...statistics, totals: { ...statistics.totals, reviews: 0 } }),
  limits: answers.limits(),
}
