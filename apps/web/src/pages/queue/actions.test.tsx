import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type { QueueEntry } from '../../api/types'
import { queueEntry, repository } from '../../test/answers'
import { play, playServer, refuse, type Sent } from '../../test/play'
import { openPage, passTime, setClock } from '../../test/render'

let queue: QueueEntry[]

beforeEach(() => {
  setClock()
  playServer('boris')
  queue = []
  play('get', '/queue', () => queue)
  play('get', '/repositories', [
    repository({ name: 'acme/auth-gateway' }),
    repository({ name: 'acme/checkout-ui', is_on: false, turned_off_by: 'team_lead' }),
    repository({ name: 'acme/core-billing' }),
  ])
})

const waitingRows = async () => within(await screen.findByRole('table', { name: 'Waiting' })).getAllByRole('row').slice(1)
const placesOf = (rows: HTMLElement[]) =>
  rows.map((row) => within(row).getAllByRole('cell').slice(0, 2).map((cell) => cell.textContent))

/** Opens the dialog and fills it. */
async function fill(number: string) {
  const { user } = openPage('/queue')
  await user.click((await screen.findAllByRole('button', { name: 'Request a review' }))[0]!)
  const dialog = within(screen.getByRole('dialog', { name: 'Request a review' }))
  await dialog.findByRole('option', { name: 'acme/core-billing' })
  await user.selectOptions(dialog.getByLabelText('Repository'), 'acme/core-billing')
  if (number) await user.type(dialog.getByLabelText('Number of the pull request'), number)
  return { user, dialog, press: (name: string) => user.click(dialog.getByRole('button', { name })) }
}

// @scenario review-pages :: Request in the dialog
test('a request in the dialog puts the pull request into the queue', async () => {
  const sent = play('post', '/reviews', ({ body }: Sent) => {
    const { repository, number } = body as { repository: string; number: number }
    const entry = queueEntry({ id: 9, repository, number, title: 'feat: add invoice export', requested_by: 'boris' })
    queue = [entry]
    return entry
  })
  const { dialog, press } = await fill('4790')
  expect(dialog.getAllByRole('option').map((option) => option.textContent))
    .toEqual(['acme/auth-gateway', 'acme/core-billing']) // only the ones that are on
  await press('Request')
  const [row] = await waitingRows()
  expect(within(row!).getByRole('link', { name: 'acme/core-billing #4790' })).toBeVisible()
  expect(within(row!).getByText('Requested by boris')).toBeVisible()
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(sent).toEqual([{ path: '/reviews', query: {}, body: { repository: 'acme/core-billing', number: 4790 } }])
})

async function expectRefusal(status: number, text: string) {
  play('post', '/reviews', refuse(status, text))
  const { dialog, press } = await fill('4790')
  await press('Request')
  expect((await dialog.findByRole('alert')).textContent).toBe(text)
  expect(screen.getByRole('dialog', { name: 'Request a review' })).toBeVisible()
  expect(dialog.getByLabelText('Repository')).toHaveValue('acme/core-billing')
  expect(dialog.getByLabelText('Number of the pull request')).toHaveValue('4790')
}

// @scenario review-pages :: Refused request in the dialog
test('a refused request keeps the dialog open', () => expectRefusal(409, 'The pull request is not open'))

// @scenario review-pages :: Pull request does not exist
test('an unknown pull request keeps the dialog open', () => expectRefusal(404, 'The pull request does not exist'))

// @scenario review-pages :: Number is missing
test.each(['', '0', '-3', '4.5', 'abc'])('the number "%s" is not sent', async (number) => {
  const sent = play('post', '/reviews', queueEntry())
  const { dialog, press } = await fill(number)
  await press('Request')
  const field = dialog.getByLabelText('Number of the pull request')
  expect(field).toHaveAccessibleDescription('Enter the number of the pull request')
  expect(field).toBeInvalid()
  expect(field).toHaveFocus()
  await passTime(1)
  expect(sent).toEqual([])
})

// @scenario review-pages :: Close the request dialog
test('"Close" closes the dialog without a request', async () => {
  const sent = play('post', '/reviews', queueEntry())
  const { press } = await fill('4790')
  await press('Close')
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  await passTime(1)
  expect(sent).toEqual([])
})

test('without a repository that is on nothing is sent', async () => {
  play('get', '/repositories', [repository({ is_on: false })])
  const sent = play('post', '/reviews', queueEntry())
  const { user } = openPage('/queue')
  await user.click((await screen.findAllByRole('button', { name: 'Request a review' }))[0]!)
  expect(await screen.findByRole('option', { name: 'No repository is on' })).toBeInTheDocument()
  await user.type(screen.getByLabelText('Number of the pull request'), '4790')
  await user.click(screen.getByRole('button', { name: 'Request' }))
  expect(screen.getByLabelText('Repository')).toHaveAccessibleDescription('Choose a repository')
  await passTime(1)
  expect(sent).toEqual([])
})

test('the dialog says why the repositories did not load', async () => {
  play('get', '/repositories', refuse(502, 'GitHub did not answer'))
  const { user } = openPage('/queue')
  await user.click((await screen.findAllByRole('button', { name: 'Request a review' }))[0]!)
  await waitFor(() => expect(screen.getByLabelText('Repository')).toHaveAccessibleDescription('GitHub did not answer'))
})

const question = () => screen.getByRole('dialog', { name: 'Cancel this review?' })

