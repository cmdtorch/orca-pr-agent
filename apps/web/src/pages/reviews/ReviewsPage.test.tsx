import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type { ReviewEntry } from '../../api/types'
import { review, reviewEntry } from '../../test/answers'
import { play, playServer, type Sent } from '../../test/play'
import { openPage, passTime, setClock } from '../../test/render'

const table = () => screen.findByRole('table', { name: 'Reviews' })
const address = () => window.location.pathname + window.location.search
const last = (sent: Sent[]) => sent.at(-1)?.query
/** What each request asks for before a press. */
const FIRST = { sort: 'queued_at', direction: 'desc' }

/** The texts of all rows, without the head of the table. */
async function rows() {
  const [, ...rows] = within(await table()).getAllByRole('row')
  return rows.map((row) => within(row).getAllByRole('cell').map((cell) => cell.textContent))
}

/** The names and titles of the pull requests in the list. */
const names = async () => (await rows()).map(([name]) => name)
const title = async (name: string) => within(await table()).getByRole('columnheader', { name })
const titleButton = async (name: string) => within(await title(name)).getByRole('button', { name })
/** The column of the table has the name "Author" too. */
const authorFilter = () => screen.getByRole('combobox', { name: 'Author' })
const search = () => screen.getByRole('searchbox', { name: 'Search' })

/** Searches, sorts and cuts the list as the server does. */
const playList = (all: ReviewEntry[]) =>
  play('get', '/reviews', ({ query }: Sent) => {
    const text = (query.search ?? '').toLowerCase()
    const found = all.filter(({ title, number }) => `${title}\n#${number}`.toLowerCase().includes(text))
    const valueOf = ({ tokens, queued_at }: ReviewEntry) => (query.sort === 'tokens' ? tokens : Date.parse(queued_at))
    const turn = query.direction === 'desc' ? -1 : 1
    found.sort((one, other) => {
      const [a, b] = [valueOf(one), valueOf(other)]
      if (a === null || b === null) return Number(a === null) - Number(b === null)
      return a === b ? 0 : (a < b ? -1 : 1) * turn
    })
    const first = (Number(query.page) - 1) * 50
    return { total: found.length, pull_requests: found.slice(first, first + 50) }
  })

/** "entry 1" is the newest one. */
const entries = (count: number, change: (number: number) => Partial<ReviewEntry> = () => ({})) =>
  Array.from({ length: count }, (_, index) => reviewEntry({
    review_id: index + 1, number: index + 1, title: `entry ${index + 1}`, tokens: 1000,
    queued_at: new Date(Date.parse('2026-12-29T10:00:00Z') - index * 60_000).toISOString(), ...change(index + 1),
  }))

/** The answer has one pull request whose number tells the page: 1000 + page. */
const playPages = (total: number) =>
  play('get', '/reviews', ({ query }: Sent) => {
    const page = Number(query.page)
    return { total, pull_requests: [reviewEntry({ review_id: page, number: 1000 + page })] }
  })

beforeEach(() => {
  setClock()
  playServer()
})

// @scenario review-pages :: One row for a pull request
test('a pull request has one row with its last review and the sums of all', async () => {
  play('get', '/reviews', { total: 61, pull_requests: [
    reviewEntry({ findings: 3, findings_before: 7, reviews: 2, tokens: 512_000 }),
  ] })
  openPage('/reviews')
  expect(await rows()).toEqual([['acme/core-billing #4818fix: round tax to two digits', 'alexey-k', 'Today, 10:42', 'Done',
    'Not ready', 'Medium', '7 → 3', '2', '512K']])
  expect(screen.getByRole('heading', { name: '61 pull requests' })).toBeVisible()
  expect(screen.getByText('One row for each pull request, with its last review.')).toBeVisible()
})

// @scenario review-pages :: Findings without an earlier number
test('the findings of a pull request with one review are one number', async () => {
  play('get', '/reviews', { total: 1, pull_requests: [reviewEntry({ findings: 3, findings_before: null, author: null })] })
  openPage('/reviews')
  expect(await rows()).toEqual([['acme/core-billing #4818fix: round tax to two digits', '—', 'Today, 10:42', 'Done',
    'Not ready', 'Medium', '3', '1', '212K']])
  expect(screen.getByRole('heading', { name: '1 pull request' })).toBeVisible()
})

