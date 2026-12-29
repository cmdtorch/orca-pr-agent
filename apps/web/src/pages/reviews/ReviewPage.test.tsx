import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type { Review } from '../../api/types'
import { attempt, finding, queueEntry, review } from '../../test/answers'
import { play, playServer, refuse, wait } from '../../test/play'
import { openPage, passTime, setClock } from '../../test/render'

const main = () => within(screen.getByRole('main'))
const repeatButton = () => main().queryByRole('button', { name: 'Repeat' })

/** The card with this heading. */
const card = async (heading: string) =>
  within((await screen.findByRole('heading', { name: heading })).closest<HTMLElement>('.card')!)

/** The lines of an attempt, as ["Queued", "10:42:03"]. */
const steps = async (heading: string) =>
  (await card(heading)).getAllByRole('listitem').map((line) => [...line.children].map((part) => part.textContent))

/** The value under a name, for example "Tokens". */
const fact = (name: string) => screen.getByText(name, { selector: 'dt' }).nextElementSibling

async function open(fields: Partial<Review>) {
  const one = review(fields)
  play('get', '/reviews/:id', one)
  const page = openPage(`/reviews/${one.id}`)
  expect(await screen.findByRole('heading', { level: 1, name: one.title })).toBeVisible()
  return page
}

beforeEach(() => {
  setClock()
  playServer()
})

const FAILED_ONCE = [
  attempt({
    finished_at: '2026-12-29T10:48:10Z',
    error: 'The model answered with an error: overloaded',
    steps: [{ name: 'code ready', at: '2026-12-29T10:42:20Z' }, { name: 'reviewer asked', at: '2026-12-29T10:42:26Z' }],
  }),
  attempt({
    number: 2,
    started_at: '2026-12-29T10:53:10Z',
    finished_at: '2026-12-29T10:59:16Z',
    steps: [
      { name: 'code ready', at: '2026-12-29T10:53:24Z' },
      { name: 'reviewer asked', at: '2026-12-29T10:53:31Z' },
      { name: 'reviewer answered', at: '2026-12-29T10:59:08Z' },
      { name: 'published', at: '2026-12-29T10:59:15Z' },
    ],
  }),
]

// @scenario review-pages :: Review that is done
test('a review that is done shows its verdict, its summary and its findings', async () => {
  await open({
    attempts: FAILED_ONCE,
    findings: [
      finding(),
      finding({ severity: 'major', category: 'tests', confidence: 8, title: 'No test for a negative amount',
        text: 'A credit note has negative lines.', file: 'src/tax/round.test.ts', line: 12 }),
      finding({ severity: 'minor', category: 'rules', confidence: 10, title: 'The name does not say its unit',
        text: 'The team rule asks for the unit.', line: 7 }),
    ],
  })
  const head = await card('fix: round tax to two digits')
  for (const text of ['acme/core-billing #4818', 'Done', 'Not ready', 'Medium risk', '3 findings',
    'The change rounds the tax of each invoice line.']) expect(head.getByText(text)).toBeVisible()
  expect(['Author', 'Commit', 'Duration', 'Model', 'Tokens', 'Attempts'].map((name) => fact(name)?.textContent))
    .toEqual(['alexey-k', '9f31c0e', '6 min 05 s', 'opus', '212K', '2 of 3'])

  const found: [string, string[]][] = [
    ['The invoice total can differ from its lines', ['Critical', 'Bug', 'Confidence 9 of 10', 'src/tax/round.ts:41',
      'Each line is rounded before the sum.']],
    ['No test for a negative amount', ['Major', 'Tests', 'Confidence 8 of 10', 'src/tax/round.test.ts:12',
      'A credit note has negative lines.']],
    ['The name does not say its unit', ['Minor', 'Team rule', 'Confidence 10 of 10', 'src/tax/round.ts:7',
      'The team rule asks for the unit.']],
  ]
  for (const [title, texts] of found) {
    const one = await card(title)
    for (const text of texts) expect(one.getByText(text)).toBeVisible()
    expect(one.queryByText('Not confirmed')).not.toBeInTheDocument()
  }
})

// @scenario review-pages :: Review that is done
test('a review that is done shows both attempts, the first one with its error', async () => {
  await open({ attempts: FAILED_ONCE })
  const attempts = main().getAllByRole('heading', { name: /^Attempt \d/ }).map((heading) => heading.textContent)
  expect(attempts).toEqual(['Attempt 2', 'Attempt 1'])
  expect((await card('Attempt 2')).getByText('Published', { selector: '.badge' })).toBeVisible()
  expect(await steps('Attempt 2')).toEqual([
    ['Queued', '10:48:10'], ['Started', '10:53:10'], ['Code ready', '10:53:24'], ['Reviewer asked', '10:53:31'],
    ['Reviewer answered', '10:59:08'], ['Published', '10:59:15'],
  ])
  const first = await card('Attempt 1')
  expect(first.getByText('Failed')).toBeVisible()
  expect(first.getByText('10:48:10 The model answered with an error: overloaded')).toBeVisible()
  expect(await steps('Attempt 1')).toEqual([
    ['Queued', '10:42:03'], ['Started', '10:42:05'], ['Code ready', '10:42:20'], ['Reviewer asked', '10:42:26'],
  ])
})

