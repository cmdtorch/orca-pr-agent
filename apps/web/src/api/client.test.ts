import { expect, test } from 'vitest'
import { noAnswer, play, proxyError, refuse } from '../test/play'
import { ApiError, NO_ANSWER, request } from './client'

const failure = async (promise: Promise<unknown>) => {
  const error = await promise.then(() => undefined, (reason: unknown) => reason)
  expect(error).toBeInstanceOf(ApiError)
  const { message, status, field } = error as ApiError
  return { message, status, field }
}

test('a request has its filters in the address, without the empty ones', async () => {
  const sent = play('get', '/log', { total: 0, entries: [] })
  const query = { repository: 'acme/a b&c', from: '', to: undefined, only_problems: false, page: 2 }
  expect(await request('GET', '/log', { query })).toEqual({ total: 0, entries: [] })
  expect(sent).toEqual([{ path: '/log', query: { repository: 'acme/a b&c', page: '2' }, body: undefined }])
})

test('a request sends JSON, and an answer without a body gives nothing', async () => {
  const sent = play('put', '/password', undefined)
  expect(await request('PUT', '/password', { body: { new_password: null } })).toBeUndefined()
  expect(sent).toEqual([{ path: '/password', query: {}, body: { new_password: null } }])
})

test('an error has the text, the status and the field of the server', async () => {
  play('post', '/accounts', refuse(409, 'This login exists already', 'login'))
  expect(await failure(request('POST', '/accounts', { body: {} }))).toEqual({
    message: 'This login exists already', status: 409, field: 'login',
  })
})

test('an error without the JSON of the server says that the server did not answer', async () => {
  const text = 'The server did not answer. Check the connection and try again.'
  expect(NO_ANSWER).toBe(text)
  play('get', '/queue', proxyError)
  expect(await failure(request('GET', '/queue'))).toEqual({ message: text, status: 502, field: null })
  play('get', '/queue', () => new Response('{"message": "bad gateway"}', { status: 502 }))
  expect(await failure(request('GET', '/queue'))).toEqual({ message: text, status: 502, field: null })
  play('get', '/queue', () => new Response('<h1>Sign in to the network</h1>'))
  expect(await failure(request('GET', '/queue'))).toEqual({ message: text, status: 200, field: null })
  play('get', '/queue', noAnswer)
  expect(await failure(request('GET', '/queue'))).toEqual({ message: text, status: null, field: null })
})
