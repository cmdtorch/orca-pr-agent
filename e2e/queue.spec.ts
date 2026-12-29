/** All tests that put a review into the queue. The queue is one for all repositories: the order, the number of waiting
 *  reviews and a used-up limit reach every test. So these tests are in one file, where one runs after the other, and each
 *  one leaves the queue empty. */
import type { Page } from '@playwright/test'
import {
  Api, expect, hold, isReached, later, morningIn, release, resetText, test as base, type Limits, type Repository,
} from './support'

const test = base.extend<{ emptyQueue: void; useUp: (limits: Partial<Limits>) => Promise<void> }>({
  /** Goes before and after `newRepository`, which ends the reviews of the test. */
  emptyQueue: [async ({ admin, newRepository: _ }, use) => {
    release('start')
    release('asked')
    const { running, waiting, hold: limit } = await admin.status()
    expect({ running, waiting, limit }, 'the queue before the test').toEqual({ running: 0, waiting: 0, limit: null })
    await use()
  }, { auto: true }],

  /** Uses a limit up in the real way: a review reports it. A second review has started before. At the end it reports a
   *  new window, and the queue goes on. */
  useUp: async ({ admin, newRepository }, use) => {
    const [first, second] = [await newRepository('limit'), await newRepository('reset')]
    const others: Repository[] = []
    await use(async (limits) => {
      hold('asked')
      first.set(1, { reports: [{ tokens: 1000, limits: { five_hour: null, week: null, ...limits } }] })
      await first.open(1)
      await expect.poll(() => isReached('asked'), 'the first review runs').toBe(true)
      hold('start')
      await second.open(1)
      await expect.poll(() => isReached('start'), 'the second review runs').toBe(true)
      release('asked')
      await expect.poll(async () => (await admin.status()).hold, 'the limit holds the queue').not.toBeNull()
    })
    for (const entry of await admin.queue()) {
      if (entry.state === 'waiting') await admin.ask('POST', `/reviews/${entry.id}/cancel`)
    }
    second.set(1, { reports: [{ tokens: 1000, limits: {
      five_hour: { used_percent: 1, resets_at: later(300).toISOString() },
      week: { used_percent: 1, resets_at: morningIn(10).toISOString() },
    } }] })
    release('start')
    await expect.poll(async () => (await admin.status()).hold, 'the limit holds the queue').toBeNull()
  },
})

const inTable = (page: Page, table: string, repository: Repository, number: number) =>
  page.getByRole('table', { name: table }).getByRole('row')
    .filter({ has: page.getByRole('link', { name: `${repository.name} #${number}`, exact: true }) })
const cell = (row: ReturnType<typeof inTable>, column: string) => row.locator(`[data-label="${column}"]`)

// @scenario web-app :: Link without a session
test('the link to a review opens it after the sign-in', async ({ page, admin, newLead, newRepository }) => {
  const repository = await newRepository()
  hold('asked')
  const { id } = await repository.open(12, { title: 'Say hello' })
  release('asked')
  await expect.poll(async () => (await admin.ask<{ state: string }>('GET', `/reviews/${id}`)).state).toBe('done')
  const lead = await newLead()

  await page.goto(`/reviews/${id}`)
  await expect(page.getByRole('heading', { name: 'Sign in', level: 1 })).toBeVisible()
  await expect(page.getByText('Say hello')).toHaveCount(0)
  await page.getByLabel('Login').fill(lead.login)
  await page.getByLabel('Password').fill(lead.password)
  await page.getByRole('button', { name: 'Sign in' }).click()

  await expect(page.getByRole('heading', { name: 'Say hello', level: 1 })).toBeVisible()
  await expect(page).toHaveURL(`/reviews/${id}`)
  await expect(page.getByText(`${repository.name} #12`)).toBeVisible()
  await expect(page.getByText('A greeting')).toBeVisible() // the summary
})

