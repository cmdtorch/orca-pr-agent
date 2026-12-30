import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import { page, userEvent } from 'vitest/browser'
import { attempt, finding, historyEntry, review, reviewEntry } from '../../test/answers'
import { play, playServer, type Sent } from '../../test/play'
import { openPage } from '../../test/render'
import '../../ui/styles.css'

/** The first page in a new browser can take more than one second. */
const PATIENT = { timeout: 10_000 }

const long = 'a-name-without-a-place-for-a-break-'.repeat(6)

function expectNoScroll() {
  expect(document.documentElement.scrollWidth).toBe(390)
  for (const element of screen.getByRole('main').querySelectorAll('*')) {
    if (element.closest('thead')) continue // hidden on a phone
    expect(element.getBoundingClientRect().right).toBeLessThanOrEqual(390)
  }
}

beforeEach(async () => {
  await page.viewport(390, 844)
  playServer()
})

test('the list of reviews fits on a phone, with its filters and buttons', async () => {
  play('get', '/reviews', { total: 112, pull_requests: [reviewEntry({ title: long, author: long, findings: 3, findings_before: 17, reviews: 2 })] })
  openPage('/reviews')
  const row = (await screen.findByRole('link', { name: 'acme/core-billing #4818' }, PATIENT)).closest('tr')!
  expect(within(row).getAllByRole('cell').map((cell) => getComputedStyle(cell, '::before').content))
    .toEqual(['Pull request', 'Author', 'Last review', 'State', 'Verdict', 'Risk', 'Findings', 'Reviews', 'Tokens']
      .map((name) => `"${name}"`))
  expect(screen.getByRole('button', { name: 'Next' })).toBeVisible()
  expectNoScroll()
})

// @scenario list-controls :: Sort on a phone
test('"Sort by" and its button sort the reviews on a phone', async () => {
  const all = [[1, 2000], [2, 9000], [3, 1000]] as const
  const sent = play('get', '/reviews', ({ query }: Sent) => {
    const turn = query.direction === 'desc' ? -1 : 1
    const sorted = query.sort === 'tokens' ? all.toSorted((one, other) => (one[1] - other[1]) * turn) : all
    return { total: 3, pull_requests: sorted.map(([number, tokens]) => reviewEntry({ review_id: number, number, tokens })) }
  })
  openPage('/reviews')
  const field = await screen.findByLabelText('Sort by', undefined, PATIENT)
  const links = () => screen.getAllByRole('link', { name: /^acme/ }).map((link) => link.textContent)
  expect(field).toBeVisible()
  expect(field).toHaveDisplayValue('Last review')
  expect(within(field).getAllByRole('option').map((option) => option.textContent))
    .toEqual(['Pull request', 'Author', 'Last review', 'Findings', 'Reviews', 'Tokens'])
  await userEvent.selectOptions(field, 'Tokens')
  await waitFor(() => expect(links()).toEqual([2, 1, 3].map((number) => `acme/core-billing #${number}`)))
  await userEvent.click(screen.getByRole('button', { name: 'Direction: descending' }))
  await waitFor(() => expect(links()).toEqual([3, 1, 2].map((number) => `acme/core-billing #${number}`)))
  expect(sent.at(-1)?.query).toEqual({ sort: 'tokens', direction: 'asc', page: '1' })
  expectNoScroll()
})

test('the page of a review fits on a phone, with long texts', async () => {
  play('get', '/reviews/:id', review({
    title: long, summary: long, author: long, findings: [finding({ title: long, text: long, file: long })],
    attempts: [attempt({ error: long })], history_tokens: 123_456_789,
    history: [historyEntry({ id: 8, number: 102, state: 'cancelled', verdict: null, findings: null }), historyEntry({ number: 101 })],
  }))
  openPage('/reviews/7')
  expect(await screen.findByRole('button', { name: 'Repeat' }, PATIENT)).toBeVisible()
  expect(screen.getByText('This is an earlier review.')).toBeVisible()
  const [last, open] = ['Review 102', 'Review 101'].map((name) => screen.getByText(name).closest('a')!.getBoundingClientRect())
  expect(open!.top).toBeGreaterThanOrEqual(last!.bottom)
  expectNoScroll()
  const [title, name] = [screen.getByRole('heading', { level: 1 }), screen.getByText('acme/core-billing #4818')]
  expect(name.getBoundingClientRect().bottom).toBeLessThanOrEqual(title.getBoundingClientRect().top)
})

test('the page of a failed review fits on a phone', async () => {
  play('get', '/reviews/:id', review({ state: 'failed', verdict: null, attempts: [attempt({ error: long, steps: [] })] }))
  openPage('/reviews/7')
  expect(await screen.findByRole('table', { name: 'Attempts' }, PATIENT)).toBeVisible()
  expectNoScroll()
})
