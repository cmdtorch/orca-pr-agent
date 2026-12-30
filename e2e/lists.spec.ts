/** The lists, the history of a pull request and the choice of the model, with the data of the real server. */
import type { Page } from '@playwright/test'
import { randomBytes } from 'node:crypto'
import type { ReviewPage } from '../apps/web/src/api/types'
import { expect, findings, newCommit, Repository, takeQueue, test as base } from './support'

const ENTRIES = 60
const ON_PAGE = 50
const TITLE = 'Round tax to two digits'

interface Fixtures {
  /** Nobody waits for a value of this setting. Its team value goes away at the end, also after a failure. */
  commonModel: void
}
interface Shared {
  /** An author with 60 reviewed pull requests. The first one got its review before all others, so it is the last one of
   *  the list: it has the title `TITLE`. */
  authorOf60: string
}

const test = base.extend<Fixtures, Shared>({
  commonModel: async ({ admin }, use) => {
    await use()
    await admin.ask('PATCH', '/settings', { remove: ['model'] })
  },
  authorOf60: [async ({ address, admin }, use) => {
    const end = await takeQueue()
    const mark = randomBytes(4).toString('hex')
    const author = `author-${mark}`
    // The reviews of one repository run one after the other, so ten repositories are ten times as fast.
    const repositories = Array.from({ length: 10 }, (_, index) => new Repository(address, admin, `acme/many-${mark}-${index}`))
    try {
      await Promise.all(repositories.map((repository) => repository.install()))
      await repositories[0]!.request(1, { author, title: TITLE })
      await Promise.all(repositories.map(async (repository, index) => {
        for (let place = index === 0 ? 1 : 0; place < ENTRIES / 10; place++) {
          const number = 10 * place + index + 1
          await repository.request(number, { author })
        }
      }))
      await expect.poll(async () => (await admin.ask<ReviewPage>('GET', `/reviews?author=${author}&state=done`)).total,
        { message: 'the reviews have ended', timeout: 120_000 }).toBe(ENTRIES)
    } finally {
      await Promise.all(repositories.map((repository) => repository.remove())) // the list keeps their reviews
      end()
    }
    await use(author)
  }, { scope: 'worker', timeout: 5 * 60_000 }],
})

const rows = (page: Page) => page.getByRole('table', { name: 'Reviews' }).locator('tbody').getByRole('row')
const cell = (row: ReturnType<typeof rows>, column: string) => row.locator(`[data-label="${column}"]`)
const cardTitle = (page: Page, text: string) => page.getByRole('heading', { name: text, exact: true })
const history = (page: Page) => page.locator('section, .card')
  .filter({ has: page.getByRole('heading', { name: /of this pull request$/ }) }).getByRole('listitem')
const place = (page: Page) => page.getByText(/^\d+–\d+ of \d+$/)

/** "Today, 10:42", as the pages show the time of the server. */
function timeText(at: string): string {
  const day = new Date().toISOString().slice(0, 10) === new Date(at).toISOString().slice(0, 10) ? 'Today' : 'Yesterday'
  return `${day}, ${new Date(at).toISOString().slice(11, 16)}`
}

/** Opens page 1 of the 60 pull requests, and shows that the wanted one is on page 2. */
async function openPage1Of60(page: Page, author: string): Promise<void> {
  const wanted = rows(page).filter({ hasText: TITLE })
  await page.goto(`/reviews?author=${author}&page=2`)
  await expect(rows(page)).toHaveCount(ENTRIES - ON_PAGE)
  await expect(wanted).toHaveCount(1)
  await page.getByRole('button', { name: 'Previous' }).click()
  await expect(place(page)).toHaveText('1–50 of 60')
  await expect(cardTitle(page, '60 pull requests')).toBeVisible()
  await expect(rows(page)).toHaveCount(ON_PAGE)
  await expect(wanted).toHaveCount(0)
}

