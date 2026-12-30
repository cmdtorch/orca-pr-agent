import { useQuery } from '@tanstack/react-query'
import { useLocation, useNavigate, useParams } from 'react-router'
import { repeatReview } from '../../api/actions'
import { keys, reviewQuery } from '../../api/queries'
import type { Review } from '../../api/types'
import { Badge, StateBadge, VerdictBadge } from '../../ui/badge'
import { ActionButton, ExternalButton, LinkButton } from '../../ui/button'
import { capitalize, formatDuration, formatTokens, NONE, plural } from '../../ui/format'
import { BackLink, Card, CardSkeletons, Empty, PageHead, SectionState, Skeleton } from '../../ui/section'
import { AttemptCards, AttemptTable } from './Attempts'
import { Findings } from './Findings'
import { EarlierNotice, History, type ListState } from './History'
import './reviews.css'

const MOST_ATTEMPTS = 3

export function ReviewPage() {
  const { id = '' } = useParams()
  const { state } = useLocation() as { state: ListState }
  return (
    <>
      <BackLink to={`/reviews${state?.search ?? ''}`}>Reviews</BackLink>
      <SectionState query={useQuery(reviewQuery(id))} skeleton={<ReviewSkeleton />} missing={<Missing />}>
        {(review) => (
          <>
            <EarlierNotice review={review} state={state} />
            <Head review={review} />
            <History review={review} state={state} />
            <Details review={review} />
          </>
        )}
      </SectionState>
    </>
  )
}

function Details({ review }: { review: Review }) {
  if (review.state === 'failed') return <AttemptTable attempts={review.attempts} />
  if (!review.verdict) return <AttemptCards review={review} />
  return (
    <div className="grid-wide">
      <Findings findings={review.findings} />
      <AttemptCards review={review} />
    </div>
  )
}

function Head({ review }: { review: Review }) {
  const { id, state, verdict, risk, findings } = review
  const navigate = useNavigate()
  const text = textOf(review)
  return (
    <Card className="review-head">
      <PageHead title={review.title} text={<span className="mono">{review.repository} #{review.number}</span>}>
        <ExternalButton href={review.url}>Open on GitHub</ExternalButton>
        {state !== 'waiting' && state !== 'running' && (
          <ActionButton icon="repeat" tone={state === 'failed' ? 'primary' : undefined} action={() => repeatReview(id)}
            refresh={[keys.queue, keys.status, keys.reviews]} onDone={() => void navigate('/queue')}>
            Repeat
          </ActionButton>
        )}
      </PageHead>
      <div className="row">
        <StateBadge state={state} />
        {verdict && (
          <>
            <VerdictBadge verdict={verdict} />
            {risk && <Badge>{capitalize(risk)} risk</Badge>}
            <Badge>{plural(findings.length, 'finding')}</Badge>
          </>
        )}
      </div>
      {text && <p className="review-text">{text}</p>}
      <Facts review={review} />
    </Card>
  )
}

/** What the review says, or why it says nothing. null: it is not finished. */
function textOf({ state, summary, note, attempts, cancelled_by, cancel_reason }: Review): string | null {
  if (state === 'failed') {
    const all = attempts.length === MOST_ATTEMPTS ? 'All three attempts failed. ' : ''
    return `No review was published. ${all}Repeat starts a new review of the last commit.`
  }
  if (state === 'cancelled') return cancelled_by ? `Cancelled by ${cancelled_by}` : cancel_reason
  return note ?? summary
}

function Facts({ review }: { review: Review }) {
  const { attempts } = review
  const facts = {
    Author: review.author ?? NONE,
    Commit: review.commit.slice(0, 7),
    Duration: formatDuration(review.duration_seconds),
    Model: review.model ?? NONE,
    Tokens: formatTokens(review.tokens),
    // An attempt that a used-up limit stopped does not count, so there can be more than the largest number.
    Attempts: attempts.length > MOST_ATTEMPTS ? attempts.length : `${attempts.length} of ${MOST_ATTEMPTS}`,
  }
  return (
    <dl className="review-facts">
      {Object.entries(facts).map(([name, value]) => (
        <div key={name}><dt className="small muted">{name}</dt><dd className="mono">{value}</dd></div>
      ))}
    </dl>
  )
}

const Missing = () => (
  <Empty icon="reviews" title="The review does not exist" text="The list has all reviews.">
    <LinkButton to="/reviews">Go to the reviews</LinkButton>
  </Empty>
)

const ReviewSkeleton = () => (
  <>
    <Card>
      <Skeleton width="25%" />
      <Skeleton width="50%" height={28} />
      <Skeleton width="30%" height={22} />
      <Skeleton width="70%" />
      <Skeleton height={60} />
    </Card>
    <Card>
      <Skeleton width="30%" height={20} />
      <Skeleton height={80} />
    </Card>
    <div className="grid-wide">
      <div className="review-list"><CardSkeletons count={3} /></div>
      <CardSkeletons count={1} />
    </div>
  </>
)
