import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type { Hold, QueueEntry } from '../../api/types'
import { ago, failedEntry, queueEntry, review, status } from '../../test/answers'
import { play, playServer, refuse, wait } from '../../test/play'
import { openPage, passTime, setClock } from '../../test/render'

const TODAY = '2026-12-29T'

beforeEach(() => {
  setClock() // 12:04 UTC
  playServer()
})

const table = (name: string) => screen.findByRole('table', { name })
const rowsOf = async (name: string) => within(await table(name)).getAllByRole('row').slice(1)
const cellsOf = (row: HTMLElement) => within(row).getAllByRole('cell')
const card = (name: string) => screen.findByRole('article', { name })
const startsOf = async () => (await rowsOf('Waiting')).map((row) => cellsOf(row)[2]!.textContent)

const running = (fields: Partial<QueueEntry> = {}) => queueEntry({
  state: 'running', attempts: 1, queued_at: `${TODAY}11:57:00Z`, started_at: `${TODAY}11:58:00Z`, ...fields,
})

/** Four reviews that wait, each for another reason, and the running review of `acme/core-billing`. */
const fourReasons = () => [
  running({ id: 1 }),
  queueEntry({ id: 2, repository: 'acme/checkout-ui', number: 2208 }),
  queueEntry({ id: 3, repository: 'acme/core-billing', number: 4825 }),
  queueEntry({
    id: 4, repository: 'acme/ml-inference', number: 912, attempts: 1, error: 'The model did not answer',
    not_before: `${TODAY}12:07:00Z`,
  }),
  queueEntry({ id: 5, repository: 'acme/docs-site', number: 77, not_before: `${TODAY}12:05:00Z` }),
]

const steps = (card: HTMLElement) =>
  within(card).getAllByRole('listitem').map((step) => [...step.children].map((part) => part.textContent))

// @scenario review-pages :: Running review in the queue
test('a running review shows its steps, its attempt and how long it runs', async () => {
  play('get', '/queue', [running({
    steps: [{ name: 'code ready', at: `${TODAY}11:58:40Z` }, { name: 'reviewer asked', at: `${TODAY}11:59:10Z` }],
  })])
  openPage('/queue')
  const shown = await card('acme/core-billing #4821')
  expect(steps(shown)).toEqual([
    ['Queued', '11:57'], ['Started', '11:58'], ['Code ready', '11:58'], ['Reviewer asked', '11:59'],
    ['Reviewer answered', 'now'], ['Published', '—'],
  ])
  expect(within(shown).getByText('Attempt 1 of 3')).toBeVisible()
  expect(within(shown).getByText(/^Runs for/).textContent).toMatch(/^Runs for 6 min( \d s)?$/)
  await passTime(60)
  expect(within(shown).getByText(/^Runs for/).textContent).toMatch(/^Runs for 7 min( \d s)?$/)
})

test('a review that has just started has no time of its attempt yet', async () => {
  play('get', '/queue', [running({ attempts: 1, started_at: null })])
  openPage('/queue')
  const shown = await card('acme/core-billing #4821')
  expect(steps(shown)).toEqual([
    ['Queued', '11:57'], ['Started', 'now'], ['Code ready', '—'], ['Reviewer asked', '—'], ['Reviewer answered', '—'],
    ['Published', '—'],
  ])
  expect(within(shown).getByText('Attempt 2 of 3')).toBeVisible()
  expect(within(shown).queryByText(/Runs for/)).not.toBeInTheDocument()
})

// @scenario review-pages :: Places in use
test('the queue shows how many places are in use', async () => {
  play('get', '/status', () => status({ max_parallel: 3, running: 2 }))
  play('get', '/queue', [running({ id: 1 }), running({ id: 2, repository: 'acme/auth-gateway' })])
  openPage('/queue')
  expect(await screen.findByText('2 of 3 places in use')).toBeVisible()
})

