import type { QueryKey } from '@tanstack/react-query'
import { repeatReview } from '../../api/actions'
import type { QueueEntry } from '../../api/types'
import { ActionButton, LinkButton } from '../../ui/button'
import { formatTime, NONE } from '../../ui/format'
import { PullRequestName } from '../../ui/pull-request'
import { Card } from '../../ui/section'
import { Table } from '../../ui/table'
import { formatAttempts } from './attempts'

/** The server gives the newest one first. */
export function FailedTable({ reviews, now, refresh }:
  { reviews: QueueEntry[]; now: number; refresh: readonly QueryKey[] }) {
  return (
    <Card flush title="Failed">
      <Table label="Failed" rows={reviews} rowKey={(review) => review.id} columns={[
        { title: 'Pull request', cell: (review) => <PullRequestName {...review} to={`/reviews/${review.id}`} /> },
        { title: 'Error', cell: (review) => <span className="problem">{review.error ?? NONE}</span> },
        { title: 'Attempts', cell: (review) => formatAttempts(review.attempts) },
        { title: 'Failed', cell: (review) => (review.finished_at ? formatTime(review.finished_at, now) : NONE) },
        {
          title: '',
          cell: (review) => (
            <>
              <LinkButton to={`/reviews/${review.id}`}>Open</LinkButton>
              <ActionButton icon="repeat" action={() => repeatReview(review.id)} refresh={refresh}>Repeat</ActionButton>
            </>
          ),
        },
      ]} />
    </Card>
  )
}
