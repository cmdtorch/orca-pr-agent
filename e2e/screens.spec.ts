/** Saves an image of each approved screen of the change `build-web-interface`, for the comparison by eye. It has no
 *  `@scenario`: it is no proof of a scenario, and it runs only when somebody names this file.
 *
 *  The pages are the built ones, from the real server. The answers of the API are played, only in this file: the images
 *  need the same numbers, texts and states as the approved ones. */
import { expect, test, type Page } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { ANSWERS, EMPTY, failed, HOLD, limitsUsedUp, NOW, status, waiting } from './screens-data'

const FOLDER = join(tmpdir(), 'build-web-interface-screens')
const LOADS = Symbol('no answer yet')
const BREAKS = Symbol('no connection')

interface Screen {
  address: string
  /** What differs from `ANSWERS`. */
  answers?: Record<string, unknown>
  /** What a team lead does before the image. */
  steps?: (page: Page) => Promise<unknown>
  /** A text that shows when the screen is ready. */
  ready: string
  look?: 'phone' | 'light'
  /** The image has the size of the window, also when the page is longer. */
  isWindow?: boolean
}

const press = (name: string) => (page: Page) => page.getByRole('button', { name, exact: true }).first().click()
const DAYS = 'from=2026-12-23&to=2026-12-29'
const LOG_DAYS = 'from=2026-12-28&to=2026-12-29'

const SCREENS: Record<string, Screen> = {
  '01-sign-in': {
    address: '/', answers: { session: null }, ready: 'Wrong login or password',
    steps: async (page) => {
      await page.getByLabel('Login').fill('anna')
      await page.getByLabel('Password').fill('a wrong one')
      await press('Sign in')(page)
    },
  },
  '02-overview': { address: '/', ready: 'elena-p' },
  '02-overview-light': { address: '/', ready: 'elena-p', look: 'light' },
  '02-overview-mobile': { address: '/', ready: 'elena-p', look: 'phone' },
  '03-queue': { address: '/queue', ready: 'docs: move the setup guide' },
  '03-queue-mobile': { address: '/queue', ready: 'docs: move the setup guide', look: 'phone' },
  '04-request-review': {
    address: '/queue', ready: 'Skip rules do not count.', isWindow: true,
    steps: async (page) => {
      await press('Request a review')(page)
      await page.getByLabel('Repository').selectOption('acme/core-billing')
      await page.getByLabel('Number of the pull request').fill('4790')
    },
  },
  '05-reviews': { address: `/reviews?${DAYS}`, ready: '112 reviews' },
  '06-review-done': { address: '/reviews/9', ready: 'Attempt 1' },
  '07-review-failed': { address: '/reviews/7', ready: 'No review was published.' },
  '08-pull-requests': { address: '/pull-requests', ready: 'No review yet' },
  '09-repositories': { address: '/repositories', ready: 'acme/legacy-reports' },
  '10-repository-rules': {
    address: '/repositories/acme/core-billing', ready: 'Files the reviewer reads first',
    steps: (page) => page.getByLabel('Largest number of findings').fill('5'),
  },
  '11-subscription': { address: '/subscription', ready: 'Tokens of the reviews, 7 days' },
  '12-log': { address: `/log?${LOG_DAYS}`, ready: '130 entries' },
  '13-settings': {
    address: '/settings', ready: 'Automatic approval', steps: (page) => page.getByLabel('Reviews at one time').fill('2'),
  },
  '14-accounts': { address: '/accounts', ready: '4 accounts' },
  '15-new-account': {
    address: '/accounts', ready: 'The password needs at least 12 characters',
    steps: async (page) => {
      await press('New account')(page)
      await page.getByLabel('Login').fill('ivan')
      await page.getByLabel('Password').fill('11 letters.')
      await press('Create account')(page)
    },
  },
  '16-new-password': { address: '/accounts', ready: 'All sessions of pavel end.', steps: press('New password') },
  '17-change-password': { address: '/accounts', ready: 'Your other sessions end.', steps: press('Change password') },
  '18-overview-loading': { address: '/', answers: { statistics: LOADS }, ready: 'Overview' },
  '19-overview-empty': { address: '/', answers: { statistics: EMPTY.statistics }, ready: 'No reviews in this period' },
  '20-overview-error': { address: '/', answers: { statistics: BREAKS }, ready: 'The data did not load' },
  '21-queue-loading': { address: '/queue', answers: { queue: LOADS }, ready: 'Queue' },
  '22-queue-empty': {
    address: '/queue', answers: { queue: [], status: { ...status, running: 0, waiting: 0 } }, ready: 'The queue is empty',
  },
  '23-queue-limit': {
    address: '/queue', ready: 'The weekly limit of the subscription is used up.',
    answers: { queue: [...waiting, ...failed], status: { ...status, running: 0, hold: HOLD } },
  },
  '24-queue-cancel': { address: '/queue', ready: 'Cancel this review?', steps: press('Cancel'), isWindow: true },
  '25-reviews-empty': { address: `/reviews?${DAYS}`, answers: { reviews: { total: 0, reviews: [] } }, ready: 'No reviews found' },
  '26-review-loading': { address: '/reviews/9', answers: { 'reviews/9': LOADS }, ready: 'Reviews' },
  '27-pulls-empty': { address: '/pull-requests', answers: { 'pull-requests': [] }, ready: 'No open pull requests' },
  '28-repositories-empty': { address: '/repositories', answers: { repositories: [] }, ready: 'No repositories yet' },
  '29-repositories-off': {
    address: '/repositories', ready: '1 waiting review of this repository will be cancelled.',
    steps: (page) => page.getByRole('switch', { name: 'acme/checkout-ui' }).click(),
  },
  '30-subscription-empty': { address: '/subscription', answers: { limits: EMPTY.limits }, ready: 'No limit data yet' },
  '31-subscription-limit': {
    address: '/subscription', ready: 'Tokens of the reviews, 7 days',
    answers: { limits: limitsUsedUp, status: { ...status, running: 0, hold: HOLD } },
  },
  '32-log-empty': { address: `/log?${LOG_DAYS}`, answers: { log: { total: 0, entries: [] } }, ready: 'No entries found' },
  '33-accounts-block': { address: '/accounts', ready: 'Block pavel?', steps: press('Block') },
}

