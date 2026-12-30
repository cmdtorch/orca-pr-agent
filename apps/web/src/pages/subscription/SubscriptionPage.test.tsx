import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type { Hold, Limits, LimitWeek } from '../../api/types'
import { ago, limits, reviewGroup, statistics, status } from '../../test/answers'
import { noAnswer, play, playServer } from '../../test/play'
import { openPage, passTime, setClock } from '../../test/render'

const TODAY_14 = '2026-12-29T14:00:00Z'
const THURSDAY = '2026-12-31T09:00:00Z'
const DAY = 24 * 3600 * 1000

beforeEach(() => {
  setClock()
  playServer()
})

/** A week by its reset time. */
const week = (resetsAt: string, percent: number): LimitWeek => ({
  starts_at: new Date(Date.parse(resetsAt) - 7 * DAY).toISOString(), resets_at: resetsAt, used_percent: percent,
})

/** Weeks one after the other. The last one ends on Thursday, 31 December. */
const weeks = (...percents: number[]) => percents.map((percent, index) =>
  week(new Date(Date.parse(THURSDAY) - 7 * DAY * (percents.length - 1 - index)).toISOString(), percent))

const present = (fields: Partial<Limits> = {}): Limits => limits({
  five_hour: { used_percent: 42, resets_at: TODAY_14 },
  week: { used_percent: 63, resets_at: THURSDAY },
  reported_at: ago({ minutes: 2 }),
  weeks: weeks(63),
  ...fields,
})

/** The state of the bot and the limits have the same used-up limit. */
function playLimits(answer: Limits, waiting = 0) {
  play('get', '/limits', () => answer)
  play('get', '/status', () => status({ waiting, hold: answer.hold }))
}

const card = async (title: string) => (await screen.findByRole('heading', { name: title })).closest('section')!
const bars = async () =>
  within(await screen.findByRole('list', { name: 'Used per week' })).getAllByRole('listitem')
    .map((item) => [...item.querySelectorAll('span')].map((part) => part.textContent))
const notice = (text: string) => (_: string, element: Element | null) =>
  element?.matches('.notice > p') === true && element.textContent === text

// @scenario subscription-limits :: Present limits
test('the limits of the last report', async () => {
  playLimits(present())
  openPage('/subscription')
  const fiveHour = within(await card('5-hour window'))
  expect(fiveHour.getByText('42%')).toBeVisible()
  expect(fiveHour.getByText('58% left')).toBeVisible()
  expect(fiveHour.getByText('Resets today at 14:00')).toBeVisible()
  const ofWeek = within(await card('Week'))
  expect(ofWeek.getByText('63%')).toBeVisible()
  expect(ofWeek.getByText('37% left')).toBeVisible()
  expect(ofWeek.getByText('Resets Thu 31 Dec at 09:00')).toBeVisible()
  expect(screen.getByText('Updated 2 min ago')).toBeVisible()
})

// @scenario subscription-limits :: Reset time has passed
test('the reset time of the 5-hour window passes', async () => {
  setClock('2026-12-29T13:59:50Z')
  playLimits(present())
  openPage('/subscription')
  const fiveHour = within(await card('5-hour window'))
  expect(fiveHour.getByText('42%')).toBeVisible()
  await passTime(11)
  expect(fiveHour.getByText('0%')).toBeVisible()
  expect(fiveHour.getByText('Reset today at 14:00. New data comes with the next review.')).toBeVisible()
  expect(fiveHour.queryByText('42%')).not.toBeInTheDocument()
  expect(within(await card('Week')).getByText('63%')).toBeVisible()
})

// @scenario subscription-limits :: No limit data
test('no limit was reported yet', async () => {
  play('get', '/statistics', statistics({ repositories: [reviewGroup({ reviews: 1 })] }))
  openPage('/subscription')
  expect(await screen.findByRole('heading', { name: 'No limit data yet' })).toBeVisible()
  expect(screen.getByText('The limits show up after the first review.')).toBeVisible()
  expect(screen.getAllByRole('heading').map((heading) => heading.textContent)).toEqual(['Subscription', 'No limit data yet'])
  expect(screen.queryByText(/Updated/)).not.toBeInTheDocument()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
  expect(screen.queryByRole('list')).not.toBeInTheDocument()
  expect(document.querySelector('.notice')).not.toBeInTheDocument()
})