// @scenario review-pages :: Review that is done
test('the links of a review lead to GitHub and back to the list', async () => {
  const url = 'https://github.com/acme/core-billing/pull/4818#pullrequestreview-77'
  const { user } = await open({ url })
  expect(screen.getByRole('link', { name: 'Open on GitHub' })).toHaveAttribute('href', url)
  await user.click(main().getByRole('link', { name: 'Reviews' }))
  expect(await screen.findByRole('heading', { level: 1, name: 'Reviews' })).toBeVisible()
  expect(window.location.pathname).toBe('/reviews')
})

test('an attempt that went over midnight shows the day of each time', async () => {
  await open({ queued_at: '2026-12-28T23:58:00Z', attempts: [attempt({ started_at: '2026-12-28T23:59:50Z',
    finished_at: '2026-12-29T00:06:00Z', steps: [{ name: 'code ready', at: '2026-12-29T00:00:10Z' }] })] })
  expect(await steps('Attempt 1')).toEqual([
    ['Queued', '28 Dec, 23:58:00'], ['Started', '28 Dec, 23:59:50'], ['Code ready', '29 Dec, 00:00:10'],
  ])
})

test('texts of other people show as text', async () => {
  const text = '<img src=x onerror="alert(1)"> <b>bold</b>'
  await open({ title: text, summary: `Summary ${text}`, findings: [finding({ title: `Title ${text}`, text: `Text ${text}` })] })
  for (const part of [text, `Summary ${text}`, `Title ${text}`, `Text ${text}`]) {
    expect(main().getByText(part)).toBeVisible()
  }
  expect(screen.getByRole('main').querySelector('img, b')).toBeNull()
})

test('a review without a finding says so', async () => {
  await open({ verdict: 'ready', risk: 'low' })
  expect((await card('fix: round tax to two digits')).getByText('0 findings')).toBeVisible()
  expect(screen.getByText('The review has no findings.')).toBeVisible()
})

// @scenario review-pages :: Finding that is not confirmed
test('a finding that was not confirmed has a mark', async () => {
  await open({ findings: [finding({ title: 'Sure' }), finding({ title: 'Not sure', confidence: 5, confirmed: false })] })
  expect((await card('Not sure')).getByText('Not confirmed')).toBeVisible()
  expect((await card('Sure')).queryByText('Not confirmed')).not.toBeInTheDocument()
})

/** A review without a result. */
const nothing = {
  verdict: null, risk: null, summary: null, model: null, duration_seconds: null, published_at: null, findings: [],
  tokens: null, url: 'https://github.com/acme/core-billing/pull/4818',
} satisfies Partial<Review>

// @scenario review-pages :: Review that failed
test('a failed review shows the last step and the error of each attempt', async () => {
  const at = '2026-12-28T16:30:00Z'
  await open({
    ...nothing,
    state: 'failed',
    error: 'GitHub refused the access token ***',
    attempts: [
      attempt({ number: 1, started_at: '2026-12-28T16:20:14Z', error: 'The model did not answer in 40 minutes',
        steps: [{ name: 'code ready', at }, { name: 'reviewer asked', at }] }),
      attempt({ number: 2, started_at: '2026-12-28T17:05:20Z', error: 'GitHub did not answer',
        steps: [{ name: 'code ready', at }] }),
      attempt({ number: 3, started_at: '2026-12-28T17:50:31Z', error: 'GitHub refused the access token ***', steps: [] }),
    ],
  })
  expect(main().getByText(/^No review was published\./)).toBeVisible()
  expect(main().getByText('Failed')).toBeVisible()
  const [, ...rows] = within(screen.getByRole('table', { name: 'Attempts' })).getAllByRole('row')
  expect(rows.map((row) => within(row).getAllByRole('cell').map((cell) => cell.textContent))).toEqual([
    ['1', '28 Dec, 16:20:14', 'Reviewer asked', 'The model did not answer in 40 minutes'],
    ['2', '28 Dec, 17:05:20', 'Code ready', 'GitHub did not answer'],
    ['3', '28 Dec, 17:50:31', 'Started', 'GitHub refused the access token ***'],
  ])
  expect(screen.getByRole('link', { name: 'Open on GitHub' })).toHaveAttribute('href', nothing.url)
})

// @scenario review-pages :: Review that was cancelled
test.each([
  ['anna', null, 'Cancelled by anna'],
  [null, 'A newer commit came', 'A newer commit came'],
])('a cancelled review says who or what cancelled it: %s %s', async (cancelled_by, cancel_reason, text) => {
  await open({ ...nothing, state: 'cancelled', cancelled_by, cancel_reason, attempts: [] })
  expect(main().getByText(text)).toBeVisible()
  expect(main().getByText('Cancelled')).toBeVisible()
  expect(repeatButton()).toBeEnabled()
})

