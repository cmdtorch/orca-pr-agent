import { useQuery, useQueryClient, type UseQueryResult } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { requestReview } from '../../api/actions'
import { keys, pullRequestsQuery, queueQuery } from '../../api/queries'
import type { OpenPullRequest, QueueEntry } from '../../api/types'
import { Badge, type Tone } from '../../ui/badge'
import { ActionButton, Button, ExternalButton } from '../../ui/button'
import { SearchField, SelectField } from '../../ui/fields'
import { useFilters, type Sorting } from '../../ui/filters'
import { capitalize, formatAge, NONE } from '../../ui/format'
import { useLocalList } from '../../ui/local-list'
import { Pager } from '../../ui/pager'
import { PullRequestName } from '../../ui/pull-request'
import { Card, Empty, PageHead, SectionState, TableSkeleton } from '../../ui/section'
import { Table } from '../../ui/table'

const STATES: Record<OpenPullRequest['state'], Tone> = {
  draft: 'neutral', 'no review yet': 'info', ready: 'ok', 'not ready': 'warning',
}

const STATE_CHOICES = Object.keys(STATES).map((state) => ({ value: state, text: capitalize(state) }))

const SORTS = {
  name: ({ repository, number }: OpenPullRequest) => [repository, number],
  author: ({ author }: OpenPullRequest) => author,
  age: ({ age_seconds }: OpenPullRequest) => age_seconds,
}
const SORT_KEYS = Object.keys(SORTS) as (keyof typeof SORTS)[]

const nameOf = ({ repository, number }: { repository: string; number: number }) => `${repository} #${number}`

const isActive = ({ state }: QueueEntry) => state === 'waiting' || state === 'running'

export function PullRequestsPage() {
  const query = useQuery(pullRequestsQuery())
  const queue = useQuery(queueQuery())
  useReloadAfterReview(queue.data)
  const filters = useFilters(['search', 'repository', 'author', 'state'],
    { sorts: SORT_KEYS, first: { sort: 'age', direction: 'desc' } })
  const { values, set } = filters
  const list = useLocalList({
    rows: query.data, filters, sorts: SORTS,
    searched: ({ title, number }) => [title, `#${number}`],
    matches: ({ repository, author, state }) => (!values.repository || repository === values.repository)
      && (!values.author || author === values.author) && (!values.state || state === values.state),
  })
  return (
    <>
      <PageHead title="Pull requests" text="Open pull requests of the repositories that are on, the oldest first." />
      <div className="filters">
        <SearchField {...filters.search} placeholder="Title or number" />
        <SelectField label="Repository" all="All repositories" value={values.repository}
          options={choicesOf(query.data, ({ repository }) => repository)} onChange={(repository) => set({ repository })} />
        <SelectField label="Author" all="All authors" value={values.author}
          options={choicesOf(query.data, ({ author }) => author)} onChange={(author) => set({ author })} />
        <SelectField label="State" all="All states" value={values.state} options={STATE_CHOICES}
          onChange={(state) => set({ state })} />
      </div>
      <SectionState query={query} skeleton={<TableSkeleton />} isEmpty={(all) => all.length === 0}
        empty={<Empty icon="pullRequests" title="No open pull requests"
          text="Open pull requests of the repositories that are on show up here." />}>
        {() => (list.total === 0 ? (
          <Empty icon="pullRequests" title="No pull requests found" text="Nothing matches the search and the filters.">
            <Button onClick={filters.clear}>Clear filters</Button>
          </Empty>
        ) : (
          <Card flush title={`${list.total} open`}>
            <PullRequestTable rows={list.rows} sorting={list.sorting} queue={queue} />
            <Pager {...list.pager} />
          </Card>
        ))}
      </SectionState>
    </>
  )
}

/** The different values from A to Z, for a filter. */
function choicesOf(list: OpenPullRequest[] | undefined, valueOf: (pullRequest: OpenPullRequest) => string | null) {
  const values = new Set((list ?? []).map(valueOf).filter((value) => value !== null))
  return [...values].sort((one, other) => one.localeCompare(other, 'en'))
}

function PullRequestTable({ rows, sorting, queue }:
  { rows: OpenPullRequest[]; sorting: Sorting | undefined; queue: UseQueryResult<QueueEntry[]> }) {
  const queued = new Set(queue.data?.filter(isActive).map(nameOf))
  return (
    <Table label="Pull requests" rows={rows} rowKey={nameOf} sorting={sorting} columns={[
      { title: 'Pull request', sort: 'name', cell: ({ repository, number, title, url, review_id }) => (
        <PullRequestName repository={repository} number={number} title={title}
          {...(review_id === null ? { href: url } : { to: `/reviews/${review_id}` })} />
      ) },
      { title: 'Author', sort: 'author', cell: ({ author }) => author ?? NONE },
      { title: 'Age', sort: 'age', first: 'desc', cell: ({ age_seconds }) => formatAge(age_seconds) },
      { title: 'State', cell: (pullRequest) => <State {...pullRequest} /> },
      { title: '', cell: (pullRequest) => (
        <>
          <ExternalButton href={pullRequest.url}>GitHub</ExternalButton>
          <RequestButton pullRequest={pullRequest} isQueued={queued.has(nameOf(pullRequest))} isLoading={queue.isPending} />
        </>
      ) },
    ]} />
  )
}

/** A review that leaves the queue can have a new verdict, so the list loads again. */
function useReloadAfterReview(queue: QueueEntry[] | undefined) {
  const client = useQueryClient()
  const before = useRef<number[]>([])
  useEffect(() => {
    if (!queue) return
    const active = queue.filter(isActive).map(({ id }) => id)
    if (before.current.some((id) => !active.includes(id))) void client.invalidateQueries({ queryKey: keys.pullRequests })
    before.current = active
  }, [queue, client])
}

function State({ state, last_commit_reviewed }: OpenPullRequest) {
  const isEarlier = (state === 'ready' || state === 'not ready') && !last_commit_reviewed
  return (
    <>
      <Badge tone={STATES[state]}>{capitalize(state)}</Badge>
      {isEarlier && <div className="small muted">The last commit is not reviewed</div>}
    </>
  )
}

/** While the queue loads nobody knows whether the review is in it, so the button waits. */
function RequestButton({ pullRequest: { repository, number }, isQueued, isLoading }:
  { pullRequest: OpenPullRequest; isQueued: boolean; isLoading: boolean }) {
  return (
    <ActionButton action={() => requestReview(repository, number)} disabled={isQueued || isLoading}
      refresh={[keys.queue, keys.status, keys.reviews, keys.pullRequests]}>
      {isQueued ? 'In the queue' : 'Request a review'}
    </ActionButton>
  )
}
