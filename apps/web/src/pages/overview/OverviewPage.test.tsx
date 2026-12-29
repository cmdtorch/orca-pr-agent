import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type { Statistics } from '../../api/types'
import { limits, reviewGroup, statistics } from '../../test/answers'
import { NO_ANSWER, noAnswer, play, playServer, type Sent } from '../../test/play'
import { openPage, passTime, setClock } from '../../test/render'

beforeEach(() => {
  setClock()
  playServer()
})

/** The cells of a table row: name, reviews, pull requests, open now, findings, critical, ready. */
function group(...[name, reviews, pullRequests, open, findings, critical, ready]:
  [string | null, number, number, number, number, number, number]) {
  return reviewGroup({
    name, reviews, pull_requests: pullRequests, open_pull_requests: open, findings, critical_findings: critical,
    ready_reviews: ready,
  })
}

/** The numbers of the screens. */
const lastWeek = (fields: Partial<Statistics> = {}): Statistics => {
  const empty = statistics()
  return {
    ...empty,
    totals: {
      reviews: 96, pull_requests: 61, findings: 148, ready_percent: 37.5, tokens: 18_430_000, tokens_per_review: 191_979.2,
    },
    medians: { first_review_seconds: 420, merge_seconds: 19_200, review_seconds: 400 },
    days: empty.days.map(({ day }, index) => ({ day, reviews: [18, 21, 16, 4, 6, 19, 12][index]! })),
    severities: [{ name: 'critical', findings: 9 }, { name: 'major', findings: 52 }, { name: 'minor', findings: 87 }],
    categories: [
      { name: 'bug', findings: 46 }, { name: 'tests', findings: 24 }, { name: 'performance', findings: 19 },
      { name: 'security', findings: 14 }, { name: 'rules', findings: 13 }, { name: 'data', findings: 12 },
      { name: 'api', findings: 11 }, { name: 'spec', findings: 9 },
    ],
    repositories: [group('acme/core-billing', 55, 34, 7, 89, 7, 19), group('acme/checkout-ui', 41, 27, 8, 59, 2, 17)],
    authors: [group('alexey-k', 50, 31, 8, 80, 6, 21), group(null, 46, 30, 7, 68, 3, 15)],
    ...fields,
  }
}

/** One review with one finding, in the last `days` days. */
const oneReview = (days: number): Statistics => {
  const empty = statistics({}, days)
  return {
    ...empty,
    totals: { reviews: 1, pull_requests: 1, findings: 1, ready_percent: 0, tokens: 950, tokens_per_review: 950 },
    medians: { first_review_seconds: 60, merge_seconds: 7200, review_seconds: 30 },
    days: empty.days.map(({ day }, index) => ({ day, reviews: index === 0 ? 1 : 0 })),
    severities: [{ name: 'critical', findings: 0 }, { name: 'major', findings: 1 }, { name: 'minor', findings: 0 }],
    categories: [{ name: 'security', findings: 1 }],
    repositories: [group('acme/core-billing', 1, 1, 2, 1, 0, 0)],
    authors: [group('maria-s', 1, 1, 3, 1, 0, 0)],
  }
}

const texts = (element: Element) => [...element.children].map((child) => child.textContent)
/** The value and the text of a card with a number. */
const card = (name: string) => texts(screen.getByRole('group', { name })).slice(1)
const bars = (name: string) =>
  [...screen.getByRole('list', { name }).children]
    .map((item) => [...item.querySelectorAll('span')].map((part) => part.textContent))
const rows = (name: string) =>
  [...screen.getByRole('table', { name }).querySelectorAll('tbody tr')].map(texts)
const loaded = () => screen.findByRole('group', { name: 'Reviews' })

// @scenario review-pages :: Numbers of the period
test('the overview opens with the numbers of the last 7 days', async () => {
  const sent = play('get', '/statistics', () => lastWeek())
  openPage('/')
  await loaded()
  expect(sent.map(({ query }) => query)).toEqual([{ days: '7' }])
  expect(screen.getByRole('button', { name: '7 days' })).toHaveAttribute('aria-pressed', 'true')
  expect(screen.getByLabelText('Repository')).toHaveDisplayValue('All repositories')

  expect(card('Reviews')).toEqual(['96', 'of 61 pull requests'])
  expect(card('Findings')).toEqual(['148', '9 of them critical'])
  expect(card('No problems')).toEqual(['38%', '36 of 96 reviews are ready'])
  expect(card('To first review')).toEqual(['7 min', 'median, from opening'])
  expect(card('To merge')).toEqual(['5 h 20 min', 'median, from opening'])
  expect(card('Review duration')).toEqual(['6 min 40 s', 'median'])

  expect(bars('Reviews per day')).toEqual([
    ['Wed 23', '18'], ['Thu 24', '21'], ['Fri 25', '16'], ['Sat 26', '4'], ['Sun 27', '6'], ['Mon 28', '19'], ['Today', '12'],
  ])
  expect(bars('Findings by severity')).toEqual([['Critical', '9'], ['Major', '52'], ['Minor', '87']])
  expect(bars('Findings by category')).toEqual([
    ['Bug', '46'], ['Tests', '24'], ['Performance', '19'], ['Security', '14'], ['Team rule', '13'], ['Data', '12'],
    ['API contract', '11'], ['Specification', '9'],
  ])
  expect(rows('Repositories')).toEqual([
    ['acme/core-billing', '55', '34', '7', '89', '7', '19'], ['acme/checkout-ui', '41', '27', '8', '59', '2', '17'],
  ])
  expect(rows('Authors')).toEqual([['alexey-k', '50', '31', '8', '80', '6', '21'], ['—', '46', '30', '7', '68', '3', '15']])
})

