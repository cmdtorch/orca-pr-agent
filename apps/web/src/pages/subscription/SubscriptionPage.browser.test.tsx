import { screen, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { ago, limits } from '../../test/answers'
import { play, playServer } from '../../test/play'
import { openPage } from '../../test/render'
import '../../ui/styles.css'

const DAY = 24 * 3600 * 1000

beforeEach(() => playServer())

/** Weeks one after the other. The last one ends in two days. */
function playWeeks(percents: number[]) {
  const resets = percents.map((_, index) => Date.now() + 2 * DAY - 7 * DAY * (percents.length - 1 - index))
  play('get', '/limits', limits({
    five_hour: { used_percent: 25, resets_at: new Date(resets.at(-1)!).toISOString() },
    week: { used_percent: percents.at(-1)!, resets_at: new Date(resets.at(-1)!).toISOString() },
    reported_at: ago({ minutes: 2 }),
    weeks: percents.map((percent, index) => ({
      starts_at: new Date(resets[index]! - 7 * DAY).toISOString(),
      resets_at: new Date(resets[index]!).toISOString(),
      used_percent: percent,
    })),
  }))
}

/** The first page of a file takes a while when the computer is busy. */
const chart = () => screen.findByRole('list', { name: 'Used per week' }, { timeout: 10_000 })
const items = (list: HTMLElement) => within(list).getAllByRole('listitem')
/** The percentages of the weeks that are in sight in full. */
function inSight(list: HTMLElement): string[] {
  const { left, right } = list.getBoundingClientRect()
  return items(list).filter((item) => {
    const box = item.getBoundingClientRect()
    return box.left >= left - 1 && box.right <= right + 1
  }).map((item) => item.children[1]!.textContent)
}
const bar = (item: HTMLElement) => item.querySelector('i')!

// @scenario subscription-limits :: More than 8 weeks
test.each([1280, 390])('the chart shows the last 8 of 20 weeks and scrolls to the earlier ones at %i px', async (width) => {
  await page.viewport(width, 844)
  const percents = Array.from({ length: 20 }, (_, index) => 40 + index)
  playWeeks(percents)
  openPage('/subscription')
  const list = await chart()
  expect(items(list)).toHaveLength(20)
  expect(inSight(list)).toEqual(['52%', '53%', '54%', '55%', '56%', '57%', '58%', '59%'])
  expect(document.documentElement.scrollWidth).toBe(width)

  list.focus()
  expect(list).toHaveFocus() // the keyboard reaches the earlier weeks
  list.scrollLeft = 0
  expect(inSight(list)).toEqual(['40%', '41%', '42%', '43%', '44%', '45%', '46%', '47%'])
})

test('8 weeks need no scroll', async () => {
  await page.viewport(390, 844)
  playWeeks([48, 71, 100, 66, 82, 91, 77, 63])
  openPage('/subscription')
  const list = await chart()
  expect(list.scrollWidth).toBe(list.clientWidth)
  expect(inSight(list)).toHaveLength(8)
})

// @scenario subscription-limits :: Week with a used-up limit
test('the bar of a week with a used-up limit has another colour', async () => {
  await page.viewport(1280, 900)
  playWeeks([50, 100, 66, 63])
  openPage('/subscription')
  const [half, full, other, now] = items(await chart()).map((item) => getComputedStyle(bar(item)).backgroundColor)
  expect(full).not.toBe(half)
  expect(other).toBe(half)
  expect(now).toBe(half)
  const heights = items(await chart()).map((item) => bar(item).getBoundingClientRect().height)
  expect(heights[0]! / heights[1]!).toBeCloseTo(0.5)
})

test('the bar of a limit has the width of its percentage', async () => {
  await page.viewport(1280, 900)
  playWeeks([63])
  openPage('/subscription')
  const track = (await screen.findByRole('heading', { name: '5-hour window' })).closest('section')!.querySelector('.bar')!
  expect(track.firstElementChild!.getBoundingClientRect().width / track.getBoundingClientRect().width).toBeCloseTo(0.25)
})
