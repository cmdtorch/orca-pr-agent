import { screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { setting, settings } from '../../test/answers'
import { play, playServer } from '../../test/play'
import { openPage } from '../../test/render'
import '../../ui/styles.css'

const LONG = `^(${'chore|build|'.repeat(12)}docs)`

const box = (name: string) => screen.getByRole('textbox', { name }).getBoundingClientRect()

const SLOW = { timeout: 10_000 } // the first page of a file loads slowly on a busy computer

test.each([1280, 1000, 390])('the rules fit into a page of %i pixels', async (width) => {
  await page.viewport(width, 844)
  playServer()
  play('get', '/repositories/:owner/:name/settings', settings({
    language: setting('English', { source: 'team_repository', team_value: 'English' }),
    skip_titles: setting([LONG], { source: 'server_repository', team_value: [LONG] }),
  }))
  openPage('/repositories/acme/core-billing')
  const field = await screen.findByRole<HTMLTextAreaElement>('textbox', { name: 'Skip titles' }, SLOW)
  expect(document.documentElement.scrollWidth).toBe(width)
  expect(field.scrollHeight).toBeLessThanOrEqual(field.clientHeight) // the whole expression is visible
  expect(box('Language').left).toBe(box('Skip titles').left)
  expect(box('Language').width).toBe(width === 390 ? 390 - 2 * (16 + 1 + 20) : 240)
  expect(screen.getByRole('heading', { name: 'Rules' }).getBoundingClientRect().height).toBe(24) // one line
  const hint = screen.getByText('The place on the right shows where the value comes from')
  if (width === 1280) expect(hint).toBeVisible()
  else expect(hint).not.toBeVisible() // the place is not on the right there
  for (const button of screen.getAllByRole('button', { name: 'Remove' })) {
    const { left, right } = button.getBoundingClientRect()
    expect(left).toBeGreaterThan(0)
    expect(right).toBeLessThanOrEqual(width - (width === 390 ? 16 : 24))
  }
})
