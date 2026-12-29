import { expect, test } from './support'

// @scenario management-pages :: Save rules
test('a team lead changes three rules of a repository', async ({ page, newLead, signIn, newRepository }) => {
  const repository = await newRepository()
  await signIn(page, await newLead())
  await page.goto(`/repositories/${repository.name}`)
  const largest = page.getByLabel('Largest number of findings')
  const branches = page.getByLabel('Skip base branches')
  const drafts = page.getByRole('switch', { name: 'Skip drafts' })
  await expect(largest).toHaveValue('10')
  await expect(branches).toHaveValue('')
  await expect(drafts).toBeChecked()
  await largest.fill('5')
  await branches.fill('^legacy/')
  await drafts.click()
  await page.getByRole('button', { name: 'Save changes' }).click()

  await expect(page.getByRole('status').filter({ hasText: 'Saved' })).toBeVisible()
  const expectSaved = async () => {
    const rules = page.locator('.setting')
    await expect(rules).toHaveCount(12)
    const own = rules.filter({ has: page.getByText('This repository', { exact: true }) })
    await expect(own).toHaveCount(3)
    for (const [index, name] of ['Largest number of findings', 'Skip drafts', 'Skip base branches'].entries()) {
      await expect(own.nth(index)).toContainText(name)
    }
    await expect(rules.filter({ has: page.getByText('Default', { exact: true }) })).toHaveCount(9)
    await expect(largest).toHaveValue('5')
    await expect(branches).toHaveValue('^legacy/')
    await expect(drafts).not.toBeChecked()
  }
  await expectSaved()
  await page.reload() // the server has them
  await expectSaved()
})

// @scenario management-pages :: Block an account on the page
test('a team lead blocks the account of another one', async ({ page, browser, address, newLead, signIn }) => {
  const [anna, pavel] = [await newLead('anna'), await newLead('pavel')]
  const pageOfPavel = await browser.newPage({ baseURL: address })
  await signIn(pageOfPavel, pavel)
  await pageOfPavel.goto('/accounts')
  await expect(pageOfPavel.getByRole('heading', { name: 'Accounts', level: 1 })).toBeVisible()

  await signIn(page, anna)
  await page.goto('/accounts')
  const row = page.getByRole('row').filter({ hasText: pavel.login })
  await expect(row.getByText('Active', { exact: true })).toBeVisible()
  const question = page.getByRole('dialog', { name: `Block ${pavel.login}?` })

  await row.getByRole('button', { name: 'Block' }).click()
  await expect(question).toContainText(`${pavel.login} is signed out at once and cannot sign in again.`)
  await question.getByRole('button', { name: 'Keep it active' }).click()
  await expect(question).toBeHidden()
  await page.reload()
  await expect(row.getByText('Active', { exact: true })).toBeVisible()

  await row.getByRole('button', { name: 'Block' }).click()
  await question.getByRole('button', { name: 'Block', exact: true }).click()
  await expect(row.getByText('Blocked', { exact: true })).toBeVisible()
  await expect(row.getByText('Active', { exact: true })).toHaveCount(0)

  await pageOfPavel.reload()
  await expect(pageOfPavel.getByRole('heading', { name: 'Sign in', level: 1 })).toBeVisible()
  await pageOfPavel.close()
})