// @scenario review-pages :: Row without a verdict
test('a last review that runs has no verdict, risk and findings, also with an earlier number', async () => {
  const running = { state: 'running', verdict: null, risk: null, findings: null } as const
  play('get', '/reviews', { total: 2, pull_requests: [
    reviewEntry({ ...running, review_id: 1 }), reviewEntry({ ...running, review_id: 2, findings_before: 7, reviews: 2 }),
  ] })
  openPage('/reviews')
  expect((await rows()).map((cells) => cells.slice(3, 7))).toEqual([['Running', '—', '—', '—'], ['Running', '—', '—', '—']])
})

// @scenario review-pages :: Row after a merge of the base branch
test('a pull request that was ready stays so after a merge of the base branch', async () => {
  play('get', '/reviews', { total: 1, pull_requests: [
    reviewEntry({ state: 'done', verdict: 'ready', risk: 'low', findings: 0, reviews: 2 }),
  ] })
  openPage('/reviews')
  expect((await rows()).map((cells) => cells.slice(3, 7))).toEqual([['Done', 'Ready', 'Low', '0']])
})

// @scenario review-pages :: Open the last review
test('a pull request opens the page of its last review', async () => {
  play('get', '/reviews', { total: 1, pull_requests: [reviewEntry({ review_id: 12, reviews: 2 })] })
  const sent = play('get', '/reviews/:id', review({ id: 12, summary: 'The last one' }))
  const { user } = openPage('/reviews')
  await user.click(await screen.findByRole('link', { name: 'acme/core-billing #4818' }))
  expect(await screen.findByText('The last one')).toBeVisible()
  expect(address()).toBe('/reviews/12')
  expect(sent.map(({ path }) => path)).toEqual(['/reviews/12'])
})

// @scenario review-pages :: Filter the reviews
test('the list has only the reviews that match all filters, from page 1', async () => {
  const sent = play('get', '/reviews', ({ query }: Sent) => {
    const all = query.repository === 'acme/core-billing' && query.author === 'alexey-k' && query.state === 'failed'
      && query.from === '2026-12-23' && query.to === '2026-12-29'
    return all ? { total: 1, pull_requests: [reviewEntry({ number: 905, state: 'failed', verdict: null, risk: null, findings: null })] }
      : { total: 112, pull_requests: [reviewEntry({ number: 4818 }), reviewEntry({ review_id: 8, number: 4809 })] }
  })
  const { user } = openPage('/reviews?page=2')
  expect(await screen.findByRole('heading', { name: '112 pull requests' })).toBeVisible()
  expect(sent[0]!.query).toEqual({ ...FIRST, page: '2' })
  await user.selectOptions(await screen.findByLabelText('Repository'), 'acme/core-billing')
  await user.selectOptions(authorFilter(), 'alexey-k')
  await user.selectOptions(screen.getByLabelText('State of the last review'), 'Failed')
  fireEvent.change(screen.getByLabelText('Last review from'), { target: { value: '2026-12-23' } })
  fireEvent.change(screen.getByLabelText('To'), { target: { value: '2026-12-29' } })
  expect(await screen.findByRole('heading', { name: '1 pull request' })).toBeVisible()
  expect(await names()).toEqual(['acme/core-billing #905fix: round tax to two digits'])
  expect(screen.queryByText(/ of 1$/)).not.toBeInTheDocument() // one page has no place in the list
  expect(last(sent)).toEqual({ ...FIRST, repository: 'acme/core-billing', author: 'alexey-k', state: 'failed',
    from: '2026-12-23', to: '2026-12-29', page: '1' })
})

