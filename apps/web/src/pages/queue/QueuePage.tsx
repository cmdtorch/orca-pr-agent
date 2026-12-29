import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { keys, queueQuery, statusQuery } from '../../api/queries'
import type { QueueEntry } from '../../api/types'
import { Button } from '../../ui/button'
import { plural } from '../../ui/format'
import { isHeld, LimitNotice } from '../../ui/limit'
import { useNow } from '../../ui/now'
import { Card, Empty, PageHead, SectionState, Skeleton, TableSkeleton } from '../../ui/section'
import { CancelDialog } from './CancelDialog'
import { FailedTable } from './FailedTable'
import './queue.css'
import { RequestReviewDialog } from './RequestReviewDialog'
import { RunningReview } from './RunningReview'
import { WaitingTable } from './WaitingTable'

/** What an action on this page changes. */
const CHANGED = [keys.queue, keys.status]

export function QueuePage() {
  const queue = useQuery(queueQuery())
  const { data: status } = useQuery(statusQuery())
  const now = useNow()
  const [isAsking, setAsking] = useState(false)
  const [cancelId, setCancelId] = useState<number | null>(null)

  const inState = (state: QueueEntry['state']) => (queue.data ?? []).filter((review) => review.state === state)
  const [running, waiting, failed] = [inState('running'), inState('waiting'), inState('failed')]
  // The queue refreshes while the question is open: the review can start, or leave the queue.
  const toCancel = [...running, ...waiting].find((review) => review.id === cancelId && review.cancelled_by === null)
  const hold = status && isHeld(status.hold, now) ? status.hold : null
  const cancel = (review: QueueEntry) => setCancelId(review.id)

  return (
    <>
      <PageHead title="Queue" text="Reviews that run, wait or failed in the last 7 days.">
        <Button tone="primary" icon="add" onClick={() => setAsking(true)}>Request a review</Button>
      </PageHead>
      {queue.data && <LimitNotice hold={hold} waiting={waiting.length} now={now} />}
      <SectionState query={queue} skeleton={<QueueSkeleton />} isEmpty={(reviews) => reviews.length === 0}
        empty={(
          <Empty icon="queue" title="The queue is empty" text="No review runs, waits or failed in the last 7 days.">
            <Button tone="primary" onClick={() => setAsking(true)}>Request a review</Button>
          </Empty>
        )}>
        {() => (
          <>
            {running.length > 0 && (
              <section className="queue-running">
                <div className="between">
                  <h2>Running</h2>
                  {status && <span className="muted small">{placesInUse(running.length, status.max_parallel)}</span>}
                </div>
                <div className="grid-2">
                  {running.map((review) => (
                    <RunningReview key={review.id} review={review} now={now} onCancel={cancel} />
                  ))}
                </div>
              </section>
            )}
            {waiting.length > 0 && (
              <WaitingTable reviews={waiting} running={running} hold={hold} now={now} refresh={CHANGED} onCancel={cancel} />
            )}
            {failed.length > 0 && <FailedTable reviews={failed} now={now} refresh={CHANGED} />}
          </>
        )}
      </SectionState>
      {isAsking && <RequestReviewDialog refresh={CHANGED} onClose={() => setAsking(false)} />}
      {toCancel && <CancelDialog review={toCancel} refresh={CHANGED} onClose={() => setCancelId(null)} />}
    </>
  )
}

/** The worker says how many places there are. Before its first sign of life nobody knows it. */
const placesInUse = (used: number, places: number | null) =>
  places === null ? `${plural(used, 'place')} in use` : `${used} of ${plural(places, 'place')} in use`

function QueueSkeleton() {
  return (
    <>
      <div className="grid-2">
        {[1, 2].map((card) => (
          <Card key={card}>
            <Skeleton width="40%" /><Skeleton width="75%" height={20} /><Skeleton height={40} /><Skeleton width="30%" />
          </Card>
        ))}
      </div>
      <TableSkeleton rows={4} />
    </>
  )
}
