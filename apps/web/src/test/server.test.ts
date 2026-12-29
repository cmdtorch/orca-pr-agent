import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'
import { server } from './server'

test('the played server answers in jsdom', async () => {
  server.use(http.get('/api/v1/queue', () => HttpResponse.json(['of the test'])))
  const answer = await fetch('/api/v1/queue')
  expect([answer.status, await answer.json()]).toEqual([200, ['of the test']])
})

test('a request without a played answer fails', async () => {
  await expect(fetch('/api/v1/queue')).rejects.toThrow(TypeError)
})
