/** Every page on a phone, in both themes, with the longest texts that a team can have. */
import '@fontsource-variable/mulish/wght.css'
import '@fontsource-variable/radio-canada-big/wght.css'
import '@fontsource-variable/spline-sans-mono/wght.css'
import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, describe, expect, test } from 'vitest'
import { page, userEvent } from 'vitest/browser'
import { LONG, longAnswers } from '../test/long-answers'
import { play, playServer, refuse, type Sent } from '../test/play'
import { openPage } from '../test/render'
import '../ui/styles.css'

const PHONE = 390
/** The first page in a new browser can take more than one second. */
const PATIENT = { timeout: 10_000 }
const BACKGROUND = { dark: 'rgb(15, 20, 24)', light: 'rgb(246, 250, 255)' }

/** What goes over the edge of the screen or of the element around it. A chart scrolls inside of its own frame. A field
 *  scrolls its text, and the name of the own account ends with dots. */
function tooWide(): string[] {
  const nameOf = (element: Element) => `<${element.tagName.toLowerCase()} class="${element.className}"> ${element.textContent.slice(0, 40)}`
  const wide: string[] = []
  for (const element of document.body.querySelectorAll('*')) {
    if (element.closest('thead, svg, .chart > *') || !element.checkVisibility({ visibilityProperty: true })) continue
    const { left, right } = element.getBoundingClientRect()
    if (left < -0.5 || right > PHONE + 0.5) wide.push(`${Math.round(left)} to ${Math.round(right)}: ${nameOf(element)}`)
    if (element.matches('.chart, .own-account, input, select')) continue
    if (element.scrollWidth > element.clientWidth + 1 && element.clientWidth > 0) wide.push(`${element.scrollWidth} in ${element.clientWidth}: ${nameOf(element)}`)
  }
  return wide
}

async function expectNoSideScroll() {
  await document.fonts.ready
  expect(tooWide()).toEqual([])
  expect(document.documentElement.scrollWidth).toBe(PHONE)
  window.scrollTo(100, 0)
  expect(window.scrollX).toBe(0)
}

function playLongAnswers() {
  const { statistics, ...answers } = longAnswers()
  playServer()
  for (const [path, answer] of Object.entries(answers)) play('get', `/${path}`, answer)
  play('get', '/statistics', ({ query }: Sent) => statistics(Number(query.days)))
}

const button = (name: string) => screen.getAllByRole('button', { name })[0]!
const press = (name: string) => userEvent.click(button(name))

/** Address, and a part of the page that shows only with its data. */
const PAGES: [address: string, role: string, name: string][] = [
  ['/', 'table', 'Authors'],
  ['/?days=365', 'table', 'Authors'],
  ['/queue', 'table', 'Failed'],
  ['/reviews', 'table', 'Reviews'],
  [`/reviews?${new URLSearchParams({ repository: LONG.repository, author: LONG.login, from: '2026-12-29', to: '2026-12-01' }).toString()}`,
    'table', 'Reviews'],
  ['/reviews/1', 'heading', 'Attempt 2'],
  ['/reviews/2', 'table', 'Attempts'],
  ['/pull-requests', 'table', 'Pull requests'],
  ['/repositories', 'table', 'Repositories'],
  [`/repositories/${LONG.repository}`, 'heading', 'Rules'],
  ['/subscription', 'table', 'Tokens of the reviews, 7 days'],
  ['/log', 'table', 'Log'],
  ['/settings', 'heading', 'Automatic approval'],
  ['/accounts', 'table', 'Accounts'],
  ['/no-such-page', 'link', 'Go to the overview'],
]
const SECTIONS = ['/', '/queue', '/reviews', '/pull-requests', '/repositories', '/subscription', '/log', '/settings', '/accounts']

/** Address, the button that opens the dialog, and the title of the dialog. */
const DIALOGS: [address: string, button: string, title: string][] = [
  ['/queue', 'Request a review', 'Request a review'],
  ['/queue', 'Cancel', 'Cancel this review?'],
  ['/repositories', `Reviews of ${LONG.repository}`, `Turn off ${LONG.repository}?`],
  ['/accounts', 'New account', 'New account'],
  ['/accounts', 'New password', `New password for ${LONG.teamLead.replace('1', '2')}`],
  ['/accounts', 'Block', `Block ${LONG.teamLead.replace('1', '2')}?`],
  ['/accounts', LONG.teamLead, 'Change your password'],
]

