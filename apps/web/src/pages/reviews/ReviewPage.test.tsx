import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type { Review } from '../../api/types'
import { attempt, finding, historyEntry, queueEntry, review, reviewEntry } from '../../test/answers'
import { play, playServer, refuse, wait, type Sent } from '../../test/play'
import { openPage, passTime, setClock } from '../../test/render'

const main = () => within(screen.getByRole('main'))
const repeatButton = () => main().queryByRole('button', { name: 'Repeat' })

/** The card with this heading. */
const card = async (heading: string) =>
  within((await screen.findByRole('heading', { name: heading })).closest<HTMLElement>('.card')!)

/** The first card, with the title of the pull request. The history repeats some of its texts. */
const head = () => card('fix: round tax to two digits')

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
  expect((await head()).getByText('Failed')).toBeVisible()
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
  expect((await head()).getByText('Cancelled')).toBeVisible()
  expect(repeatButton()).toBeEnabled()
})

// @scenario review-pages :: Review with a note
test('a review with a note shows it and no verdict', async () => {
  await open({ ...nothing, state: 'done', note: 'Only the base branch was merged in' })
  expect(main().getByText('Only the base branch was merged in')).toBeVisible()
  expect((await head()).getByText('Done')).toBeVisible()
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

/** The card with the history, its links and their parts, for example ["Review 2", "Not ready", "7 findings", ...]. */
const history = () => card(screen.getByRole('heading', { name: /of this pull request$/ }).textContent)
const historyLinks = async () => (await history()).getAllByRole('link')
const historyTexts = async () => (await historyLinks()).map((link) =>
  [...link.querySelectorAll('strong, .badge, p')].map((part) => part.textContent))
const historyLink = (number: number) => main().getByRole('link', { name: new RegExp(`^Review ${number}\\b`) })
const marked = async () => (await historyLinks()).filter((link) => link.getAttribute('aria-current') === 'page')
const EARLIER = 'This is an earlier review.'

/** Four reviews with the ids 11 to 14. The last one has the number 4. */
const HISTORY = [
  historyEntry({ id: 14, number: 4, findings: 3 }),
  historyEntry({ id: 13, number: 3, state: 'failed', verdict: null, findings: null, queued_at: '2026-12-28T17:20:00Z' }),
  historyEntry({ id: 12, number: 2, findings: 7, commit: '41ab7d2e4b7a2d5c8e1f6a3b0d9c7e2f4a5b8c1d', queued_at: '2026-12-28T14:05:00Z' }),
  historyEntry({ id: 11, number: 1, verdict: 'ready', findings: 1, commit: 'c07e55b4b7a2d5c8e1f6a3b0d9c7e2f4a5b8c1d6', queued_at: '2026-12-27T16:31:00Z' }),
]

/** Each of the four reviews has a summary and a finding with its number. */
const playHistory = () => play('get', '/reviews/:id', ({ path }: Sent) => {
  const id = Number(path.split('/').at(-1))
  return review({ id, summary: `Summary ${id}`, history: HISTORY, history_tokens: 820_000,
    findings: [finding({ title: `Finding ${id}` })], attempts: [attempt({ error: `Error ${id}` })] })
})

// @scenario review-pages :: History of a pull request
test('the last review shows all reviews of the pull request and is marked', async () => {
  await open({ id: 14, history: HISTORY })
  expect(screen.getByRole('heading', { name: '4 reviews of this pull request' })).toBeVisible()
  expect((await historyTexts()).map((texts) => texts.slice(0, 3))).toEqual([
    ['Review 4', 'Not ready', '3 findings'], ['Review 3', 'Failed', 'No result'], ['Review 2', 'Not ready', '7 findings'],
    ['Review 1', 'Ready', '1 finding'],
  ])
  expect(await marked()).toEqual([historyLink(4)])
})

// @scenario review-pages :: Details of the history
test('an entry of the history shows its time and commit, and the card the tokens of all', async () => {
  await open({ id: 14, history: HISTORY, history_tokens: 820_000 })
  expect((await historyTexts()).map((texts) => texts.at(-1))).toEqual([
    'Today, 10:42 · 9f31c0e', 'Yesterday, 17:20 · 9f31c0e', 'Yesterday, 14:05 · 41ab7d2', '27 Dec, 16:31 · c07e55b',
  ])
  expect((await history()).getByText('820K tokens in all')).toBeVisible()
})

// @scenario review-pages :: Reviews without a verdict in the history
test('a review without a verdict shows its state in the history', async () => {
  const states = ['waiting', 'running', 'failed', 'cancelled', 'done'] as const
  await open({ ...nothing, id: 5, state: 'waiting', attempts: [], history: states.map((state, index) =>
    historyEntry({ id: 5 - index, number: 5 - index, state, verdict: null, findings: null })) })
  expect((await historyTexts()).map((texts) => texts.slice(0, 3))).toEqual([
    ['Review 5', 'Waiting', 'No result'], ['Review 4', 'Running', 'No result'], ['Review 3', 'Failed', 'No result'],
    ['Review 2', 'Cancelled', 'No result'], ['Review 1', 'Done', 'No result'],
  ])
})

// @scenario review-pages :: Unknown tokens in the history
test('the history shows no sum of unknown tokens, and 0 is a sum', async () => {
  const { unmount } = await open({ id: 14, history: HISTORY, history_tokens: null })
  expect(await historyLinks()).toHaveLength(4)
  expect(screen.queryByText(/tokens in all/)).not.toBeInTheDocument()
  unmount()
  await open({ id: 14, history: HISTORY, history_tokens: 0 })
  expect((await history()).getByText('0 tokens in all')).toBeVisible()
})

// @scenario review-pages :: Pull request with one review
test('the only review of a pull request is the only one in the history', async () => {
  await open({})
  expect(screen.getByRole('heading', { name: '1 review of this pull request' })).toBeVisible()
  expect((await historyTexts()).map(([name]) => name)).toEqual(['Review 1'])
  expect(await marked()).toEqual([historyLink(1)])
})

// @scenario review-pages :: Open an earlier review
test('an entry of the history opens its review', async () => {
  playHistory()
  const { user } = openPage('/reviews/14')
  expect(await screen.findByRole('heading', { name: 'Finding 14' })).toBeVisible()
  await user.click(historyLink(2))
  expect(await screen.findByRole('heading', { name: 'Finding 12' })).toBeVisible()
  expect(window.location.pathname).toBe('/reviews/12')
  expect((await card('Attempt 1')).getByText(/Error 12$/)).toBeVisible()
  expect(screen.queryByText(/(Finding|Error|Summary) 14/)).not.toBeInTheDocument()
  expect(await marked()).toEqual([historyLink(2)])
})

// @scenario review-pages :: Earlier review says so
test('an earlier review says so and leads to the last one', async () => {
  playHistory()
  const { user } = openPage('/reviews/12')
  expect(await screen.findByText(EARLIER)).toBeVisible()
  await user.click(screen.getByRole('link', { name: 'Open the last review' }))
  expect(await screen.findByRole('heading', { name: 'Finding 14' })).toBeVisible()
  expect(window.location.pathname).toBe('/reviews/14')
  expect(await marked()).toEqual([historyLink(4)])
})

// @scenario review-pages :: Last review has no notice
test('the last review does not say that it is an earlier one', async () => {
  await open({ id: 14, history: HISTORY })
  expect(await historyLinks()).toHaveLength(4)
  expect(screen.queryByText(EARLIER)).not.toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Open the last review' })).not.toBeInTheDocument()
})

// @scenario review-pages :: Link from before this version
test('a saved address of a review opens this review, and "Reviews" the whole list', async () => {
  const sent = playHistory()
  const { user } = openPage('/reviews/12')
  expect(await screen.findByText('Summary 12')).toBeVisible()
  expect(sent.map(({ path }) => path)).toEqual(['/reviews/12'])
  expect(window.location.pathname).toBe('/reviews/12')
  await user.click(main().getByRole('link', { name: 'Reviews' }))
  expect(await screen.findByRole('heading', { level: 1, name: 'Reviews' })).toBeVisible()
  expect(window.location.pathname + window.location.search).toBe('/reviews')
})

// @scenario review-pages :: Back to the list from an earlier review
test.each(['an earlier review', 'the last review again'])('"Reviews" leads back to the filters from %s', async (from) => {
  playHistory()
  const sent = play('get', '/reviews', { total: 112, pull_requests: [reviewEntry({ review_id: 14 })] })
  const list = '/reviews?search=tax&repository=acme%2Fcore-billing&state=done&sort=tokens&direction=asc&page=2'
  const { user } = openPage(list)
  await user.click(await screen.findByRole('link', { name: 'acme/core-billing #4818' }))
  await screen.findByText('Summary 14')
  await user.click(historyLink(2))
  await screen.findByText('Summary 12')
  if (from === 'the last review again') {
    await user.click(screen.getByRole('link', { name: 'Open the last review' }))
    await screen.findByText('Summary 14')
  }
  await user.click(main().getByRole('link', { name: 'Reviews' }))
  expect(await screen.findByText('51–100 of 112')).toBeVisible()
  expect(window.location.pathname + window.location.search).toBe(list)
  expect(screen.getByLabelText('Repository')).toHaveValue('acme/core-billing')
  expect(screen.getByLabelText('State of the last review')).toHaveDisplayValue('Done')
  expect(sent.at(-1)?.query).toEqual({ search: 'tax', repository: 'acme/core-billing', state: 'done', sort: 'tokens',
    direction: 'asc', page: '2' })
})
