import { screen, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { statistics } from '../../test/answers'
import { play, playServer } from '../../test/play'
import { openPage } from '../../test/render'
import '../../ui/styles.css'

beforeEach(() => playServer())

function playDays(days: number, reviews: (index: number) => number) {
  const empty = statistics({}, days)
  play('get', '/statistics', {
    ...empty,
    totals: { ...empty.totals, reviews: 100, pull_requests: 60, findings: 10, ready_percent: 40 },
    days: empty.days.map(({ day }, index) => ({ day, reviews: reviews(index) })),
    severities: [{ name: 'critical', findings: 1 }, { name: 'major', findings: 4 }, { name: 'minor', findings: 5 }],
    categories: [{ name: 'bug', findings: 8 }, { name: 'tests', findings: 2 }],
  })
}

/** The first page of a file takes a while when the computer is busy. */
const chart = () => screen.findByRole('list', { name: 'Reviews per day' }, { timeout: 10_000 })
const heights = (list: HTMLElement) =>
  [...list.querySelectorAll('i')].map((bar) => Math.round(bar.getBoundingClientRect().height))

test('the bars have the size of their numbers', async () => {
  await page.viewport(1280, 900)
  playDays(7, (index) => [20, 10, 5, 0, 1, 0, 20][index]!)
  openPage('/')
  const [first, half, quarter, none, small, , last] = heights(await chart())
  expect(first).toBeGreaterThan(100)
  expect(half).toBe(Math.round(first! / 2))
  expect(quarter).toBe(Math.round(first! / 4))
  expect(none).toBe(0)
  expect(small).toBeGreaterThan(0)
  expect(last).toBe(first)

  const shares = (name: string) => within(screen.getByRole('list', { name })).getAllByRole('listitem').map((item) => {
    const bar = item.querySelector('.bar')!
    return Math.round(100 * bar.firstElementChild!.getBoundingClientRect().width / bar.getBoundingClientRect().width)
  })
  expect(shares('Findings by severity')).toEqual([10, 40, 50]) // of all findings
  expect(shares('Findings by category')).toEqual([100, 25]) // of the biggest one
})

test.each([7, 30, 90, 365])('the chart of %i days stays inside of a phone and shows the last day', async (days) => {
  await page.viewport(390, 844)
  playDays(days, (index) => index % 20)
  openPage(`/?days=${days}`)
  const list = await chart()
  expect(document.documentElement.scrollWidth).toBe(390)
  const today = within(list).getByText('Today').getBoundingClientRect()
  expect(today.right).toBeLessThanOrEqual(list.getBoundingClientRect().right + 1)
  expect(today.width).toBeGreaterThan(20)
  expect(list.scrollWidth / list.clientWidth).toBeLessThan(2)
  const labels = within(list).getAllByRole('listitem').map((item) => item.firstElementChild!.getBoundingClientRect())
    .filter(({ width }) => width > 1)
  expect(labels.length).toBeGreaterThanOrEqual(4)
  for (const [index, label] of labels.slice(1).entries()) expect(label.left).toBeGreaterThanOrEqual(labels[index]!.right)
})

test.each([7, 30, 90, 365])('the chart of %i days needs no scroll on a wide screen', async (days) => {
  await page.viewport(1280, 900)
  playDays(days, (index) => index % 20)
  openPage(`/?days=${days}`)
  const list = await chart()
  expect(list.scrollWidth).toBe(list.clientWidth)
})
