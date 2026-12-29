import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type { Repository } from '../../api/types'
import { queueEntry, repository, setting, settings } from '../../test/answers'
import { play, playServer, refuse, wait } from '../../test/play'
import { openPage, setClock } from '../../test/render'

const NAME = 'acme/checkout-ui'
const OFF: Partial<Repository> = { is_on: false, turned_off_by: 'team_lead' }

beforeEach(() => {
  setClock()
  playServer()
})

/** The server has one repository, which the switch turns on and off. */
function playRepository(fields: Partial<Repository> = {}) {
  let now = repository({ name: NAME, ...fields })
  play('get', '/repositories', () => [now])
  return {
    turnedOn: play('post', `/repositories/${NAME}/turn-on`, () => (now = repository({ name: NAME }))),
    turnedOff: play('post', `/repositories/${NAME}/turn-off`, () => (now = repository({ name: NAME, ...OFF }))),
  }
}

const rowOf = async (name: string) => (await screen.findByRole('cell', { name })).closest('tr')!
const cells = (row: HTMLElement) => within(row).getAllByRole('cell').map((cell) => cell.textContent)

// @scenario management-pages :: Turn a repository on
test('the switch turns a repository on without a question', async () => {
  const { turnedOn } = playRepository(OFF)
  const { user } = openPage('/repositories')
  const row = await rowOf(NAME)
  const reviews = within(row).getByRole('switch', { name: `Reviews of ${NAME}` })
  expect(within(row).getByText('Off')).toBeVisible()
  expect(reviews).not.toBeChecked()

  await user.click(reviews)
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(await within(row).findByText('On')).toBeVisible()
  expect(within(row).queryByText('Off')).not.toBeInTheDocument()
  expect(reviews).toBeChecked()
  expect(turnedOn).toEqual([{ path: `/repositories/${NAME}/turn-on`, query: {}, body: undefined }])
})

// @scenario management-pages :: Turn a repository off on the page
test('the switch asks before it turns a repository off', async () => {
  const { turnedOff } = playRepository()
  play('get', '/queue', [queueEntry({ repository: NAME })])
  const { user } = openPage('/repositories')
  const row = await rowOf(NAME)
  const reviews = within(row).getByRole('switch')

  await user.click(reviews)
  let question = screen.getByRole('dialog', { name: `Turn off ${NAME}?` })
  expect(await within(question).findByText(
    '1 waiting review of this repository will be cancelled. A running review finishes.')).toBeVisible()
  await user.click(within(question).getByRole('button', { name: 'Keep it on' }))
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(within(row).getByText('On')).toBeVisible()
  expect(reviews).toBeChecked()
  expect(turnedOff).toEqual([])

  await user.click(reviews)
  question = screen.getByRole('dialog', { name: `Turn off ${NAME}?` })
  await user.click(within(question).getByRole('button', { name: 'Turn off' }))
  expect(await within(row).findByText('Off')).toBeVisible()
  expect(within(row).queryByText('On')).not.toBeInTheDocument()
  expect(reviews).not.toBeChecked()
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(turnedOff).toEqual([{ path: `/repositories/${NAME}/turn-off`, query: {}, body: undefined }])
})

// @scenario management-pages :: Number of waiting reviews in the question
test.each([
  ['no waiting review', 0, 'No review of this repository waits. A running review finishes.'],
  ['2 waiting reviews', 2, '2 waiting reviews of this repository will be cancelled. A running review finishes.'],
])('the question with %s', async (_, count, text) => {
  playRepository()
  play('get', '/queue', [
    queueEntry({ id: 1, repository: NAME, state: 'running' }),
    queueEntry({ id: 2, repository: 'acme/core-billing' }),
    ...Array.from({ length: count }, (_, index) => queueEntry({ id: 3 + index, repository: NAME })),
    queueEntry({ id: 9, repository: NAME, state: 'failed' }),
  ])
  const { user } = openPage('/repositories')
  await user.click(within(await rowOf(NAME)).getByRole('switch'))
  expect(await within(screen.getByRole('dialog')).findByText(text)).toBeVisible()
})

