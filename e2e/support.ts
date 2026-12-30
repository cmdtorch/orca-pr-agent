/** What the tests share: the API of the product, the events of GitHub, and the files that steer the stub reviewer
 *  (`apps/api/tests/stub_bridge.py`). Each test makes its own accounts and repositories. */
import { expect, test as base, type Page } from '@playwright/test'
import { createHmac, randomBytes, randomUUID } from 'node:crypto'
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import type { QueueEntry, Review, Status } from '../apps/web/src/api/types'

const ADMIN = 'e2e' // `--account` of playwright.config.ts
const WEBHOOK_SECRET = 'development' // the one of dev.py

const unique = () => randomBytes(4).toString('hex')

// The API

export class Api {
  private constructor(private readonly address: string, private readonly cookie: string) {}

  static async signIn(address: string, login: string, password: string): Promise<Api> {
    const response = await fetch(`${address}/api/v1/session`, {
      method: 'POST', headers: { Origin: address, 'Content-Type': 'application/json' }, body: JSON.stringify({ login, password }),
    })
    if (!response.ok) {
      throw new Error(`${login} cannot sign in at ${address}: ${await response.text()} When another run has started this `
        + 'server, stop it, or set its E2E_PASSWORD and E2E_REVIEWER_FOLDER')
    }
    return new Api(address, response.headers.getSetCookie()[0]!.split(';')[0]!)
  }

  send(method: string, path: string, body?: unknown): Promise<Response> {
    return fetch(`${this.address}/api/v1${path}`, {
      method, headers: { Cookie: this.cookie, Origin: this.address, 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    })
  }

  async ask<Answer>(method: string, path: string, body?: unknown): Promise<Answer> {
    const response = await this.send(method, path, body)
    if (!response.ok) throw new Error(`${method} ${path}: ${response.status} ${await response.text()}`)
    return await response.json() as Answer
  }

  queue = () => this.ask<QueueEntry[]>('GET', '/queue')
  status = () => this.ask<Status>('GET', '/status')
}

export interface Lead { login: string; password: string }

// GitHub and the reviewer

interface Window { used_percent: number; resets_at: string }
export interface Limits { five_hour: Window | null; week: Window | null }

interface Finding {
  severity: string; category: string; confidence: number; confirmed: boolean
  title: string; text: string; file: string; line: number
}

interface Pull {
  title?: string
  author?: string
  /** The present commit. Without it the pull request keeps the one it has. */
  head?: string
  /** The last reviewed commit. With another one than the present commit, the pull request has a quiet time. */
  reviewed?: string
  failures?: { code: string; text: string; at: 'start' | 'asked' }[]
  reports?: { tokens: number | null; limits: Limits | null }[]
  /** What the reviewer publishes. Without it: ready, a low risk and no findings. */
  review?: { verdict?: 'ready' | 'not ready'; risk?: string; findings?: Finding[] }
}

export const newCommit = () => randomBytes(20).toString('hex')

export const findings = (count: number): Finding[] => Array.from({ length: count }, (_, index) => ({
  severity: 'major', category: 'bug', confidence: 9, confirmed: true, title: `Problem ${index + 1}`,
  text: 'The sum is wrong.', file: 'src/tax/round.ts', line: index + 1,
}))

const inFolder = (...names: string[]) => join(process.env.E2E_REVIEWER_FOLDER!, ...names)

function write(file: string, value: unknown): void {
  mkdirSync(dirname(file), { recursive: true })
  writeFileSync(`${file}.part`, JSON.stringify(value))
  renameSync(`${file}.part`, file) // a reviewer never reads a half of it
}

/** The reviewer waits at this place, in every repository, until `release`. */
export const hold = (place: 'start' | 'asked') => writeFileSync(inFolder(`hold-${place}`), '')

export function release(place: 'start' | 'asked'): void {
  rmSync(inFolder(`hold-${place}`), { force: true })
  rmSync(inFolder(`reached-${place}`), { force: true })
}

export const isReached = (place: 'start' | 'asked') => existsSync(inFolder(`reached-${place}`))

/** The settings of the server, from its own file, with enough places for the reviews of all tests. */
export function writeSettings(): void {
  const common = JSON.parse(readFileSync(new URL('../auto-review/config.json', import.meta.url), 'utf8')) as object
  write(inFolder('settings.json'), { ...common, max_parallel: 10, quiet_minutes: 30 })
}

/** A repository with the App. */
export class Repository {
  constructor(private readonly address: string, private readonly api: Api, readonly name: string) {}

