import { screen, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { logEntry } from '../../test/answers'
import { play, playServer } from '../../test/play'
import { openPage, setClock } from '../../test/render'
import '../../ui/styles.css'

const FAILED = 'Attempt 1 of the review failed: the model did not answer in 40 minutes'

beforeEach(() => {
  setClock()
  playServer()
})

// @scenario management-pages :: Problem in the log
test.each(['dark', 'light'])('a problem has its own colour and mark in the %s theme', async (theme) => {
  document.documentElement.dataset.theme = theme
  play('get', '/log', { total: 2, entries: [
    logEntry({ id: 2, text: FAILED, problem: true }), logEntry({ id: 1, text: 'The review started' }),
  ] })
  openPage('/log')
  const problem = await screen.findByText(FAILED)
  const other = screen.getByText('The review started')
  expect(getComputedStyle(problem).color).not.toBe(getComputedStyle(other).color)
  const [bad, good] = screen.getAllByRole('row').slice(1)
  expect(within(bad!).getByText('Problem')).toBeVisible()
  expect(within(good!).queryByText('Problem')).not.toBeInTheDocument()
})

test.each([390, 1280])('a long word in an entry does not make the page of %i pixels wider', async (width) => {
  await page.viewport(width, 844)
  play('get', '/log', { total: 1, entries: [logEntry({ text: `Failed: ${'x'.repeat(400)}` })] })
  openPage('/log')
  const table = await screen.findByRole('table', { name: 'Log' })
  expect(document.documentElement.scrollWidth).toBe(width)
  expect(table.scrollWidth).toBeLessThanOrEqual(table.parentElement!.clientWidth)
  for (const text of ['29 Dec, 12:02:11', 'acme/core-billing #4821']) {
    const range = document.createRange()
    range.selectNodeContents(screen.getByText(text))
    expect(new Set([...range.getClientRects()].map(({ top }) => top)).size, `lines of ${text}`).toBe(1)
  }
})
