import { screen, within } from '@testing-library/react'
import { expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { queueEntry } from '../../test/answers'
import { play, playServer } from '../../test/play'
import { openPage } from '../../test/render'
import '../../ui/styles.css'

const VALUES = ['Place', 'Pull request', 'Starts', 'Attempts', 'Came in']

// @scenario web-app :: Table on a phone
test('each waiting review is a block with the name of each value and its buttons on a phone', async () => {
  await page.viewport(390, 844)
  playServer()
  play('get', '/queue', [
    queueEntry({ id: 1, state: 'running', attempts: 1, started_at: new Date().toISOString() }),
    queueEntry({ id: 2, number: 4825, requested_by: 'anna' }),
    queueEntry({ id: 3, repository: 'acme/a-repository-with-a-long-name-and-no-place-for-a-break', number: 77 }),
  ])
  openPage('/queue')
  const rows = within(await screen.findByRole('table', { name: 'Waiting' })).getAllByRole('row').slice(1)
  expect(rows).toHaveLength(2)
  for (const row of rows) {
    const block = row.getBoundingClientRect()
    const cells = within(row).getAllByRole('cell')
    expect(cells.slice(0, 5).map((cell) => getComputedStyle(cell, '::before').content))
      .toEqual(VALUES.map((name) => `"${name}"`))
    const tops = cells.map((cell) => cell.getBoundingClientRect().top)
    expect(tops).toEqual([...tops].sort((one, other) => one - other))
    expect(new Set(tops).size).toBe(6) // one value below the other
    for (const name of ['Move to front', 'Cancel']) {
      const button = within(row).getByRole('button', { name })
      const place = button.getBoundingClientRect()
      expect(button).toBeVisible()
      expect(place.left).toBeGreaterThanOrEqual(block.left)
      expect(place.right).toBeLessThanOrEqual(block.right)
      expect(place.top).toBeGreaterThanOrEqual(block.top)
      expect(place.bottom).toBeLessThanOrEqual(block.bottom)
    }
  }
  expect(document.documentElement.scrollWidth).toBe(390)
})

test('the steps of a running review are below each other on a phone', async () => {
  await page.viewport(390, 844)
  playServer()
  play('get', '/queue', [queueEntry({ state: 'running', attempts: 1, started_at: new Date().toISOString() })])
  openPage('/queue')
  const steps = within(await screen.findByRole('article', { name: 'acme/core-billing #4821' })).getAllByRole('listitem')
  const places = steps.map((step) => step.getBoundingClientRect())
  expect(new Set(places.map(({ left }) => left)).size).toBe(1)
  for (const [index, place] of places.slice(1).entries()) expect(place.top).toBeGreaterThanOrEqual(places[index]!.bottom)
})
