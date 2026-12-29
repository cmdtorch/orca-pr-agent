import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import { ago, review, status } from '../test/answers'
import { play, playServer } from '../test/play'
import { openPage, passTime, setClock } from '../test/render'

beforeEach(() => {
  setClock()
  playServer()
})

const sections = () => within(screen.getByRole('navigation', { name: 'Sections' })).getAllByRole('link')
const queueLink = () => sections()[1]!
const worker = () => screen.getByRole('region', { name: 'Worker' })

// @scenario web-app :: Open a section
test('a link of the navigation opens its section', async () => {
  const { user } = openPage('/')
  await user.click(await screen.findByRole('link', { name: /Queue/ }))
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Queue')
  expect(window.location.pathname).toBe('/queue')
  expect(sections().filter((link) => link.ariaCurrent === 'page' || link.getAttribute('aria-current') === 'page'))
    .toEqual([queueLink()])
})

test.each([
  ['Overview', '/'], ['Queue', '/queue'], ['Reviews', '/reviews'], ['Pull requests', '/pull-requests'],
  ['Repositories', '/repositories'], ['Subscription', '/subscription'], ['Log', '/log'], ['Settings', '/settings'],
  ['Accounts', '/accounts'],
])('the section %s has the address %s', async (title, address) => {
  openPage(address)
  expect(await screen.findByRole('heading', { level: 1, name: title })).toBeVisible()
  expect(sections()).toHaveLength(9)
  const current = sections().filter((link) => link.getAttribute('aria-current') === 'page')
  expect(current.map((link) => link.textContent)).toEqual([title])
  expect(document.title).toBe(`${title} · PR-Agent Ops`)
})

test('the rules of a repository have an address, inside of the repositories', async () => {
  openPage('/repositories/acme/core.billing')
  expect(await screen.findByRole('heading', { level: 1, name: 'acme/core.billing' })).toBeVisible()
  expect(sections()[4]).toHaveAttribute('aria-current', 'page')
})

// @scenario web-app :: Reload of a page
test('the address of a review shows the same review again', async () => {
  const titles: Record<string, string> = { '/reviews/7': 'fix: seven', '/reviews/8': 'fix: eight' }
  play('get', '/reviews/:id', ({ path }: { path: string }) => review({ title: titles[path] }))
  const { unmount } = openPage('/reviews/8')
  expect(await screen.findByRole('heading', { name: 'fix: eight' })).toBeVisible()
  const address = window.location.href.replace(window.location.origin, '')
  unmount()
  expect(screen.queryByText('fix: eight')).not.toBeInTheDocument()
  openPage(address)
  expect(await screen.findByRole('heading', { name: 'fix: eight' })).toBeVisible()
  expect(address).toBe('/reviews/8')
})

// @scenario web-app :: Unknown address
test.each(['/missing', '/reviews/7/more', '/repositories/acme'])('the address %s does not exist', async (address) => {
  const { user } = openPage(address)
  expect(await screen.findByRole('heading', { name: 'This page does not exist' })).toBeVisible()
  await user.click(within(screen.getByRole('main')).getByRole('link', { name: /overview/ }))
  expect(await screen.findByRole('heading', { level: 1, name: 'Overview' })).toBeVisible()
  expect(window.location.pathname).toBe('/')
})

// @scenario web-app :: Reviews wait
test('the number of waiting reviews stands next to "Queue", and refreshes', async () => {
  play('get', '/status', () => status({ waiting: 4, running: 2 }))
  openPage('/')
  await waitFor(() => expect(queueLink().textContent).toMatch(/^Queue4$/))
  play('get', '/status', () => status({ waiting: 5, running: 2 }))
  await passTime(30)
  await waitFor(() => expect(queueLink().textContent).toMatch(/^Queue5$/))
})

// @scenario web-app :: No review waits
test('no number stands next to "Queue" when no review waits', async () => {
  play('get', '/status', () => status({ waiting: 0, running: 2 }))
  openPage('/')
  expect(await screen.findByText('Online')).toBeVisible()
  expect(queueLink().textContent).toMatch(/^Queue$/)
})

// @scenario web-app :: Worker is online
test('the worker is online', async () => {
  play('get', '/status', status({ worker: { state: 'online', last_sign_of_life: ago({ seconds: 6 }) } }))
  openPage('/')
  await waitFor(() => expect(worker()).toHaveTextContent('Online'))
  expect(worker().textContent).toMatch(/Last sign of life [67] s ago/) // the clock of the test goes on
})

// @scenario web-app :: Worker is offline
test('the worker is offline', async () => {
  play('get', '/status', status({ worker: { state: 'offline', last_sign_of_life: ago({ minutes: 5 }) } }))
  openPage('/')
  await waitFor(() => expect(worker()).toHaveTextContent('Offline'))
  expect(worker()).toHaveTextContent('Last sign of life 5 min ago')
})

test('the worker goes offline 2 minutes after its last sign of life', async () => {
  const last = ago({ seconds: 6 })
  play('get', '/status', () => status({ worker: { state: 'online', last_sign_of_life: last } }))
  openPage('/')
  await waitFor(() => expect(worker()).toHaveTextContent('Online'))
  await passTime(110)
  expect(worker()).toHaveTextContent('Online')
  await passTime(5)
  expect(worker()).toHaveTextContent('Offline')
  expect(worker()).toHaveTextContent('Last sign of life 2 min ago')
})

// @scenario web-app :: Worker never started
test('the worker has never started', async () => {
  play('get', '/status', status({ worker: { state: 'offline', last_sign_of_life: null } }))
  openPage('/')
  await waitFor(() => expect(worker()).toHaveTextContent('Offline'))
  expect(worker()).toHaveTextContent('No sign of life yet')
})

test('the header shows the time of the server, also when the device has another one', async () => {
  play('get', '/status', status({ now: '2026-12-29T15:30:00Z',
    worker: { state: 'online', last_sign_of_life: '2026-12-29T15:29:50Z' } }))
  openPage('/')
  await waitFor(() => expect(worker()).toHaveTextContent('Online'))
  await passTime(1)
  expect(screen.getByRole('banner')).toHaveTextContent('15:30 UTC')
  expect(worker().textContent).toMatch(/Last sign of life 1\d s ago/)
})
