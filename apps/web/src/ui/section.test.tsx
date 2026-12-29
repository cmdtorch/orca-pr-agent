import { useQuery } from '@tanstack/react-query'
import { screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import { accountsQuery, queueQuery } from '../api/queries'
import { account, queueEntry } from '../test/answers'
import { noAnswer, play, refuse, wait } from '../test/play'
import { passTime, setClock, show } from '../test/render'
import { Empty, PageHead, SectionState, TableSkeleton } from './section'

const TITLE = queueEntry().title
const NO_ANSWER = 'The server did not answer. Check the connection and try again.'

function Queue() {
  return (
    <>
      <PageHead title="Queue" text="Reviews that run or wait." />
      <SectionState query={useQuery(queueQuery())} skeleton={<TableSkeleton rows={3} />}
        isEmpty={(queue) => !queue.length} empty={<Empty icon="queue" title="The queue is empty" text="Nothing waits." />}>
        {(queue) => queue.map((entry) => <p key={entry.id}>{entry.title}</p>)}
      </SectionState>
    </>
  )
}

function Accounts() {
  return (
    <SectionState query={useQuery(accountsQuery())} skeleton={<TableSkeleton />}>
      {(accounts) => accounts.map(({ login }) => <p key={login}>{login}</p>)}
    </SectionState>
  )
}

beforeEach(() => setClock())

// @scenario web-app :: Section loads
test('placeholders show in place of the data', async () => {
  play('get', '/accounts', [account({ login: 'pavel' })])
  const { rerender } = show(<Accounts />)
  expect(await screen.findByText('pavel')).toBeVisible()

  let answer: (queue: unknown) => void = () => {}
  play('get', '/queue', new Promise((resolve) => { answer = resolve }))
  rerender(<Queue />)
  expect(screen.getByRole('status', { name: 'Loading' })).not.toBeEmptyDOMElement()
  expect(screen.getByRole('heading', { name: 'Queue' })).toBeVisible()
  expect(screen.queryByText('The queue is empty')).not.toBeInTheDocument()
  expect(screen.queryByText('pavel')).not.toBeInTheDocument()

  answer([])
  expect(await screen.findByRole('heading', { name: 'The queue is empty' })).toBeVisible()
  expect(screen.queryByRole('status', { name: 'Loading' })).not.toBeInTheDocument()
})

// @scenario web-app :: Data does not load
test('a server that does not answer shows the error', async () => {
  play('get', '/queue', noAnswer)
  show(<Queue />)
  expect(await screen.findByRole('heading', { name: 'The data did not load' })).toBeVisible()
  expect(screen.getByText(NO_ANSWER)).toBeVisible()
  expect(screen.getByRole('button', { name: 'Try again' })).toBeEnabled()
  expect(screen.getByRole('heading', { name: 'Queue' })).toBeVisible()
  expect(screen.queryByText('The queue is empty')).not.toBeInTheDocument()
})

// @scenario web-app :: Error text of the server
test('the error shows the text of the server', async () => {
  play('get', '/queue', refuse(502, 'The settings of the server were not read: timeout'))
  show(<Queue />)
  expect(await screen.findByRole('heading', { name: 'The data did not load' })).toBeVisible()
  expect(screen.getByText('The settings of the server were not read: timeout')).toBeVisible()
  expect(screen.getByRole('button', { name: 'Try again' })).toBeEnabled()
  expect(screen.queryByText(NO_ANSWER)).not.toBeInTheDocument()
})

// @scenario web-app :: Try again
test('"Try again" loads the data', async () => {
  play('get', '/queue', noAnswer)
  const { user } = show(<Queue />)
  const button = await screen.findByRole('button', { name: 'Try again' })
  play('get', '/queue', [queueEntry()])
  await user.click(button)
  expect(await screen.findByText(TITLE)).toBeVisible()
  expect(screen.queryByText('The data did not load')).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Try again' })).not.toBeInTheDocument()
})

// @scenario web-app :: Refresh fails
test('the data stays when its refresh fails', async () => {
  play('get', '/queue', [queueEntry()])
  const { user } = show(<Queue />)
  expect(await screen.findByText(TITLE)).toBeVisible()
  play('get', '/queue', noAnswer)
  await passTime(5)
  expect(await screen.findByText('The data is not up to date')).toBeVisible()
  expect(screen.getByText(TITLE)).toBeVisible()
  expect(screen.queryByText('The data did not load')).not.toBeInTheDocument()

  play('get', '/queue', [queueEntry({ title: 'feat: add invoice export' })])
  await user.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await screen.findByText('feat: add invoice export')).toBeVisible()
  await waitFor(() => expect(screen.queryByText('The data is not up to date')).not.toBeInTheDocument())
})

test('a thing that does not exist has its own text', async () => {
  play('get', '/queue', refuse(404, 'The review does not exist'))
  const Missing = () => (
    <SectionState query={useQuery(queueQuery())} skeleton={<TableSkeleton />} missing={<p>No such review</p>}>
      {() => null}
    </SectionState>
  )
  show(<Missing />)
  expect(await screen.findByText('No such review')).toBeVisible()
  expect(screen.queryByText('The data did not load')).not.toBeInTheDocument()
})

test('the queue refreshes every 5 seconds', async () => {
  const sent = play('get', '/queue', [])
  show(<Queue />)
  await screen.findByText('The queue is empty')
  await passTime(20)
  expect(sent.length).toBeGreaterThanOrEqual(4)
})

test('a section that waits for its first answer sends one request', async () => {
  const sent = play('get', '/queue', wait)
  show(<Queue />)
  await passTime(20)
  expect(sent).toHaveLength(1)
})
