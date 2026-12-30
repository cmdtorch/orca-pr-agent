/** Plays the server of the tests. */
import { HttpResponse, http } from 'msw'
import { NO_ANSWER } from '../api/client'
import * as answers from './answers'
import { server } from './server'

type Method = 'get' | 'post' | 'put' | 'patch' | 'delete'

export interface Sent {
  /** without /api/v1 */
  path: string
  query: Record<string, string>
  /** undefined: the request had none */
  body: unknown
}

/** Sets the answer to a request and returns the list of the requests that come, which grows during the test:
 *
 *    const sent = play('post', '/reviews/:id/cancel', refuse(409, 'The review is published already'))
 *    ...
 *    expect(sent).toEqual([{ path: '/reviews/7/cancel', query: {}, body: undefined }])
 *
 *  `answer` is a value for JSON (undefined: 204), a `Response`, a promise, or a function that gives one of them and
 *  gets the request. A later `play` of the same path takes the place of the earlier one. */
export function play(method: Method, path: string, answer: unknown): Sent[] {
  const all: Sent[] = []
  server.use(
    http[method](`/api/v1${path}`, async ({ request }) => {
      const url = new URL(request.url)
      const text = await request.text()
      const sent: Sent = {
        path: url.pathname.replace('/api/v1', ''),
        query: Object.fromEntries(url.searchParams),
        body: text ? JSON.parse(text) : undefined,
      }
      all.push(sent)
      const given: unknown = await (typeof answer === 'function' ? (answer as (sent: Sent) => unknown)(sent) : answer)
      if (given instanceof Response) return given.clone()
      return given === undefined ? new HttpResponse(null, { status: 204 }) : HttpResponse.json(given as never)
    }),
  )
  return all
}

/** The server refuses the request with its text. */
export const refuse = (status: number, text: string, field: string | null = null) =>
  HttpResponse.json({ error: { text, field } }, { status })

/** The proxy answers in place of the server. The page shows the text `NO_ANSWER`. */
export const proxyError = () => new HttpResponse('<h1>502 Bad Gateway</h1>', { status: 502 })

/** The connection breaks. */
export const noAnswer = () => HttpResponse.error()

/** An answer that does not come. */
export const wait = () => new Promise<never>(() => {})

export { NO_ANSWER }

/** An answer to every GET, so that a test names only what matters to it. The team lead `login` is signed in; null:
 *  nobody is. */
export function playServer(login: string | null = 'anna'): void {
  if (login === null) {
    server.use(http.all('/api/v1/*', () => refuse(401, 'Sign in first')))
    return
  }
  play('get', '/session', { login })
  play('get', '/status', () => answers.status())
  play('get', '/queue', [])
  play('get', '/reviews', { total: 0, pull_requests: [] })
  play('get', '/reviews/:id', refuse(404, 'The review does not exist'))
  play('get', '/choices', { repositories: ['acme/auth-gateway', 'acme/core-billing'], authors: ['alexey-k', 'maria-s'] })
  play('get', '/pull-requests', [])
  play('get', '/repositories', [])
  play('get', '/repositories/:owner/:name/settings', answers.settings())
  play('get', '/settings', answers.settings())
  play('get', '/limits', () => answers.limits())
  play('get', '/statistics', ({ query }: Sent) => answers.statistics({}, Number(query.days ?? 30)))
  play('get', '/log', { total: 0, entries: [] })
  play('get', '/accounts', () => [answers.account({ login })])
}