// @scenario subscription-limits :: Limit is used up before the first report
test('the first review was refused because of a limit', async () => {
  playLimits(limits({ hold: { limits: ['week'], until: THURSDAY }, weeks: weeks(100) }), 1)
  openPage('/subscription')
  const empty = await screen.findByRole('heading', { name: 'No limit data yet' })
  const line = await screen.findByText(notice(
    'The weekly limit of the subscription is used up. 1 review waits. The queue goes on by itself on Thu 31 Dec at 09:00.'))
  expect(line.compareDocumentPosition(empty)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
  expect(screen.queryByRole('list')).not.toBeInTheDocument()
})

// @scenario subscription-limits :: Weekly reset has passed
test('no review ran after the weekly reset', async () => {
  const reset = '2026-12-29T09:00:00Z'
  playLimits(present({
    week: { used_percent: 63, resets_at: reset }, reported_at: ago({ hours: 5 }),
    weeks: [week('2026-12-22T09:00:00Z', 77), week(reset, 63)],
  }))
  openPage('/subscription')
  const ofWeek = within(await card('Week'))
  expect(ofWeek.getByText('0%')).toBeVisible()
  expect(ofWeek.getByText('Reset today at 09:00. New data comes with the next review.')).toBeVisible()
  expect(await bars()).toEqual([['15 Dec', '77%'], ['22 Dec', '63%']])
})

// @scenario subscription-limits :: Bars of the weeks
test('each week has a bar', async () => {
  playLimits(present({ weeks: weeks(48, 71, 90, 66, 82, 91, 77, 63) }))
  openPage('/subscription')
  expect(await bars()).toEqual([
    ['5 Nov', '48%'], ['12 Nov', '71%'], ['19 Nov', '90%'], ['26 Nov', '66%'], ['3 Dec', '82%'], ['10 Dec', '91%'],
    ['17 Dec', '77%'], ['Now', '63%'],
  ])
  expect(screen.queryByText(/used up/)).not.toBeInTheDocument()
})

test('a week without a review has no bar', async () => {
  playLimits(present({ weeks: [week('2026-12-10T09:00:00Z', 20), week(THURSDAY, 63)] }))
  openPage('/subscription')
  expect(await bars()).toEqual([['3 Dec', '20%'], ['Now', '63%']])
})

// @scenario subscription-limits :: Week with a used-up limit
test('the text under the chart names the weeks with a used-up limit', async () => {
  playLimits(present({ weeks: weeks(48, 71, 100, 66, 82, 91, 77, 100) }))
  const { unmount } = openPage('/subscription')
  expect(await screen.findByText('In the week of 19 Nov the limit was used up.')).toBeVisible()
  unmount()

  playLimits(present({ weeks: weeks(48, 71, 100, 66, 82, 100, 77, 100) }))
  const second = openPage('/subscription')
  expect(await screen.findByText('In the weeks of 19 Nov and 10 Dec the limit was used up.')).toBeVisible()
  second.unmount()

  playLimits(present({ weeks: weeks(100, 71, 100, 66, 82, 100, 77, 63) }))
  openPage('/subscription')
  expect(await screen.findByText('In the weeks of 5 Nov, 19 Nov and 10 Dec the limit was used up.')).toBeVisible()
})

// @scenario subscription-limits :: Notice on the subscription page
test('the 5-hour limit is used up', async () => {
  playLimits(present({
    five_hour: { used_percent: 100, resets_at: TODAY_14 }, hold: { limits: ['five_hour'], until: TODAY_14 },
  }), 1)
  openPage('/subscription')
  expect(await screen.findByText(notice(
    'The 5-hour limit of the subscription is used up. 1 review waits. The queue goes on by itself today at 14:00.')))
    .toBeVisible()
  const fiveHour = within(await card('5-hour window'))
  expect(fiveHour.getByText('100%')).toBeVisible()
  expect(fiveHour.getByText('Used up')).toBeVisible()
  expect(within(await card('Week')).getByText('37% left')).toBeVisible()
})

const both: Hold = { limits: ['five_hour', 'week'], until: THURSDAY }

// @scenario subscription-limits :: Notice for both limits
test('both limits are used up', async () => {
  playLimits(present({
    five_hour: { used_percent: 100, resets_at: TODAY_14 }, week: { used_percent: 100, resets_at: THURSDAY }, hold: both,
  }), 4)
  openPage('/subscription')
  expect(await screen.findByText(notice(
    'The 5-hour and the weekly limit of the subscription are used up. 4 reviews wait. '
    + 'The queue goes on by itself on Thu 31 Dec at 09:00.'))).toBeVisible()
})

// @scenario subscription-limits :: Notice without a name and a time
test('a limit without a name and a time keeps the last report', async () => {
  playLimits(present({ hold: { limits: ['other'], until: null } }), 4)
  openPage('/subscription')
  expect(await screen.findByText(notice(
    'A limit of the subscription is used up. 4 reviews wait. The queue goes on by itself when the limit resets.')))
    .toBeVisible()
  const fiveHour = within(await card('5-hour window'))
  expect(fiveHour.getByText('42%')).toBeVisible()
  expect(fiveHour.getByText('58% left')).toBeVisible()
  const ofWeek = within(await card('Week'))
  expect(ofWeek.getByText('63%')).toBeVisible()
  expect(ofWeek.getByText('37% left')).toBeVisible()
})

// @scenario subscription-limits :: Notice without waiting reviews
test('no review waits for the limit', async () => {
  playLimits(present({
    week: { used_percent: 100, resets_at: THURSDAY }, hold: { limits: ['week'], until: THURSDAY },
  }))
  openPage('/subscription')
  expect(await screen.findByText(notice(
    'The weekly limit of the subscription is used up. No review waits. '
    + 'The queue goes on by itself on Thu 31 Dec at 09:00.'))).toBeVisible()
})

// @scenario subscription-limits :: Notice after the reset
test('the notice goes away at the reset time', async () => {
  setClock('2026-12-29T13:59:50Z')
  playLimits(present({
    five_hour: { used_percent: 100, resets_at: TODAY_14 }, hold: { limits: ['five_hour'], until: TODAY_14 },
  }), 1)
  openPage('/subscription')
  await waitFor(() => expect(document.querySelector('.notice')).toBeVisible())
  await passTime(11)
  expect(document.querySelector('.notice')).not.toBeInTheDocument()
  expect(within(await card('5-hour window')).getByText('0%')).toBeVisible()
})

test('one window was reported, without a reset time', async () => {
  playLimits(present({ five_hour: { used_percent: 100, resets_at: null }, week: null, weeks: [] }))
  openPage('/subscription')
  expect(within(await card('5-hour window')).getByText('The reset time is not known')).toBeVisible()
  const ofWeek = within(await card('Week'))
  expect(ofWeek.getByText('—')).toBeVisible()
  expect(ofWeek.getByText('No data yet')).toBeVisible()
  expect(within(await card('Used per week')).getByText('No data yet')).toBeVisible()
})

const rows = async () =>
  within(await screen.findByRole('table', { name: 'Tokens of the reviews, 7 days' })).getAllByRole('row')
    .map((row) => [...row.children].map((cell) => cell.textContent))
const HEAD = ['Repository', 'Reviews', 'Tokens', 'Per review']
const totals = (reviews: number, tokens: number | null, perReview: number | null) =>
  ({ ...statistics().totals, reviews, tokens, tokens_per_review: perReview })

// @scenario review-tokens :: Tokens by repository
test('the tokens of each repository', async () => {
  playLimits(present())
  const sent = play('get', '/statistics', statistics({
    totals: totals(3, 600_000, 200_000),
    repositories: [
      reviewGroup({ name: 'acme/core-billing', reviews: 2, tokens: 400_000, tokens_per_review: 200_000 }),
      reviewGroup({ name: 'acme/auth-gateway', reviews: 1, tokens: 200_000, tokens_per_review: 200_000 }),
      reviewGroup({ name: 'acme/docs-site', reviews: 0, open_pull_requests: 3 }),
    ],
  }))
  openPage('/subscription')
  expect(await rows()).toEqual([
    HEAD, ['acme/core-billing', '2', '400K', '200K'], ['acme/auth-gateway', '1', '200K', '200K'],
    ['All', '3', '600K', '200K'],
  ])
  expect(sent.map(({ query }) => query)).toEqual([{ days: '7' }])
})

// @scenario review-tokens :: Only unknown tokens
test('no review has a number of tokens', async () => {
  playLimits(present())
  play('get', '/statistics', statistics({
    totals: totals(2, null, null), repositories: [reviewGroup({ name: 'acme/core-billing', reviews: 2 })],
  }))
  openPage('/subscription')
  expect(await rows()).toEqual([HEAD, ['acme/core-billing', '2', '—', '—'], ['All', '2', '—', '—']])
})

// @scenario review-tokens :: Average with unknown tokens
test('the average leaves out a review without a number', async () => {
  playLimits(present())
  play('get', '/statistics', statistics({
    totals: totals(2, 100_000, 100_000),
    repositories: [reviewGroup({ name: 'acme/core-billing', reviews: 2, tokens: 100_000, tokens_per_review: 100_000 })],
  }))
  openPage('/subscription')
  expect(await rows()).toEqual([HEAD, ['acme/core-billing', '2', '100K', '100K'], ['All', '2', '100K', '100K']])
})

const names = async () => (await rows()).slice(1).map(([name]) => name)
const titleButton = async (name: string) =>
  within(await screen.findByRole('table', { name: 'Tokens of the reviews, 7 days' })).getByRole('button', { name })

// @scenario list-controls :: Row with the sum
test('the row with the sum stays the last one in every order', async () => {
  playLimits(present())
  play('get', '/statistics', statistics({
    totals: totals(18, 900_000, 60_000),
    repositories: [
      reviewGroup({ name: 'acme/docs-site', reviews: 3, tokens: null }),
      reviewGroup({ name: 'acme/auth-gateway', reviews: 10, tokens: 200_000, tokens_per_review: 20_000 }),
      reviewGroup({ name: 'acme/core-billing', reviews: 5, tokens: 700_000, tokens_per_review: 140_000 }),
    ],
  }))
  const { user } = openPage('/subscription')
  const [docs, auth, core] = ['acme/docs-site', 'acme/auth-gateway', 'acme/core-billing']
  expect(await names()).toEqual([core, auth, docs, 'All'])
  expect(screen.getAllByRole('columnheader').map((title) => title.getAttribute('aria-sort')))
    .toEqual([null, null, 'descending', null])

  const press = async (name: string) => {
    await user.click(await titleButton(name))
    return names()
  }
  expect(await press('Tokens')).toEqual([auth, core, docs, 'All'])
  expect(await press('Tokens')).toEqual([core, auth, docs, 'All'])
  expect(await press('Repository')).toEqual([auth, core, docs, 'All'])
  expect(await press('Repository')).toEqual([docs, core, auth, 'All'])
  expect(await press('Reviews')).toEqual([auth, core, docs, 'All'])
  expect(await press('Reviews')).toEqual([docs, core, auth, 'All'])
  expect(await press('Per review')).toEqual([core, auth, docs, 'All'])
  expect(await press('Per review')).toEqual([auth, core, docs, 'All'])
  expect((await rows()).at(-1)).toEqual(['All', '18', '900K', '60K'])
})

// @scenario list-controls :: Row with the sum on two pages
test('both pages of the tokens end with the sums of all repositories', async () => {
  playLimits(present())
  play('get', '/statistics', statistics({
    totals: totals(120, 1_830_000, 15_250),
    repositories: [
      ...Array.from({ length: 60 }, (_, index) => reviewGroup({
        name: `acme/r${index + 1}`, reviews: 2, tokens: (60 - index) * 1000, tokens_per_review: (60 - index) * 500,
      })),
      reviewGroup({ name: 'acme/only-open', open_pull_requests: 1 }),
    ],
  }))
  const { user } = openPage('/subscription')
  const first = await names()
  expect(first).toHaveLength(51)
  expect(first.slice(0, 2)).toEqual(['acme/r1', 'acme/r2'])
  const sums = (await rows()).at(-1)
  expect(sums).toEqual(['All', '120', '1.8M', '15K'])
  expect(screen.getByText('1–50 of 60')).toBeVisible()

  await user.click(screen.getByRole('button', { name: 'Next' }))
  expect(await names()).toEqual([...Array.from({ length: 10 }, (_, index) => `acme/r${index + 51}`), 'All'])
  expect((await rows()).at(-1)).toEqual(sums)
  expect(screen.getByText('51–60 of 60')).toBeVisible()
})

test('the limits stay when the tokens do not load', async () => {
  playLimits(present())
  play('get', '/statistics', noAnswer)
  openPage('/subscription')
  expect(await screen.findByRole('heading', { name: 'The data did not load' })).toBeVisible()
  expect(within(await card('Week')).getByText('63%')).toBeVisible()
})