  private async event(name: string, payload: object): Promise<void> {
    const body = JSON.stringify(payload)
    const response = await fetch(`${this.address}/webhooks/github`, {
      method: 'POST', body, headers: {
        'Content-Type': 'application/json', 'X-GitHub-Event': name, 'X-GitHub-Delivery': randomUUID(),
        'X-Hub-Signature-256': `sha256=${createHmac('sha256', WEBHOOK_SECRET).update(body).digest('hex')}`,
      },
    })
    expect(response.status, 'the answer to the event').toBe(202)
  }

  private installation = (added: string[], removed: string[]) => this.event('installation_repositories', {
    action: added.length ? 'added' : 'removed', installation: { id: 5 },
    repositories_added: added.map((full_name) => ({ full_name })),
    repositories_removed: removed.map((full_name) => ({ full_name })),
  })

  async install(): Promise<void> {
    await this.installation([this.name], [])
    await expect.poll(async () => (await this.api.ask<{ name: string }[]>('GET', '/repositories'))
      .some(({ name }) => name === this.name), 'the repository is installed').toBe(true)
  }

  /** Ends all its reviews. */
  async remove(): Promise<void> {
    await this.installation([], [this.name])
    await expect.poll(async () => (await this.active()).length, 'reviews of the removed repository').toBe(0)
  }

  /** Sets a pull request on GitHub. Nobody tells the product. */
  set(number: number, { title = `Change ${number}`, ...pull }: Pull = {}): string {
    const file = inFolder('pulls', this.name.replace('/', '__'), `${number}.json`)
    const known = existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) as { head: string } : undefined
    const head = pull.head ?? known?.head ?? newCommit()
    write(file, {
      number, title, author: 'ben', head, draft: false, state: 'OPEN',
      url: `https://github.com/${this.name}/pull/${number}`,
      created_at: `${new Date().toISOString().slice(0, 19)}Z`, merged_at: null, closed_at: null, reviewed: null,
      skipped: false, selected: true, failures: [], reports: [], unchanged: false, review: {}, ...known, ...pull,
    })
    return head
  }

  /** Opens a pull request. Its review comes into the queue, and starts when it can. A review that nothing holds can end
   *  before this looks at the queue: hold it before. */
  async open(number: number, pull: Pull = {}): Promise<QueueEntry> {
    const head = this.set(number, pull)
    await this.event('pull_request', {
      action: 'opened', number, repository: { id: 1, full_name: this.name },
      pull_request: { number, head: { sha: head }, title: pull.title },
    })
    let entry: QueueEntry | undefined
    await expect.poll(async () => (entry = await this.find(number)), `the review of #${number} is in the queue`).toBeDefined()
    return entry!
  }

  /** The team lead `e2e` asks for a review of a pull request, which is set first. Gives the id of the review. */
  async request(number: number, pull: Pull = {}): Promise<number> {
    this.set(number, pull)
    return (await this.api.ask<QueueEntry>('POST', '/reviews', { repository: this.name, number })).id
  }

  /** `request`, and waits for the end of the review. The next attempt after a failed one starts without its pause. */
  async review(number: number, pull: Pull = {}): Promise<Review> {
    const id = await this.request(number, pull)
    let review: Review | undefined
    await expect.poll(async () => {
      review = await this.api.ask<Review>('GET', `/reviews/${id}`)
      if (review.state === 'waiting' && review.attempts.length > 0) {
        await this.api.send('POST', `/reviews/${id}/move-to-front`) // refused when it runs again already
      }
      return review.state
    }, { message: `the review of #${number} has ended`, timeout: 30_000 }).toMatch(/^(done|failed)$/)
    return review!
  }

  /** Opens a pull request whose review does not end, so that the others of this repository wait. */
  async occupy(number = 1): Promise<void> {
    hold('asked')
    await this.open(number)
    await expect.poll(async () => (await this.find(number))?.steps.at(-1)?.name, 'the review runs').toBe('reviewer asked')
  }

