import { act, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import { review, status } from '../test/answers'
import { noAnswer, play, playServer, refuse } from '../test/play'
import { openPage, passTime, setClock } from '../test/render'

const TITLE = 'feat: add invoice export'

beforeEach(() => setClock())

function playWithReview() {
  playServer()
  play('get', '/reviews/:id', ({ path }: { path: string }) => review({ id: Number(path.split('/')[2]), title: TITLE }))
}

// @scenario web-app :: Link without a session
test('the wanted review opens after the sign-in', async () => {
  playServer(null)
  const { user } = openPage('/reviews/12?from=mail')
  expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeVisible()
  expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
  play('post', '/session', () => {
    playWithReview()
    return { login: 'anna' }
  })
  await user.type(screen.getByLabelText('Login'), 'anna')
  await user.type(screen.getByLabelText('Password'), 'twelve chars{Enter}')
  expect(await screen.findByRole('heading', { name: TITLE })).toBeVisible()
  expect(window.location.pathname + window.location.search).toBe('/reviews/12?from=mail')
})

// @scenario web-app :: Session ends during the work
test('the end of the session takes all data from the screen', async () => {
  playWithReview()
  const { user } = openPage('/reviews/12')
  expect(await screen.findByRole('heading', { name: TITLE })).toBeVisible()
  playServer(null)
  play('get', '/status', () => status()) // so only the request of the opened section says that the session has ended
  await user.click(screen.getByRole('link', { name: 'Accounts' }))
  expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeVisible()
  expect(screen.queryByText(TITLE)).not.toBeInTheDocument()
  expect(screen.queryByText('anna')).not.toBeInTheDocument()
  expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
})

// @scenario web-app :: Open page keeps the session
test('a page that stays open for 8 days keeps the session', async () => {
  const UNUSED = 7 * 24 * 3600 * 1000 // the server ends a session after 7 days without a request
  playServer()
  Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'hidden' })
  try {
    let last = Date.now()
    let longest = 0
    const sent = play('get', '/status', () => {
      const pause = Date.now() - last
      longest = Math.max(longest, pause)
      if (pause > UNUSED) return refuse(401, 'Sign in first')
      last = Date.now()
      return { now: new Date().toISOString(), worker: { state: 'online', last_sign_of_life: new Date().toISOString() },
        max_parallel: 2, running: 0, waiting: 0, hold: null }
    })
    openPage('/')
    expect(await screen.findByText('Online')).toBeVisible()
    await passTime(60)
    expect(sent.length).toBeGreaterThanOrEqual(3)
    for (let hour = 0; hour < 8 * 24; hour += 6) {
      vi.setSystemTime(Date.now() + 6 * 3600 * 1000) // a jump, because the page counts every second that passes
      await passTime(30)
    }
    expect(Date.now() - last).toBeLessThan(3600 * 1000)
    expect(longest).toBeLessThan(UNUSED)
    expect(screen.getByRole('heading', { name: 'Overview' })).toBeVisible()
    expect(screen.queryByRole('heading', { name: 'Sign in' })).not.toBeInTheDocument()
  } finally {
    Reflect.deleteProperty(document, 'visibilityState')
  }
})

// @scenario web-app :: Sign-out on the page
test('after the sign-out the button "Back" shows no data', async () => {
  playWithReview()
  const { user } = openPage('/reviews/12')
  expect(await screen.findByRole('heading', { name: TITLE })).toBeVisible()
  const sent = play('delete', '/session', () => {
    playServer(null)
    return undefined
  })
  await user.click(screen.getByRole('button', { name: 'Sign out' }))
  await waitFor(() => expect(window.location.pathname).toBe('/sign-in'))
  // The sign-in page shows at the old address first and again at the new one, so a heading that was found can be gone.
  await waitFor(() => expect(screen.getByRole('heading', { name: 'Sign in' })).toBeVisible())
  expect(sent).toHaveLength(1)
  act(() => window.history.back())
  await waitFor(() => expect(window.location.pathname).toBe('/reviews/12'))
  await passTime(1)
  expect(screen.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  expect(screen.queryByText(TITLE)).not.toBeInTheDocument()
})

test('a sign-out without an answer keeps the page and says so', async () => {
  playServer()
  const { user } = openPage('/')
  play('delete', '/session', noAnswer)
  await user.click(await screen.findByRole('button', { name: 'Sign out' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('The server did not answer.')
  expect(screen.getByRole('heading', { name: 'Overview' })).toBeVisible()
})

test('a server that does not answer leaves the page, and the login comes later', async () => {
  playServer()
  play('get', '/session', noAnswer)
  play('get', '/reviews/:id', noAnswer)
  openPage('/reviews/12')
  expect(await screen.findByRole('heading', { name: 'The data did not load' })).toBeVisible()
  play('get', '/session', { login: 'anna' })
  await passTime(30)
  expect(await screen.findByRole('button', { name: 'anna' })).toBeVisible()
})
