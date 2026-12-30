import type { QueryKey } from '@tanstack/react-query'
import { repeatReview } from '../../api/actions'
import type { QueueEntry } from '../../api/types'
import { ActionButton, LinkButton } from '../../ui/button'
import { formatTime, NONE } from '../../ui/format'
import { useLocalList } from '../../ui/local-list'
import { Pager } from '../../ui/pager'
import { PullRequestName } from '../../ui/pull-request'
import { Card } from '../../ui/section'
import { Table } from '../../ui/table'
import { formatAttempts } from './attempts'

const SORTS = {
  name: ({ repository, number }: QueueEntry) => [repository, number],
  attempts: ({ attempts }: QueueEntry) => attempts,
  time: ({ finished_at }: QueueEntry) => finished_at && Date.parse(finished_at),
}

export function FailedTable({ reviews, now, refresh }:
  { reviews: QueueEntry[]; now: number; refresh: readonly QueryKey[] }) {
  const { rows, sorting, pager } = useLocalList({ rows: reviews, sorts: SORTS, first: { sort: 'time', direction: 'desc' } })
  return (
    <Card flush title="Failed">
      <Table label="Failed" rows={rows} rowKey={(review) => review.id} sorting={sorting} columns={[
        {
          title: 'Pull request', sort: 'name',
          cell: (review) => <PullRequestName {...review} to={`/reviews/${review.id}`} />,
        },
        { title: 'Error', cell: (review) => <span className="problem">{review.error ?? NONE}</span> },
        { title: 'Attempts', sort: 'attempts', first: 'desc', cell: (review) => formatAttempts(review.attempts) },
        {
          title: 'Failed', sort: 'time', first: 'desc',
          cell: (review) => (review.finished_at ? formatTime(review.finished_at, now) : NONE),
        },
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
      <Pager {...pager} />
    </Card>
  )
}
