import { screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { show } from '../test/render'
import { Card } from './section'
import './styles.css'

const LONG = 'Each bar is a week and starts on the day shown'
const place = (text: string) => screen.getByText(text).getBoundingClientRect()
const LINE = 24

test.each([true, false])('a long text goes below the title of a card on a phone, flush: %s', async (flush) => {
  await page.viewport(390, 844)
  show(<Card flush={flush} title="Used per subscription" aside={LONG}>data</Card>)
  expect(place('Used per subscription').height).toBe(LINE)
  expect(place(LONG).top).toBeGreaterThanOrEqual(place('Used per subscription').bottom)
  expect(place(LONG).left).toBe(place('Used per subscription').left)
  expect(document.documentElement.scrollWidth).toBe(390)
})

test('a short text stays at the right of the title on a phone', async () => {
  await page.viewport(390, 844)
  show(<Card title="Week" aside="37% left">data</Card>)
  const [title, aside, data] = [place('Week'), place('37% left'), place('data')]
  expect(aside.top).toBeLessThan(title.bottom)
  expect(aside.left).toBeGreaterThan(title.right)
  expect(aside.right).toBeCloseTo(data.right - 1 - 16) // the edge and the space of the card
})

test('a long text stays at the right of the title on a wide screen', async () => {
  await page.viewport(1280, 900)
  show(<Card title="Used per week" aside={LONG}>data</Card>)
  expect(place(LONG).top).toBeLessThan(place('Used per week').bottom)
  expect(place(LONG).left).toBeGreaterThan(place('Used per week').right)
})

test('a title without a place for a break stays inside of its card', async () => {
  await page.viewport(390, 844)
  show(<Card title={'long-'.repeat(30)} aside="text">data</Card>)
  expect(place('long-'.repeat(30)).right).toBeLessThanOrEqual(390)
  expect(document.documentElement.scrollWidth).toBe(390)
})