test('the filters are empty at first', async () => {
  const sent = playPages(3)
  openPage('/reviews')
  await table()
  expect(search()).toHaveValue('')
  expect(screen.getByLabelText('Repository')).toHaveDisplayValue('All repositories')
  expect(authorFilter()).toHaveDisplayValue('All authors')
  expect(screen.getByLabelText('State of the last review')).toHaveDisplayValue('All states')
  expect(screen.getByLabelText('Last review from')).toHaveValue('')
  expect(screen.getByLabelText('To')).toHaveValue('')
  expect(sent.map(({ query }) => query)).toEqual([{ ...FIRST, page: '1' }])
})

// @scenario review-pages :: Period with one day
test.each([
  ['Last review from', 'from'],
  ['To', 'to'],
])('a period with only "%s" has no other end, and holds its day', async (label, name) => {
  const sent = play('get', '/reviews', ({ query }: Sent) => {
    // the server takes both days as included
    const all = [['2026-12-24', 1], ['2026-12-23', 2], ['2026-12-22', 3]] as const
    const found = all.filter(([day]) => (!query.from || day >= query.from) && (!query.to || day <= query.to))
    return { total: found.length,
      pull_requests: found.map(([day, id]) => reviewEntry({ review_id: id, number: id, queued_at: `${day}T10:00:00Z` })) }
  })
  openPage('/reviews')
  expect(await screen.findByRole('heading', { name: '3 pull requests' })).toBeVisible()
  fireEvent.change(screen.getByLabelText(label), { target: { value: '2026-12-23' } })
  expect(await screen.findByRole('heading', { name: '2 pull requests' })).toBeVisible()
  expect((await rows()).map((cells) => cells[2])).toEqual(name === 'from' ? ['24 Dec, 10:00', '23 Dec, 10:00']
    : ['23 Dec, 10:00', '22 Dec, 10:00'])
  expect(last(sent)).toEqual({ ...FIRST, [name]: '2026-12-23', page: '1' })
  expect(screen.queryByText('The first day is after the last day')).not.toBeInTheDocument()
})

// @scenario review-pages :: Filtered list is opened again
test.each(['the button of the browser', 'the link "Reviews"'])('%s leads back to the same filters and page',
  async (way) => {
    const sent = playPages(112)
    play('get', '/reviews/:id', review({ id: 2 }))
    const { user } = openPage('/reviews?repository=acme%2Fcore-billing&state=done&page=2')
    await user.click(await screen.findByRole('link', { name: 'acme/core-billing #1002' }))
    expect(await screen.findByRole('heading', { name: 'fix: round tax to two digits' })).toBeVisible()
    expect(address()).toBe('/reviews/2')
    if (way === 'the link "Reviews"') {
      await user.click(within(screen.getByRole('main')).getByRole('link', { name: 'Reviews' }))
    } else act(() => window.history.back())
    expect(await screen.findByText('51–100 of 112')).toBeVisible()
    expect(address()).toBe('/reviews?repository=acme%2Fcore-billing&state=done&page=2')
    expect(screen.getByLabelText('Repository')).toHaveValue('acme/core-billing')
    expect(screen.getByLabelText('State of the last review')).toHaveDisplayValue('Done')
    expect(screen.getByRole('link', { name: 'acme/core-billing #1002' })).toBeVisible()
    expect(last(sent)).toEqual({ ...FIRST, repository: 'acme/core-billing', state: 'done', page: '2' })
  })

// @scenario review-pages :: Choices of the filters
test('the filters offer every repository and author that the product knows', async () => {
  play('get', '/choices', { repositories: ['acme/core-billing', 'acme/removed'], authors: ['alexey-k', 'gone-person'] })
  play('get', '/repositories', []) // the App is in none of them now
  openPage('/reviews')
  const texts = (label: string) =>
    within(screen.getByLabelText(label)).getAllByRole('option').map((option) => option.textContent)
  await waitFor(() => expect(texts('Repository')).toEqual(['All repositories', 'acme/core-billing', 'acme/removed']))
  expect(texts('Author')).toEqual(['All authors', 'alexey-k', 'gone-person'])
  expect(texts('State of the last review')).toEqual(['All states', 'Waiting', 'Running', 'Done', 'Failed', 'Cancelled'])
})