test('without the number of places the queue shows only the ones in use', async () => {
  play('get', '/status', () => status({ max_parallel: null, running: 1 }))
  play('get', '/queue', [running()])
  openPage('/queue')
  expect(await screen.findByText('1 place in use')).toBeVisible()
})

// @scenario review-pages :: Queue changes by itself
test('a published review leaves the queue without an action', async () => {
  let queue = [running({ id: 1 }), running({ id: 2, repository: 'acme/auth-gateway', number: 1094 })]
  play('get', '/queue', () => queue)
  openPage('/queue')
  expect(await card('acme/core-billing #4821')).toBeVisible()
  queue = queue.slice(1)
  await passTime(9)
  await waitFor(() => expect(screen.queryByText('acme/core-billing #4821')).not.toBeInTheDocument(), { timeout: 900 })
  expect(screen.getByRole('article', { name: 'acme/auth-gateway #1094' })).toBeVisible()
})

// @scenario review-pages :: Open a review from the queue
test.each([
  ['running', running({ id: 31 })],
  ['waiting', queueEntry({ id: 31 })],
  ['failed', queueEntry({ id: 31, state: 'failed', attempts: 3, finished_at: ago({ days: 1 }) })],
])('the name of a %s review opens its page', async (_, entry) => {
  play('get', '/queue', [entry])
  const asked = play('get', '/reviews/:id', review({ id: 31 }))
  const { user } = openPage('/queue')
  await user.click(await screen.findByRole('link', { name: 'acme/core-billing #4821' }))
  expect(window.location.pathname).toBe('/reviews/31')
  expect(screen.queryByRole('heading', { level: 1, name: 'Queue' })).not.toBeInTheDocument()
  expect(asked.every(({ path }) => path === '/reviews/31')).toBe(true)
})

// @scenario review-pages :: Reasons to wait
test('each waiting review shows its place and why it waits', async () => {
  play('get', '/queue', fourReasons())
  openPage('/queue')
  const rows = await rowsOf('Waiting')
  expect(rows.map((row) => cellsOf(row)[0]!.textContent)).toEqual(['1', '2', '3', '4'])
  expect(within(rows[0]!).getByText('When a place is free')).toBeVisible()
  expect(within(rows[1]!).getByText('After the running review of this repository')).toBeVisible()
  expect(within(rows[2]!).getByText('Next attempt at 12:07')).toBeVisible()
  expect(within(rows[3]!).getByText('Quiet time until 12:05')).toBeVisible()
  expect(cellsOf(rows[0]!)[4]).toHaveTextContent('2 min ago')
})

// @scenario review-pages :: Two reasons to wait
test('after the quiet time the next reason shows', async () => {
  play('get', '/queue', [running({ id: 1 }), queueEntry({ id: 2, number: 4825, not_before: `${TODAY}12:05:00Z` })])
  openPage('/queue')
  expect(await startsOf()).toEqual(['Quiet time until 12:05'])
  await passTime(61)
  expect(await startsOf()).toEqual(['After the running review of this repository'])
})

// @scenario review-pages :: Failed attempt of a waiting review
test('a waiting review shows its failed attempt', async () => {
  play('get', '/queue', [queueEntry({ attempts: 1, error: 'The model did not answer', not_before: ago({ minutes: 1 }) })])
  openPage('/queue')
  const [row] = await rowsOf('Waiting')
  expect(cellsOf(row!)[3]!.textContent).toBe('1 of 3')
  expect(within(row!).getByText('The model did not answer')).toBeVisible()
})

// @scenario review-pages :: Requested review in the queue
test('a waiting review shows who asked for it', async () => {
  play('get', '/queue', [queueEntry({ id: 1, requested_by: 'anna' }), queueEntry({ id: 2, number: 4825 })])
  openPage('/queue')
  const rows = await rowsOf('Waiting')
  expect(within(rows[0]!).getByText('Requested by anna')).toBeVisible()
  expect(within(rows[1]!).queryByText(/Requested by/)).not.toBeInTheDocument()
})