// @scenario review-pages :: Numbers of the period
test('a median without data shows a dash', async () => {
  play('get', '/statistics', () =>
    lastWeek({ medians: { first_review_seconds: null, merge_seconds: null, review_seconds: null } }))
  openPage('/')
  await loaded()
  expect(card('To first review')[0]).toBe('—')
  expect(card('To merge')[0]).toBe('—')
  expect(card('Review duration')[0]).toBe('—')
})

function expectOneReview() {
  expect(card('Reviews')).toEqual(['1', 'of 1 pull request'])
  expect(card('Findings')).toEqual(['1', '0 of them critical'])
  expect(card('No problems')).toEqual(['0%', '0 of 1 review is ready'])
  expect(card('Tokens')).toEqual(['950', 'for the published reviews'])
  expect(card('To first review')[0]).toBe('1 min')
  expect(card('To merge')[0]).toBe('2 h')
  expect(card('Review duration')[0]).toBe('30 s')
  expect(bars('Findings by severity')).toEqual([['Critical', '0'], ['Major', '1'], ['Minor', '0']])
  expect(bars('Findings by category')).toEqual([['Security', '1']])
  expect(rows('Repositories')).toEqual([['acme/core-billing', '1', '1', '2', '1', '0', '0']])
  expect(rows('Authors')).toEqual([['maria-s', '1', '1', '3', '1', '0', '0']])
}

// @scenario review-pages :: Another period
test('another period changes all numbers, charts and tables', async () => {
  const sent = play('get', '/statistics', ({ query }: Sent) => (query.days === '30' ? oneReview(30) : lastWeek()))
  const { user } = openPage('/')
  await loaded()
  const choices = within(screen.getByRole('group', { name: 'Period' })).getAllByRole('button')
  expect(choices.map((choice) => choice.textContent)).toEqual(['7 days', '30 days', '90 days', '1 year'])

  await user.click(screen.getByRole('button', { name: '30 days' }))
  await waitFor(() => expect(card('Reviews')[0]).toBe('1'))
  expect(sent.at(-1)!.query).toEqual({ days: '30' })
  expect(choices.map((choice) => choice.getAttribute('aria-pressed'))).toEqual(['false', 'true', 'false', 'false'])
  expectOneReview()
  const days = bars('Reviews per day')
  expect(days).toHaveLength(30)
  expect([days[0], days[1], days[29]]).toEqual([['30 Nov', '1'], ['1 Dec', '0'], ['Today', '0']])

  await user.click(screen.getByRole('button', { name: '90 days' }))
  await waitFor(() => expect(sent.at(-1)!.query).toEqual({ days: '90' }))
  await user.click(screen.getByRole('button', { name: '1 year' }))
  await waitFor(() => expect(sent.at(-1)!.query).toEqual({ days: '365' }))
})

// @scenario review-pages :: One repository
test('one repository changes all numbers, charts and tables', async () => {
  const sent = play('get', '/statistics', ({ query }: Sent) =>
    (query.repository === 'acme/core-billing' ? oneReview(7) : lastWeek()))
  const { user } = openPage('/')
  await loaded()
  await screen.findByRole('option', { name: 'acme/core-billing' })
  await user.selectOptions(screen.getByLabelText('Repository'), 'acme/core-billing')
  await waitFor(() => expect(card('Reviews')[0]).toBe('1'))
  expect(sent.at(-1)!.query).toEqual({ days: '7', repository: 'acme/core-billing' })
  expectOneReview()
  expect(bars('Reviews per day')).toEqual([
    ['Wed 23', '1'], ['Thu 24', '0'], ['Fri 25', '0'], ['Sat 26', '0'], ['Sun 27', '0'], ['Mon 28', '0'], ['Today', '0'],
  ])
})

test('the filters are in the address, and a wrong period counts as 7 days', async () => {
  const sent = play('get', '/statistics', () => lastWeek())
  const { user } = openPage('/?days=366&repository=acme/core-billing')
  await loaded()
  expect(sent.map(({ query }) => query)).toEqual([{ days: '7', repository: 'acme/core-billing' }])
  await user.click(screen.getByRole('button', { name: '90 days' }))
  expect(Object.fromEntries(new URLSearchParams(window.location.search)))
    .toEqual({ days: '90', repository: 'acme/core-billing' })
})

