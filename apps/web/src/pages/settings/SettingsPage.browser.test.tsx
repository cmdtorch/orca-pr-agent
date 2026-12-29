import { screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { setting, settings } from '../../test/answers'
import { play, playServer } from '../../test/play'
import { openPage } from '../../test/render'
import '../../ui/styles.css'

const SLOW = { timeout: 10_000 } // the first page of a file loads slowly on a busy computer

test.each([1280, 390])('the settings fit into a page of %i pixels', async (width) => {
  await page.viewport(width, 844)
  playServer()
  play('get', '/settings', settings({
    max_parallel: setting(2, { source: 'team_common', team_value: 2 }),
    approve_block_sensitive: setting(['Migrations', 'Dependencies', 'CI and deployment'], { read_only: true }),
  }))
  openPage('/settings')
  const title = await screen.findByRole('heading', { name: 'Automatic approval' }, SLOW)
  expect(title.getBoundingClientRect().height).toBe(24) // one line
  expect(screen.getByText('Read-only. Only the server file changes it.')).toBeVisible()
  expect(document.documentElement.scrollWidth).toBe(width)
})
