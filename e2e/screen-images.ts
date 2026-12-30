/** Saves an image of a built page with played answers, for the comparison with an approved one by eye. The pages come from
 *  the real server. Only the answers of the API are played: the images need the same numbers, texts and states. */
import { expect, type Page } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { dirname } from 'node:path'
import { ANSWERS, NOW } from './screens-data'

export const LOADS = Symbol('no answer yet')
export const BREAKS = Symbol('no connection')

export interface Screen {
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

/** For `test.use`. UTC+4: all times of the pages are in UTC all the same. */
export const DEVICE = { timezoneId: 'Asia/Dubai', locale: 'en-US' }

export const press = (name: string) => (page: Page) => page.getByRole('button', { name, exact: true }).first().click()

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

/** `height` is the smallest one: a longer page gets a longer image. */
export async function saveImage(page: Page, { address, answers, steps, ready, look, isWindow }: Screen,
  { file, width, height }: { file: string; width: number; height: number }): Promise<void> {
  await page.setViewportSize({ width, height })
  await page.emulateMedia({ colorScheme: look === 'light' ? 'light' : 'dark' })
  await page.clock.setFixedTime(NOW)
  const unknown = await playServer(page, { ...ANSWERS, ...answers })
  await page.goto(address)
  await steps?.(page)
  // A filter can have the same text among its choices, which do not show.
  await expect(page.locator('main, dialog').getByText(ready).filter({ visible: true }).first()).toBeVisible()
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
  mkdirSync(dirname(file), { recursive: true })
  await page.screenshot({ path: file, animations: 'allow' })
  expect(unknown, 'requests without a played answer').toEqual([])
}