// @scenario review-pages :: Empty queue on the page
test('an empty queue says so and offers a request', async () => {
  const { user } = openPage('/queue')
  const heading = await screen.findByRole('heading', { name: 'The queue is empty' })
  const section = within(heading.closest('section')!)
  expect(section.getByText('No review runs, waits or failed in the last 7 days.')).toBeVisible()
  await user.click(section.getByRole('button', { name: 'Request a review' }))
  expect(screen.getByRole('dialog', { name: 'Request a review' })).toBeVisible()
})

test('placeholders show while the queue loads', async () => {
  play('get', '/queue', wait)
  openPage('/queue')
  expect(await screen.findByRole('status', { name: 'Loading' })).toBeVisible()
  expect(screen.getByRole('heading', { level: 1, name: 'Queue' })).toBeVisible()
  expect(screen.queryByText('The queue is empty')).not.toBeInTheDocument()
})

const failed = () => queueEntry({
  id: 41, repository: 'acme/ml-inference', number: 905, state: 'failed', attempts: 3, error: 'The model did not answer',
  finished_at: '2026-12-28T18:22:00Z',
})

// @scenario review-pages :: Open a failed review
test('"Open" at a failed review opens its page', async () => {
  play('get', '/queue', [failed()])
  play('get', '/reviews/:id', review({ id: 41 }))
  const { user } = openPage('/queue')
  const [row] = await rowsOf('Failed')
  expect(cellsOf(row!).slice(1, 4).map((cell) => cell.textContent))
    .toEqual(['The model did not answer', '3 of 3', 'Yesterday, 18:22'])
  await user.click(within(row!).getByRole('link', { name: 'Open' }))
  expect(window.location.pathname).toBe('/reviews/41')
  expect(screen.queryByRole('heading', { level: 1, name: 'Queue' })).not.toBeInTheDocument()
})

// @scenario review-pages :: Repeat from the queue
test('"Repeat" at a failed review puts a new review into the queue', async () => {
  let queue = [failed()]
  play('get', '/queue', () => queue)
  const sent = play('post', '/reviews/:id/repeat', () => {
    const next = queueEntry({ id: 42, repository: 'acme/ml-inference', number: 905, requested_by: 'anna' })
    queue = [next, failed()]
    return next
  })
  const { user } = openPage('/queue')
  await user.click(await screen.findByRole('button', { name: 'Repeat' }))
  const [row] = await rowsOf('Waiting')
  expect(within(row!).getByRole('link', { name: 'acme/ml-inference #905' })).toHaveAttribute('href', '/reviews/42')
  expect(cellsOf(row!)[3]!.textContent).toBe('0 of 3')
  expect(sent).toEqual([{ path: '/reviews/41/repeat', query: {}, body: undefined }])
})

const held = (hold: Hold) => play('get', '/status', () => status({ waiting: 4, hold }))
const fourWaiting = () => fourReasons().slice(1)
const notice = async () => (await screen.findByText(/used up/)).closest('p')!.textContent

// @scenario subscription-limits :: Notice on the queue
test('a used-up limit shows on the queue and at each waiting review', async () => {
  held({ limits: ['week'], until: '2026-12-31T09:00:00Z' })
  play('get', '/queue', fourWaiting())
  const moved = play('post', '/reviews/:id/move-to-front', queueEntry({ id: 5 }))
  const cancelled = play('post', '/reviews/:id/cancel', queueEntry({ id: 2, state: 'cancelled' }))
  const { user } = openPage('/queue')
  expect(await notice()).toBe(
    'The weekly limit of the subscription is used up. 4 reviews wait. The queue goes on by itself on Thu 31 Dec at 09:00.')
  const rows = await rowsOf('Waiting')
  expect(rows).toHaveLength(4)
  for (const row of rows) {
    expect(within(row).getByText('After the limit resets, Thu 31 Dec at 09:00')).toBeVisible()
    expect(within(row).getByRole('button', { name: 'Move to front' })).toBeEnabled()
    expect(within(row).getByRole('button', { name: 'Cancel' })).toBeEnabled()
  }
  await user.click(within(rows[3]!).getByRole('button', { name: 'Move to front' }))
  await waitFor(() => expect(moved.map(({ path }) => path)).toEqual(['/reviews/5/move-to-front']))
  await user.click(within(rows[0]!).getByRole('button', { name: 'Cancel' }))
  await user.click(screen.getByRole('button', { name: 'Cancel review' }))
  await waitFor(() => expect(cancelled.map(({ path }) => path)).toEqual(['/reviews/2/cancel']))
})

