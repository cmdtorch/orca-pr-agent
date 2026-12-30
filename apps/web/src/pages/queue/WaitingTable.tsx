import type { QueryKey } from '@tanstack/react-query'
import { moveToFront } from '../../api/actions'
import type { Hold, QueueEntry } from '../../api/types'
import { Badge } from '../../ui/badge'
import { ActionButton, Button } from '../../ui/button'
import { formatAgo, formatClock, formatReset } from '../../ui/format'
import { useLocalList } from '../../ui/local-list'
import { Pager } from '../../ui/pager'
import { PullRequestName } from '../../ui/pull-request'
import { Card } from '../../ui/section'
import { Table } from '../../ui/table'
import { formatAttempts } from './attempts'

interface Props {
  /** in the order in which they start */
  reviews: QueueEntry[]
  running: QueueEntry[]
  /** the used-up limit that holds the queue now */
  hold: Hold | null
  now: number
  refresh: readonly QueryKey[]
  onCancel: (review: QueueEntry) => void
}

export function WaitingTable({ reviews, running, hold, now, refresh, onCancel }: Props) {
  const list = useLocalList({ rows: reviews })
  const busy = new Set(running.map((review) => review.repository))
  return (
    <Card flush title="Waiting" aside="In the order in which they start">
      <Table label="Waiting" rows={list.rows} rowKey={(review) => review.id} columns={[
        { title: 'Place', cell: (review) => <span className="mono">{reviews.indexOf(review) + 1}</span> },
        { title: 'Pull request', cell: (review) => <PullRequestName {...review} to={`/reviews/${review.id}`} /> },
        {
          title: 'Starts',
          cell: (review) => (
            <div className="queue-starts">
              <span>{whenItStarts(review, busy, hold, now)}</span>
              {review.attempts > 0 && review.error && <span className="small problem">{review.error}</span>}
              {review.requested_by && <Badge tone="info">Requested by {review.requested_by}</Badge>}
            </div>
          ),
        },
        { title: 'Attempts', cell: (review) => formatAttempts(review.attempts) },
        { title: 'Came in', cell: (review) => formatAgo(review.queued_at, now) },
        {
          title: '',
          cell: (review) => (
            <>
              <ActionButton action={() => moveToFront(review.id)} refresh={refresh}>Move to front</ActionButton>
              <Button tone="danger" onClick={() => onCancel(review)}>Cancel</Button>
            </>
          ),
        },
      ]} />
      <Pager {...list.pager} />
    </Card>
  )
}

/** Several reasons can apply. The first one of this order shows. */
function whenItStarts(review: QueueEntry, busy: Set<string>, hold: Hold | null, now: number): string {
  if (hold) return `After the limit resets${hold.until === null ? '' : `, ${formatReset(hold.until, now)}`}`
  if (review.not_before !== null && Date.parse(review.not_before) > now) {
    return `${review.attempts > 0 ? 'Next attempt at' : 'Quiet time until'} ${formatClock(review.not_before)}`
  }
  if (busy.has(review.repository)) return 'After the running review of this repository'
  return 'When a place is free'
}
