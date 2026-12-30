import { Link } from 'react-router'
import type { HistoryEntry, Review } from '../../api/types'
import { StateBadge, VerdictBadge } from '../../ui/badge'
import { formatTime, formatTokens, plural } from '../../ui/format'
import { Icon } from '../../ui/icon'
import { useNow } from '../../ui/now'
import { Card } from '../../ui/section'

/** What the page of a review gets from the list and passes on: the filters, for the link "Reviews". */
export type ListState = { search?: string } | null

/** All reviews of the pull request, the newest first. The open one is marked. */
export function History({ review, state }: { review: Review; state: ListState }) {
  const { id, history, history_tokens } = review
  return (
    <Card flush title={`${plural(history.length, 'review')} of this pull request`}
      aside={history_tokens !== null && `${formatTokens(history_tokens)} tokens in all`}>
      <ul className="review-history">
        {history.map((entry) => <li key={entry.id}><Entry entry={entry} isOpen={entry.id === id} state={state} /></li>)}
      </ul>
    </Card>
  )
}

function Entry({ entry, isOpen, state }: { entry: HistoryEntry; isOpen: boolean; state: ListState }) {
  const { id, number, verdict, findings, commit, queued_at } = entry
  const now = useNow()
  return (
    <Link to={`/reviews/${id}`} state={state} aria-current={isOpen ? 'page' : undefined}>
      <div className="between">
        <strong>Review {number}</strong>{' '}
        {verdict ? <VerdictBadge verdict={verdict} /> : <StateBadge state={entry.state} />}
      </div>
      <p>{findings === null ? 'No result' : plural(findings, 'finding')}</p>
      <p className="small muted">{formatTime(queued_at, now)} · <span className="mono">{commit.slice(0, 7)}</span></p>
    </Link>
  )
}

/** Shows only when the pull request has a newer review. */
export function EarlierNotice({ review: { id, history }, state }: { review: Review; state: ListState }) {
  const last = history[0]
  if (!last || last.id === id) return null
  return (
    <div className="notice review-earlier">
      <Icon name="reviews" />
      <p><b>This is an earlier review.</b> <Link to={`/reviews/${last.id}`} state={state}>Open the last review</Link></p>
    </div>
  )
}
