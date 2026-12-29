import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import { review, reviewEntry } from '../../test/answers'
import { play, playServer, type Sent } from '../../test/play'
import { openPage, setClock } from '../../test/render'

const table = () => screen.findByRole('table', { name: 'Reviews' })
const address = () => window.location.pathname + window.location.search
const last = (sent: Sent[]) => sent.at(-1)?.query

/** The texts of all rows, without the head of the table. */
async function rows() {
  const [, ...rows] = within(await table()).getAllByRole('row')
  return rows.map((row) => within(row).getAllByRole('cell').map((cell) => cell.textContent))
}

/** The answer has one review whose number tells the page: 1000 + page. */
const playPages = (total: number) =>
  play('get', '/reviews', ({ query }: Sent) => {
    const page = Number(query.page)
    return { total, reviews: [reviewEntry({ id: page, number: 1000 + page })] }
  })

beforeEach(() => {
  setClock()
  playServer()
})

test('each review shows its values, and one without a result shows none', async () => {
  play('get', '/reviews', { total: 3, reviews: [
    reviewEntry({ id: 1, number: 4821, title: 'feat: retry', queued_at: '2026-12-29T11:57:00Z', state: 'running',
      verdict: null, risk: null, tokens: null }),
    reviewEntry({ id: 2, findings: 3 }),
    reviewEntry({ id: 3, number: 1092, title: 'feat: block', author: null, queued_at: '2026-12-28T09:30:00Z',
      verdict: 'ready', risk: 'low', findings: 0, tokens: 950 }),
  ] })
  openPage('/reviews')
  expect(await rows()).toEqual([
    ['acme/core-billing #4821feat: retry', 'alexey-k', 'Today, 11:57', 'Running', '—', '—', '—', '—'],
    ['acme/core-billing #4818fix: round tax to two digits', 'alexey-k', 'Today, 10:42', 'Done', 'Not ready', 'Medium',
      '3', '212K'],
    ['acme/core-billing #1092feat: block', '—', 'Yesterday, 09:30', 'Done', 'Ready', 'Low', '0', '950'],
  ])
  expect(screen.getByRole('heading', { name: '3 reviews' })).toBeVisible()
  expect(screen.getByRole('link', { name: 'acme/core-billing #4818' })).toHaveAttribute('href', '/reviews/2')
})

// @scenario review-pages :: Filter the reviews
test('the list has only the reviews that match all filters, from page 1', async () => {
  const sent = play('get', '/reviews', ({ query }: Sent) => {
    const all = query.repository === 'acme/core-billing' && query.author === 'alexey-k' && query.state === 'failed'
      && query.from === '2026-12-23' && query.to === '2026-12-29'
    return all ? { total: 1, reviews: [reviewEntry({ number: 905, state: 'failed', verdict: null, risk: null })] }
      : { total: 112, reviews: [reviewEntry({ number: 4818 }), reviewEntry({ id: 8, number: 4809 })] }
  })
  const { user } = openPage('/reviews?page=2')
  expect(await screen.findByRole('heading', { name: '112 reviews' })).toBeVisible()
  expect(sent[0]!.query).toEqual({ page: '2' })
  await user.selectOptions(await screen.findByLabelText('Repository'), 'acme/core-billing')
  await user.selectOptions(screen.getByLabelText('Author'), 'alexey-k')
  await user.selectOptions(screen.getByLabelText('State'), 'Failed')
  fireEvent.change(screen.getByLabelText('From'), { target: { value: '2026-12-23' } })
  fireEvent.change(screen.getByLabelText('To'), { target: { value: '2026-12-29' } })
  expect(await screen.findByRole('heading', { name: '1 review' })).toBeVisible()
  expect((await rows()).map(([name]) => name)).toEqual(['acme/core-billing #905fix: round tax to two digits'])
  expect(screen.getByText('1–1 of 1')).toBeVisible()
  expect(last(sent)).toEqual({ repository: 'acme/core-billing', author: 'alexey-k', state: 'failed', from: '2026-12-23',
    to: '2026-12-29', page: '1' })
})

