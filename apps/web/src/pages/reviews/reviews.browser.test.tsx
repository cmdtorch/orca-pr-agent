import { screen, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { attempt, finding, review, reviewEntry } from '../../test/answers'
import { play, playServer } from '../../test/play'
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
  play('get', '/reviews', { total: 112, reviews: [reviewEntry({ title: long, author: long })] })
  openPage('/reviews')
  const row = (await screen.findByRole('link', { name: 'acme/core-billing #4818' }, PATIENT)).closest('tr')!
  expect(within(row).getAllByRole('cell').map((cell) => getComputedStyle(cell, '::before').content))
    .toEqual(['Pull request', 'Author', 'Came in', 'State', 'Verdict', 'Risk', 'Findings', 'Tokens'].map((name) => `"${name}"`))
  expect(screen.getByRole('button', { name: 'Next' })).toBeVisible()
  expectNoScroll()
})

test('the page of a review fits on a phone, with long texts', async () => {
  play('get', '/reviews/:id', review({
    title: long, summary: long, author: long, findings: [finding({ title: long, text: long, file: long })],
    attempts: [attempt({ error: long })],
  }))
  openPage('/reviews/7')
  expect(await screen.findByRole('button', { name: 'Repeat' }, PATIENT)).toBeVisible()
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
