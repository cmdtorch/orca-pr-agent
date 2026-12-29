import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type { OpenPullRequest } from '../../api/types'
import { pullRequest, queueEntry, review } from '../../test/answers'
import { play, playServer, refuse } from '../../test/play'
import { openPage, passTime, setClock } from '../../test/render'

const NAME = 'acme/core-billing #4818'

/** The row of a pull request. */
const row = async (name = NAME) =>
  within((await screen.findByRole('link', { name })).closest<HTMLElement>('tr')!)
const cells = async (name: string) => (await row(name)).getAllByRole('cell').map((cell) => cell.textContent)

function open(...list: Partial<OpenPullRequest>[]) {
  play('get', '/pull-requests', list.map(pullRequest))
  return openPage('/pull-requests')
}

beforeEach(() => {
  setClock()
  playServer()
})

// @scenario review-pages :: States on the page
test('each open pull request shows its state', async () => {
  open(
    { number: 1, title: 'chore: a', state: 'draft', age_seconds: 12 * 86400 },
    { number: 2, title: 'docs: b', state: 'no review yet', age_seconds: 3 * 3600 + 60, author: null },
    { number: 3, title: 'feat: c', state: 'ready', last_commit_reviewed: true, review_id: 5, age_seconds: 119 },
    { number: 4, title: 'fix: d', state: 'not ready', last_commit_reviewed: true, review_id: 6, age_seconds: 86400 },
  )
  const buttons = 'GitHubRequest a review'
  expect(await cells('acme/core-billing #1')).toEqual(['acme/core-billing #1chore: a', 'alexey-k', '12 days', 'Draft', buttons])
  expect(await cells('acme/core-billing #2')).toEqual(['acme/core-billing #2docs: b', '—', '3 h', 'No review yet', buttons])
  expect(await cells('acme/core-billing #3')).toEqual(['acme/core-billing #3feat: c', 'alexey-k', '1 min', 'Ready', buttons])
  expect(await cells('acme/core-billing #4')).toEqual(['acme/core-billing #4fix: d', 'alexey-k', '1 day', 'Not ready', buttons])
  expect(screen.getByRole('heading', { name: '4 open' })).toBeVisible()
  const names = within(screen.getByRole('table')).getAllByRole('link', { name: /#/ }).map((link) => link.textContent)
  expect(names).toEqual([1, 2, 3, 4].map((number) => `acme/core-billing #${number}`)) // the order of the server
})

// @scenario review-pages :: New commit since the review
test('a new commit since the review shows next to the verdict', async () => {
  open({ state: 'ready', last_commit_reviewed: false, review_id: 5 })
  expect((await row()).getByText('Ready')).toBeVisible()
  expect((await row()).getByText('The last commit is not reviewed')).toBeVisible()
})

// @scenario review-pages :: Links of a pull request
test('the name opens the last published review, and "GitHub" the pull request', async () => {
  play('get', '/reviews/:id', review({ id: 5 }))
  const { user } = open({ state: 'ready', review_id: 5, url: 'https://github.com/acme/core-billing/pull/4818' })
  expect((await row()).getByRole('link', { name: 'GitHub' }))
    .toHaveAttribute('href', 'https://github.com/acme/core-billing/pull/4818')
  await user.click(screen.getByRole('link', { name: NAME }))
  expect(await screen.findByRole('heading', { level: 1, name: 'fix: round tax to two digits' })).toBeVisible()
  expect(window.location.pathname).toBe('/reviews/5')
})

// @scenario review-pages :: Pull request without a published review
test('without a published review the name opens the pull request on GitHub', async () => {
  open({ url: 'https://github.com/acme/core-billing/pull/4818', review_id: null })
  expect(await screen.findByRole('link', { name: NAME }))
    .toHaveAttribute('href', 'https://github.com/acme/core-billing/pull/4818')
})

// @scenario review-pages :: Request from the list
test('a requested review makes its button "In the queue"', async () => {
  const { user } = open({}, { number: 4790 })
  const sent = play('post', '/reviews', () => {
    const entry = queueEntry({ number: 4818, requested_by: 'anna' })
    play('get', '/queue', [entry])
    return entry
  })
  const button = (await row()).getByRole('button')
  await waitFor(() => expect(button).toBeEnabled())
  expect(button).toHaveTextContent('Request a review')
  await user.click(button)
  await waitFor(() => expect(button).toHaveTextContent('In the queue'))
  expect(button).toBeDisabled()
  expect(sent).toEqual([{ path: '/reviews', query: {}, body: { repository: 'acme/core-billing', number: 4818 } }])
  expect((await row('acme/core-billing #4790')).getByRole('button', { name: 'Request a review' })).toBeEnabled()
})

test('a refused request says why, and the button can be pressed again', async () => {
  const { user } = open({})
  play('post', '/reviews', refuse(409, 'The pull request is not open'))
  const button = (await row()).getByRole('button')
  await waitFor(() => expect(button).toBeEnabled())
  await user.click(button)
  expect(await screen.findByRole('alert')).toHaveTextContent('The pull request is not open')
  await waitFor(() => expect(button).toBeEnabled())
  expect(button).toHaveTextContent('Request a review')
})

// @scenario review-pages :: Pull request is in the queue already
test.each(['waiting', 'running'] as const)('a pull request whose review is %s cannot be asked for', async (state) => {
  play('get', '/queue', [
    queueEntry({ number: 4818, state }),
    queueEntry({ id: 8, number: 4790, state: 'failed' }),
    queueEntry({ id: 9, repository: 'acme/docs-site', number: 77, state }),
  ])
  open({}, { number: 4790 }, { number: 77 })
  expect(await (await row()).findByRole('button', { name: 'In the queue' })).toBeDisabled()
  for (const name of ['acme/core-billing #4790', 'acme/core-billing #77']) {
    expect((await row(name)).getByRole('button', { name: 'Request a review' })).toBeEnabled()
  }
})

test('the verdict of a review shows as soon as the review leaves the queue', async () => {
  play('get', '/queue', [
    queueEntry({ id: 7, number: 4818, state: 'running' }), queueEntry({ id: 8, number: 4790, state: 'waiting' }),
  ])
  open({ state: 'no review yet' })
  expect(await (await row()).findByRole('button', { name: 'In the queue' })).toBeDisabled()
  const reviewed = pullRequest({ state: 'ready', last_commit_reviewed: true, review_id: 7 })
  const sent = play('get', '/pull-requests', [reviewed])
  await passTime(5) // the same reviews are in the queue
  expect(sent).toHaveLength(0)
  expect((await row()).getByText('No review yet')).toBeVisible()

  play('get', '/queue', [queueEntry({ id: 8, number: 4790, state: 'running' })])
  await passTime(5)
  await waitFor(async () => expect((await row()).getByText('Ready')).toBeVisible())
  expect((await row()).getByRole('link', { name: NAME })).toHaveAttribute('href', '/reviews/7')
  expect((await row()).getByRole('button', { name: 'Request a review' })).toBeEnabled()
  await passTime(10)
  expect(sent).toHaveLength(1)
})

// @scenario review-pages :: No open pull request
test('without an open pull request the page says so', async () => {
  open()
  expect(await screen.findByRole('heading', { name: 'No open pull requests' })).toBeVisible()
  expect(screen.getByText('Open pull requests of the repositories that are on show up here.')).toBeVisible()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
})