// @scenario review-pages :: Request in the dialog
test('a team lead asks for a review in the dialog', async ({ page, newLead, signIn, newRepository }) => {
  const [other, repository] = [await newRepository('api'), await newRepository('billing')]
  await repository.occupy() // else the review starts at once
  repository.set(4825, { title: 'Export invoices' })
  const lead = await newLead()
  await signIn(page, lead)
  await page.goto('/queue')
  await page.getByRole('button', { name: 'Request a review' }).click()
  const dialog = page.getByRole('dialog', { name: 'Request a review' })
  const field = dialog.getByLabel('Repository')
  await expect(field.getByRole('option', { name: other.name })).toBeAttached()
  await field.selectOption(repository.name)
  await dialog.getByLabel('Number of the pull request').fill('4825')
  await dialog.getByRole('button', { name: 'Request', exact: true }).click()

  await expect(dialog).toBeHidden()
  const row = inTable(page, 'Waiting', repository, 4825)
  await expect(row).toContainText('Export invoices')
  await expect(row.getByText(`Requested by ${lead.login}`, { exact: true })).toBeVisible()
})

// @scenario review-pages :: Move a review to the front
test('a team lead moves the third review to the front', async ({ page, address, newLead, signIn, newRepository }) => {
  const repository = await newRepository('billing')
  await repository.open(3, { reviewed: 'an earlier commit' }) // it has a quiet time
  await repository.open(4, { failures: [{ code: 'failed', text: 'The model did not answer', at: 'start' }] })
  await expect.poll(async () => {
    const entry = await repository.find(4)
    return entry && [entry.state, entry.attempts]
  }, 'the first attempt has failed').toEqual(['waiting', 1])
  await repository.occupy()
  const [first, second] = [await newLead('anna'), await newLead('boris')]
  repository.set(2)
  await (await Api.signIn(address, first.login, first.password))
    .ask('POST', '/reviews', { repository: repository.name, number: 2 })

  await signIn(page, second)
  await page.goto('/queue')
  const row = (number: number) => inTable(page, 'Waiting', repository, number)
  for (const [index, number] of [2, 3, 4].entries()) {
    await expect(cell(row(number), 'Place')).toHaveText(String(index + 1))
  }
  await expect(row(2)).toContainText(`Requested by ${first.login}`)
  await expect(cell(row(4), 'Attempts')).toHaveText('1 of 3')
  await expect(row(4)).toContainText('Next attempt at')
  await row(4).getByRole('button', { name: 'Move to front' }).click()

  for (const [index, number] of [4, 2, 3].entries()) {
    await expect(cell(row(number), 'Place')).toHaveText(String(index + 1))
  }
  await expect(row(4).getByText(`Requested by ${second.login}`, { exact: true })).toBeVisible()
  await expect(cell(row(4), 'Attempts')).toHaveText('1 of 3')
  await expect(row(4)).toContainText('After the running review of this repository') // its pause has ended
  await expect(row(2)).toContainText(`Requested by ${first.login}`)
})

// @scenario review-pages :: Cancel a waiting review on the page
test('a team lead cancels a waiting review', async ({ page, newLead, signIn, newRepository }) => {
  const repository = await newRepository('core-billing')
  await repository.occupy()
  await repository.open(4825)
  await signIn(page, await newLead())
  await page.goto('/queue')
  const row = inTable(page, 'Waiting', repository, 4825)
  await row.getByRole('button', { name: 'Cancel' }).click()
  const question = page.getByRole('dialog', { name: 'Cancel this review?' })
  await expect(question)
    .toContainText(`${repository.name} #4825 waits for its review. The bot publishes nothing.`)
  await question.getByRole('button', { name: 'Cancel review' }).click()

  await expect(question).toBeHidden()
  await expect(row).toHaveCount(0)
  await page.reload()
  await expect(page.getByRole('article', { name: `${repository.name} #1`, exact: true })).toBeVisible()
  await expect(page.getByText(`${repository.name} #4825`)).toHaveCount(0)
})

