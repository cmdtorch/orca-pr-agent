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

const title = (name: string) => screen.getByRole('columnheader', { name })
const sortBy = (name: string) => within(title(name)).getByRole('button', { name })
const field = (name: string) => screen.getByRole('combobox', { name })
const search = () => screen.getByRole('searchbox', { name: 'Search' })
const heading = (name: string) => screen.getByRole('heading', { level: 2, name })
/** The numbers of the pull requests in the list, from the top. */
const numbers = () => within(screen.getByRole('table')).getAllByRole('link', { name: /#/ })
  .map((link) => Number(link.textContent.split('#')[1]))
const choices = (name: string) => within(field(name)).getAllByRole('option').map((option) => option.textContent)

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
  expect(numbers()).toEqual([1, 4, 2, 3]) // the oldest first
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

// @scenario review-pages :: Search the open pull requests
test.each(['4818', 'ROUND tax', ' two digits '])('the search for "%s" finds the number or the title', async (text) => {
  const { user } = open({}, { number: 4790, title: 'chore: move to the new tax tables' }, { number: 77, title: 'docs: a' })
  await row()
  expect(search()).toHaveAttribute('placeholder', 'Title or number')
  await user.type(search(), text)
  await passTime(0.3)
  expect(numbers()).toEqual([4818])
  expect(heading('1 open')).toBeVisible()
})

test('the search does not look at the repository and the author', async () => {
  const { user } = open({ number: 1, title: 'about billing' }, { number: 2, author: 'billing' })
  await row('acme/core-billing #1')
  await user.type(search(), 'billing')
  await passTime(0.3)
  expect(numbers()).toEqual([1])
})

// @scenario review-pages :: Search the open pull requests by the number sign
test('the number sign finds the numbers that begin with the digits', async () => {
  const { user } = open({ number: 48 }, { number: 481 }, { number: 1048 })
  await row('acme/core-billing #48')
  await user.type(search(), '#48')
  await passTime(0.3)
  expect(numbers()).toEqual([48, 481])
  expect(heading('2 open')).toBeVisible()
})

// @scenario review-pages :: Filter the open pull requests
test('the list holds only what matches the repository, the author and the state', async () => {
  const match: Partial<OpenPullRequest> = { repository: 'acme/docs-site', author: 'maria-s', state: 'not ready' }
  const { user } = open(
    { ...match, number: 1 },
    { ...match, number: 2, repository: 'acme/core-billing' },
    { ...match, number: 3, author: 'Boris' },
    { ...match, number: 4, state: 'ready' },
    { ...match, number: 5, author: null },
    { ...match, number: 6 },
  )
  await row('acme/docs-site #1')
  const repositories = ['All repositories', 'acme/core-billing', 'acme/docs-site']
  const authors = ['All authors', 'Boris', 'maria-s']
  expect(choices('Repository')).toEqual(repositories)
  expect(choices('Author')).toEqual(authors)

  await user.selectOptions(field('Repository'), 'acme/docs-site')
  expect(numbers()).toEqual([1, 3, 4, 5, 6])
  await user.selectOptions(field('Author'), 'maria-s')
  expect(numbers()).toEqual([1, 4, 6])
  await user.selectOptions(field('State'), 'Not ready')
  expect(numbers()).toEqual([1, 6])
  expect(heading('2 open')).toBeVisible()
  expect(choices('Repository')).toEqual(repositories)
  expect(choices('Author')).toEqual(authors)
})

// @scenario review-pages :: States of the filter
test('the filter offers each state of an open pull request', async () => {
  const states = ['draft', 'no review yet', 'ready', 'not ready'] as const
  const { user } = open(...states.map((state, index) => ({ number: index + 1, state })))
  await row('acme/core-billing #1')
  expect(choices('State')).toEqual(['All states', 'Draft', 'No review yet', 'Ready', 'Not ready'])
  for (const [index, name] of ['Draft', 'No review yet', 'Ready', 'Not ready'].entries()) {
    await user.selectOptions(field('State'), name)
    expect(numbers()).toEqual([index + 1])
  }
})

// @scenario list-controls :: Sort the open pull requests
test('"Age" shows the oldest first and turns to the newest', async () => {
  const { user } = open({ number: 1, age_seconds: 60 }, { number: 2, age_seconds: 9000 }, { number: 3, age_seconds: 500 })
  await row('acme/core-billing #1')
  expect(numbers()).toEqual([2, 3, 1])
  expect(title('Age')).toHaveAttribute('aria-sort', 'descending')
  await user.click(sortBy('Age'))
  expect(numbers()).toEqual([1, 3, 2])
  expect(title('Age')).toHaveAttribute('aria-sort', 'ascending')
  expect(within(title('State')).queryByRole('button')).not.toBeInTheDocument()
})

// @scenario list-controls :: Sort by the age after another column
test('the first press of "Age" after another column shows the oldest first', async () => {
  const { user } = open(
    { number: 1, age_seconds: 60, author: 'boris' }, { number: 2, age_seconds: 9000, author: null },
    { number: 3, age_seconds: 500, author: 'Alex' },
  )
  await row('acme/core-billing #1')
  await user.click(sortBy('Author'))
  expect(numbers()).toEqual([3, 1, 2])
  expect(title('Author')).toHaveAttribute('aria-sort', 'ascending')
  await user.click(sortBy('Age'))
  expect(numbers()).toEqual([2, 3, 1])
  expect(title('Age')).toHaveAttribute('aria-sort', 'descending')
})

test('"Pull request" sorts by the repository and then by the number', async () => {
  const { user } = open({ repository: 'acme/b', number: 3 }, { repository: 'acme/a', number: 10 }, { repository: 'acme/a', number: 9 })
  await row('acme/b #3')
  await user.click(sortBy('Pull request'))
  expect(numbers()).toEqual([9, 10, 3])
  await user.click(sortBy('Pull request'))
  expect(numbers()).toEqual([3, 10, 9])
})

// @scenario list-controls :: List with two pages
test('62 pull requests stand on two pages', async () => {
  const { user } = open(...Array.from({ length: 62 }, (_, index) => ({ number: index + 1, age_seconds: 9000 - index })))
  await row('acme/core-billing #1')
  const button = (name: string) => screen.getByRole('button', { name })
  const from = (first: number, last: number) => Array.from({ length: last - first + 1 }, (_, index) => first + index)
  expect(numbers()).toEqual(from(1, 50))
  expect(screen.getByText('1–50 of 62')).toBeVisible()
  expect(button('Previous')).toBeDisabled()

  await user.click(button('Next'))
  expect(numbers()).toEqual(from(51, 62))
  expect(screen.getByText('51–62 of 62')).toBeVisible()
  expect(button('Next')).toBeDisabled()
  expect(heading('62 open')).toBeVisible()

  await user.click(button('Previous'))
  expect(screen.getByText('1–50 of 62')).toBeVisible()
  expect(numbers()).toEqual(from(1, 50))
})

// @scenario list-controls :: Nothing matches
// @scenario list-controls :: Clear the search
test('without a match the page offers to clear the search and the filters', async () => {
  const { user } = open({ number: 1, author: 'maria-s' }, { number: 2, repository: 'acme/docs-site', author: 'Boris', state: 'ready' })
  await row('acme/core-billing #1')
  await user.click(sortBy('Author'))
  await user.selectOptions(field('Repository'), 'acme/docs-site')
  await user.selectOptions(field('Author'), 'Boris')
  await user.selectOptions(field('State'), 'Ready')
  await user.type(search(), 'no such title')
  await passTime(0.3)
  expect(heading('No pull requests found')).toBeVisible()
  expect(screen.getByText('Nothing matches the search and the filters.')).toBeVisible()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
  expect(screen.queryByText('No open pull requests')).not.toBeInTheDocument()

  await user.click(screen.getByRole('button', { name: 'Clear filters' }))
  expect(search()).toHaveValue('')
  for (const name of ['Repository', 'Author', 'State']) expect(field(name)).toHaveValue('')
  expect(numbers()).toEqual([2, 1])
  expect(heading('2 open')).toBeVisible()
  expect(title('Author')).toHaveAttribute('aria-sort', 'ascending')
  expect(window.location.search).toBe('?sort=author&direction=asc')
})

test('a finished review shows also when nothing matched before', async () => {
  play('get', '/queue', [queueEntry({ id: 7, number: 4818, state: 'running' })])
  const { user } = open({ state: 'no review yet' })
  expect(await (await row()).findByRole('button', { name: 'In the queue' })).toBeDisabled()
  await user.selectOptions(field('State'), 'Ready')
  expect(heading('No pull requests found')).toBeVisible()
  play('get', '/pull-requests', [pullRequest({ state: 'ready', last_commit_reviewed: true, review_id: 7 })])
  play('get', '/queue', [])
  await passTime(5)
  await waitFor(() => expect(numbers()).toEqual([4818]))
})
