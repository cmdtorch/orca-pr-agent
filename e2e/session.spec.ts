import { expect, test } from './support'

// @scenario web-app :: Sign-in on the page
test('a team lead signs in and sees the overview', async ({ page, newLead }) => {
  const lead = await newLead()
  await page.goto('/')
  await page.getByLabel('Login').fill(lead.login)
  await page.getByLabel('Password').fill(lead.password)
  await page.getByRole('button', { name: 'Sign in' }).click()

  await expect(page.getByRole('heading', { name: 'Overview', level: 1 })).toBeVisible()
  await expect(page.getByRole('banner').getByRole('button', { name: lead.login })).toBeVisible()
  await expect(page.getByRole('group', { name: 'Reviews', exact: true })
    .or(page.getByRole('heading', { name: 'No reviews in this period' }))).toBeVisible() // the server gave its data
})

// @scenario web-app :: Sign-out on the page
test('after the sign-out the button "Back" shows no data', async ({ page, newLead, signIn }) => {
  const lead = await newLead()
  await signIn(page, lead)
  await page.goto('/accounts')
  await expect(page.getByRole('row').filter({ hasText: lead.login })).toBeVisible()
  await page.getByRole('link', { name: 'Repositories' }).click()
  await expect(page.getByRole('heading', { name: 'Repositories', level: 1 })).toBeVisible()
  await page.getByRole('button', { name: 'Sign out' }).click()

  const signInPage = page.getByRole('heading', { name: 'Sign in', level: 1 })
  await expect(signInPage).toBeVisible()
  for (const address of ['/repositories', '/accounts']) {
    await page.goBack()
    await expect(page).toHaveURL(address)
    await expect(signInPage).toBeVisible()
    await expect(page.getByText(lead.login)).toHaveCount(0)
    await expect(page.getByRole('navigation')).toHaveCount(0)
    await expect(page.getByRole('table')).toHaveCount(0)
  }
})
