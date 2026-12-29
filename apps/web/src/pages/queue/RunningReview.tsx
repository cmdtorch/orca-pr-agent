import { useId } from 'react'
import { Link } from 'react-router'
import type { QueueEntry } from '../../api/types'
import { Button } from '../../ui/button'
import { capitalize, formatClock, formatDuration, NONE } from '../../ui/format'
import { formatAttempts } from './attempts'

const STEPS = ['queued', 'started', 'code ready', 'reviewer asked', 'reviewer answered', 'published']

/** The card of a running review. A review that has just started has no attempt yet: `started_at` is null, and
 *  `attempts` does not count the coming one. */
export function RunningReview({ review, now, onCancel }:
  { review: QueueEntry; now: number; onCancel: (review: QueueEntry) => void }) {
  const { repository, number, title, attempts, started_at } = review
  const id = useId()
  return (
    <article className="card" aria-labelledby={id}>
      <div className="queue-card-head">
        <div>
          <Link id={id} to={`/reviews/${review.id}`} className="mono">{`${repository} #${number}`}</Link>
          <h3>{title}</h3>
        </div>
        {review.cancelled_by === null
          ? <Button tone="danger" onClick={() => onCancel(review)}>Cancel</Button>
          : <Button tone="danger" disabled>Stopping</Button>}
      </div>
      <Steps review={review} />
      <div className="between muted small">
        <span>Attempt {formatAttempts(started_at === null ? attempts + 1 : attempts)}</span>
        {started_at !== null && (
          <span className="mono">Runs for {formatDuration((now - Date.parse(started_at)) / 1000)}</span>
        )}
      </div>
    </article>
  )
}

function Steps({ review }: { review: QueueEntry }) {
  const times = new Map<string, string>(review.steps.map(({ name, at }) => [name, at]))
  times.set('queued', review.queued_at)
  if (review.started_at !== null) times.set('started', review.started_at)
  const present = STEPS.findLastIndex((step) => times.has(step)) + 1
  return (
    <ol className="queue-steps">
      {STEPS.map((step, index) => {
        const at = times.get(step)
        const isPresent = index === present
        return (
          <li key={step} className={index < present ? 'queue-step-done' : undefined}
            aria-current={isPresent ? 'step' : undefined}>
            <span>{capitalize(step)}</span>
            <span className="mono">{at ? formatClock(at) : isPresent ? 'now' : NONE}</span>
          </li>
        )
      })}
    </ol>
  )
}