// @scenario subscription-limits :: Notice without a name and a time
test('a limit without a name and a time shows on the queue', async () => {
  held({ limits: ['other'], until: null })
  play('get', '/queue', fourWaiting())
  openPage('/queue')
  expect(await notice()).toBe(
    'A limit of the subscription is used up. 4 reviews wait. The queue goes on by itself when the limit resets.')
  const rows = await rowsOf('Waiting')
  expect(rows).toHaveLength(4)
  for (const row of rows) expect(within(row).getByText('After the limit resets')).toBeVisible()
})

// @scenario subscription-limits :: Notice after the reset
test('after the reset the other reasons show again', async () => {
  held({ limits: ['five_hour'], until: `${TODAY}12:04:30Z` })
  play('get', '/queue', [queueEntry()])
  openPage('/queue')
  await waitFor(async () => expect(await startsOf()).toEqual(['After the limit resets, today at 12:04']))
  await passTime(31)
  expect(await startsOf()).toEqual(['When a place is free'])
  expect(screen.queryByText(/used up/)).not.toBeInTheDocument()
})

test('a refused repeat shows its text', async () => {
  play('get', '/queue', [failed()])
  play('post', '/reviews/:id/repeat', refuse(409, 'The pull request is not open'))
  const { user } = openPage('/queue')
  await user.click(await screen.findByRole('button', { name: 'Repeat' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('The pull request is not open')
})

/** The numbers of the pull requests in a table. It reads the table itself: a search by role in many rows takes seconds. */
const numbersOf = (name: string) =>
  [...document.querySelectorAll(`table[aria-label="${name}"] tbody .pull-request > a`)]
    .map((link) => Number(link.textContent.split('#')[1]))
const placesOf = () =>
  [...document.querySelectorAll('table[aria-label="Waiting"] tbody td:first-child')].map((cell) => cell.textContent)
const titlesOf = async (name: string) => [...(await table(name)).querySelectorAll('th')]
const sectionOf = async (name: string) => within((await table(name)).closest('section')!)
const range = (first: number, last: number) => Array.from({ length: last - first + 1 }, (_, index) => first + index)
/** Reviews with the numbers from 1. */
const manyWaiting = (count: number) => range(1, count).map((number) => queueEntry({ id: number, number }))
/** Failed reviews with the numbers from 1001. The first one is the newest. */
const manyFailed = (count: number) => range(1, count).map((index) =>
  failedEntry({ id: 1000 + index, number: 1000 + index, finished_at: ago({ hours: index }) }))

// @scenario list-controls :: Sort the failed reviews
test('the failed reviews are sorted by the time, the pull request and the attempts', async () => {
  play('get', '/queue', [
    failedEntry({ id: 1, repository: 'acme/docs-site', number: 71, attempts: 1, finished_at: ago({ days: 3 }) }),
    failedEntry({ id: 2, repository: 'acme/ml-inference', number: 1005, attempts: 3, finished_at: ago({ hours: 5 }) }),
    failedEntry({ id: 3, repository: 'acme/ml-inference', number: 905, attempts: 2, finished_at: ago({ days: 1 }) }),
  ])
  const { user } = openPage('/queue')
  const titles = await titlesOf('Failed')
  expect(titles.map((title) => title.querySelector('button')?.textContent))
    .toEqual(['Pull request', undefined, 'Attempts', 'Failed', undefined])
  expect(titles.map((title) => title.getAttribute('aria-sort'))).toEqual([null, null, null, 'descending', null])
  expect(numbersOf('Failed')).toEqual([1005, 905, 71])

  const press = async (title: number) => {
    await user.click(titles[title]!.querySelector('button')!)
    return numbersOf('Failed')
  }
  expect(await press(3)).toEqual([71, 905, 1005])
  expect(titles[3]).toHaveAttribute('aria-sort', 'ascending')
  expect(await press(0)).toEqual([71, 905, 1005])
  expect(await press(0)).toEqual([1005, 905, 71])
  expect(await press(2)).toEqual([1005, 905, 71])
  expect(await press(2)).toEqual([71, 905, 1005])
  expect(await press(3)).toEqual([1005, 905, 71])
})

// @scenario list-controls :: Waiting reviews are not sorted
test('the waiting reviews stand in the order in which they start', async () => {
  play('get', '/queue', [
    queueEntry({ id: 1, number: 30, queued_at: ago({ minutes: 5 }) }),
    queueEntry({ id: 2, number: 10, queued_at: ago({ minutes: 9 }), attempts: 2 }),
    queueEntry({ id: 3, number: 20, queued_at: ago({ minutes: 1 }), attempts: 1 }),
  ])
  openPage('/queue')
  const titles = await titlesOf('Waiting')
  expect(titles.map((title) => title.textContent)).toEqual(['Place', 'Pull request', 'Starts', 'Attempts', 'Came in', ''])
  for (const title of titles) {
    expect(title.querySelector('button')).toBeNull()
    expect(title).not.toHaveAttribute('aria-sort')
  }
  expect(screen.queryByLabelText('Sort by')).not.toBeInTheDocument()
  expect(numbersOf('Waiting')).toEqual([30, 10, 20])
  expect(placesOf()).toEqual(['1', '2', '3'])
})

// @scenario list-controls :: List of the waiting reviews with two pages
test('"Move to front" on page 2 of the waiting reviews makes the review the first one', async () => {
  let queue = manyWaiting(55)
  play('get', '/queue', () => queue)
  const sent = play('post', '/reviews/:id/move-to-front', () => {
    const moved = queue[50]!
    queue = [moved, ...queue.filter((review) => review !== moved)]
    return moved
  })
  const { user } = openPage('/queue')
  const waiting = await sectionOf('Waiting')
  expect(placesOf()).toEqual(range(1, 50).map(String))
  await user.click(waiting.getByText('Next'))
  expect(waiting.getByText('51–55 of 55')).toBeVisible()
  expect(placesOf()).toEqual(['51', '52', '53', '54', '55'])
  expect(numbersOf('Waiting')).toEqual([51, 52, 53, 54, 55])

  await user.click(waiting.getAllByText('Move to front')[0]!)
  await waitFor(() => expect(numbersOf('Waiting')).toEqual([50, 52, 53, 54, 55]))
  expect(sent.map(({ path }) => path)).toEqual(['/reviews/51/move-to-front'])
  await user.click(waiting.getByText('Previous'))
  expect(numbersOf('Waiting')).toEqual([51, ...range(1, 49)])
  expect(placesOf()[0]).toBe('1')
})

// @scenario list-controls :: Pages of the failed reviews
test('the failed reviews have their own pages', async () => {
  play('get', '/queue', [...manyWaiting(55), ...manyFailed(60)])
  const { user } = openPage('/queue')
  const [waiting, failed] = [await sectionOf('Waiting'), await sectionOf('Failed')]
  expect(failed.getByText('1–50 of 60')).toBeVisible()
  expect(numbersOf('Failed')).toEqual(range(1001, 1050))
  await user.click(failed.getByText('Next'))
  expect(failed.getByText('51–60 of 60')).toBeVisible()
  expect(numbersOf('Failed')).toEqual(range(1051, 1060))
  expect(waiting.getByText('1–50 of 55')).toBeVisible()
  expect(numbersOf('Waiting')).toEqual(range(1, 50))
})