test.each([['has not come', wait], ['failed', () => refuse(500, 'No queue')]])(
  'the question names no number when the queue %s', async (_, answer) => {
    playRepository()
    play('get', '/queue', answer)
    const { user } = openPage('/repositories')
    await user.click(within(await rowOf(NAME)).getByRole('switch'))
    const question = screen.getByRole('dialog')
    expect(await within(question).findByText(
      'The waiting reviews of this repository will be cancelled. A running review finishes.')).toBeVisible()
    expect(within(question).getByRole('button', { name: 'Turn off' })).toBeEnabled()
  })

// @scenario management-pages :: Repository is off by the server file
test('a repository that the server file turns off cannot be turned on', async () => {
  const { turnedOn, turnedOff } = playRepository({ is_on: false, turned_off_by: 'server_file' })
  const { user } = openPage('/repositories')
  const row = await rowOf(NAME)
  expect(within(row).getByText('Off by the server file')).toBeVisible()
  const reviews = within(row).getByRole('switch')
  expect(reviews).toBeDisabled()
  expect(reviews).not.toBeChecked()
  await user.click(reviews)
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect([...turnedOn, ...turnedOff]).toEqual([])
})

// @scenario management-pages :: Own rules of a repository
test('the list shows the number of own rules', async () => {
  play('get', '/repositories', [
    repository({ name: 'acme/auth-gateway' }),
    repository({ name: 'acme/checkout-ui', own_rules: 1 }),
    repository({ name: 'acme/core-billing', own_rules: 3 }),
  ])
  openPage('/repositories')
  expect(await screen.findByRole('heading', { name: '3 repositories' })).toBeVisible()
  const row = async (name: string) => cells(await rowOf(name))
  expect(await row('acme/core-billing')).toEqual(['acme/core-billing', 'On', '3 rules', '', 'Rules'])
  expect(await row('acme/checkout-ui')).toEqual(['acme/checkout-ui', 'On', '1 rule', '', 'Rules'])
  expect(await row('acme/auth-gateway')).toEqual(['acme/auth-gateway', 'On', '—', '', 'Rules'])
})

// @scenario management-pages :: Open the rules
test('"Rules" opens the rules of the repository, and a link leads back', async () => {
  play('get', '/repositories', [repository({ name: 'acme/auth-gateway' }), repository({ name: NAME })])
  const asked = play('get', '/repositories/:owner/:name/settings', settings({ language: setting('German') }))
  const { user } = openPage('/repositories')
  await user.click(within(await rowOf(NAME)).getByRole('link', { name: 'Rules' }))
  expect(await screen.findByRole('heading', { level: 1, name: NAME })).toBeVisible()
  expect(await screen.findByRole('textbox', { name: 'Language' })).toHaveValue('German')
  expect(window.location.pathname).toBe(`/repositories/${NAME}`)
  expect(asked.map(({ path }) => path)).toEqual([`/repositories/${NAME}/settings`])

  await user.click(within(screen.getByRole('main')).getByRole('link', { name: 'Repositories' }))
  expect(await screen.findByRole('heading', { level: 1, name: 'Repositories' })).toBeVisible()
  expect(window.location.pathname).toBe('/repositories')
  expect(await rowOf(NAME)).toBeVisible()
})

// @scenario management-pages :: No repository yet
test('the page says that there is no repository yet', async () => {
  openPage('/repositories')
  expect(await screen.findByRole('heading', { name: 'No repositories yet' })).toBeVisible()
  expect(screen.getByText('Install the GitHub App on a repository. It shows up here after that.')).toBeVisible()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
})

test('a refused switch shows the reason and what the server has', async () => {
  playRepository(OFF)
  play('post', `/repositories/${NAME}/turn-on`, refuse(409, 'The server file turns this repository off'))
  const { user } = openPage('/repositories')
  const reviews = within(await rowOf(NAME)).getByRole('switch')
  play('get', '/repositories', [repository({ name: NAME, is_on: false, turned_off_by: 'server_file' })])
  await user.click(reviews)
  expect(await screen.findByRole('alert')).toHaveTextContent('The server file turns this repository off')
  expect(await screen.findByText('Off by the server file')).toBeVisible()
  await waitFor(() => expect(reviews).toBeDisabled())
})