// @scenario review-pages :: Next page of reviews
test('"Next" and "Previous" move between the pages', async () => {
  playPages(112)
  const { user } = openPage('/reviews')
  const button = (name: string) => screen.getByRole('button', { name })
  expect(await screen.findByText('1–50 of 112')).toBeVisible()
  expect(button('Previous')).toBeDisabled()
  await user.click(button('Next'))
  expect(await screen.findByText('51–100 of 112')).toBeVisible()
  expect(await screen.findByRole('link', { name: 'acme/core-billing #1002' })).toBeVisible()
  expect(button('Previous')).toBeEnabled()
  await user.click(button('Next'))
  expect(await screen.findByText('101–112 of 112')).toBeVisible()
  expect(button('Next')).toBeDisabled()
  await user.click(button('Previous'))
  await user.click(button('Previous'))
  expect(await screen.findByText('1–50 of 112')).toBeVisible()
  expect(await screen.findByRole('link', { name: 'acme/core-billing #1001' })).toBeVisible()
  expect(button('Previous')).toBeDisabled()
})

// @scenario review-pages :: Wrong period of reviews
test('a wrong period shows at the filter and keeps the list', async () => {
  const sent = playPages(3)
  openPage('/reviews?to=2026-12-23')
  await table()
  fireEvent.change(screen.getByLabelText('Last review from'), { target: { value: '2026-12-24' } })
  expect(await screen.findByText('The first day is after the last day')).toBeVisible()
  expect(screen.getByLabelText('Last review from')).toHaveAccessibleDescription('The first day is after the last day')
  expect(screen.getByLabelText('Last review from')).toBeInvalid()
  expect(screen.getByRole('link', { name: 'acme/core-billing #1001' })).toBeVisible()
  expect(screen.getByRole('heading', { name: '3 pull requests' })).toBeVisible()
  expect(sent.map(({ query }) => query)).toEqual([{ ...FIRST, to: '2026-12-23', page: '1' }])
})

// @scenario review-pages :: No review matches
test.each(['?state=failed', '?search=nothing'])('without a match for %s the page says so and offers to clear the filters', async (filters) => {
  play('get', '/reviews', ({ query }: Sent) => (query.state === 'failed' || query.search === 'nothing'
    ? { total: 0, pull_requests: [] } : { total: 1, pull_requests: [reviewEntry()] }))
  openPage(`/reviews${filters}`)
  expect(await screen.findByRole('heading', { name: 'No reviews found' })).toBeVisible()
  expect(screen.getByText('No review matches these filters.')).toBeVisible()
  expect(screen.getByRole('button', { name: 'Clear filters' })).toBeEnabled()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
})