// @scenario review-pages :: Review with a note
test('a review with a note shows it and no verdict', async () => {
  await open({ ...nothing, state: 'done', note: 'Only the base branch was merged in' })
  expect(main().getByText('Only the base branch was merged in')).toBeVisible()
  expect(main().getAllByText('Done')[0]).toBeVisible()
  for (const verdict of ['Ready', 'Not ready']) expect(main().queryByText(verdict)).not.toBeInTheDocument()
  expect(main().queryByText(/risk|finding/i)).not.toBeInTheDocument()
})

// @scenario review-pages :: Repeat from the page of a review
test.each(['done', 'failed', 'cancelled'] as const)('"Repeat" at a review that is %s opens the queue with the new one',
  async (state) => {
    const { user } = await open({ id: 7, state, ...(state !== 'done' && nothing) })
    const sent = play('post', '/reviews/:id/repeat', () => {
      const entry = queueEntry({ id: 8, number: 4818, title: 'fix: round tax to two digits', requested_by: 'anna' })
      play('get', '/queue', [entry])
      return entry
    })
    await user.click(repeatButton()!)
    expect(await screen.findByRole('heading', { level: 1, name: 'Queue' })).toBeVisible()
    expect(window.location.pathname).toBe('/queue')
    expect(sent).toEqual([{ path: '/reviews/7/repeat', query: {}, body: undefined }])
    expect(await main().findByRole('link', { name: 'acme/core-billing #4818' })).toHaveAttribute('href', '/reviews/8')
    expect(main().getByText('Requested by anna')).toBeVisible()
  })

test('a refused "Repeat" says why and stays on the page', async () => {
  const { user } = await open({})
  play('post', '/reviews/:id/repeat', refuse(409, 'The pull request is not open'))
  await user.click(repeatButton()!)
  expect(await screen.findByRole('alert')).toHaveTextContent('The pull request is not open')
  expect(window.location.pathname).toBe('/reviews/7')
  await waitFor(() => expect(repeatButton()).toBeEnabled())
})

// @scenario review-pages :: Review that is not finished
test('a review that waits shows when it came in and when its attempts failed, without "Repeat"', async () => {
  await open({ ...nothing, state: 'waiting', finished_at: null, attempts: [] })
  expect(repeatButton()).not.toBeInTheDocument()
  expect(await steps('Attempt 1')).toEqual([['Queued', '10:42:03']])
  play('get', '/reviews/:id', review({ ...nothing, state: 'waiting', finished_at: null, attempts: FAILED_ONCE.slice(0, 1) }))
  await passTime(5)
  expect(await steps('Attempt 2')).toEqual([['Queued', '10:48:10']])
  expect((await card('Attempt 2')).getByText('Waiting')).toBeVisible()
  expect(await steps('Attempt 1')).toHaveLength(4)
  expect(repeatButton()).not.toBeInTheDocument()
})

// @scenario review-pages :: Review that is not finished
test('a review that runs shows the steps that are done, and the next ones by itself', async () => {
  const running = attempt({ finished_at: null, steps: [{ name: 'code ready', at: '2026-12-29T10:42:20Z' }] })
  const unfinished = { ...nothing, state: 'running', finished_at: null } as const
  await open({ ...unfinished, attempts: [running] })
  const done = [['Queued', '10:42:03'], ['Started', '10:42:05'], ['Code ready', '10:42:20']]
  expect(await steps('Attempt 1')).toEqual(done)
  expect((await card('Attempt 1')).getByText('Running')).toBeVisible()
  expect(repeatButton()).not.toBeInTheDocument()
  play('get', '/reviews/:id', review({ ...unfinished, attempts: [{ ...running,
    steps: [...running.steps, { name: 'reviewer asked', at: '2026-12-29T10:42:26Z' }] }] }))
  await passTime(5)
  await waitFor(async () => expect(await steps('Attempt 1')).toEqual([...done, ['Reviewer asked', '10:42:26']]))
})

// @scenario review-pages :: Review does not exist
test.each(['/reviews/99', '/reviews/abc'])('the address %s of no review leads to the list', async (address) => {
  const { user } = openPage(address)
  expect(await screen.findByRole('heading', { name: 'The review does not exist' })).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Try again' })).not.toBeInTheDocument()
  await user.click(screen.getByRole('link', { name: 'Go to the reviews' }))
  expect(await screen.findByRole('heading', { level: 1, name: 'Reviews' })).toBeVisible()
  expect(window.location.pathname).toBe('/reviews')
})

// @scenario review-tokens :: Unknown tokens
test('the page shows no number for unknown tokens', async () => {
  await open({ tokens: null })
  expect(fact('Tokens')?.textContent).toBe('—')
})

test('more attempts than count show without the largest number', async () => {
  await open({ attempts: [1, 2, 3, 4].map((number) => attempt({ number })) })
  expect(fact('Attempts')?.textContent).toBe('4')
})

test('placeholders show while the review loads', async () => {
  play('get', '/reviews/:id', wait)
  openPage('/reviews/7')
  expect(await screen.findByRole('status', { name: 'Loading' })).toBeVisible()
  expect(main().getByRole('link', { name: 'Reviews' })).toBeVisible()
  expect(repeatButton()).not.toBeInTheDocument()
})