const week = (resetsAt: string | null) =>
  limits({ week: { used_percent: 63, resets_at: resetsAt }, reported_at: '2026-12-29T08:00:00Z' })

// @scenario review-pages :: Weekly limit on the overview
test('the weekly limit has a link to the subscription', async () => {
  play('get', '/statistics', () => lastWeek())
  play('get', '/limits', () => week('2026-12-31T09:00:00Z'))
  const { user } = openPage('/')
  const link = await screen.findByRole('link', { name: 'Resets Thu 31 Dec at 09:00' })
  expect(card('Weekly limit')).toEqual(['63%', 'Resets Thu 31 Dec at 09:00'])
  await user.click(link)
  expect(await screen.findByRole('heading', { level: 1, name: 'Subscription' })).toBeVisible()
  expect(window.location.pathname).toBe('/subscription')
})

// @scenario review-pages :: Weekly limit is unknown
test('the weekly limit without data', async () => {
  play('get', '/statistics', () => lastWeek())
  openPage('/')
  expect(await screen.findByRole('link', { name: 'No data yet' })).toHaveAttribute('href', '/subscription')
  expect(card('Weekly limit')).toEqual(['—', 'No data yet'])
})

// @scenario review-pages :: Weekly limit after the reset
test('the weekly limit after the reset', async () => {
  play('get', '/statistics', () => lastWeek())
  play('get', '/limits', () => week('2026-12-29T12:04:30Z'))
  openPage('/')
  await screen.findByRole('link', { name: 'Resets today at 12:04' })
  expect(card('Weekly limit')[0]).toBe('63%')
  await passTime(31)
  expect(card('Weekly limit')).toEqual(['0%', 'New data comes with the next review'])
  expect(screen.getByRole('link', { name: 'New data comes with the next review' })).toHaveAttribute('href', '/subscription')
})

test('the weekly limit without a reset time, and one that did not load', async () => {
  play('get', '/statistics', () => lastWeek())
  play('get', '/limits', () => week(null))
  const { unmount } = openPage('/')
  await screen.findByRole('link', { name: 'The reset time is not known' })
  expect(card('Weekly limit')).toEqual(['63%', 'The reset time is not known'])
  unmount()

  play('get', '/limits', noAnswer)
  openPage('/')
  await screen.findByRole('link', { name: 'The data did not load' })
  expect(card('Weekly limit')).toEqual(['—', 'The data did not load'])
  expect(card('Reviews')[0]).toBe('96')
})

// @scenario review-pages :: Overview without reviews
test('a period without reviews', async () => {
  play('get', '/statistics', ({ query }: Sent) => statistics({}, Number(query.days)))
  const { user } = openPage('/')
  expect(await screen.findByRole('heading', { name: 'No reviews in this period' })).toBeVisible()
  expect(screen.getByText('Published reviews show up here. Choose a longer period or another repository.')).toBeVisible()
  expect(screen.queryByRole('group', { name: 'Reviews' })).not.toBeInTheDocument()

  expect(screen.getByLabelText('Repository')).toBeEnabled()
  play('get', '/statistics', () => oneReview(30))
  await user.click(screen.getByRole('button', { name: '30 days' }))
  await loaded()
  expect(card('Reviews')[0]).toBe('1')
})

// @scenario review-tokens :: Tokens of a period
test('the tokens of 30 days', async () => {
  play('get', '/statistics', ({ query }: Sent) =>
    lastWeek({ totals: { ...lastWeek().totals, tokens: query.days === '30' ? 61_240_000 : 18_430_000 } }))
  const { user } = openPage('/')
  await loaded()
  expect(card('Tokens')).toEqual(['18.4M', 'for the published reviews'])
  await user.click(screen.getByRole('button', { name: '30 days' }))
  await waitFor(() => expect(card('Tokens')).toEqual(['61.2M', 'for the published reviews']))
})

// @scenario review-tokens :: Only unknown tokens
test('a period with only unknown tokens', async () => {
  play('get', '/statistics', () =>
    lastWeek({ totals: { ...lastWeek().totals, tokens: null, tokens_per_review: null } }))
  openPage('/')
  await loaded()
  expect(card('Tokens')[0]).toBe('—')
})

test('reviews without a finding', async () => {
  play('get', '/statistics', () => lastWeek({
    totals: { ...lastWeek().totals, findings: 0 }, severities: statistics().severities, categories: [],
  }))
  openPage('/')
  await loaded()
  expect(bars('Findings by severity')).toEqual([['Critical', '0'], ['Major', '0'], ['Minor', '0']])
  expect(screen.getByText('No findings in this period')).toBeVisible()
})

test('the filters stay when the statistics do not load', async () => {
  play('get', '/statistics', noAnswer)
  openPage('/')
  expect(await screen.findByText(NO_ANSWER)).toBeVisible()
  expect(screen.getByRole('button', { name: 'Try again' })).toBeEnabled()
  expect(screen.getByRole('button', { name: '30 days' })).toBeEnabled()
})
