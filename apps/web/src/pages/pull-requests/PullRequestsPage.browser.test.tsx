import { screen, within } from '@testing-library/react'
import { expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { pullRequest } from '../../test/answers'
import { play, playServer } from '../../test/play'
import { openPage } from '../../test/render'
import '../../ui/styles.css'

/** The first page in a new browser can take more than one second. */
const PATIENT = { timeout: 10_000 }

test('each pull request is a block with its buttons on a phone', async () => {
  await page.viewport(390, 844)
  const long = 'a-name-without-a-place-for-a-break-'.repeat(6)
  playServer()
  play('get', '/pull-requests', [pullRequest({ title: long, author: long, state: 'ready', review_id: 5 })])
  openPage('/pull-requests')
  const row = within((await screen.findByRole('link', { name: 'acme/core-billing #4818' }, PATIENT)).closest('tr')!)
  for (const button of [row.getByRole('link', { name: 'GitHub' }), row.getByRole('button', { name: 'Request a review' })]) {
    expect(button).toBeVisible()
    expect(button.getBoundingClientRect().right).toBeLessThanOrEqual(390)
  }
  expect(document.documentElement.scrollWidth).toBe(390)
})
