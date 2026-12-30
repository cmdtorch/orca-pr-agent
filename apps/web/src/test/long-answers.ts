/** Answers with the longest texts that a team can have, for the tests of the layout. Many of them have no place for a
 *  break. */
import * as answers from './answers'
import { ago } from './answers'

export const LONG = {
  /** The name of a team lead has 32 characters at most, a login of GitHub 39, a name of a repository 39 + 100. */
  teamLead: 'maximiliana_konstantinopolskaya1',
  login: 'maximiliana-konstantinopolskaya-contrac',
  repository: 'international-payments-and-invoices-ltd/customer_facing_billing_and_subscription_management_service_monorepo',
  title: 'feat(billing): retry CustomerSubscriptionRenewalIdempotencyKeyRepositoryFactoryBeanConfiguration when the '
    + 'provider answers with a conflict, and keep the key of the first request for all later ones',
  error: 'The code did not load: fatal: unable to access https://github.com/international-payments-and-invoices-ltd/'
    + 'customer_facing_billing_and_subscription_management_service_monorepo.git/: The requested URL returned error: 503',
  expression: '^(chore|build|ci|docs)(\\(dependencies|github-actions|infrastructure|documentation\\))?!?:\\s+(bump|update|upgrade)',
  path: 'services/billing/src/main/java/com/acme/billing/subscription/CustomerSubscriptionRenewalIdempotencyKeyRepository.java',
}

const { repository, title, login, teamLead, error, expression, path } = LONG
const OTHER = 'acme/core-billing'
const NUMBER = 104_821
const URL = `https://github.com/${repository}/pull/${NUMBER}`
const DAY = 24 * 3600 * 1000

