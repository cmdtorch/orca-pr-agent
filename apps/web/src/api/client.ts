/** The one place that sends requests to the server. */

export const NO_ANSWER = 'The server did not answer. Check the connection and try again.'

/** The longest work of the server is one minute. Without an end the page would wait for a lost answer for ever. */
const LONGEST_ANSWER = 90_000

/** An error of a request. `message` is the text for the team lead. */
export class ApiError extends Error {
  /** null: there was no answer */
  readonly status: number | null
  /** the name of the wrong field in the request */
  readonly field: string | null

  constructor(message: string, status: number | null = null, field: string | null = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.field = field
  }
}

type Method = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
type Query = Record<string, string | number | boolean | null | undefined>

interface Options {
  /** Values that are empty, false or missing are left out. */
  query?: Query
  body?: unknown
  signal?: AbortSignal
}

/** Sends a request to `/api/v1` + `path`. It throws nothing but `ApiError`, except when `signal` ends the request. */
export async function request<Answer = void>(method: Method, path: string, options: Options = {}): Promise<Answer> {
  const { body, signal } = options
  const end = AbortSignal.timeout(LONGEST_ANSWER)
  let response: Response
  let text: string
  try {
    response = await fetch(`/api/v1${path}${queryOf(options.query)}`, {
      method,
      signal: signal ? AbortSignal.any([signal, end]) : end,
      ...(body !== undefined && { body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } }),
    })
    text = await response.text()
  } catch (error) {
    if (signal?.aborted) throw error
    throw new ApiError(NO_ANSWER)
  }
  if (response.status === 204) return undefined as Answer
  let answer: unknown
  try {
    answer = JSON.parse(text)
  } catch {
    throw new ApiError(NO_ANSWER, response.status) // for example the page of a proxy
  }
  if (!response.ok) throw refusal(response.status, answer)
  return answer as Answer
}

function queryOf(query: Query = {}): string {
  const given = Object.entries(query).filter(([, value]) => value || value === 0)
  return given.length ? `?${new URLSearchParams(given.map(([name, value]) => [name, String(value)])).toString()}` : ''
}

/** The server gives `{"error": {"text", "field"}}`. */
function refusal(status: number, answer: unknown): ApiError {
  const error = (answer as { error?: { text?: unknown; field?: unknown } } | null)?.error
  if (typeof error?.text !== 'string' || !error.text) return new ApiError(NO_ANSWER, status)
  return new ApiError(error.text, status, typeof error.field === 'string' ? error.field : null)
}