test('a product without a review offers no filters to clear', async () => {
  openPage('/reviews')
  expect(await screen.findByRole('heading', { name: 'No reviews found' })).toBeVisible()
  expect(screen.getByText('The bot has no review yet.')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Clear filters' })).not.toBeInTheDocument()
})

// @scenario review-pages :: Clear the filters of reviews
test('"Clear filters" empties all filters and shows all pull requests', async () => {
  const sent = play('get', '/reviews', ({ query }: Sent) =>
    (query.repository || query.search ? { total: 0, pull_requests: [] } : { total: 112, pull_requests: [reviewEntry()] }))
  const { user } = openPage(
    '/reviews?search=tax&repository=acme%2Fcore-billing&author=alexey-k&state=failed&from=2026-12-23&to=2026-12-29')
  await user.click(await screen.findByRole('button', { name: 'Clear filters' }))
  expect(await screen.findByRole('heading', { name: '112 pull requests' })).toBeVisible()
  expect(authorFilter()).toHaveValue('')
  for (const label of ['Search', 'Repository', 'State of the last review', 'Last review from', 'To']) {
    expect(screen.getByLabelText(label)).toHaveValue('')
  }
  expect(address()).toBe('/reviews')
  expect(last(sent)).toEqual({ ...FIRST, page: '1' })
})

// @scenario review-tokens :: Unknown tokens
test('the list shows no number for unknown tokens, and 0 is a number', async () => {
  play('get', '/reviews', { total: 2, pull_requests: [reviewEntry({ review_id: 1, tokens: null }), reviewEntry({ review_id: 2, tokens: 0 })] })
  openPage('/reviews')
  expect((await rows()).map((cells) => cells.at(-1))).toEqual(['—', '0'])
})

// @scenario list-controls :: Search over all pages
test('the search finds an entry of page 2, in any letter case', async () => {
  const sent = playList(entries(60, (number) => (number === 55 ? { title: 'Round tax to two digits' } : {})))
  const { user } = openPage('/reviews')
  expect(await screen.findByRole('heading', { name: '60 pull requests' })).toBeVisible()
  expect(screen.queryByText('Round tax to two digits')).not.toBeInTheDocument()
  await user.type(search(), 'round TAX')
  await passTime(0.3)
  expect(await screen.findByRole('heading', { name: '1 pull request' })).toBeVisible()
  expect(await names()).toEqual(['acme/core-billing #55Round tax to two digits'])
  expect(last(sent)).toEqual({ ...FIRST, search: 'round TAX', page: '1' })
})

// @scenario list-controls :: Signs with a meaning in a search
test('a sign with a meaning goes to the server as it is', async () => {
  const sent = playList([reviewEntry({ review_id: 1, number: 1, title: 'Cover 100% of it' }),
    reviewEntry({ review_id: 2, number: 2, title: 'Try 100 times' })])
  const { user } = openPage('/reviews')
  expect(await names()).toHaveLength(2)
  await user.type(search(), '100%')
  await passTime(0.3)
  expect(await screen.findByRole('heading', { name: '1 pull request' })).toBeVisible()
  expect(await names()).toEqual(['acme/core-billing #1Cover 100% of it'])
  expect(last(sent)?.search).toBe('100%')
  expect(address()).toBe('/reviews?search=100%25')
})

// @scenario list-controls :: Sort by a number
test('"Tokens" shows the most tokens first, and then the fewest', async () => {
  const sent = playList(entries(3, (number) => ({ tokens: [2000, 9000, 1000][number - 1]! })))
  const { user } = openPage('/reviews')
  await user.click(await titleButton('Tokens'))
  await waitFor(async () => expect(await names()).toEqual([2, 1, 3].map((n) => `acme/core-billing #${n}entry ${n}`)))
  expect(await title('Tokens')).toHaveAttribute('aria-sort', 'descending')
  expect(await title('Last review')).not.toHaveAttribute('aria-sort')
  await user.click(await titleButton('Tokens'))
  await waitFor(async () => expect(await names()).toEqual([3, 1, 2].map((n) => `acme/core-billing #${n}entry ${n}`)))
  expect(await title('Tokens')).toHaveAttribute('aria-sort', 'ascending')
  expect(sent.map(({ query }) => query)).toEqual([
    { ...FIRST, page: '1' }, { sort: 'tokens', direction: 'desc', page: '1' }, { sort: 'tokens', direction: 'asc', page: '1' },
  ])
})

// @scenario list-controls :: Sort over all pages
test('the sorting brings an entry of page 2 to the top of page 1', async () => {
  playList(entries(60, (number) => (number === 55 ? { tokens: 5_000_000 } : {})))
  const { user } = openPage('/reviews')
  expect(await names()).not.toContain('acme/core-billing #55entry 55')
  await user.click(await titleButton('Tokens'))
  await waitFor(async () => expect((await names())[0]).toBe('acme/core-billing #55entry 55'))
  expect(screen.getByText('1–50 of 60')).toBeVisible()
})

// @scenario list-controls :: Entry without a value
test('unknown tokens stay the last ones in both directions', async () => {
  playList(entries(3, (number) => ({ tokens: [null, 1000, 9000][number - 1]! })))
  const { user } = openPage('/reviews')
  const tokens = async () => (await rows()).map((cells) => cells.at(-1))
  expect(await tokens()).toEqual(['—', '1K', '9K'])
  await user.click(await titleButton('Tokens'))
  await waitFor(async () => expect(await tokens()).toEqual(['9K', '1K', '—']))
  await user.click(await titleButton('Tokens'))
  await waitFor(async () => expect(await tokens()).toEqual(['1K', '9K', '—']))
})

// @scenario list-controls :: Columns of the reviews
test('six columns can be pressed, and "Last review" is the first one with the newest first', async () => {
  const sent = playPages(3)
  const { user } = openPage('/reviews')
  const heads = within(await table()).getAllByRole('columnheader')
  expect(heads.map((head) => [head.textContent, within(head).queryByRole('button') !== null, head.getAttribute('aria-sort')]))
    .toEqual([
      ['Pull request', true, null], ['Author', true, null], ['Last review', true, 'descending'], ['State', false, null],
      ['Verdict', false, null], ['Risk', false, null], ['Findings', true, null], ['Reviews', true, null],
      ['Tokens', true, null],
    ])
  const asked = [['Pull request', 'pull_request', 'asc'], ['Author', 'author', 'asc'], ['Findings', 'findings', 'desc'],
    ['Reviews', 'reviews', 'desc'], ['Tokens', 'tokens', 'desc'], ['Last review', 'queued_at', 'desc']] as const
  for (const [name, sort, direction] of asked) {
    await user.click(await titleButton(name))
    await waitFor(async () => expect(await title(name)).toHaveAttribute('aria-sort', direction === 'asc' ? 'ascending' : 'descending'))
    if (sort !== 'queued_at') await waitFor(() => expect(last(sent)).toEqual({ sort, direction, page: '1' }))
  }
  expect(address()).toBe('/reviews')
})

// @scenario list-controls :: Reload of a changed list
test('a reload keeps the text, the order and the page', async () => {
  const sent = playList(entries(60, (number) => ({ tokens: number * 1000 })))
  const { user, unmount } = openPage('/reviews')
  await user.type(search(), 'entry')
  await passTime(0.3)
  await user.click(await titleButton('Tokens'))
  await user.click(await screen.findByRole('button', { name: 'Next' }))
  expect(await screen.findByText('51–60 of 60')).toBeVisible()
  const smallest = Array.from({ length: 10 }, (_, index) => `acme/core-billing #${10 - index}entry ${10 - index}`)
  await waitFor(async () => expect(await names()).toEqual(smallest))
  unmount()
  sent.length = 0
  openPage(address())
  expect(await names()).toEqual(smallest)
  expect(search()).toHaveValue('entry')
  expect(await title('Tokens')).toHaveAttribute('aria-sort', 'descending')
  expect(screen.getByText('51–60 of 60')).toBeVisible()
  expect(sent.map(({ query }) => query)).toEqual([{ search: 'entry', sort: 'tokens', direction: 'desc', page: '2' }])
})

// @scenario list-controls :: Back from a review
test('"Reviews" leads back to the same search and sorting', async () => {
  const sent = playList(entries(3, (number) => ({ tokens: [2000, 9000, 1000][number - 1]! })))
  play('get', '/reviews/:id', review({ id: 3 }))
  const { user } = openPage('/reviews?search=entry&sort=tokens&direction=asc')
  await user.click(await screen.findByRole('link', { name: 'acme/core-billing #3' }))
  expect(await screen.findByRole('heading', { name: 'fix: round tax to two digits' })).toBeVisible()
  await user.click(within(screen.getByRole('main')).getByRole('link', { name: 'Reviews' }))
  expect(await names()).toEqual([3, 1, 2].map((n) => `acme/core-billing #${n}entry ${n}`))
  expect(search()).toHaveValue('entry')
  expect(await title('Tokens')).toHaveAttribute('aria-sort', 'ascending')
  expect(address()).toBe('/reviews?search=entry&sort=tokens&direction=asc')
  expect(last(sent)).toEqual({ search: 'entry', sort: 'tokens', direction: 'asc', page: '1' })
})

test('page 1 shows when the page of the address exists no more', async () => {
  playList(entries(3))
  openPage('/reviews?page=2')
  expect(await screen.findByRole('link', { name: 'acme/core-billing #1' })).toBeVisible()
  expect(address()).toBe('/reviews')
})
