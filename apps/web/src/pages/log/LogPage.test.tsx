import { fireEvent, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type { LogEntry } from '../../api/types'
import { logEntry } from '../../test/answers'
import { play, playServer, type Sent } from '../../test/play'
import { openPage, setClock } from '../../test/render'

beforeEach(() => {
  setClock()
  playServer()
})

const SIZE = 100

/** Plays the log with its filters and pages, as the server has them. */
function playLog(all: LogEntry[]): Sent[] {
  return play('get', '/log', ({ query }: Sent) => {
    const { repository, from, to, only_problems, page = '1' } = query
    const found = all.filter((entry) => (!repository || entry.repository === repository)
      && (!from || entry.at.slice(0, 10) >= from) && (!to || entry.at.slice(0, 10) <= to)
      && (only_problems !== 'true' || entry.problem))
    const first = (Number(page) - 1) * SIZE
    return { total: found.length, entries: found.slice(first, first + SIZE) }
  })
}

const many = (count: number) =>
  Array.from({ length: count }, (_, index) => logEntry({ id: count - index, text: `Entry ${index + 1}` }))

const MIXED = [
  logEntry({ id: 6, at: '2026-12-29T12:02:11Z', text: 'In the period', problem: true }),
  logEntry({ id: 5, at: '2026-12-29T12:01:58Z', text: 'No problem', login: 'anna' }),
  logEntry({ id: 4, at: '2026-12-28T11:58:03Z', text: 'Another repository', problem: true,
    repository: 'acme/auth-gateway' }),
  logEntry({ id: 3, at: '2026-12-28T09:00:00Z', text: 'On the first day', problem: true }),
  logEntry({ id: 2, at: '2026-12-28T08:00:00Z', text: 'Event refused', problem: true, repository: null, number: null }),
  logEntry({ id: 1, at: '2026-12-27T09:00:00Z', text: 'Before the period', problem: true }),
]

/** The texts of the cells of each row. It reads the table itself: a search by role in 100 rows takes seconds. */
const rows = () => [...screen.getByLabelText<HTMLTableElement>('Log').tBodies[0]!.rows]
  .map((row) => [...row.cells].map((cell) => cell.textContent))
const setDay = (name: 'From' | 'To', value: string) =>
  fireEvent.change(screen.getByLabelText(name), { target: { value } })

test('an entry has its time, repository with pull request, text and team lead', async () => {
  const sent = playLog([
    logEntry({ id: 3, text: 'The review was cancelled', login: 'anna' }),
    logEntry({ id: 2, at: '2026-12-29T11:40:26Z', text: 'The repository was turned on', number: null, login: 'pavel' }),
    logEntry({ id: 1, at: '2025-12-29T10:31:40Z', text: 'The common settings were changed', repository: null,
      number: null }),
  ])
  openPage('/log')
  expect(await screen.findByRole('heading', { name: '3 entries' })).toBeVisible()
  expect(rows()).toEqual([
    ['29 Dec, 12:02:11', 'acme/core-billing #4821', 'The review was cancelled', 'anna'],
    ['29 Dec, 11:40:26', 'acme/core-billing', 'The repository was turned on', 'pavel'],
    ['29 Dec 2025, 10:31:40', '—', 'The common settings were changed', '—'],
  ])
  expect(screen.getByLabelText('Repository')).toHaveValue('')
  expect(screen.getByLabelText('From')).toHaveValue('')
  expect(screen.getByLabelText('To')).toHaveValue('')
  expect(screen.getByRole('checkbox', { name: 'Only problems' })).not.toBeChecked()
  expect(sent).toEqual([{ path: '/log', query: { page: '1' }, body: undefined }])
})

// @scenario management-pages :: Filter the log
test('the filters choose the entries and their total, and are in the address', async () => {
  const sent = playLog(MIXED)
  const { user, unmount } = openPage('/log')
  expect(await screen.findByRole('heading', { name: '6 entries' })).toBeVisible()
  await user.selectOptions(screen.getByLabelText('Repository'), 'acme/core-billing')
  setDay('From', '2026-12-28')
  setDay('To', '2026-12-29')
  await user.click(screen.getByRole('checkbox', { name: 'Only problems' }))

  const filtered = async () => {
    expect(await screen.findByRole('heading', { name: '2 entries' })).toBeVisible()
    expect(rows()).toEqual([
      ['29 Dec, 12:02:11', 'acme/core-billing #4821', 'Problem In the period', '—'],
      ['28 Dec, 09:00:00', 'acme/core-billing #4821', 'Problem On the first day', '—'],
    ])
    expect(screen.getByText('1–2 of 2')).toBeVisible()
    expect(sent.at(-1)).toEqual({ path: '/log', body: undefined, query: {
      repository: 'acme/core-billing', from: '2026-12-28', to: '2026-12-29', only_problems: 'true', page: '1',
    } })
  }
  await filtered()
  const address = window.location.pathname + window.location.search
  expect(address).toBe('/log?repository=acme%2Fcore-billing&from=2026-12-28&to=2026-12-29&only_problems=true')

  unmount()
  openPage(address)
  await filtered()
  expect(screen.getByLabelText('Repository')).toHaveValue('acme/core-billing')
  expect(screen.getByLabelText('From')).toHaveValue('2026-12-28')
  expect(screen.getByLabelText('To')).toHaveValue('2026-12-29')
  expect(screen.getByRole('checkbox', { name: 'Only problems' })).toBeChecked()
})

// @scenario management-pages :: Next page of the log
test('the second page has the rest of the entries', async () => {
  const sent = playLog(many(130))
  const { user } = openPage('/log')
  expect(await screen.findByText('1–100 of 130')).toBeVisible()
  expect(screen.getByRole('heading', { name: '130 entries' })).toBeVisible()
  expect(rows()).toHaveLength(100)
  expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()

  await user.click(screen.getByRole('button', { name: 'Next' }))
  await waitFor(() => expect(rows()).toHaveLength(30))
  expect(screen.getByText('101–130 of 130')).toBeVisible()
  expect(rows()[0]![2]).toBe('Entry 101')
  expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled()
  expect(window.location.search).toBe('?page=2')
  expect(sent.map(({ query }) => query)).toEqual([{ page: '1' }, { page: '2' }])

  await user.click(screen.getByRole('button', { name: 'Previous' }))
  await waitFor(() => expect(rows()).toHaveLength(100))
  expect(screen.getByText('1–100 of 130')).toBeVisible()
  expect(rows()[0]![2]).toBe('Entry 1')
  expect(window.location.search).toBe('')
})

// @scenario management-pages :: Wrong period of the log
test('a wrong period keeps the list', async () => {
  const sent = playLog(MIXED)
  openPage('/log?to=2026-12-27')
  expect(await screen.findByRole('heading', { name: '1 entry' })).toBeVisible()
  const before = rows()
  setDay('From', '2026-12-28')
  expect(screen.getByLabelText('From')).toHaveAccessibleDescription('The first day is after the last day')
  expect(screen.getByLabelText('From')).toBeInvalid()
  expect(before).toEqual([['27 Dec, 09:00:00', 'acme/core-billing #4821', 'Problem Before the period', '—']])
  expect(rows()).toEqual(before)
  expect(screen.getByRole('heading', { name: '1 entry' })).toBeVisible()
  expect(sent.map(({ query }) => query)).toEqual([{ to: '2026-12-27', page: '1' }])

  setDay('To', '2026-12-28')
  expect(await screen.findByRole('heading', { name: '3 entries' })).toBeVisible()
  expect(screen.getByLabelText('From')).not.toHaveAccessibleDescription()
})

// @scenario management-pages :: No entry matches
test('filters without a match can be cleared', async () => {
  playLog([logEntry({ text: 'The only entry' })])
  const { user } = openPage(
    '/log?repository=acme%2Fauth-gateway&from=2026-12-28&to=2026-12-29&only_problems=true')
  expect(await screen.findByRole('heading', { name: 'No entries found' })).toBeVisible()
  expect(screen.getByText('No entry matches these filters.')).toBeVisible()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Clear filters' }))
  expect(await screen.findByText('The only entry')).toBeVisible()
  expect(screen.getByLabelText('Repository')).toHaveValue('')
  expect(screen.getByLabelText('From')).toHaveValue('')
  expect(screen.getByLabelText('To')).toHaveValue('')
  expect(screen.getByRole('checkbox', { name: 'Only problems' })).not.toBeChecked()
  expect(window.location.search).toBe('')
})

test('an empty log without filters has no button to clear them', async () => {
  openPage('/log')
  expect(await screen.findByRole('heading', { name: 'No entries found' })).toBeVisible()
  expect(screen.getByText('What the bot and the team leads do shows up here.')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Clear filters' })).not.toBeInTheDocument()
})