describe.each(['dark', 'light'] as const)('on a phone in the %s theme', (theme) => {
  beforeEach(async () => {
    await page.viewport(PHONE, 844)
    document.documentElement.dataset.theme = theme
    expect(getComputedStyle(document.body).backgroundColor).toBe(BACKGROUND[theme])
    playLongAnswers()
  })

  test.each(PAGES)('the page %s has no horizontal scroll', async (address, role, name) => {
    openPage(address)
    expect(await screen.findByRole(role, { name }, PATIENT)).toBeVisible()
    await expectNoSideScroll()
  })

  test.each(SECTIONS)('%s has none without data, while it loads and after an error', async (address) => {
    const { session, status } = longAnswers()
    const playOnly = (answer: unknown) => {
      play('get', '/*', answer)
      play('get', '/session', session)
      play('get', '/status', status)
    }
    let answerLate = () => {}
    playOnly(new Promise<void>((resolve) => { answerLate = resolve }))
    const loading = openPage(address)
    expect(await screen.findByRole('status', { name: 'Loading' }, PATIENT)).toBeVisible()
    await screen.findByRole('button', { name: LONG.teamLead })
    await expectNoSideScroll()
    loading.unmount()
    answerLate() // the played server ends only after its last answer

    playOnly(refuse(502, LONG.error))
    const broken = openPage(address)
    expect(await screen.findByRole('heading', { name: 'The data did not load' }, PATIENT)).toBeVisible()
    expect(button('Try again')).toBeVisible()
    await expectNoSideScroll()
    broken.unmount()

    playServer()
    openPage(address)
    await waitFor(() => expect(screen.queryByRole('status', { name: 'Loading' })).not.toBeInTheDocument(), PATIENT)
    expect(screen.getByRole('heading', { level: 1 })).toBeVisible()
    await expectNoSideScroll()
  })

  test('the sign-in page has none, also with errors', async () => {
    playServer(null)
    openPage('/queue')
    expect(await screen.findByRole('heading', { name: 'Sign in' }, PATIENT)).toBeVisible()
    await expectNoSideScroll()
    await press('Sign in')
    expect(await screen.findByText('Enter the password')).toBeVisible()
    await expectNoSideScroll()
    play('post', '/session', refuse(502, LONG.error))
    await userEvent.fill(screen.getByLabelText('Login'), LONG.teamLead)
    await userEvent.fill(screen.getByLabelText('Password'), 'x'.repeat(80))
    await press('Sign in')
    expect(await screen.findByRole('alert')).toHaveTextContent(LONG.error)
    await expectNoSideScroll()
  })

  test.each(DIALOGS)('%s: the dialog of "%s" has none', async (address, opener, title) => {
    openPage(address)
    const control = await waitFor(() => {
      const found = screen.getAllByRole(opener.startsWith('Reviews of') ? 'switch' : 'button', { name: opener })[0]!
      expect(found).toBeEnabled()
      return found
    }, PATIENT)
    await userEvent.click(control)
    const dialog = await screen.findByRole('dialog', { name: title })
    await waitFor(() => expect(dialog).toBeVisible()) // it comes in with an animation
    await expectNoSideScroll()
    const { left, right } = dialog.getBoundingClientRect()
    for (const action of within(dialog).getAllByRole('button')) {
      expect(action).toBeVisible()
      expect(action.getBoundingClientRect().left).toBeGreaterThanOrEqual(left)
      expect(action.getBoundingClientRect().right).toBeLessThanOrEqual(right)
    }
  })

  test('a long login takes no place from the buttons of the header', async () => {
    openPage('/no-such-page')
    const account = await screen.findByRole('button', { name: LONG.teamLead }, PATIENT)
    await document.fonts.ready
    for (const name of ['Menu', 'Change theme', 'Sign out']) {
      expect(button(name).getBoundingClientRect().width, name).toBe(44)
    }
    expect(screen.getByText(/^\d\d:\d\d UTC$/).getClientRects()).toHaveLength(1) // one line
    const { left } = account.getBoundingClientRect()
    expect(account.querySelector('svg')!.getBoundingClientRect().left).toBeGreaterThan(left)
    expect(getComputedStyle(account).textOverflow).toBe('ellipsis')
    expect(getComputedStyle(account).display).toBe('block') // the dots do not come in a flex box
  })

  test('the message about a refused action has none', async () => {
    play('post', '/reviews/:id/move-to-front', refuse(409, LONG.error))
    openPage('/queue')
    await screen.findByRole('table', { name: 'Waiting' }, PATIENT)
    await press('Move to front')
    expect(await screen.findByRole('alert')).toHaveTextContent(LONG.error)
    await expectNoSideScroll()
  })

  // @scenario web-app :: Navigation on a phone
  test('the open menu has none, slides in and closes after a choice', async () => {
    openPage('/reviews')
    const menu = document.querySelector('aside')
    const place = () => document.querySelector('aside')!.getBoundingClientRect()
    expect(await screen.findByRole('table', { name: 'Reviews' }, PATIENT)).toBeVisible()
    expect(menu).not.toBeVisible()
    expect(place().right).toBeLessThanOrEqual(0)
    await press('Menu')
    await waitFor(() => expect(place().left).toBe(0))
    expect(menu).toBeVisible()
    expect(screen.getByText('Online')).toBeVisible()
    await expectNoSideScroll()
    await userEvent.click(screen.getByRole('link', { name: /^Queue/ }))
    expect(await screen.findByRole('table', { name: 'Waiting' })).toBeVisible()
    expect(window.location.pathname).toBe('/queue')
    await waitFor(() => expect(place().right).toBeLessThanOrEqual(0))
    expect(menu).not.toBeVisible()
    await expectNoSideScroll()
  })

  // @scenario web-app :: Table on a phone
  test('each waiting review is a block with the name of each value and its buttons', async () => {
    openPage('/queue')
    const rows = within(await screen.findByRole('table', { name: 'Waiting' }, PATIENT)).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(2)
    for (const row of rows) {
      const cells = within(row).getAllByRole('cell')
      expect(cells.map((cell) => getComputedStyle(cell, '::before').content))
        .toEqual(['"Place"', '"Pull request"', '"Starts"', '"Attempts"', '"Came in"', 'none'])
      const places = cells.map((cell) => cell.getBoundingClientRect())
      for (const [index, next] of places.slice(1).entries()) expect(next.top).toBeGreaterThanOrEqual(places[index]!.bottom)
      const block = row.getBoundingClientRect()
      for (const name of ['Move to front', 'Cancel']) {
        const action = within(row).getByRole('button', { name })
        expect(action).toBeVisible()
        const { left, right, top, bottom } = action.getBoundingClientRect()
        expect(left).toBeGreaterThanOrEqual(block.left)
        expect(right).toBeLessThanOrEqual(block.right)
        expect(top).toBeGreaterThanOrEqual(block.top)
        expect(bottom).toBeLessThanOrEqual(block.bottom)
      }
    }
    await expectNoSideScroll()
  })
})
