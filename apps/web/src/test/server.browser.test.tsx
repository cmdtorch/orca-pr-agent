import { render, screen } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { server } from './server'

test('the played server answers in Chromium', async () => {
  server.use(http.get('/api/v1/queue', () => HttpResponse.json(['of the test'])))
  const answer = await fetch('/api/v1/queue')
  expect([answer.status, await answer.json()]).toEqual([200, ['of the test']])
})

test('a request without a played answer fails', async () => {
  expect((await fetch('/api/v1/queue')).status).toBe(500) // the worker of MSW cannot break the connection
})

test('a page can have the width of a phone', async () => {
  await page.viewport(390, 844)
  render(<main>phone</main>)
  expect(window.innerWidth).toBe(390)
  expect(screen.getByRole('main').getBoundingClientRect().width).toBeLessThanOrEqual(390)
})
