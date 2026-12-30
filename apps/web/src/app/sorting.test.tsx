/** The columns to sort by and the first order of the lists on all pages. The list of the reviews has its own test. */
import { screen, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import {
  account, ago, failedEntry, limits, logEntry, pullRequest, repository, reviewGroup, statistics,
} from '../test/answers'
import { play, playServer, type Sent } from '../test/play'
import { openPage, setClock } from '../test/render'

beforeEach(() => {
  setClock()
  playServer()
})

interface List {
  address: string
  /** the name of the table */
  name: string
  playList: () => void
  /** the titles that can be pressed */
  sortable: string[]
  /** the only title that shows a direction */
  first: [title: string, direction: 'ascending' | 'descending']
  /** The rows from top to bottom: a text in the column `column`. The played server sends them in another order. */
  rows: string[]
  column?: number
}

const playStatistics = () => {
  play('get', '/limits', limits({ week: { used_percent: 63, resets_at: '2026-12-31T09:00:00Z' } }))
  play('get', '/statistics', statistics({
    totals: { reviews: 12, pull_requests: 9, findings: 9, ready_percent: 50, tokens: 1_000_000, tokens_per_review: 83_000 },
    repositories: [
      reviewGroup({
        name: 'acme/b', reviews: 2, pull_requests: 2, open_pull_requests: 1, findings: 5, critical_findings: 1,
        ready_reviews: 1, tokens: 100_000, tokens_per_review: 50_000,
      }),
      reviewGroup({
        name: 'acme/a', reviews: 3, pull_requests: 1, open_pull_requests: 3, findings: 1, critical_findings: 0,
        ready_reviews: 3, tokens: 600_000, tokens_per_review: 200_000,
      }),
      reviewGroup({
        name: 'acme/c', reviews: 7, pull_requests: 6, open_pull_requests: 2, findings: 3, critical_findings: 2,
        ready_reviews: 2, tokens: 300_000, tokens_per_review: 43_000,
      }),
    ],
    authors: [
      reviewGroup({
        name: 'alex', reviews: 4, pull_requests: 1, open_pull_requests: 1, findings: 1, critical_findings: 0,
        ready_reviews: 3,
      }),
      reviewGroup({
        name: 'maria', reviews: 2, pull_requests: 2, open_pull_requests: 3, findings: 6, critical_findings: 1,
        ready_reviews: 1,
      }),
      reviewGroup({
        name: 'boris', reviews: 6, pull_requests: 6, open_pull_requests: 2, findings: 2, critical_findings: 2,
        ready_reviews: 2,
      }),
    ],
  }))
}

/** The expected order of each list differs from the one of every other column in both directions. */
const LISTS: List[] = [
  {
    address: '/pull-requests',
    name: 'Pull requests',
    playList: () => play('get', '/pull-requests', [
      pullRequest({ number: 2, author: 'maria', opened_at: ago({ hours: 5 }), age_seconds: 5 * 3600 }),
      pullRequest({ number: 3, author: 'alex', opened_at: ago({ hours: 1 }), age_seconds: 3600 }),
      pullRequest({ number: 1, author: 'boris', opened_at: ago({ hours: 9 }), age_seconds: 9 * 3600 }),
      pullRequest({ number: 4, author: 'clara', opened_at: ago({ hours: 7 }), age_seconds: 7 * 3600 }),
    ]),
    sortable: ['Pull request', 'Author', 'Age'],
    first: ['Age', 'descending'],
    rows: ['#1', '#4', '#2', '#3'],
  },
  {
    address: '/repositories',
    name: 'Repositories',
    playList: () => play('get', '/repositories', [
      repository({ name: 'acme/c', own_rules: 2 }),
      repository({ name: 'acme/a', own_rules: 1 }),
      repository({ name: 'acme/b', own_rules: 3, is_on: false, turned_off_by: 'team_lead' }),
    ]),
    sortable: ['Repository', 'State', 'Own rules'],
    first: ['Repository', 'ascending'],
    rows: ['acme/a', 'acme/b', 'acme/c'],
  },
  {
    address: '/log',
    name: 'Log',
    // The server sorts the log.
    playList: () => play('get', '/log', ({ query }: Sent) => {
      const oldestFirst = [
        logEntry({ id: 3, at: ago({ hours: 3 }), text: 'The review started' }),
        logEntry({ id: 1, at: ago({ hours: 2 }), text: 'The review ended' }),
        logEntry({ id: 2, at: ago({ hours: 1 }), text: 'A comment came' }),
      ]
      return { total: 3, entries: query.direction === 'desc' ? oldestFirst.reverse() : oldestFirst }
    }),
    sortable: ['Time'],
    first: ['Time', 'descending'],
    rows: ['A comment came', 'The review ended', 'The review started'],
    column: 2,
  },
  {
    address: '/accounts',
    name: 'Accounts',
    playList: () => play('get', '/accounts', [
      account({ login: 'maria', last_sign_in_at: ago({ hours: 2 }) }),
      account({ login: 'anna', last_sign_in_at: ago({ hours: 3 }) }),
      account({ login: 'boris', last_sign_in_at: ago({ hours: 1 }), state: 'blocked' }),
    ]),
    sortable: ['Login', 'State', 'Last sign-in'],
    first: ['Login', 'ascending'],
    rows: ['anna', 'boris', 'maria'],
  },
  {
    address: '/queue',
    name: 'Failed',
    playList: () => play('get', '/queue', [
      failedEntry({ id: 1, number: 2, attempts: 3, finished_at: ago({ hours: 2 }) }),
      failedEntry({ id: 2, number: 3, attempts: 1, finished_at: ago({ hours: 3 }) }),
      failedEntry({ id: 3, number: 1, attempts: 2, finished_at: ago({ hours: 1 }) }),
      failedEntry({ id: 4, number: 4, attempts: 4, finished_at: ago({ minutes: 90 }) }),
    ]),
    sortable: ['Pull request', 'Attempts', 'Failed'],
    first: ['Failed', 'descending'],
    rows: ['#1', '#4', '#2', '#3'],
  },
  {
    address: '/',
    name: 'Repositories',
    playList: playStatistics,
    sortable: ['Repository', 'Reviews', 'Pull requests', 'Open now', 'Findings', 'Critical', 'Ready'],
    first: ['Reviews', 'descending'],
    rows: ['acme/c', 'acme/a', 'acme/b'],
  },
  {
    address: '/',
    name: 'Authors',
    playList: playStatistics,
    sortable: ['Author', 'Reviews', 'Pull requests', 'Open now', 'Findings', 'Critical', 'Ready'],
    first: ['Reviews', 'descending'],
    rows: ['boris', 'alex', 'maria'],
  },
  {
    address: '/subscription',
    name: 'Tokens of the reviews, 7 days',
    playList: playStatistics,
    sortable: ['Repository', 'Reviews', 'Tokens', 'Per review'],
    first: ['Tokens', 'descending'],
    rows: ['acme/a', 'acme/c', 'acme/b', 'All'],
  },
]

// @scenario list-controls :: Columns of the other lists
test.each(LISTS)('$address: "$name" offers its columns and shows its first order',
  async ({ address, name, playList, sortable, first, rows, column = 0 }) => {
    playList()
    openPage(address)
    const table = within(await screen.findByRole('table', { name }))
    const titles = table.getAllByRole('columnheader')
    expect(titles.flatMap((title) => within(title).queryAllByRole('button')).map((button) => button.textContent))
      .toEqual(sortable)
    expect(titles.filter((title) => title.hasAttribute('aria-sort'))
      .map((title) => [title.textContent, title.getAttribute('aria-sort')])).toEqual([first])
    expect(table.getAllByRole('row').slice(1).map((row) => within(row).getAllByRole('cell')[column]!.textContent))
      .toEqual(rows.map((text) => expect.stringContaining(text) as string))
  })