// @scenario review-pages :: One row for a pull request
test('two reviews of a pull request are one row', { tag: '@regression' }, async (
  { page, queueTurn: _, newLead, signIn, newRepository }) => {
  const repository = await newRepository('billing')
  const title = 'Round the tax'
  await repository.review(4818, {
    title, author: 'maria', reports: [{ tokens: 300_000, limits: null }],
    review: { verdict: 'not ready', risk: 'high', findings: findings(7) },
  })
  await repository.review(4820) // between the two: the order shows which review counts
  const last = await repository.review(4818, {
    head: newCommit(), reports: [{ tokens: 212_000, limits: null }],
    review: { verdict: 'not ready', risk: 'medium', findings: findings(3) },
  })
  await signIn(page, await newLead())
  await page.goto(`/reviews?repository=${repository.name}`)

  await expect(cardTitle(page, '2 pull requests')).toBeVisible()
  await expect(rows(page)).toHaveCount(2)
  const row = rows(page).filter({ hasText: `${repository.name} #4818` })
  await expect(row).toHaveCount(1)
  await expect(rows(page).first()).toContainText(`${repository.name} #4818`)
  await expect(row).toContainText(title)
  for (const [column, text] of Object.entries({
    Author: 'maria', 'Last review': timeText(last.queued_at), State: 'Done', Verdict: 'Not ready', Risk: 'Medium',
    Findings: '7 → 3', Reviews: '2', Tokens: '512K',
  })) await expect(cell(row, column), column).toHaveText(text)
})

// @scenario review-pages :: History of a pull request
test('the last of four reviews shows the history', { tag: '@regression' }, async (
  { page, queueTurn: _, newLead, signIn, newRepository }) => {
  const repository = await newRepository('billing')
  await repository.review(4818, { title: 'Round the tax' })
  await repository.review(4818, { head: newCommit(), review: { verdict: 'not ready', findings: findings(7) } })
  const failure = { code: 'failed', text: 'The model did not answer', at: 'start' as const }
  const third = await repository.review(4818, { head: newCommit(), failures: [failure, failure, failure] })
  expect(third.state, 'the third review').toBe('failed')
  await repository.review(4818, { review: {} })
  await signIn(page, await newLead())
  await page.goto(`/reviews?repository=${repository.name}`)
  await page.getByRole('link', { name: `${repository.name} #4818` }).click()

  await expect(cardTitle(page, '4 reviews of this pull request')).toBeVisible()
  await expect(history(page)).toHaveCount(4)
  for (const [index, texts] of [
    ['Review 4', 'Ready', '0 findings'], ['Review 3', 'Failed', 'No result'], ['Review 2', 'Not ready', '7 findings'],
    ['Review 1', 'Ready', '0 findings'],
  ].entries()) {
    for (const text of texts) await expect(history(page).nth(index).getByText(text, { exact: true })).toBeVisible()
  }
  const open = history(page).locator('[aria-current="page"]')
  await expect(open).toHaveCount(1)
  await expect(open).toContainText('Review 4')
})

// @scenario list-controls :: Search over all pages
test('the search finds a pull request of page 2', { tag: '@regression' }, async ({ page, newLead, signIn, authorOf60 }) => {
  await signIn(page, await newLead())
  await openPage1Of60(page, authorOf60)
  await page.getByRole('searchbox', { name: 'Search' }).fill('round TAX')

  await expect(cardTitle(page, '1 pull request')).toBeVisible()
  await expect(rows(page)).toHaveCount(1)
  await expect(rows(page)).toContainText(TITLE)
})

// @scenario management-pages :: Exact name of a model
test('a team lead enters the exact name of a model', { tag: '@regression' }, async ({ page, newLead, signIn, commonModel: _ }) => {
  await signIn(page, await newLead())
  await page.goto('/settings')
  const model = page.getByRole('combobox', { name: 'Model', exact: true })
  const name = page.getByRole('textbox', { name: 'Exact name of the model' })
  const line = page.locator('.setting').filter({ has: model })
  await expect(model).toHaveValue('opus')
  await expect(line.getByText('Default', { exact: true })).toBeVisible()
  await model.selectOption('Other')
  await name.fill('claude-opus-5-6')
  await page.getByRole('button', { name: 'Save changes' }).click()

  await expect(page.getByRole('status').filter({ hasText: 'Saved' })).toBeVisible()
  const expectSaved = async () => {
    await expect(model).toHaveValue('Other')
    await expect(name).toHaveValue('claude-opus-5-6')
    await expect(line.getByText('Team leads', { exact: true })).toBeVisible()
  }
  await expectSaved()
  await page.reload() // the server has it
  await expectSaved()
})