// @scenario management-pages :: Turn a repository off on the page
test('a team lead turns a repository off', async ({ page, newLead, signIn, newRepository }) => {
  const repository = await newRepository()
  await repository.occupy()
  await repository.open(2)
  await signIn(page, await newLead())
  await page.goto('/repositories')
  const row = page.getByRole('row').filter({ has: page.getByText(repository.name, { exact: true }) })
  const reviews = row.getByRole('switch')
  const question = page.getByRole('dialog', { name: `Turn off ${repository.name}?` })
  await expect(row.getByText('On', { exact: true })).toBeVisible()

  await reviews.click()
  await expect(question).toContainText('1 waiting review of this repository will be cancelled. A running review finishes.')
  await question.getByRole('button', { name: 'Keep it on' }).click()
  await expect(question).toBeHidden()
  await page.reload()
  await expect(row.getByText('On', { exact: true })).toBeVisible()
  await expect(reviews).toBeChecked()

  await reviews.click()
  await question.getByRole('button', { name: 'Turn off' }).click()
  await expect(question).toBeHidden()
  await expect(row.getByText('Off', { exact: true })).toBeVisible()
  await expect(reviews).not.toBeChecked()

  await page.getByRole('link', { name: 'Queue' }).click() // the question was right
  await expect(page.getByRole('article', { name: `${repository.name} #1`, exact: true })).toBeVisible()
  await expect(page.getByText(`${repository.name} #2`)).toHaveCount(0)
})

// @scenario subscription-limits :: Notice on the queue
test('the queue shows the used-up weekly limit', async ({ page, newLead, signIn, newRepository, useUp }) => {
  const reset = morningIn(3)
  await useUp({ week: { used_percent: 100, resets_at: reset.toISOString() } })
  const repository = await newRepository()
  for (const number of [1, 2, 3, 4]) await repository.open(number)
  await signIn(page, await newLead())
  await page.goto('/queue')

  const notice = page.getByRole('status').filter({ hasText: 'limit' })
  await expect(notice).toHaveText('The weekly limit of the subscription is used up. 4 reviews wait. '
    + `The queue goes on by itself on ${resetText(reset)}.`)
  const row = (number: number) => inTable(page, 'Waiting', repository, number)
  for (const number of [1, 2, 3, 4]) {
    await expect(cell(row(number), 'Starts')).toHaveText(`After the limit resets, ${resetText(reset)}`)
    await expect(row(number).getByRole('button', { name: 'Move to front' })).toBeEnabled()
    await expect(row(number).getByRole('button', { name: 'Cancel' })).toBeEnabled()
  }
  await row(4).getByRole('button', { name: 'Move to front' }).click()
  await expect(cell(row(4), 'Place')).toHaveText('1')
  await row(3).getByRole('button', { name: 'Cancel' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Cancel review' }).click()
  await expect(row(3)).toHaveCount(0)
  await expect(notice).toContainText('3 reviews wait.')
})

// @scenario subscription-limits :: Notice on the subscription page
test('the subscription page shows the used-up 5-hour window', async ({ page, newLead, signIn, newRepository, useUp }) => {
  const reset = later(120)
  await useUp({ five_hour: { used_percent: 100, resets_at: reset.toISOString() } })
  await (await newRepository()).open(1)
  await signIn(page, await newLead())
  await page.goto('/subscription')

  await expect(page.getByRole('status').filter({ hasText: 'limit' }))
    .toHaveText('The 5-hour limit of the subscription is used up. 1 review waits. '
      + `The queue goes on by itself ${resetText(reset)}.`)
  const card = page.locator('section').filter({ has: page.getByRole('heading', { name: '5-hour window' }) })
  await expect(card.getByText('100%', { exact: true })).toBeVisible()
  await expect(card.getByText('Used up', { exact: true })).toBeVisible()
})
