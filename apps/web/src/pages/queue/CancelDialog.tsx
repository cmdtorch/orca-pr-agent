import { useQueryClient, type QueryKey } from '@tanstack/react-query'
import { cancelReview } from '../../api/actions'
import { queueQuery } from '../../api/queries'
import type { QueueEntry } from '../../api/types'
import { ConfirmDialog } from '../../ui/dialog'

/** Asks before a waiting or running review is cancelled. */
export function CancelDialog({ review, refresh, onClose }:
  { review: QueueEntry; refresh: readonly QueryKey[]; onClose: () => void }) {
  const client = useQueryClient()
  // Its button must become "Stopping" at once, and not only after the next answer of the queue.
  const showStopping = (answer: QueueEntry) => {
    if (answer.state !== 'running') return
    client.setQueryData(queueQuery().queryKey, (queue) => queue?.map((entry) => (entry.id === answer.id ? answer : entry)))
  }
  return (
    <ConfirmDialog title="Cancel this review?" confirm="Cancel review" keep="Keep it" refresh={refresh}
      action={() => cancelReview(review.id)} onDone={showStopping} onClose={onClose}>
      <p>
        {`${review.repository} #${review.number} `}
        {review.state === 'running' ? 'is under review. The bot stops and publishes nothing.'
          : 'waits for its review. The bot publishes nothing.'}
      </p>
      <p className="muted">A new commit or a request starts a new review.</p>
    </ConfirmDialog>
  )
}