test('the filters are empty at first', async () => {
  const sent = playPages(3)
  openPage('/reviews')
  await table()
  expect(screen.getByLabelText('Repository')).toHaveDisplayValue('All repositories')
  expect(screen.getByLabelText('Author')).toHaveDisplayValue('All authors')
  expect(screen.getByLabelText('State')).toHaveDisplayValue('All states')
  expect(screen.getByLabelText('From')).toHaveValue('')
  expect(screen.getByLabelText('To')).toHaveValue('')
  expect(sent.map(({ query }) => query)).toEqual([{ page: '1' }])
})

// @scenario review-pages :: Period with one day
test.each([
  ['From', 'from'],
  ['To', 'to'],
])('a period with only "%s" has no other end, and holds its day', async (label, name) => {
  const sent = play('get', '/reviews', ({ query }: Sent) => {
    // the server takes both days as included
    const all = [['2026-12-24', 1], ['2026-12-23', 2], ['2026-12-22', 3]] as const
    const found = all.filter(([day]) => (!query.from || day >= query.from) && (!query.to || day <= query.to))
    return { total: found.length,
      reviews: found.map(([day, id]) => reviewEntry({ id, number: id, queued_at: `${day}T10:00:00Z` })) }
  })
  openPage('/reviews')
  expect(await screen.findByRole('heading', { name: '3 reviews' })).toBeVisible()
  fireEvent.change(screen.getByLabelText(label), { target: { value: '2026-12-23' } })
  expect(await screen.findByRole('heading', { name: '2 reviews' })).toBeVisible()
  expect((await rows()).map((cells) => cells[2])).toEqual(name === 'from' ? ['24 Dec, 10:00', '23 Dec, 10:00']
    : ['23 Dec, 10:00', '22 Dec, 10:00'])
  expect(last(sent)).toEqual({ [name]: '2026-12-23', page: '1' })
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
    expect(screen.getByLabelText('State')).toHaveDisplayValue('Done')
    expect(screen.getByRole('link', { name: 'acme/core-billing #1002' })).toBeVisible()
    expect(last(sent)).toEqual({ repository: 'acme/core-billing', state: 'done', page: '2' })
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
  expect(texts('State')).toEqual(['All states', 'Waiting', 'Running', 'Done', 'Failed', 'Cancelled'])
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
  fireEvent.change(screen.getByLabelText('From'), { target: { value: '2026-12-24' } })
  expect(await screen.findByText('The first day is after the last day')).toBeVisible()
  expect(screen.getByLabelText('From')).toHaveAccessibleDescription('The first day is after the last day')
  expect(screen.getByLabelText('From')).toBeInvalid()
  expect(screen.getByRole('link', { name: 'acme/core-billing #1001' })).toBeVisible()
  expect(screen.getByRole('heading', { name: '3 reviews' })).toBeVisible()
  expect(sent.map(({ query }) => query)).toEqual([{ to: '2026-12-23', page: '1' }])
})

// @scenario review-pages :: No review matches
test('without a match the page says so and offers to clear the filters', async () => {
  openPage('/reviews?state=failed')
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
test('"Clear filters" empties all filters and shows all reviews', async () => {
  const sent = play('get', '/reviews', ({ query }: Sent) =>
    (query.repository ? { total: 0, reviews: [] } : { total: 112, reviews: [reviewEntry()] }))
  const { user } = openPage(
    '/reviews?repository=acme%2Fcore-billing&author=alexey-k&state=failed&from=2026-12-23&to=2026-12-29')
  await user.click(await screen.findByRole('button', { name: 'Clear filters' }))
  expect(await screen.findByRole('heading', { name: '112 reviews' })).toBeVisible()
  for (const label of ['Repository', 'Author', 'State', 'From', 'To']) {
    expect(screen.getByLabelText(label)).toHaveValue('')
  }
  expect(address()).toBe('/reviews')
  expect(last(sent)).toEqual({ page: '1' })
})

// @scenario review-tokens :: Unknown tokens
test('the list shows no number for unknown tokens, and 0 is a number', async () => {
  play('get', '/reviews', { total: 2, reviews: [reviewEntry({ id: 1, tokens: null }), reviewEntry({ id: 2, tokens: 0 })] })
  openPage('/reviews')
  expect((await rows()).map((cells) => cells.at(-1))).toEqual(['—', '0'])
})
