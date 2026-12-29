import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { requestReview } from '../../api/actions'
import { keys, pullRequestsQuery, queueQuery } from '../../api/queries'
import type { OpenPullRequest, QueueEntry } from '../../api/types'
import { Badge, type Tone } from '../../ui/badge'
import { ActionButton, ExternalButton } from '../../ui/button'
import { capitalize, formatAge, NONE } from '../../ui/format'
import { PullRequestName } from '../../ui/pull-request'
import { Card, Empty, PageHead, SectionState, TableSkeleton } from '../../ui/section'
import { Table } from '../../ui/table'

const STATES: Record<OpenPullRequest['state'], Tone> = {
  draft: 'neutral', 'no review yet': 'info', ready: 'ok', 'not ready': 'warning',
}

const nameOf = ({ repository, number }: { repository: string; number: number }) => `${repository} #${number}`

const isActive = ({ state }: QueueEntry) => state === 'waiting' || state === 'running'

export function PullRequestsPage() {
  return (
    <>
      <PageHead title="Pull requests" text="Open pull requests of the repositories that are on, the oldest first." />
      <SectionState query={useQuery(pullRequestsQuery())} skeleton={<TableSkeleton />}
        isEmpty={(list) => list.length === 0}
        empty={<Empty icon="pullRequests" title="No open pull requests"
          text="Open pull requests of the repositories that are on show up here." />}>
        {(list) => <Card flush title={`${list.length} open`}><PullRequestTable list={list} /></Card>}
      </SectionState>
    </>
  )
}

function PullRequestTable({ list }: { list: OpenPullRequest[] }) {
  const queue = useQuery(queueQuery())
  const queued = new Set(queue.data?.filter(isActive).map(nameOf))
  useReloadAfterReview(queue.data)
  return (
    <Table label="Pull requests" rows={list} rowKey={nameOf} columns={[
      { title: 'Pull request', cell: ({ repository, number, title, url, review_id }) => (
        <PullRequestName repository={repository} number={number} title={title}
          {...(review_id === null ? { href: url } : { to: `/reviews/${review_id}` })} />
      ) },
      { title: 'Author', cell: ({ author }) => author ?? NONE },
      { title: 'Age', cell: ({ age_seconds }) => formatAge(age_seconds) },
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