  find = async (number: number) => (await this.active()).find((entry) => entry.number === number)

  private active = async () => (await this.api.queue())
    .filter(({ repository, state }) => repository === this.name && state !== 'failed')
}

/** The queue is one for all repositories: the order, a used-up limit, `hold` and the number of running reviews reach every
 *  test. So only one test of all files puts reviews into it at one time. Gives the function that ends the turn. */
export async function takeQueue(): Promise<() => void> {
  const file = inFolder('queue-turn')
  for (;;) {
    try {
      writeFileSync(file, String(process.pid), { flag: 'wx' })
      release('start') // the test before can have left the reviewer on hold
      release('asked')
      return () => rmSync(file, { force: true })
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== 'EEXIST') throw error
    }
    if (hasEnded(file)) rmSync(file, { force: true })
    await new Promise((resolve) => setTimeout(resolve, 100))
  }
}

/** The process that had the turn was stopped before it could end it. */
function hasEnded(file: string): boolean {
  try {
    const process_id = Number(readFileSync(file, 'utf8'))
    return process_id > 0 && !isAlive(process_id)
  } catch {
    return false // the turn has just ended
  }
}

function isAlive(process_id: number): boolean {
  try {
    return process.kill(process_id, 0)
  } catch {
    return false
  }
}

// The tests

interface Fixtures {
  /** The turn of this test, from before its first repository until after its last one. It must stand before
   *  `newRepository` in the list of the fixtures. The wait for it does not count as time of the test. */
  queueTurn: void
  newLead: (name?: string) => Promise<Lead>
  /** Signs a team lead in without the page of the sign-in. */
  signIn: (page: Page, lead: Lead) => Promise<void>
  newRepository: (name?: string) => Promise<Repository>
}

export const test = base.extend<Fixtures, { address: string; admin: Api }>({
  address: [async ({}, use, { project }) => use(project.use.baseURL!), { scope: 'worker' }],
  admin: [async ({ address }, use) => {
    writeSettings()
    await use(await Api.signIn(address, ADMIN, process.env.E2E_PASSWORD!))
  }, { scope: 'worker' }],
  queueTurn: [async ({ admin: _ }, use) => {
    const end = await takeQueue()
    await use()
    end()
  }, { timeout: 5 * 60_000 }],
  newLead: async ({ admin }, use) => use(async (name = 'lead') => {
    const lead = { login: `${name}-${unique()}`, password: randomBytes(18).toString('base64url') }
    await admin.ask('POST', '/accounts', lead)
    return lead
  }),
  signIn: async ({ address }, use) => use(async (page, lead) => {
    const response = await page.request.post('/api/v1/session', { data: lead, headers: { Origin: address } })
    expect(response.status(), 'the answer to the sign-in').toBe(200)
  }),
  newRepository: async ({ address, admin }, use) => {
    const made: Repository[] = []
    await use(async (name = 'shop') => {
      const repository = new Repository(address, admin, `acme/${name}-${unique()}`)
      made.push(repository)
      await repository.install()
      return repository
    })
    for (const repository of made) await repository.remove()
  },
})

export { expect }

// Times

const MINUTE = 60_000
const DAY = 24 * 60 * MINUTE

/** A time without seconds. */
export const later = (minutes: number) => new Date(Math.floor(Date.now() / MINUTE + minutes) * MINUTE)

/** 09:00 UTC on a later day. */
export function morningIn(days: number): Date {
  const time = new Date(Date.now() + days * DAY)
  time.setUTCHours(9, 0, 0, 0)
  return time
}

/** A reset time as the page must show it: "Thu 31 Dec at 09:00", or "today at 14:00". */
export function resetText(time: Date): string {
  const days = Math.floor(time.getTime() / DAY) - Math.floor(Date.now() / DAY)
  const clock = time.toISOString().slice(11, 16)
  if (days < 2) return `${days === 0 ? 'today' : 'tomorrow'} at ${clock}`
  const part = (options: Intl.DateTimeFormatOptions) => time.toLocaleDateString('en-US', { timeZone: 'UTC', ...options })
  return `${part({ weekday: 'short' })} ${time.getUTCDate()} ${part({ month: 'short' })} at ${clock}`
}
