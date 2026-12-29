import type { Attempt, Review } from '../../api/types'
import { Badge, StateBadge } from '../../ui/badge'
import { capitalize, formatSeconds, formatSteps, NONE } from '../../ui/format'
import { useNow } from '../../ui/now'
import { Card } from '../../ui/section'
import { Table } from '../../ui/table'

/** The attempts of a failed review: how far each one came, and its error. */
export function AttemptTable({ attempts }: { attempts: Attempt[] }) {
  const now = useNow()
  return (
    <Card flush title="Attempts">
      <Table label="Attempts" rows={attempts} rowKey={({ number }) => number} columns={[
        { title: 'Attempt', cell: ({ number }) => number },
        { title: 'Started', cell: ({ started_at }) => <span className="mono">{formatSeconds(started_at, now)}</span> },
        { title: 'Last step', cell: ({ steps }) => capitalize(steps.at(-1)?.name ?? 'started') },
        { title: 'Error', cell: ({ error }) => (error ? <span className="problem">{error}</span> : NONE) },
      ]} />
    </Card>
  )
}

/** An attempt with the time when it came into the queue. The next attempt of a review that waits has only this time. */
type Queued = Partial<Attempt> & { number: number; queued_at: string | null }

/** The attempts with all their steps, the newest first. */
export function AttemptCards({ review }: { review: Review }) {
  const attempts = withQueue(review)
  if (attempts.length === 0) return null
  return (
    <section className="review-list">
      <h2>Attempts</h2>
      {attempts.reverse().map((attempt) => <AttemptCard key={attempt.number} attempt={attempt} state={review.state} />)}
    </section>
  )
}

/** A review goes back into the queue when an attempt fails. */
function withQueue({ state, queued_at, attempts }: Review): Queued[] {
  const list: Queued[] = attempts.map((attempt, index) => (
    { ...attempt, queued_at: index === 0 ? queued_at : attempts[index - 1]!.finished_at }))
  const last = attempts.at(-1)
  if ((state === 'waiting' || state === 'running') && (!last || last.finished_at)) {
    list.push({ number: (last?.number ?? 0) + 1, queued_at: last?.finished_at ?? queued_at })
  }
  return list
}

function AttemptCard({ attempt, state }: { attempt: Queued; state: Review['state'] }) {
  const { number, queued_at, started_at, finished_at, steps = [], error } = attempt
  const now = useNow()
  const lines = [
    ...(queued_at ? [{ name: 'queued', at: queued_at }] : []),
    ...(started_at ? [{ name: 'started', at: started_at }] : []),
    ...steps,
  ]
  const end = error && finished_at ? [finished_at] : []
  const times = formatSteps([...lines.map(({ at }) => at), ...end], now)
  return (
    <Card className="review-part">
      <div className="between">
        <h3>Attempt {number}</h3>
        {error ? <Badge tone="bad">Failed</Badge>
          : steps.some(({ name }) => name === 'published') ? <Badge tone="ok">Published</Badge>
            : <StateBadge state={state} />}
      </div>
      <ul className="review-steps">
        {lines.map(({ name }, index) => (
          <li key={name} className="between">
            <span>{capitalize(name)}</span><span className="mono muted">{times[index]}</span>
          </li>
        ))}
      </ul>
      {error && <p className="small problem">{times[lines.length]} {error}</p>}
    </Card>
  )
}