/** An answer to every GET that a page sends, by its path. `reviews/1` is done and `reviews/2` is failed. */
export function longAnswers() {
  const entry = { repository, number: NUMBER, title }
  const reset = Date.now() + 2 * DAY
  const hold = { until: new Date(reset).toISOString(), limits: ['five_hour' as const, 'week' as const] }
  const failed = answers.attempt({ error, steps: [{ name: 'code ready', at: '2026-12-29T10:42:20Z' }] })
  const lists = { source: 'server_repository' as const, team_value: [expression, expression] }
  const settings = answers.settings({
    max_parallel: answers.setting(10, { source: 'team_common', team_value: 10 }),
    quiet_minutes: answers.setting(120, { source: 'repository_file', team_value: 100 }),
    max_findings: answers.setting(20, { source: 'team_repository', team_value: 20 }),
    min_confidence: answers.setting(10),
    language: answers.setting('Brazilian Portuguese with English technical terms', { source: 'server', team_value: 'Portuguese' }),
    model: answers.setting('claude-opus-with-a-very-long-name-of-its-version-20261201'),
    effort: answers.setting('xhigh', { source: 'team_common', team_value: 'xhigh' }),
    skip_drafts: answers.setting(true, { source: 'team_repository', team_value: true }),
    skip_titles: answers.setting([expression, expression], lists),
    skip_base_branches: answers.setting([expression], lists),
    skip_head_branches: answers.setting([expression], lists),
    skip_authors: answers.setting([login, 'dependabot[bot]'], lists),
    skip_labels: answers.setting(['work in progress, please do not review before the end of the sprint'], lists),
    diff_ignore: answers.setting([path, '**/*.generated.ts'], lists),
    context_files: answers.setting([path], lists),
    approve_max_changed_lines: answers.setting(100_000, { read_only: true }),
    approve_others: answers.setting(true, { read_only: true }),
    approve_needs_ci: answers.setting(false, { read_only: true }),
    approve_block_sensitive: answers.setting(['Database migrations', 'Dependencies', 'CI and deployment', path], { read_only: true }),
  })
  const group = {
    reviews: 1_204, pull_requests: 1_118, open_pull_requests: 1_032, findings: 10_417, critical_findings: 1_233,
    ready_reviews: 1_001, tokens: 1_234_567_890, tokens_per_review: 12_345_678,
  }
  const history = [
    answers.historyEntry({ id: 2, number: 104, state: 'failed', verdict: null, findings: null }),
    answers.historyEntry({ id: 1, number: 103, findings: 20, queued_at: '2025-12-29T10:42:03Z' }),
    answers.historyEntry({ id: 3, number: 102, state: 'cancelled', verdict: null, findings: null }),
  ]
  const statistics = (days: number) => {
    const empty = answers.statistics({}, days)
    return {
      ...empty,
      totals: { reviews: 12_040, pull_requests: 11_180, findings: 104_170, ready_percent: 100, tokens: 12_345_678_900,
        tokens_per_review: 12_345_678 },
      medians: { first_review_seconds: 26 * 3600 + 59 * 60, merge_seconds: 123 * DAY / 1000, review_seconds: 59 * 60 + 59 },
      days: empty.days.map(({ day }, index) => ({ day, reviews: index % 7 ? 1_000 + index : 0 })),
      severities: empty.severities.map(({ name }) => ({ name, findings: 34_723 })),
      categories: ['bug', 'security', 'performance', 'api', 'spec', 'rules', 'tests'].map((name) => ({ name, findings: 14_881 })),
      repositories: [answers.reviewGroup({ ...group, name: repository }), answers.reviewGroup({ ...group, name: OTHER })],
      authors: [answers.reviewGroup({ ...group, name: login }), answers.reviewGroup({ ...group, name: null })],
    }
  }
  return {
    session: { login: teamLead },
    status: answers.status({ waiting: 1_250, running: 2, max_parallel: 10, hold }),
    queue: [
      answers.queueEntry({ ...entry, id: 1, state: 'running', attempts: 2, started_at: ago({ hours: 1, minutes: 12 }),
        steps: [{ name: 'code ready', at: ago({ minutes: 70 }) }] }),
      answers.queueEntry({ id: 2, number: 7, state: 'running', attempts: 1, started_at: ago({ minutes: 1 }), cancelled_by: teamLead }),
      answers.queueEntry({ ...entry, id: 3, number: NUMBER + 1, attempts: 2, requested_by: teamLead, error,
        queued_at: ago({ days: 6 }), not_before: ago({ minutes: -20 }) }),
      answers.queueEntry({ id: 4 }),
      answers.queueEntry({ ...entry, id: 5, number: NUMBER + 2, state: 'failed', attempts: 3, error, finished_at: ago({ days: 3 }) }),
    ],
    reviews: { total: 104_821, pull_requests: [
      answers.reviewEntry({ ...entry, review_id: 1, author: login, risk: 'medium', findings: 20, findings_before: 17, reviews: 104,
        tokens: 123_456_789, url: URL }),
      answers.reviewEntry({ ...entry, review_id: 2, author: login, state: 'failed', verdict: null, risk: null, findings: null, url: URL }),
      answers.reviewEntry({ review_id: 3 }),
    ] },
    'reviews/1': answers.review({
      ...entry, id: 1, author: login, url: URL, risk: 'medium', tokens: 123_456_789, duration_seconds: 7_199,
      model: 'claude-opus-with-a-very-long-name-of-its-version-20261201', summary: `${title}. ${error}`,
      findings: [
        answers.finding({ title, text: `${error}\n\n${expression}`, file: path, line: 104_821, category: 'spec', confirmed: false }),
        answers.finding({ severity: 'major', category: 'api' }),
      ],
      attempts: [answers.attempt({ error }), answers.attempt({ number: 2 })], history, history_tokens: 1_234_567_890,
    }),
    'reviews/2': answers.review({
      ...entry, id: 2, author: login, url: URL, state: 'failed', verdict: null, risk: null, summary: null, error,
      attempts: [failed, { ...failed, number: 2 }, { ...failed, number: 3 }], history, history_tokens: 1_234_567_890,
    }),
    choices: { repositories: [repository, OTHER], authors: [login, 'alexey-k'] },
    'pull-requests': [
      answers.pullRequest({ ...entry, author: login, url: URL, state: 'not ready', review_id: 1, age_seconds: 1_234 * 86_400 }),
      answers.pullRequest({ ...entry, number: NUMBER + 1, author: login, url: URL }),
      answers.pullRequest({ state: 'draft' }),
    ],
    repositories: [
      answers.repository({ name: repository, own_rules: 12 }),
      answers.repository({ name: `${repository}_2`, is_on: false, turned_off_by: 'server_file' }),
      answers.repository({ is_on: false, turned_off_by: 'team_lead' }),
    ],
    [`repositories/${repository}/settings`]: settings,
    settings,
    limits: answers.limits({
      five_hour: { used_percent: 100, resets_at: hold.until }, week: { used_percent: 100, resets_at: hold.until },
      reported_at: ago({ minutes: 59 }), hold,
      weeks: Array.from({ length: 20 }, (_, index) => ({
        starts_at: new Date(reset - 7 * DAY * (20 - index)).toISOString(),
        resets_at: new Date(reset - 7 * DAY * (19 - index)).toISOString(), used_percent: 100,
      })),
    }),
    log: { total: 104_821, entries: [
      answers.logEntry({ id: 3, repository, number: NUMBER, text: error, problem: true }),
      answers.logEntry({ id: 2, repository, number: null, login: teamLead, text: `${teamLead} set "skip_titles" to ${expression}` }),
      answers.logEntry({ id: 1 }),
    ] },
    accounts: [
      answers.account({ login: teamLead }), answers.account({ login: teamLead.replace('1', '2') }),
      answers.account({ login: teamLead.replace('1', '3'), state: 'blocked', last_sign_in_at: null }),
    ],
    statistics,
  }
}