// @scenario review-pages :: Cancel a waiting review on the page
test('a waiting review leaves the queue after the question', async () => {
  queue = [queueEntry({ id: 5, number: 4825 }), queueEntry({ id: 6, repository: 'acme/docs-site', number: 77 })]
  const sent = play('post', '/reviews/:id/cancel', () => {
    const [review] = queue
    queue = queue.slice(1)
    return { ...review, state: 'cancelled', cancelled_by: 'boris' }
  })
  const { user } = openPage('/queue')
  await user.click(within((await waitingRows())[0]!).getByRole('button', { name: 'Cancel' }))
  expect(within(question()).getByText('acme/core-billing #4825 waits for its review. The bot publishes nothing.'))
    .toBeVisible()
  expect(sent).toEqual([])
  await user.click(within(question()).getByRole('button', { name: 'Cancel review' }))
  await waitFor(() => expect(screen.queryByText('acme/core-billing #4825')).not.toBeInTheDocument())
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(placesOf(await waitingRows())).toEqual([['1', expect.stringContaining('acme/docs-site #77')]])
  expect(sent).toEqual([{ path: '/reviews/5/cancel', query: {}, body: undefined }])
})

// @scenario review-pages :: Cancel a running review on the page
test('a running review shows "Stopping" until it leaves the queue', async () => {
  queue = [queueEntry({ id: 5, state: 'running', attempts: 1, started_at: '2026-12-29T11:58:00Z' })]
  const sent = play('post', '/reviews/:id/cancel', () => {
    queue = [{ ...queue[0]!, cancelled_by: 'boris' }]
    return queue[0]
  })
  const { user } = openPage('/queue')
  await user.click(await screen.findByRole('button', { name: 'Cancel' }))
  expect(within(question()).getByText('acme/core-billing #4821 is under review. The bot stops and publishes nothing.'))
    .toBeVisible()
  await user.click(within(question()).getByRole('button', { name: 'Cancel review' }))
  expect(await screen.findByRole('button', { name: 'Stopping' })).toBeDisabled()
  expect(screen.queryByRole('button', { name: 'Cancel' })).not.toBeInTheDocument()
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(sent).toEqual([{ path: '/reviews/5/cancel', query: {}, body: undefined }])
  await passTime(5)
  expect(screen.getByRole('button', { name: 'Stopping' })).toBeDisabled()
  queue = []
  await passTime(5)
  await waitFor(() => expect(screen.queryByText('acme/core-billing #4821')).not.toBeInTheDocument())
})

test('"Stopping" shows also when the queue does not load after the cancel', async () => {
  queue = [queueEntry({ id: 5, state: 'running', attempts: 1, started_at: '2026-12-29T11:58:00Z' })]
  play('post', '/reviews/:id/cancel', () => {
    play('get', '/queue', refuse(502, 'The database did not answer'))
    return { ...queue[0], cancelled_by: 'boris' }
  })
  const { user } = openPage('/queue')
  await user.click(await screen.findByRole('button', { name: 'Cancel' }))
  await user.click(screen.getByRole('button', { name: 'Cancel review' }))
  expect(await screen.findByText('The data is not up to date')).toBeVisible()
  expect(screen.getByRole('button', { name: 'Stopping' })).toBeDisabled()
})

test('"Keep it" cancels nothing', async () => {
  queue = [queueEntry({ id: 5 })]
  const sent = play('post', '/reviews/:id/cancel', queueEntry())
  const { user } = openPage('/queue')
  await user.click(await screen.findByRole('button', { name: 'Cancel' }))
  await user.click(within(question()).getByRole('button', { name: 'Keep it' }))
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  await passTime(1)
  expect(sent).toEqual([])
})

test('the question follows a review that starts, and closes when it ends', async () => {
  queue = [queueEntry({ id: 5 })]
  const { user } = openPage('/queue')
  await user.click(await screen.findByRole('button', { name: 'Cancel' }))
  queue = [queueEntry({ id: 5, state: 'running' })]
  await passTime(5)
  expect(await within(question()).findByText(/is under review\. The bot stops/)).toBeVisible()
  queue = []
  await passTime(5)
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
})

// @scenario review-pages :: Move a review to the front
test('"Move to front" gives a review place 1 and the login of the team lead', async () => {
  queue = [
    queueEntry({ id: 1, number: 11, requested_by: 'anna' }),
    queueEntry({ id: 2, number: 12 }),
    queueEntry({ id: 3, number: 13, attempts: 1, error: 'The model did not answer' }),
  ]
  const sent = play('post', '/reviews/:id/move-to-front', () => {
    const moved = { ...queue[2]!, requested_by: 'boris' }
    queue = [moved, queue[0]!, queue[1]!]
    return moved
  })
  const { user } = openPage('/queue')
  await user.click(within((await waitingRows())[2]!).getByRole('button', { name: 'Move to front' }))
  await waitFor(async () => expect(placesOf(await waitingRows())).toEqual([
    ['1', expect.stringContaining('#13')], ['2', expect.stringContaining('#11')], ['3', expect.stringContaining('#12')],
  ]))
  const [first] = await waitingRows()
  expect(within(first!).getByText('Requested by boris')).toBeVisible()
  expect(within(first!).getAllByRole('cell')[3]!.textContent).toBe('1 of 3')
  expect(sent).toEqual([{ path: '/reviews/3/move-to-front', query: {}, body: undefined }])
})

// @scenario review-pages :: Move a review that started
test('"Move to front" at a review that has just started shows why it was refused', async () => {
  queue = [queueEntry({ id: 5 })]
  play('post', '/reviews/:id/move-to-front', () => {
    queue = [queueEntry({ id: 5, state: 'running' })]
    return refuse(409, 'The review does not wait')
  })
  const { user } = openPage('/queue')
  await user.click(await screen.findByRole('button', { name: 'Move to front' }))
  expect((await screen.findByRole('alert')).textContent).toBe('The review does not wait')
  expect(await screen.findByRole('article', { name: 'acme/core-billing #4821' })).toBeVisible()
})