async function playServer(page: Page, all: Record<string, unknown>): Promise<string[]> {
  const unknown: string[] = []
  await page.route('**/api/v1/**', async (route) => {
    const path = new URL(route.request().url()).pathname.replace('/api/v1/', '')
    const refuse = (status: number, text: string) => route.fulfill({ status, json: { error: { text, field: null } } })
    if (path === 'session' && all.session === null) {
      return route.request().method() === 'GET' ? refuse(401, 'Sign in first') : refuse(401, 'Wrong login or password')
    }
    const answer = all[path]
    if (answer === LOADS) return
    if (answer === BREAKS) return route.abort()
    if (answer === undefined || route.request().method() !== 'GET') {
      unknown.push(`${route.request().method()} ${path}`)
      return refuse(404, 'The test has no answer')
    }
    return route.fulfill({ json: answer })
  })
  return unknown
}

test.describe.configure({ mode: 'parallel' })
test.use({ timezoneId: 'Asia/Dubai', locale: 'en-US' }) // UTC+4: all times of the pages are in UTC all the same

for (const [name, { address, answers, steps, ready, look, isWindow }] of Object.entries(SCREENS)) {
  test(`image of ${name}`, async ({ page }) => {
    const [width, height] = look === 'phone' ? [390, 844] : [1280, 900]
    await page.setViewportSize({ width, height })
    await page.emulateMedia({ colorScheme: look === 'light' ? 'light' : 'dark' })
    await page.clock.setFixedTime(NOW)
    const unknown = await playServer(page, { ...ANSWERS, ...answers })
    await page.goto(address)
    await steps?.(page)
    await expect(page.locator('main, dialog').getByText(ready).first()).toBeVisible()
    if (answers?.session !== null) await expect(page.getByText('Last sign of life 6 s ago')).toBeAttached()

    if (!isWindow) { // the window gets the height of the page, so that the navigation reaches its end
      const whole = await page.evaluate(() => document.documentElement.scrollHeight)
      await page.setViewportSize({ width, height: Math.max(height, whole) })
    }
    await page.evaluate(async () => {
      await document.fonts.ready
      if (document.activeElement instanceof HTMLElement) document.activeElement.blur() // the approved images show no focus
      for (const animation of document.getAnimations()) {
        if (animation.effect?.getComputedTiming().iterations === Infinity) { // a placeholder, in the middle of its change
          animation.pause()
          animation.currentTime = 700
        } else animation.finish()
      }
    })
    await page.mouse.move(0, 0)
    mkdirSync(FOLDER, { recursive: true })
    await page.screenshot({ path: join(FOLDER, `${name}.png`), animations: 'allow' })
    expect(unknown, 'requests without a played answer').toEqual([])
  })
}
