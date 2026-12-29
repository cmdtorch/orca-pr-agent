import { useQuery } from '@tanstack/react-query'
import { screen, waitFor, within } from '@testing-library/react'
import { useState } from 'react'
import { beforeEach, expect, test, vi } from 'vitest'
import { cancelReview, createAccount, repeatReview } from '../api/actions'
import { keys, queueQuery } from '../api/queries'
import { queueEntry } from '../test/answers'
import { noAnswer, play, proxyError, refuse } from '../test/play'
import { setClock, show } from '../test/render'
import { ActionButton, Button } from './button'
import { ConfirmDialog, FormDialog } from './dialog'
import { TextField } from './fields'
import { useForm } from './form'

const TITLE = queueEntry().title
const NO_ANSWER = 'The server did not answer. Check the connection and try again.'

function Queue() {
  const { data } = useQuery(queueQuery())
  const [asks, setAsks] = useState(false)
  return (
    <>
      {data?.map((entry) => <p key={entry.id}>{entry.title}, {entry.state}</p>)}
      <ActionButton action={() => repeatReview(7)} refresh={[keys.queue]}>Repeat</ActionButton>
      <Button tone="danger" onClick={() => setAsks(true)}>Cancel</Button>
      {asks && (
        <ConfirmDialog title="Cancel this review?" confirm="Cancel review" keep="Keep it" action={() => cancelReview(7)}
          refresh={[keys.queue]} onClose={() => setAsks(false)}>
          <p>The bot publishes nothing.</p>
        </ConfirmDialog>
      )}
    </>
  )
}

beforeEach(() => {
  setClock()
  play('get', '/queue', [queueEntry()])
})

async function openQueue() {
  const { user } = show(<Queue />)
  expect(await screen.findByText(`${TITLE}, waiting`)).toBeVisible()
  return user
}

// @scenario web-app :: Action is refused
test('the page shows why an action was refused, and what the server has', async () => {
  const user = await openQueue()
  play('post', '/reviews/7/cancel', refuse(409, 'The review is published already'))
  play('get', '/queue', [queueEntry({ state: 'running' })])
  await user.click(screen.getByRole('button', { name: 'Cancel' }))
  await user.click(screen.getByRole('button', { name: 'Cancel review' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('The review is published already')
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(await screen.findByText(`${TITLE}, running`)).toBeVisible()
})

// @scenario web-app :: Action without an answer
test.each([['no answer', noAnswer], ['an answer of the proxy', proxyError]])('an action with %s', async (_, answer) => {
  const user = await openQueue()
  play('post', '/reviews/7/repeat', answer)
  await user.click(screen.getByRole('button', { name: 'Repeat' }))
  expect(await screen.findByRole('alert')).toHaveTextContent(NO_ANSWER)
  expect(screen.getByText(`${TITLE}, waiting`)).toBeVisible()
  await waitFor(() => expect(screen.getByRole('button', { name: 'Repeat' })).toBeEnabled())
})

// @scenario web-app :: Two presses
test('two presses send one request', async () => {
  const user = await openQueue()
  let answer: (entry: unknown) => void = () => {}
  const sent = play('post', '/reviews/7/repeat', new Promise((resolve) => { answer = resolve }))
  await user.dblClick(screen.getByRole('button', { name: 'Repeat' }))
  await waitFor(() => expect(sent).toHaveLength(1))
  expect(screen.getByRole('button', { name: 'Repeat' })).toBeDisabled()
  await user.click(screen.getByRole('button', { name: 'Repeat' }))
  answer(queueEntry())
  await waitFor(() => expect(screen.getByRole('button', { name: 'Repeat' })).toBeEnabled())
  expect(sent).toHaveLength(1)
})

// @scenario web-app :: Confirmation is refused
test.each(['the button', 'Escape'])('a refused question sends nothing: %s', async (way) => {
  const user = await openQueue()
  const sent = play('post', '/reviews/7/cancel', queueEntry({ state: 'cancelled' }))
  await user.click(screen.getByRole('button', { name: 'Cancel' }))
  const question = screen.getByRole('dialog', { name: 'Cancel this review?' })
  expect(within(question).getByText('The bot publishes nothing.')).toBeVisible()
  await (way === 'Escape' ? user.keyboard('{Escape}')
    : user.click(within(question).getByRole('button', { name: 'Keep it' })))
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(screen.getByText(`${TITLE}, waiting`)).toBeVisible()
  expect(sent).toEqual([])
})

test('a confirmed question acts and closes', async () => {
  const user = await openQueue()
  const sent = play('post', '/reviews/7/cancel', queueEntry({ state: 'cancelled' }))
  play('get', '/queue', [])
  await user.click(screen.getByRole('button', { name: 'Cancel' }))
  await user.click(screen.getByRole('button', { name: 'Cancel review' }))
  await waitFor(() => expect(screen.queryByText(`${TITLE}, waiting`)).not.toBeInTheDocument())
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(sent).toHaveLength(1)
})

function NewAccount({ onDone }: { onDone: () => void }) {
  const [login, setLogin] = useState('')
  const form = useForm({
    fields: ['login'],
    check: () => ({ login: login ? undefined : 'Enter the login' }),
    send: () => createAccount(login, 'twelve chars'),
    onDone,
  })
  return (
    <FormDialog title="New account" submit="Create account" form={form} onClose={() => {}}>
      <TextField label="Login" hint="3 to 32 letters" value={login} onChange={setLogin} error={form.errors.login} />
    </FormDialog>
  )
}

test('a dialog shows an error at its field or above its buttons, and keeps the values', async () => {
  const done = vi.fn()
  const { user } = show(<NewAccount onDone={done} />)
  const field = screen.getByRole('textbox', { name: 'Login' })
  expect(field).toHaveAccessibleDescription('3 to 32 letters')
  const sent = play('post', '/accounts', refuse(409, 'This login exists already', 'login'))
  await user.click(screen.getByRole('button', { name: 'Create account' }))
  expect(field).toHaveAccessibleDescription('Enter the login')
  expect(field).toBeInvalid()
  expect(field).toHaveFocus()
  expect(sent).toEqual([])

  await user.type(field, 'pavel{Enter}')
  await waitFor(() => expect(field).toHaveAccessibleDescription('This login exists already'))
  expect(field).toHaveValue('pavel')

  play('post', '/accounts', refuse(422, 'A text for no field', 'password'))
  await user.click(screen.getByRole('button', { name: 'Create account' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('A text for no field')
  expect(field).toBeValid()
  expect(done).not.toHaveBeenCalled()

  play('post', '/accounts', { login: 'pavel', state: 'active', last_sign_in_at: null })
  await user.click(screen.getByRole('button', { name: 'Create account' }))
  await waitFor(() => expect(done).toHaveBeenCalledTimes(1))
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})
